import os, sqlite3, csv, io
from datetime import datetime, date
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, send_file, g
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-demo-secret-before-deployment")
DB_PATH = os.environ.get("DATABASE_PATH", os.path.join(os.path.dirname(__file__), "pawpal.db"))

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

@app.context_processor
def inject_globals():
    return {"nowdate": date.today().strftime("%d %b %Y")}

@app.teardown_appcontext
def close_db(exc):
    conn = g.pop("db", None)
    if conn is not None: conn.close()

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'Admin');
    CREATE TABLE IF NOT EXISTS pets(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, species TEXT NOT NULL, breed TEXT NOT NULL, age TEXT, gender TEXT, price REAL NOT NULL CHECK(price>=0), status TEXT NOT NULL DEFAULT 'Available', supplier_id INTEGER, health TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS customers(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, phone TEXT NOT NULL, email TEXT, address TEXT);
    CREATE TABLE IF NOT EXISTS suppliers(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, phone TEXT, email TEXT, address TEXT);
    CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, category TEXT NOT NULL, qty INTEGER NOT NULL DEFAULT 0 CHECK(qty>=0), price REAL NOT NULL CHECK(price>=0), expiry TEXT, supplier_id INTEGER, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS health_records(id INTEGER PRIMARY KEY AUTOINCREMENT, pet_id INTEGER NOT NULL REFERENCES pets(id) ON DELETE CASCADE, record_type TEXT NOT NULL, record_date TEXT, due_date TEXT, notes TEXT);
    CREATE TABLE IF NOT EXISTS sales(id INTEGER PRIMARY KEY AUTOINCREMENT, customer_id INTEGER REFERENCES customers(id) ON DELETE SET NULL, customer_name TEXT, sale_date TEXT NOT NULL, subtotal REAL NOT NULL, discount REAL NOT NULL, total REAL NOT NULL, payment TEXT NOT NULL, payment_status TEXT NOT NULL DEFAULT 'Paid');
    CREATE TABLE IF NOT EXISTS sale_items(id INTEGER PRIMARY KEY AUTOINCREMENT, sale_id INTEGER NOT NULL REFERENCES sales(id) ON DELETE CASCADE, item_type TEXT NOT NULL, item_id INTEGER NOT NULL, item_name TEXT NOT NULL, qty INTEGER NOT NULL, unit_price REAL NOT NULL, line_total REAL NOT NULL);
    CREATE TABLE IF NOT EXISTS stock_purchases(id INTEGER PRIMARY KEY AUTOINCREMENT, supplier_id INTEGER REFERENCES suppliers(id) ON DELETE SET NULL, purchase_date TEXT NOT NULL, total_cost REAL NOT NULL, notes TEXT);
    """)
    count=conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if not count:
        conn.execute("INSERT INTO users(username,password_hash,role) VALUES(?,?,?)",("admin",generate_password_hash(os.environ.get("ADMIN_PASSWORD","PawPal@123")),"Admin"))
        conn.executemany("INSERT INTO pets(name,species,breed,age,gender,price,status,health) VALUES(?,?,?,?,?,?,?,?)",[
          ("Milo","Dog","Golden Retriever","4 months","Male",18000,"Available","First vaccination recorded"),
          ("Luna","Cat","Persian","6 months","Female",12000,"Available","Routine check due soon"),
          ("Coco","Dog","Beagle","8 months","Female",15000,"Available","Healthy at last store check")])
        conn.executemany("INSERT INTO products(name,category,qty,price,expiry) VALUES(?,?,?,?,?)",[
          ("Puppy Starter Food","Food",4,850,"2027-04-30"),("Rope Chew Toy","Toys",18,220,""),("Pet Shampoo","Grooming",3,340,"2027-01-15"),("Cat Litter 5kg","Hygiene",12,490,"")])
        conn.execute("INSERT INTO customers(name,phone,email,address) VALUES(?,?,?,?)",("Ananya Rao","9876543210","ananya@example.com",""))
    conn.commit(); conn.close()

def login_required(f):
    @wraps(f)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("login", next=request.path))
        return f(*args, **kwargs)
    return wrapped

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method=="POST":
        username=request.form.get("username","").strip()
        password=request.form.get("password","")
        user=db().execute("SELECT * FROM users WHERE username=?",(username,)).fetchone()
        if user and check_password_hash(user["password_hash"],password):
            session.clear(); session["user_id"]=user["id"]; session["username"]=user["username"]; session["role"]=user["role"]
            return redirect(request.args.get("next") or url_for("dashboard"))
        flash("Incorrect username or password.","error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear(); return redirect(url_for("login"))

@app.route("/")
@login_required
def dashboard():
    conn=db()
    stats={
      "pets":conn.execute("SELECT COUNT(*) FROM pets WHERE status='Available'").fetchone()[0],
      "products":conn.execute("SELECT COUNT(*) FROM products").fetchone()[0],
      "sales":conn.execute("SELECT COUNT(*) FROM sales").fetchone()[0],
      "low":conn.execute("SELECT COUNT(*) FROM products WHERE qty<=5").fetchone()[0],
      "revenue":conn.execute("SELECT COALESCE(SUM(total),0) FROM sales").fetchone()[0]}
    recent=conn.execute("SELECT s.*, COALESCE(c.name,s.customer_name,'Walk-in') customer FROM sales s LEFT JOIN customers c ON c.id=s.customer_id ORDER BY s.id DESC LIMIT 6").fetchall()
    low=conn.execute("SELECT * FROM products WHERE qty<=5 ORDER BY qty ASC").fetchall()
    return render_template("dashboard.html",stats=stats,recent=recent,low=low)

@app.route("/pets",methods=["GET","POST"])
@login_required
def pets():
    conn=db()
    if request.method=="POST":
        try:
            name=request.form["name"].strip(); species=request.form["species"].strip(); breed=request.form["breed"].strip()
            price=float(request.form["price"])
            if not name or not species or not breed or price<0: raise ValueError()
            conn.execute("INSERT INTO pets(name,species,breed,age,gender,price,status,health,supplier_id) VALUES(?,?,?,?,?,?,?,?,?)",
              (name,species,breed,request.form.get("age",""),request.form.get("gender",""),price,request.form.get("status","Available"),request.form.get("health",""),request.form.get("supplier_id") or None))
            conn.commit(); flash("Pet profile saved.","success")
        except (ValueError,KeyError): flash("Please enter valid pet details and a non-negative price.","error")
        return redirect(url_for("pets"))
    q=request.args.get("q","")
    rows=conn.execute("SELECT * FROM pets WHERE name LIKE ? OR species LIKE ? OR breed LIKE ? ORDER BY id DESC",tuple([f"%{q}%"]*3)).fetchall()
    return render_template("pets.html",pets=rows,q=q)

@app.post("/pets/<int:item_id>/status")
@login_required
def pet_status(item_id):
    status=request.form.get("status")
    if status in ("Available","Sold"):
        db().execute("UPDATE pets SET status=? WHERE id=?",(status,item_id)); db().commit(); flash("Pet status updated.","success")
    return redirect(url_for("pets"))

@app.route("/products",methods=["GET","POST"])
@login_required
def products():
    conn=db()
    if request.method=="POST":
        try:
            name=request.form["name"].strip(); category=request.form["category"].strip()
            qty=int(request.form["qty"]); price=float(request.form["price"])
            if not name or not category or qty<0 or price<0: raise ValueError()
            conn.execute("INSERT INTO products(name,category,qty,price,expiry,supplier_id) VALUES(?,?,?,?,?,?)",
             (name,category,qty,price,request.form.get("expiry",""),request.form.get("supplier_id") or None))
            conn.commit(); flash("Product saved.","success")
        except (ValueError,KeyError): flash("Enter valid product details. Quantity and price cannot be negative.","error")
        return redirect(url_for("products"))
    q=request.args.get("q","")
    rows=conn.execute("SELECT * FROM products WHERE name LIKE ? OR category LIKE ? ORDER BY id DESC",(f"%{q}%",f"%{q}%")).fetchall()
    return render_template("products.html",products=rows,q=q)

@app.post("/products/<int:item_id>/restock")
@login_required
def restock(item_id):
    try:
        qty=int(request.form.get("qty","0"))
        if qty<=0: raise ValueError()
        db().execute("UPDATE products SET qty=qty+? WHERE id=?",(qty,item_id)); db().commit(); flash("Stock quantity updated.","success")
    except ValueError: flash("Restock quantity must be a positive whole number.","error")
    return redirect(url_for("products"))

@app.route("/customers",methods=["GET","POST"])
@login_required
def customers():
    conn=db()
    if request.method=="POST":
        name=request.form.get("name","").strip(); phone=request.form.get("phone","").strip()
        if not name or not phone: flash("Customer name and phone are required.","error")
        else:
            conn.execute("INSERT INTO customers(name,phone,email,address) VALUES(?,?,?,?)",(name,phone,request.form.get("email","").strip(),request.form.get("address","").strip()))
            conn.commit(); flash("Customer saved.","success")
        return redirect(url_for("customers"))
    q=request.args.get("q","")
    rows=conn.execute("SELECT * FROM customers WHERE name LIKE ? OR phone LIKE ? ORDER BY id DESC",(f"%{q}%",f"%{q}%")).fetchall()
    return render_template("customers.html",customers=rows,q=q)

@app.route("/suppliers",methods=["GET","POST"])
@login_required
def suppliers():
    conn=db()
    if request.method=="POST":
        name=request.form.get("name","").strip()
        if not name: flash("Supplier name is required.","error")
        else:
            conn.execute("INSERT INTO suppliers(name,phone,email,address) VALUES(?,?,?,?)",(name,request.form.get("phone",""),request.form.get("email",""),request.form.get("address","")))
            conn.commit(); flash("Supplier saved.","success")
        return redirect(url_for("suppliers"))
    return render_template("suppliers.html",suppliers=conn.execute("SELECT * FROM suppliers ORDER BY id DESC").fetchall())

@app.route("/billing",methods=["GET","POST"])
@login_required
def billing():
    conn=db()
    if request.method=="POST":
        try:
            item_type=request.form["item_type"]; item_id=int(request.form["item_id"]); qty=int(request.form["qty"])
            discount=float(request.form.get("discount",0)); payment=request.form.get("payment","Cash")
            if qty<1 or discount<0: raise ValueError()
            if item_type=="product":
                item=conn.execute("SELECT * FROM products WHERE id=?",(item_id,)).fetchone()
                if not item or item["qty"]<qty: raise ValueError("stock")
                name=item["name"]; price=float(item["price"])
            elif item_type=="pet":
                item=conn.execute("SELECT * FROM pets WHERE id=? AND status='Available'",(item_id,)).fetchone()
                if not item or qty!=1: raise ValueError("stock")
                name=item["name"]+" ("+item["species"]+")"; price=float(item["price"])
            else: raise ValueError()
            subtotal=price*qty
            if discount>subtotal: raise ValueError()
            customer_id=request.form.get("customer_id") or None
            customer=conn.execute("SELECT name FROM customers WHERE id=?",(customer_id,)).fetchone() if customer_id else None
            conn.execute("INSERT INTO sales(customer_id,customer_name,sale_date,subtotal,discount,total,payment,payment_status) VALUES(?,?,?,?,?,?,?,?)",
             (customer_id,customer["name"] if customer else "Walk-in",datetime.now().strftime("%Y-%m-%d %H:%M"),subtotal,discount,subtotal-discount,payment,"Paid"))
            sale_id=conn.execute("SELECT last_insert_rowid()").fetchone()[0]
            conn.execute("INSERT INTO sale_items(sale_id,item_type,item_id,item_name,qty,unit_price,line_total) VALUES(?,?,?,?,?,?,?)",
             (sale_id,item_type,item_id,name,qty,price,subtotal))
            if item_type=="product": conn.execute("UPDATE products SET qty=qty-? WHERE id=?",(qty,item_id))
            else: conn.execute("UPDATE pets SET status='Sold' WHERE id=?",(item_id,))
            conn.commit(); flash(f"Sale #{sale_id} completed. Receipt is ready below.","success")
            return redirect(url_for("receipt",sale_id=sale_id))
        except (ValueError,KeyError):
            conn.rollback(); flash("Sale could not be completed. Check item, quantity, discount and available stock.","error")
            return redirect(url_for("billing"))
    prods=conn.execute("SELECT * FROM products WHERE qty>0 ORDER BY name").fetchall()
    pets=conn.execute("SELECT * FROM pets WHERE status='Available' ORDER BY name").fetchall()
    customers=conn.execute("SELECT * FROM customers ORDER BY name").fetchall()
    sales=conn.execute("SELECT s.*, COALESCE(c.name,s.customer_name,'Walk-in') customer, (SELECT GROUP_CONCAT(item_name, ', ') FROM sale_items si WHERE si.sale_id=s.id) items FROM sales s LEFT JOIN customers c ON c.id=s.customer_id ORDER BY s.id DESC").fetchall()
    return render_template("billing.html",products=prods,pets=pets,customers=customers,sales=sales)

@app.route("/receipt/<int:sale_id>")
@login_required
def receipt(sale_id):
    conn=db()
    sale=conn.execute("SELECT s.*,COALESCE(c.name,s.customer_name,'Walk-in') customer, c.phone FROM sales s LEFT JOIN customers c ON c.id=s.customer_id WHERE s.id=?",(sale_id,)).fetchone()
    if not sale: flash("Receipt not found.","error"); return redirect(url_for("billing"))
    items=conn.execute("SELECT * FROM sale_items WHERE sale_id=?",(sale_id,)).fetchall()
    return render_template("receipt.html",sale=sale,items=items)

@app.route("/health",methods=["GET","POST"])
@login_required
def health():
    conn=db()
    if request.method=="POST":
        try:
            pet_id=int(request.form["pet_id"]); kind=request.form["record_type"].strip()
            if not kind: raise ValueError()
            conn.execute("INSERT INTO health_records(pet_id,record_type,record_date,due_date,notes) VALUES(?,?,?,?,?)",
             (pet_id,kind,request.form.get("record_date",""),request.form.get("due_date",""),request.form.get("notes","")))
            conn.commit(); flash("Care record saved.","success")
        except (ValueError,KeyError): flash("Please choose a pet and enter a record type.","error")
        return redirect(url_for("health"))
    pets=conn.execute("SELECT id,name,species FROM pets ORDER BY name").fetchall()
    rows=conn.execute("SELECT h.*,p.name pet_name,p.species FROM health_records h JOIN pets p ON p.id=h.pet_id ORDER BY COALESCE(h.due_date,'9999-12-31'),h.id DESC").fetchall()
    return render_template("health.html",pets=pets,records=rows,today=date.today().isoformat())

@app.route("/reports")
@login_required
def reports():
    conn=db()
    revenue=conn.execute("SELECT COALESCE(SUM(total),0) FROM sales").fetchone()[0]
    count=conn.execute("SELECT COUNT(*) FROM sales").fetchone()[0]
    products=conn.execute("SELECT * FROM products ORDER BY qty ASC,name").fetchall()
    sales=conn.execute("SELECT substr(sale_date,1,10) day,COUNT(*) count,SUM(total) total FROM sales GROUP BY substr(sale_date,1,10) ORDER BY day DESC").fetchall()
    return render_template("reports.html",revenue=revenue,count=count,average=revenue/count if count else 0,products=products,sales=sales)

@app.route("/export/products.csv")
@login_required
def export_products():
    out=io.StringIO(); writer=csv.writer(out); writer.writerow(["Product ID","Name","Category","Quantity","Unit Price","Expiry"])
    for p in db().execute("SELECT * FROM products ORDER BY name"):
        writer.writerow([p["id"],p["name"],p["category"],p["qty"],p["price"],p["expiry"]])
    return send_file(io.BytesIO(out.getvalue().encode("utf-8-sig")),mimetype="text/csv",as_attachment=True,download_name="pawpal-inventory.csv")

@app.route("/change-password",methods=["GET","POST"])
@login_required
def change_password():
    if request.method=="POST":
        old=request.form.get("old_password",""); new=request.form.get("new_password","")
        user=db().execute("SELECT * FROM users WHERE id=?",(session["user_id"],)).fetchone()
        if not check_password_hash(user["password_hash"],old): flash("Current password is incorrect.","error")
        elif len(new)<8: flash("New password must be at least 8 characters.","error")
        else:
            db().execute("UPDATE users SET password_hash=? WHERE id=?",(generate_password_hash(new),session["user_id"])); db().commit(); flash("Password changed.","success"); return redirect(url_for("dashboard"))
    return render_template("change_password.html")

@app.errorhandler(404)
def not_found(e): return render_template("404.html"),404

with app.app_context():
    init_db()

if __name__=="__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG")=="1",host="0.0.0.0",port=int(os.environ.get("PORT",5000)))
