# FIXTRACK — Garage Management Starter

A dark-blue Flask web app for managing garage customers, vehicles, repair jobs, appointments and manually recorded payments.

## Requirements
- Python 3.10 or newer
- VS Code (recommended)

## 1. Open the project
Open the `FIXTRACK` folder in VS Code. Open the VS Code terminal in that folder.

## 2. Create and activate a virtual environment

Windows PowerShell:
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```
If PowerShell blocks activation, use Command Prompt:
```bat
.venv\Scripts\activate.bat
```

macOS/Linux:
```bash
python3 -m venv .venv
source .venv/bin/activate
```

## 3. Install packages
```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 4. Configure the secret
Copy `.env.example` to `.env` and replace `SECRET_KEY` with a long random value. The app can run without a `.env` file for local testing, but do not deploy with the development secret.

## 5. Run the website
```bash
python app.py
```
Open `http://127.0.0.1:5000` in your browser and create your garage account.

The SQLite database file `fixtrack.db` is created automatically in the project folder.

## 6. Run tests
```bash
python -m unittest discover -s tests -v
```

## Important commercial-launch work still required
This is a starter, not a production-audited SaaS. Before accepting real customers, add database migrations (Flask-Migrate/Alembic), automated backups, email verification, password reset, login rate limiting, audit logs, role-based permissions, data export/deletion, monitoring, HTTPS, secure production secrets, PostgreSQL deployment, privacy/terms documents and professional security review. Subscription billing is not connected. Payments in this app are records only; the app does not charge cards or contact mobile-money providers. Monetary amounts have no configured currency yet.
