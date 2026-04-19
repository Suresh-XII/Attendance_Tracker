from datetime import date, timedelta
from io import BytesIO

from openpyxl import Workbook

from app.models import Attendance, LowAttendanceAlert, Student


def attendance_percentage(student_id, start_date=None, end_date=None):
    query = Attendance.query.filter_by(student_id=student_id)
    if start_date:
        query = query.filter(Attendance.attendance_date >= start_date)
    if end_date:
        query = query.filter(Attendance.attendance_date <= end_date)

    total = query.count()
    if total == 0:
        return 0.0, 0, 0

    present = query.filter_by(present=True).count()
    percentage = (present / total) * 100
    return round(percentage, 2), present, total


def date_window(period, selected_date):
    if period == "daily":
        return selected_date, selected_date
    if period == "weekly":
        start = selected_date - timedelta(days=selected_date.weekday())
        end = start + timedelta(days=6)
        return start, end
    if period == "monthly":
        start = selected_date.replace(day=1)
        if start.month == 12:
            end = start.replace(year=start.year + 1, month=1) - timedelta(days=1)
        else:
            end = start.replace(month=start.month + 1) - timedelta(days=1)
        return start, end
    return selected_date, selected_date


def build_attendance_workbook(students, start_date=None, end_date=None, title="Attendance Report"):
    wb = Workbook()
    ws = wb.active
    ws.title = "Attendance"

    ws.append([title])
    ws.append([])
    ws.append([
        "Roll Number",
        "Student Name",
        "Class",
        "Present Days",
        "Total Days",
        "Percentage",
    ])

    for student in students:
        percentage, present, total = attendance_percentage(student.id, start_date, end_date)
        ws.append([
            student.roll_number,
            student.full_name,
            f"{student.school_class.name}-{student.school_class.section}",
            present,
            total,
            percentage,
        ])

    stream = BytesIO()
    wb.save(stream)
    stream.seek(0)
    return stream


def build_student_daily_workbook(student):
    wb = Workbook()
    ws = wb.active
    ws.title = "Student Attendance"

    ws.append(["Roll Number", student.roll_number])
    ws.append(["Student Name", student.full_name])
    ws.append(["Class", f"{student.school_class.name}-{student.school_class.section}"])
    ws.append([])
    ws.append(["Date", "Status"])

    records = (
        Attendance.query.filter_by(student_id=student.id)
        .order_by(Attendance.attendance_date.asc())
        .all()
    )

    for record in records:
        ws.append([
            record.attendance_date.isoformat(),
            "Present" if record.present else "Absent",
        ])

    percentage, present, total = attendance_percentage(student.id)
    ws.append([])
    ws.append(["Present Days", present])
    ws.append(["Total Days", total])
    ws.append(["Attendance %", percentage])

    stream = BytesIO()
    wb.save(stream)
    stream.seek(0)
    return stream


def is_end_of_month():
    """Check if today is the last day of the month"""
    today = date.today()
    if today.month == 12:
        last_day = date(today.year + 1, 1, 1) - timedelta(days=1)
    else:
        last_day = date(today.year, today.month + 1, 1) - timedelta(days=1)
    return today.day == last_day.day


def create_low_attendance_alerts(students, threshold, mail_sender, send_emails=False):
    import smtplib
    from email.message import EmailMessage
    from flask import current_app
    from email_validator import EmailNotValidError, validate_email
    
    alerts_created = []
    
    host = current_app.config.get("SMTP_HOST", "")
    port = int(current_app.config.get("SMTP_PORT", 587))
    username = current_app.config.get("SMTP_USERNAME", "")
    password = current_app.config.get("SMTP_PASSWORD", "")
    use_tls = bool(current_app.config.get("SMTP_USE_TLS", True))
    use_ssl = bool(current_app.config.get("SMTP_USE_SSL", False))
    timeout = int(current_app.config.get("SMTP_TIMEOUT", 15))
    smtp_from = current_app.config.get("SMTP_FROM", "") or mail_sender or username

    if not host and username and "@" in username:
        domain = username.split("@", 1)[1].lower()
        if domain == "gmail.com":
            host = "smtp.gmail.com"
            if not current_app.config.get("SMTP_PORT"):
                port = 587
        elif domain in {"outlook.com", "hotmail.com", "live.com", "office365.com"}:
            host = "smtp.office365.com"
            if not current_app.config.get("SMTP_PORT"):
                port = 587
        elif domain == "yahoo.com":
            host = "smtp.mail.yahoo.com"
            if not current_app.config.get("SMTP_PORT"):
                port = 587

    smtp_client = None
    smtp_setup_error = None

    # Only setup SMTP if we're actually sending emails
    if send_emails:
        if not host:
            smtp_setup_error = "SMTP_HOST/MAIL_SERVER not configured"
        elif use_ssl and use_tls:
            smtp_setup_error = "Invalid SMTP config: enable only one of SMTP_USE_SSL or SMTP_USE_TLS"
        elif (username and not password) or (password and not username):
            smtp_setup_error = "Both SMTP_USERNAME and SMTP_PASSWORD are required for authenticated SMTP"
        else:
            try:
                if use_ssl:
                    smtp_client = smtplib.SMTP_SSL(host, port, timeout=timeout)
                else:
                    smtp_client = smtplib.SMTP(host, port, timeout=timeout)
                    smtp_client.ehlo()
                    if use_tls:
                        smtp_client.starttls()
                        smtp_client.ehlo()

                if username and password:
                    smtp_client.login(username, password)
            except Exception as exc:
                smtp_setup_error = str(exc)
                smtp_client = None
    
    for student in students:
        percentage, _, _ = attendance_percentage(student.id)
        if percentage < threshold:
            recipient = student.parent_email or "parent-email-not-set"
            subject = f"Attendance Alert for {student.full_name}"
            body_text = f"Dear Parent/Guardian,\n\n{student.full_name}'s attendance is currently {percentage}%, which is below the required threshold of {threshold}%.\n\nPlease contact the school."
            
            note = f"Mail intended from {mail_sender} to {recipient}: {student.full_name} attendance {percentage}%."

            try:
                validate_email(recipient, check_deliverability=False)
                recipient_valid = True
            except EmailNotValidError as exc:
                recipient_valid = False
                note += f" [Invalid recipient email: {exc}]"

            # Only attempt to send if send_emails=True
            if send_emails:
                if recipient_valid and smtp_client and not smtp_setup_error:
                    try:
                        msg = EmailMessage()
                        msg.set_content(body_text)
                        msg["Subject"] = subject
                        msg["From"] = smtp_from
                        msg["To"] = recipient
                        smtp_client.send_message(msg)
                        note += " [Email Sent successfully]"
                    except Exception as exc:
                        note += f" [SMTP Error: {exc}]"
                else:
                    if not recipient_valid:
                        pass
                    elif smtp_setup_error:
                        note += f" [Email NOT sent - SMTP setup error: {smtp_setup_error}]"
                    else:
                        note += " [Email NOT sent - SMTP client unavailable]"
            else:
                note += " [Email scheduled for end-of-month batch]"

            alert = LowAttendanceAlert(
                student_id=student.id,
                threshold=threshold,
                percentage=percentage,
                sent_to=recipient,
                note=note,
            )
            alerts_created.append(alert)

    if smtp_client:
        try:
            smtp_client.quit()
        except Exception:
            pass

    return alerts_created


def today_iso():
    return date.today().isoformat()
