# PawPal — Complete Pet Store Management System

A student-project web application based on the supplied Software Engineering project report.

## Features
- Login and logout with password hashing
- Dashboard summaries and low-stock alerts
- Pet profile management and availability status
- Product catalog, stock quantities, restocking and expiry dates
- Customer and supplier records
- Sales billing with quantity/discount validation
- Sale receipt, printable receipt and transaction history
- Inventory updates after sales; sold pets become unavailable
- Pet care/vaccination notes and due-date reminders
- Reports and inventory CSV export
- SQLite database created automatically with demo data

## Run locally (Windows / HP laptop)
1. Install Python 3.11 or 3.12 from https://www.python.org/downloads/ (check "Add Python to PATH").
2. Extract this ZIP to a folder.
3. Open the extracted folder in File Explorer.
4. Click the address bar, type `cmd`, and press Enter.
5. Run:
   ```
   py -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   python app.py
   ```
6. Open http://127.0.0.1:5000 in Chrome.
7. Demo login:
   - Username: `admin`
   - Password: `PawPal@123`
8. Immediately change the password from the sidebar.

## Run on macOS / Linux
```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```
Then visit http://127.0.0.1:5000.

## Deploy online
The project includes a `Procfile` for a Python web host such as Render. For a hosted deployment:
1. Upload the project to a private/public GitHub repository.
2. Create a new Web Service on your chosen host and connect the repository.
3. Build command: `pip install -r requirements.txt`
4. Start command: `gunicorn app:app`
5. Set environment variables:
   - `SECRET_KEY`: a long random secret
   - `ADMIN_PASSWORD`: a strong initial password
   - `DATABASE_PATH`: path on a persistent disk, e.g. `/var/data/pawpal.db` if your host supports persistent disks
6. If using SQLite in production, attach persistent storage and set `DATABASE_PATH` to its mounted path. Without persistent storage, database data may be lost during redeploys/restarts.
7. For a multi-user production deployment, use a managed database (MySQL or PostgreSQL) and configure backups. Do not use the demo credentials in a public deployment.

## Important limitations
- This is a complete educational prototype, not a security-audited commercial product.
- SQLite is used to keep local setup simple; the project report's suggested stack mentions MySQL. Database migration may be needed for the final requirement.
- Login currently has one seeded administrator account. Role fields are stored, but separate staff-user administration and granular role authorization are not implemented.
- Payment method is recorded for demonstration; the system does not process actual payments.
- Care reminders are displayed from saved due dates; the system does not send push/email notifications.
- Never enter real customer data in a public demo until security, hosting and privacy controls have been reviewed.

## Reset demo data
Stop the app, then delete `pawpal.db` from the project folder and restart `python app.py`. This recreates sample data and the default demo admin. Existing sales and added records will be removed.
