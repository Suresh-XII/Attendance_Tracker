# Full-Stack Attendance Management & Analytics System

<div align="center">

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-Web%20Framework-000000?style=for-the-badge&logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![SQLite](https://img.shields.io/badge/SQLite-Database-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Bootstrap](https://img.shields.io/badge/Bootstrap-5.3-7952B3?style=for-the-badge&logo=bootstrap&logoColor=white)](https://getbootstrap.com/)
[![License](https://img.shields.io/badge/License-MIT-green?style=for-the-badge)](LICENSE)

</div>

A full-stack, role-based Web application built with **Python, Flask, SQLAlchemy, and Bootstrap 5**. Designed for academic institutions, the platform streamlines attendance tracking with multi-tier role permissions (Admin, Teacher, Student), automated low-attendance email alerting, teacher-controlled student self-attendance windows, and one-click Excel report generation.

---

## 🌟 Key Features

* 🔐 **Multi-Tier Role-Based Access Control (RBAC)**: Distinct dashboards and permissions for Administrators, Teachers, and Students.
* ⏱️ **Timed Self-Attendance Window**: Teachers can activate a dynamic 2-minute geofenced/timed window for students to mark attendance directly from mobile devices.
* 📊 **Automated Low-Attendance Alerts**: Background calculation formula identifying students falling below attendance thresholds with automated email notifications.
* 📥 **Excel Spreadsheet Export**: Instant generation of attendance registers, individual student attendance metrics, and class summaries (`openpyxl`).
* 📸 **Profile & Verification Workflows**: Formal verification pipelines for student contact updates requiring teacher review and administrator approval.

---

## 🏗️ Architecture & Roles

```
                      +---------------------------------+
                      |     Authentication Gateway      |
                      |   (Session & RBAC Decorators)   |
                      +----------------+----------------+
                                       |
              +------------------------+------------------------+
              |                        |                        |
              v                        v                        v
     +-----------------+      +-----------------+      +-----------------+
     |      Admin      |      |     Teacher     |      |     Student     |
     +-----------------+      +-----------------+      +-----------------+
     | • User & Class  |      | • Mark Register |      | • Self-Mark     |
     |   Provisioning  |      | • Open 2m Window|      |   (Timed)       |
     | • Thresholds    |      | • Contact Review|      | • View Stats    |
     | • System Audits |      | • Excel Export  |      | • Contact Update|
     +-----------------+      +-----------------+      +-----------------+
              |                        |                        |
              +------------------------+------------------------+
                                       |
                                       v
                      +---------------------------------+
                      |    Flask Factory Application    |
                      |       (SQLAlchemy Models)       |
                      +----------------+----------------+
                                       |
                                       v
                      +---------------------------------+
                      |     SQLite / PostgreSQL DB      |
                      +---------------------------------+
```

---

## 📁 Project Structure

```text
attendance_tracker/
├── app/
│   ├── blueprints/          # Route controllers (admin, auth, student, teacher)
│   ├── static/              # CSS stylesheets, JavaScript, UI branding
│   ├── templates/           # Jinja2 role-based HTML templates
│   ├── __init__.py          # Flask application factory
│   ├── config.py            # Environment configurations & secrets
│   ├── decorators.py        # RBAC role security decorators
│   ├── extensions.py        # SQLAlchemy, LoginManager, Flask-Mail
│   ├── models.py            # Relational database schemas
│   └── services.py          # Attendance algorithms & Excel export logic
├── instance/                # Local SQLite storage database
├── .env.example             # Environment variables template
├── requirements.txt         # Package dependencies
├── run.py                   # Development entry point
└── seed.py                  # Demo dataset generator (sample students & teachers)
```

---

## ⚡ Quickstart & Installation

### 1. Clone & Set Up Environment
```bash
git clone https://github.com/Suresh-XII/Attendance_Tracker.git
cd Attendance_Tracker/attendance_tracker

# Create virtual environment
python -m venv .venv

# Activate environment
# On Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# On Linux / macOS:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure Environment
```bash
cp .env.example .env
# Edit .env with your SECRET_KEY and optional SMTP mail settings
```

### 3. Initialize Demo Data & Launch
```bash
# Seed database with sample classes, teachers, and student accounts
python seed.py

# Launch development server
python run.py
```

Visit **`http://127.0.0.1:5000`** in your browser.

---

## 🔑 Demo Access Credentials

| Role | Username | Password |
| :--- | :--- | :--- |
| **System Administrator** | `admin` | `Admin@123` |
| **Class 10-A Teacher** | `teacher_10a` | `Teacher@123` |
| **Class 10-B Teacher** | `teacher_10b` | `Teacher@123` |
| **Student Accounts** | `REG000` through `REG049` | `REG00020080615` (Roll + DOB format) |

---

## 📄 License
This project is open source and available under the [MIT License](LICENSE).
