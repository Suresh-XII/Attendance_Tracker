# Student Attendance Tracker

A Flask-based attendance management system for schools. It supports admin, teacher, and student workflows, attendance marking, verification approvals, low-attendance alerts, Excel export, and a polished responsive UI.

**Note**: See [FEATURES.md](FEATURES.md) for the complete feature log and development history.

## What This Project Does

- Admins manage classes, teachers, students, verifications, and low-attendance alerts.
- Teachers mark attendance, review contact changes, and open a short self-attendance window for students.
- Students register using roll number and date of birth, view their own attendance, and request contact updates.
- The app exports reports to Excel and stores data in SQLite by default.

## Key Features

- Role-based login for Admin, Teacher, and Student
- Student registration using roll number + date of birth
- Student management with parent contact and photo details
- Daily attendance entry with Present, Absent, and On Duty options
- Daily, weekly, and monthly attendance register views
- Teacher-controlled 2-minute student self-attendance window
- Parent contact verification workflow: student â†’ teacher â†’ admin
- Low-attendance alert tracking with batch email support
- Excel export for class and individual reports
- Modern responsive UI with improved typography and color system

## Roles & Permissions

### Admin

- Manage classes, teachers, and students
- Review verification requests and password requests
- Run low-attendance checks and review alert history
- Upload or remove profile photo

### Teacher

- Mark class attendance
- View attendance registers and export Excel reports
- Approve or reject student contact changes
- Open the 2-minute student self-attendance window
- Upload or remove profile photo

### Student

- Register with roll number and date of birth
- Mark attendance during the teacher-enabled window
- View personal attendance summary and download report
- Request parent contact updates
- Upload or remove profile photo

## Tech Stack

- Python + Flask
- SQLAlchemy + SQLite
- Bootstrap 5
- Vanilla JavaScript
- openpyxl for Excel export
- python-dotenv for environment loading

## Project Structure

```
attendance_tracker/
â”œâ”€â”€ app/
â”‚   â”œâ”€â”€ blueprints/        # Route modules for admin, auth, student, teacher
â”‚   â”œâ”€â”€ static/            # CSS and uploaded assets
â”‚   â”œâ”€â”€ templates/         # Jinja templates for each role
â”‚   â”œâ”€â”€ __init__.py        # Flask app factory
â”‚   â”œâ”€â”€ config.py          # Configuration and environment loading
â”‚   â”œâ”€â”€ decorators.py      # Role-check helpers
â”‚   â”œâ”€â”€ extensions.py      # SQLAlchemy, login manager, mail helpers
â”‚   â”œâ”€â”€ models.py          # Database models
â”‚   â””â”€â”€ services.py        # Attendance, alert, and export logic
â”œâ”€â”€ instance/              # Local database/runtime files
â”œâ”€â”€ .env.example           # Environment template
â”œâ”€â”€ .gitignore
â”œâ”€â”€ requirements.txt
â”œâ”€â”€ run.py                 # Application entry point
â”œâ”€â”€ seed.py                # Optional demo-data seeder
â”œâ”€â”€ README.md
â””â”€â”€ FEATURES.md
```

## How It Works

1. Admin creates classes, teachers, and students.
2. Students register using their roll number and date of birth.
3. Teachers mark attendance and can open a 2-minute self-attendance window.
4. Students request parent contact changes when needed.
5. Admin reviews alerts, verifications, and exports reports.

## Fresh PC Setup

If you open this project on a new PC with no existing Python environment, follow these steps.

1. Install Python 3.10+ from [python.org](https://www.python.org/downloads/).
2. Open a terminal in the project folder.
3. Create a virtual environment:
   ```bash
   python -m venv .venv
   ```
4. Activate it:
   - PowerShell:
     ```powershell
     .\.venv\Scripts\Activate.ps1
     ```
   - Command Prompt:
     ```cmd
     .venv\Scripts\activate.bat
     ```
5. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
6. Create your environment file:
   - Copy `.env.example` to `.env`
   - Fill in `SECRET_KEY`
   - Fill in SMTP details if you want email alerts to send
7. Initialize demo data if you want sample records:
   ```bash
   python seed.py
   ```
8. Start the app:
   ```bash
   python run.py
   ```
9. Open `http://127.0.0.1:5000`

## Quick Start

1. Set up the virtual environment.
2. Install dependencies with `pip install -r requirements.txt`.
3. Copy `.env.example` to `.env` and edit it.
4. Seed demo data if you want sample users:
   ```bash
   python seed.py
   ```
5. Run the app:
   ```bash
   python run.py
   ```
6. Open `http://127.0.0.1:5000`.

## Demo Credentials

If you've run `python seed.py`:

- **Admin** â†’ username: `admin` | password: `Admin@123`
- **Teacher (10-A)** â†’ username: `teacher_10a` | password: `Teacher@123`
- **Teacher (10-B)** â†’ username: `teacher_10b` | password: `Teacher@123`
- **Students** â†’ usernames follow `REG000` to `REG049`, and passwords are generated as `roll_number + DOB_YYYYMMDD`.

Example:

- Username: `REG000`
- Password: `REG00020080615`

## Primary Workflows

1. Admin logs in using the default account.
2. Admin creates classes, teachers, and students.
3. Students register and update contact details when needed.
4. Teachers mark attendance and open the student self-mark window.
5. Admin reviews alerts and approvals.
6. Reports can be exported at any time.

## Implementation Notes

- The app uses a Flask application factory in [app/__init__.py](app/__init__.py).
- Configuration is loaded from environment variables using `.env` support.
- SQLAlchemy models define students, teachers, attendance, alerts, and verification requests.
- Route logic is separated into blueprints under [app/blueprints/](app/blueprints).
- Presentation lives in [app/templates/](app/templates) and styling in [app/static/css/styles.css](app/static/css/styles.css).
- Runtime database files stay in [instance/](instance).
- Generated cache files like `__pycache__` are not part of the project source.

## Default Bootstrap Data

On first run, the app auto-creates:

- Admin account
  - username: `admin`
  - password: `Admin@123`

You can then create classes, teachers, and students from admin dashboard.

## Notes For Email Alerts

- Email alerts require valid SMTP settings in `.env`.
- If you only want to run the app locally, you can still use the app without email delivery.
- If SMTP is not configured correctly, alerts will still be recorded in the database.

## Attendance Formula

Attendance percentage is calculated as:

`(present_days / total_class_days) * 100`

