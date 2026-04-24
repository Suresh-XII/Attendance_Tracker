import glob
import os
from datetime import datetime, timedelta

from flask import Blueprint, current_app, flash, jsonify, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename

from app.decorators import role_required
from app.extensions import db
from app.models import Attendance, LowAttendanceAlert, Student, StudentSelfMarkWindow, Teacher, VerificationRequest
from app.services import attendance_percentage, build_attendance_workbook, create_low_attendance_alerts, date_window


teacher_bp = Blueprint("teacher", __name__, url_prefix="/teacher")

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def _teacher_upload_dir():
    return os.path.join(current_app.static_folder, "uploads", "teachers")


def _teacher_photo_relative_path(teacher_id):
    for photo_path in glob.glob(os.path.join(_teacher_upload_dir(), f"teacher_{teacher_id}.*")):
        if os.path.isfile(photo_path):
            extension = os.path.splitext(photo_path)[1].lower()
            return f"uploads/teachers/teacher_{teacher_id}{extension}"
    return None


def _wants_json():
    return request.headers.get("X-Requested-With") == "XMLHttpRequest"


def _attendance_export_filename(label, selected_date):
    safe_label = " ".join(str(label).split()).replace("/", "-").replace("\\", "-")
    return f"{safe_label} attendance {selected_date.strftime('%d-%m-%y')}.xlsx"


@teacher_bp.route("/dashboard")
@login_required
@role_required("teacher")
def dashboard():
    teacher = current_user.teacher_profile
    if not teacher:
        flash("Teacher profile not configured. Contact admin.", "danger")
        return redirect(url_for("auth.logout"))

    students_count = Student.query.filter_by(class_id=teacher.class_id).count()
    student_ids = [student.id for student in Student.query.filter_by(class_id=teacher.class_id).all()]
    pending_verifications = VerificationRequest.query.filter(
        VerificationRequest.student_id.in_(student_ids),
        VerificationRequest.status == "pending_teacher"
    ).all()

    now = datetime.now()
    active_window = StudentSelfMarkWindow.query.filter_by(class_id=teacher.class_id).first()
    window_remaining_seconds = 0
    if active_window and active_window.expires_at > now:
        window_remaining_seconds = int((active_window.expires_at - now).total_seconds())

    teacher_photo_rel = _teacher_photo_relative_path(teacher.id)
    teacher_photo_url = url_for("static", filename=teacher_photo_rel) if teacher_photo_rel else None

    return render_template(
        "teacher/dashboard.html", 
        teacher=teacher, 
        students_count=students_count,
        pending_verifications=pending_verifications,
        window_remaining_seconds=window_remaining_seconds,
        teacher_photo_url=teacher_photo_url,
    )


@teacher_bp.route("/profile-photo", methods=["POST"])
@login_required
@role_required("teacher")
def upload_profile_photo():
    teacher = current_user.teacher_profile
    if not teacher:
        flash("Teacher profile not configured. Contact admin.", "danger")
        return redirect(url_for("auth.logout"))

    file = request.files.get("profile_photo")
    if not file or not file.filename:
        flash("Please choose an image file to upload.", "warning")
        return redirect(url_for("teacher.dashboard"))

    filename = secure_filename(file.filename)
    extension = os.path.splitext(filename)[1].lower()
    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        flash("Invalid image format. Use JPG, JPEG, PNG, or WEBP.", "danger")
        return redirect(url_for("teacher.dashboard"))

    upload_dir = _teacher_upload_dir()
    os.makedirs(upload_dir, exist_ok=True)

    for old_path in glob.glob(os.path.join(upload_dir, f"teacher_{teacher.id}.*")):
        if os.path.isfile(old_path):
            os.remove(old_path)

    save_name = f"teacher_{teacher.id}{extension}"
    file.save(os.path.join(upload_dir, save_name))

    flash("Profile photo updated successfully.", "success")
    return redirect(url_for("teacher.dashboard"))


@teacher_bp.route("/profile-photo/remove", methods=["POST"])
@login_required
@role_required("teacher")
def remove_profile_photo():
    teacher = current_user.teacher_profile
    if not teacher:
        flash("Teacher profile not configured. Contact admin.", "danger")
        return redirect(url_for("auth.logout"))

    removed = False
    for old_path in glob.glob(os.path.join(_teacher_upload_dir(), f"teacher_{teacher.id}.*")):
        if os.path.isfile(old_path):
            os.remove(old_path)
            removed = True

    message = "Profile photo removed successfully." if removed else "No profile photo found to remove."
    category = "success" if removed else "info"

    if _wants_json():
        return jsonify({"success": True, "removed": removed, "message": message})

    flash(message, category)
    return redirect(url_for("teacher.dashboard"))


@teacher_bp.route("/attendance/enable-student-window", methods=["POST"])
@login_required
@role_required("teacher")
def enable_student_window():
    teacher = current_user.teacher_profile
    if not teacher:
        flash("Teacher profile not configured. Contact admin.", "danger")
        return redirect(url_for("auth.logout"))

    now = datetime.now()
    expires_at = now.replace(microsecond=0) + timedelta(minutes=2)

    window = StudentSelfMarkWindow.query.filter_by(class_id=teacher.class_id).first()
    if window:
        window.enabled_by_teacher_id = teacher.id
        window.enabled_at = now
        window.expires_at = expires_at
    else:
        window = StudentSelfMarkWindow(
            class_id=teacher.class_id,
            enabled_by_teacher_id=teacher.id,
            enabled_at=now,
            expires_at=expires_at,
        )
        db.session.add(window)

    db.session.commit()
    flash("Student self attendance enabled for 2 minutes.", "success")
    return redirect(url_for("teacher.dashboard"))


@teacher_bp.route("/attendance/mark", methods=["GET"])
@login_required
@role_required("teacher")
def mark_attendance():
    teacher = current_user.teacher_profile
    selected_date_str = request.args.get("date")

    try:
        selected_date = datetime.strptime(selected_date_str, "%Y-%m-%d").date() if selected_date_str else datetime.today().date()
    except ValueError:
        selected_date = datetime.today().date()

    students = Student.query.filter_by(class_id=teacher.class_id).order_by(Student.roll_number.asc()).all()

    existing = Attendance.query.join(Student).filter(
        Student.class_id == teacher.class_id,
        Attendance.attendance_date == selected_date,
    ).all()
    existing_map = {item.student_id: item.present for item in existing}
    on_duty_map = {item.student_id: item.on_duty for item in existing}

    return render_template(
        "teacher/mark_attendance.html",
        teacher=teacher,
        students=students,
        selected_date=selected_date,
        existing_map=existing_map,
        on_duty_map=on_duty_map,
    )


@teacher_bp.route("/attendance/save", methods=["POST"])
@login_required
@role_required("teacher")
def save_attendance():
    teacher = current_user.teacher_profile
    selected_date_str = request.form.get("attendance_date")

    try:
        selected_date = datetime.strptime(selected_date_str, "%Y-%m-%d").date()
    except ValueError:
        flash("Invalid attendance date.", "danger")
        return redirect(url_for("teacher.mark_attendance"))

    if selected_date > datetime.today().date():
        flash("Cannot mark attendance for future dates.", "warning")
        return redirect(url_for("teacher.mark_attendance"))

    students = Student.query.filter_by(class_id=teacher.class_id).all()
    for student in students:
        record = Attendance.query.filter_by(student_id=student.id, attendance_date=selected_date).first()
        status = request.form.get(f"attendance_{student.id}")
        
        is_present = (status == "present")
        is_absent = (status == "absent")
        is_on_duty = (status == "on_duty")

        # Fallback if nothing submitted
        if not status:
            continue

        from datetime import timedelta
        if record:
            if record.marked_at and (datetime.now() - record.marked_at) > timedelta(hours=24):
                flash(f"Editing attendance for {student.full_name} is locked after 24 hours.", "warning")
                continue
                
            old_present = record.present
            old_on_duty = record.on_duty
                
            record.present = is_present
            record.on_duty = is_on_duty
            record.teacher_id = teacher.id
            record.marked_at = datetime.now()
            
            from app.models import AuditLog
            audit = AuditLog(
                user_id=current_user.id,
                action="Edited Attendance",
                details=f"Changed {student.full_name} attendance for {selected_date}"
            )
            db.session.add(audit)
        else:
            new_record = Attendance(
                student_id=student.id,
                attendance_date=selected_date,
                present=is_present,
                on_duty=is_on_duty,
                teacher_id=teacher.id,
                marked_at=datetime.now(),
            )
            db.session.add(new_record)
            
            from app.models import AuditLog
            audit = AuditLog(
                user_id=current_user.id,
                action="Marked Attendance",
                details=f"Marked {student.full_name} attendance for {selected_date}"
            )
            db.session.add(audit)

    db.session.commit()

    threshold = 75.0
    class_students = Student.query.filter_by(class_id=teacher.class_id).all()
    alerts_created = create_low_attendance_alerts(
        students=class_students,
        threshold=threshold,
        mail_sender=current_app.config["MAIL_SENDER"],
        send_emails=False,  # Emails sent only at end-of-month from admin panel
    )

    today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    unique_alerts = []
    for alert in alerts_created:
        exists_today = LowAttendanceAlert.query.filter(
            LowAttendanceAlert.student_id == alert.student_id,
            LowAttendanceAlert.threshold == threshold,
            LowAttendanceAlert.created_at >= today_start,
        ).first()
        if not exists_today:
            unique_alerts.append(alert)

    if unique_alerts:
        for alert in unique_alerts:
            db.session.add(alert)
        db.session.commit()

        flash(
            f"Low-attendance alerts recorded: {len(unique_alerts)} students. "
            f"Emails will be sent at end-of-month from Admin panel.",
            "info",
        )

    flash("Attendance saved successfully.", "success")
    return redirect(url_for("teacher.mark_attendance", date=selected_date.isoformat()))


@teacher_bp.route("/attendance/register")
@login_required
@role_required("teacher")
def attendance_register():
    teacher = current_user.teacher_profile
    period = request.args.get("period", "daily")
    selected_date_str = request.args.get("date")
    selected_student_id = request.args.get("student_id", type=int)

    try:
        selected_date = datetime.strptime(selected_date_str, "%Y-%m-%d").date() if selected_date_str else datetime.today().date()
    except ValueError:
        selected_date = datetime.today().date()

    start_date, end_date = date_window(period, selected_date)

    students = Student.query.filter_by(class_id=teacher.class_id).order_by(Student.roll_number.asc()).all()
    if selected_student_id:
        students = [s for s in students if s.id == selected_student_id]

    rows = []
    for student in students:
        percentage, present, total = attendance_percentage(student.id, start_date, end_date)
        rows.append({
            "student": student,
            "present": present,
            "total": total,
            "percentage": percentage,
        })

    return render_template(
        "teacher/attendance_register.html",
        rows=rows,
        students=Student.query.filter_by(class_id=teacher.class_id).order_by(Student.roll_number.asc()).all(),
        period=period,
        start_date=start_date,
        end_date=end_date,
        selected_date=selected_date,
        selected_student_id=selected_student_id,
    )


@teacher_bp.route("/attendance/export")
@login_required
@role_required("teacher")
def export_attendance():
    teacher = current_user.teacher_profile
    period = request.args.get("period", "monthly")
    selected_date_str = request.args.get("date")

    try:
        selected_date = datetime.strptime(selected_date_str, "%Y-%m-%d").date() if selected_date_str else datetime.today().date()
    except ValueError:
        selected_date = datetime.today().date()

    start_date, end_date = date_window(period, selected_date)
    students = Student.query.filter_by(class_id=teacher.class_id).order_by(Student.roll_number.asc()).all()

    stream = build_attendance_workbook(
        students=students,
        start_date=start_date,
        end_date=end_date,
        title=f"Class {teacher.school_class.name}-{teacher.school_class.section} {period.title()} Report",
    )

    download_name = _attendance_export_filename(
        f"{teacher.school_class.name}-{teacher.school_class.section}",
        selected_date,
    )

    return send_file(
        stream,
        as_attachment=True,
        download_name=download_name,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@teacher_bp.route("/verifications", methods=["GET"])
@login_required
@role_required("teacher")
def verifications():
    teacher = current_user.teacher_profile
    students = Student.query.filter_by(class_id=teacher.class_id).all()
    student_ids = [s.id for s in students]
    
    pending = VerificationRequest.query.filter(
        VerificationRequest.student_id.in_(student_ids),
        VerificationRequest.status == "pending_teacher"
    ).order_by(VerificationRequest.created_at.desc()).all()
    
    approved = VerificationRequest.query.filter(
        VerificationRequest.student_id.in_(student_ids),
        VerificationRequest.status == "pending_admin"
    ).order_by(VerificationRequest.created_at.desc()).limit(5).all()
    
    return render_template("teacher/verifications.html", pending=pending, approved=approved)


@teacher_bp.route("/verifications/<int:verification_id>/approve", methods=["POST"])
@login_required
@role_required("teacher")
def approve_verification(verification_id):
    verification = VerificationRequest.query.get_or_404(verification_id)
    student = verification.student
    teacher = current_user.teacher_profile
    
    if student.class_id != teacher.class_id:
        flash("Unauthorized.", "danger")
        return redirect(url_for("teacher.dashboard"))

    if verification.status != "pending_teacher":
        flash("This request is already processed.", "warning")
        return redirect(url_for("teacher.verifications"))
    
    verification.status = "pending_admin"
    verification.reviewed_at = datetime.now()
    verification.reviewed_by = "teacher"
    db.session.commit()
    flash(f"Contact change approved for {student.full_name}. Sent to admin for final approval.", "success")
    return redirect(url_for("teacher.verifications"))


@teacher_bp.route("/verifications/<int:verification_id>/reject", methods=["POST"])
@login_required
@role_required("teacher")
def reject_verification(verification_id):
    verification = VerificationRequest.query.get_or_404(verification_id)
    student = verification.student
    teacher = current_user.teacher_profile
    
    if student.class_id != teacher.class_id:
        flash("Unauthorized.", "danger")
        return redirect(url_for("teacher.dashboard"))

    if verification.status != "pending_teacher":
        flash("This request is already processed.", "warning")
        return redirect(url_for("teacher.verifications"))
    
    verification.status = "rejected"
    verification.reviewed_at = datetime.now()
    verification.reviewed_by = "teacher"
    db.session.commit()
    flash(f"Contact change rejected for {student.full_name}.", "info")
    return redirect(url_for("teacher.verifications"))


@teacher_bp.route("/students/<int:student_id>/edit-contact", methods=["GET", "POST"])
@login_required
@role_required("teacher")
def edit_student_contact(student_id):
    student = Student.query.get_or_404(student_id)
    teacher = current_user.teacher_profile
    
    if student.class_id != teacher.class_id:
        flash("Unauthorized.", "danger")
        return redirect(url_for("teacher.dashboard"))
    
    if request.method == "POST":
        new_phone = request.form.get("parent_phone", "").strip()
        new_email = request.form.get("parent_email", "").strip()
        
        if new_phone and (len(new_phone) != 10 or not new_phone.isdigit()):
            flash("Please enter number correctly (10 digits only).", "danger")
            return redirect(url_for("teacher.edit_student_contact", student_id=student_id))
        
        if new_phone and new_phone != student.parent_phone:
            verification = VerificationRequest(
                student_id=student.id,
                request_type="parent_contact",
                field_name="parent_phone",
                old_value=student.parent_phone,
                new_value=new_phone,
                requested_by="teacher",
                status="pending_admin",
            )
            db.session.add(verification)
        
        if new_email and new_email != student.parent_email:
            verification = VerificationRequest(
                student_id=student.id,
                request_type="parent_contact",
                field_name="parent_email",
                old_value=student.parent_email,
                new_value=new_email,
                requested_by="teacher",
                status="pending_admin",
            )
            db.session.add(verification)
        
        db.session.commit()
        flash("Contact change request sent to admin for approval.", "success")
        return redirect(url_for("teacher.dashboard"))
    
    return render_template("teacher/edit_student_contact.html", student=student)
