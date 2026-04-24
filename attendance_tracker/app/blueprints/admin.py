import glob
import os
from datetime import datetime

from flask import Blueprint, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename

from app.decorators import role_required
from app.extensions import db
from app.models import LowAttendanceAlert, PasswordResetRequest, SchoolClass, Student, Teacher, User, VerificationRequest
from app.services import create_low_attendance_alerts


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def _admin_upload_dir():
    return os.path.join(current_app.static_folder, "uploads", "admins")


def _admin_photo_relative_path(admin_user_id):
    for photo_path in glob.glob(os.path.join(_admin_upload_dir(), f"admin_{admin_user_id}.*")):
        if os.path.isfile(photo_path):
            extension = os.path.splitext(photo_path)[1].lower()
            return f"uploads/admins/admin_{admin_user_id}{extension}"
    return None


def _wants_json():
    return request.headers.get("X-Requested-With") == "XMLHttpRequest"


@admin_bp.route("/dashboard")
@login_required
@role_required("admin")
def dashboard():
    pending_verifications = VerificationRequest.query.filter_by(status="pending_admin").all()
    admin_photo_rel = _admin_photo_relative_path(current_user.id)
    admin_photo_url = url_for("static", filename=admin_photo_rel) if admin_photo_rel else None
    return render_template(
        "admin/dashboard.html",
        class_count=SchoolClass.query.count(),
        teacher_count=Teacher.query.count(),
        student_count=Student.query.count(),
        alerts=LowAttendanceAlert.query.order_by(LowAttendanceAlert.created_at.desc()).limit(5).all(),
        pending_verifications=pending_verifications,
        admin_photo_url=admin_photo_url,
    )


@admin_bp.route("/profile-photo", methods=["POST"])
@login_required
@role_required("admin")
def upload_profile_photo():
    file = request.files.get("profile_photo")
    if not file or not file.filename:
        flash("Please choose an image file to upload.", "warning")
        return redirect(url_for("admin.dashboard"))

    filename = secure_filename(file.filename)
    extension = os.path.splitext(filename)[1].lower()
    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        flash("Invalid image format. Use JPG, JPEG, PNG, or WEBP.", "danger")
        return redirect(url_for("admin.dashboard"))

    upload_dir = _admin_upload_dir()
    os.makedirs(upload_dir, exist_ok=True)

    for old_path in glob.glob(os.path.join(upload_dir, f"admin_{current_user.id}.*")):
        if os.path.isfile(old_path):
            os.remove(old_path)

    save_name = f"admin_{current_user.id}{extension}"
    file.save(os.path.join(upload_dir, save_name))
    flash("Admin profile photo updated successfully.", "success")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/profile-photo/remove", methods=["POST"])
@login_required
@role_required("admin")
def remove_profile_photo():
    removed = False
    upload_dir = _admin_upload_dir()
    for old_path in glob.glob(os.path.join(upload_dir, f"admin_{current_user.id}.*")):
        if os.path.isfile(old_path):
            os.remove(old_path)
            removed = True

    message = "Admin profile photo removed successfully." if removed else "No admin profile photo found to remove."
    category = "success" if removed else "info"

    if _wants_json():
        return jsonify({"success": True, "removed": removed, "message": message})

    flash(message, category)
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/classes", methods=["GET", "POST"])
@login_required
@role_required("admin")
def classes():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        section = request.form.get("section", "").strip().upper()

        if not name or not section:
            flash("Class name and section are required.", "danger")
            return redirect(url_for("admin.classes"))

        class_obj = SchoolClass(name=name, section=section)
        db.session.add(class_obj)
        try:
            db.session.commit()
            flash("Class created.", "success")
        except Exception:
            db.session.rollback()
            flash("Class with same name and section already exists.", "warning")

    classes_list = SchoolClass.query.order_by(SchoolClass.name.asc(), SchoolClass.section.asc()).all()
    return render_template("admin/classes.html", classes=classes_list)


@admin_bp.route("/teachers", methods=["GET", "POST"])
@login_required
@role_required("admin")
def teachers():
    classes_list = SchoolClass.query.order_by(SchoolClass.name.asc()).all()

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        class_id = request.form.get("class_id", type=int)

        if not all([full_name, username, password, class_id]):
            flash("All teacher fields are required.", "danger")
            return redirect(url_for("admin.teachers"))

        if User.query.filter_by(username=username).first():
            flash("Username already exists.", "danger")
            return redirect(url_for("admin.teachers"))

        user = User(username=username, role="teacher")
        user.set_password(password)
        db.session.add(user)
        db.session.flush()

        teacher = Teacher(full_name=full_name, class_id=class_id, user_id=user.id)
        db.session.add(teacher)
        db.session.commit()
        flash("Teacher account created.", "success")
        return redirect(url_for("admin.teachers"))

    teachers_list = Teacher.query.order_by(Teacher.full_name.asc()).all()
    return render_template("admin/teachers.html", teachers=teachers_list, classes=classes_list)


@admin_bp.route("/teachers/<int:teacher_id>/edit", methods=["POST"])
@login_required
@role_required("admin")
def edit_teacher(teacher_id):
    teacher = Teacher.query.get_or_404(teacher_id)

    full_name = request.form.get("full_name", teacher.full_name).strip()
    class_id = request.form.get("class_id", type=int)
    password = request.form.get("password", "").strip()

    teacher.full_name = full_name or teacher.full_name
    if class_id:
        teacher.class_id = class_id

    if password:
        teacher.user.set_password(password)

    db.session.commit()
    flash("Teacher updated.", "success")
    return redirect(url_for("admin.teachers"))


@admin_bp.route("/students", methods=["GET", "POST"])
@login_required
@role_required("admin")
def students():
    classes_list = SchoolClass.query.order_by(SchoolClass.name.asc()).all()

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        roll_number = request.form.get("roll_number", "").strip()
        dob_str = request.form.get("date_of_birth", "")
        parent_name = request.form.get("parent_name", "").strip()
        parent_phone = request.form.get("parent_phone", "").strip()
        parent_email = request.form.get("parent_email", "").strip()
        photo_url = request.form.get("photo_url", "").strip()
        class_id = request.form.get("class_id", type=int)

        if parent_phone and (len(parent_phone) != 10 or not parent_phone.isdigit()):
            flash("Please enter number correctly (10 digits only).", "danger")
            return redirect(url_for("admin.students"))

        if not all([full_name, roll_number, dob_str, class_id]):
            flash("Name, roll number, date of birth, and class are required.", "danger")
            return redirect(url_for("admin.students"))

        try:
            dob = datetime.strptime(dob_str, "%Y-%m-%d").date()
        except ValueError:
            flash("Invalid date of birth.", "danger")
            return redirect(url_for("admin.students"))

        user = User(username=roll_number, role="student")
        password_plain = f"{roll_number}{dob.strftime('%Y%m%d')}"
        user.set_password(password_plain)
        db.session.add(user)
        try:
            db.session.flush()
        except Exception:
            db.session.rollback()
            flash("Username (roll number) already exists.", "warning")
            return redirect(url_for("admin.students"))

        student = Student(
            full_name=full_name,
            roll_number=roll_number,
            date_of_birth=dob,
            parent_name=parent_name or None,
            parent_phone=parent_phone or None,
            parent_email=parent_email or None,
            photo_url=photo_url or None,
            class_id=class_id,
            user_id=user.id,
        )
        db.session.add(student)
        try:
            db.session.commit()
            flash("Student created.", "success")
        except Exception:
            db.session.rollback()
            flash("Student roll number must be unique.", "warning")

        return redirect(url_for("admin.students"))

    students_list = Student.query.order_by(Student.roll_number.asc()).all()

    registration_map = {}
    links_updated = False
    for student in students_list:
        is_registered = bool(student.user_id)
        if not is_registered:
            matched_user = User.query.filter_by(username=student.roll_number, role="student").first()
            if matched_user:
                # Auto-heal older records where account exists but foreign key was not linked.
                if not matched_user.student_profile:
                    student.user_id = matched_user.id
                    is_registered = True
                    links_updated = True
                elif matched_user.student_profile.id == student.id:
                    is_registered = True

        registration_map[student.id] = is_registered

    if links_updated:
        db.session.commit()

    return render_template(
        "admin/students.html",
        students=students_list,
        classes=classes_list,
        registration_map=registration_map,
    )


@admin_bp.route("/students/<int:student_id>/edit", methods=["POST"])
@login_required
@role_required("admin")
def edit_student(student_id):
    student = Student.query.get_or_404(student_id)

    student.full_name = request.form.get("full_name", student.full_name).strip()
    student.parent_name = request.form.get("parent_name", "").strip() or None
    phone_val = request.form.get("parent_phone", "").strip()
    if phone_val and (len(phone_val) != 10 or not phone_val.isdigit()):
        flash("Please enter number correctly (10 digits only).", "danger")
        return redirect(url_for("admin.students"))
    student.parent_phone = phone_val or None
    student.parent_email = request.form.get("parent_email", "").strip() or None
    student.photo_url = request.form.get("photo_url", "").strip() or None

    class_id = request.form.get("class_id", type=int)
    if class_id:
        student.class_id = class_id

    db.session.commit()
    flash("Student updated.", "success")
    return redirect(url_for("admin.students"))


@admin_bp.route("/alerts", methods=["GET", "POST"])
@login_required
@role_required("admin")
def alerts():
    if request.method == "POST":
        threshold = request.form.get("threshold", type=float, default=75.0)
        students_list = Student.query.all()

        alerts_created = create_low_attendance_alerts(
            students=students_list,
            threshold=threshold,
            mail_sender=current_app.config["MAIL_SENDER"],
            send_emails=False,  # Emails sent only via end-of-month batch
        )
        for alert in alerts_created:
            db.session.add(alert)

        db.session.commit()
        flash(
            f"Low attendance check complete. Alerts created: {len(alerts_created)} | "
            f"Emails scheduled to send at end of month",
            "info",
        )
        return redirect(url_for("admin.alerts"))

    alerts_list = LowAttendanceAlert.query.order_by(LowAttendanceAlert.created_at.desc()).all()
    return render_template("admin/alerts.html", alerts=alerts_list)


@admin_bp.route("/send-end-of-month-alerts", methods=["POST"])
@login_required
@role_required("admin")
def send_end_of_month_alerts():
    """Send all pending low attendance alerts via email (end-of-month batch)"""
    from app.services import is_end_of_month
    
    # Get all students for threshold check
    students_list = Student.query.all()
    threshold = 75.0
    
    alerts_created = create_low_attendance_alerts(
        students=students_list,
        threshold=threshold,
        mail_sender=current_app.config["MAIL_SENDER"],
        send_emails=True,  # Actually send emails
    )
    for alert in alerts_created:
        db.session.add(alert)

    db.session.commit()
    sent_count = sum(1 for alert in alerts_created if "[Email Sent successfully]" in (alert.note or ""))
    failed_count = len(alerts_created) - sent_count
    first_failure = next((alert for alert in alerts_created if "[Email Sent successfully]" not in (alert.note or "")), None)
    failure_hint = ""
    if first_failure and first_failure.note:
        failure_hint = f" | First error: {first_failure.note.split('[')[-1].rstrip(']')}"
    
    flash(
        f"End-of-month alerts sent. Total: {len(alerts_created)} | Sent: {sent_count} | Failed: {failed_count}{failure_hint}",
        "info",
    )
    return redirect(url_for("admin.alerts"))


@admin_bp.route("/students/<int:student_id>/delete", methods=["POST"])
@login_required
@role_required("admin")
def delete_student(student_id):
    student = Student.query.get_or_404(student_id)
    student_name = student.full_name
    if student.user_id:
        User.query.filter_by(id=student.user_id).delete()
    db.session.delete(student)
    db.session.commit()
    flash(f"Student {student_name} deleted successfully.", "success")
    return redirect(url_for("admin.students"))


@admin_bp.route("/teachers/<int:teacher_id>/delete", methods=["POST"])
@login_required
@role_required("admin")
def delete_teacher(teacher_id):
    teacher = Teacher.query.get_or_404(teacher_id)
    teacher_name = teacher.full_name
    user_id = teacher.user_id
    db.session.delete(teacher)
    if user_id:
        User.query.filter_by(id=user_id).delete()
    db.session.commit()
    flash(f"Teacher {teacher_name} deleted successfully.", "success")
    return redirect(url_for("admin.teachers"))


@admin_bp.route("/verifications", methods=["GET"])
@login_required
@role_required("admin")
def verifications():
    pending_teacher = VerificationRequest.query.filter_by(status="pending_teacher").order_by(VerificationRequest.created_at.desc()).all()
    pending_admin = VerificationRequest.query.filter_by(status="pending_admin").order_by(VerificationRequest.created_at.desc()).all()
    approved = VerificationRequest.query.filter_by(status="approved").order_by(VerificationRequest.created_at.desc()).limit(10).all()
    rejected = VerificationRequest.query.filter_by(status="rejected").order_by(VerificationRequest.created_at.desc()).limit(10).all()
    return render_template(
        "admin/verifications.html",
        pending_teacher=pending_teacher,
        pending_admin=pending_admin,
        approved=approved,
        rejected=rejected,
    )


@admin_bp.route("/verifications/<int:verification_id>/approve", methods=["POST"])
@login_required
@role_required("admin")
def approve_verification(verification_id):
    verification = VerificationRequest.query.get_or_404(verification_id)
    student = verification.student

    if verification.status != "pending_admin":
        flash("This request must be approved by teacher first.", "warning")
        return redirect(url_for("admin.verifications"))
    
    if verification.field_name == "parent_email":
        student.parent_email = verification.new_value
    elif verification.field_name == "parent_phone":
        student.parent_phone = verification.new_value
    
    verification.status = "approved"
    verification.reviewed_at = datetime.now()
    verification.reviewed_by = "admin"
    db.session.commit()
    flash(f"Verification approved for {student.full_name}.", "success")
    return redirect(url_for("admin.verifications"))


@admin_bp.route("/verifications/<int:verification_id>/reject", methods=["POST"])
@login_required
@role_required("admin")
def reject_verification(verification_id):
    verification = VerificationRequest.query.get_or_404(verification_id)
    student = verification.student
    verification.status = "rejected"
    verification.reviewed_at = datetime.now()
    verification.reviewed_by = "admin"
    db.session.commit()
    flash(f"Verification rejected for {student.full_name}.", "info")
    return redirect(url_for("admin.verifications"))


@admin_bp.route("/password-requests")
@login_required
@role_required("admin")
def password_requests():
    pending = PasswordResetRequest.query.filter_by(status="pending").order_by(PasswordResetRequest.requested_at.desc()).all()
    approved = PasswordResetRequest.query.filter_by(status="approved").order_by(PasswordResetRequest.requested_at.desc()).limit(20).all()
    completed = PasswordResetRequest.query.filter_by(status="completed").order_by(PasswordResetRequest.requested_at.desc()).limit(20).all()
    rejected = PasswordResetRequest.query.filter_by(status="rejected").order_by(PasswordResetRequest.requested_at.desc()).limit(20).all()
    return render_template(
        "admin/password_requests.html",
        pending=pending,
        approved=approved,
        completed=completed,
        rejected=rejected,
    )


@admin_bp.route("/password-requests/<int:req_id>/approve", methods=["POST"])
@login_required
@role_required("admin")
def approve_password_request(req_id):
    req = PasswordResetRequest.query.get_or_404(req_id)
    if req.status != "pending":
        flash("Request already processed.", "warning")
        return redirect(url_for("admin.password_requests"))

    req.status = "approved"
    req.reviewed_at = datetime.now()
    req.reviewed_by = "admin"
    req.user.must_change_password = True
    db.session.commit()
    flash(f"Password change request approved for {req.user.username}.", "success")
    return redirect(url_for("admin.password_requests"))


@admin_bp.route("/password-requests/<int:req_id>/reject", methods=["POST"])
@login_required
@role_required("admin")
def reject_password_request(req_id):
    req = PasswordResetRequest.query.get_or_404(req_id)
    if req.status != "pending":
        flash("Request already processed.", "warning")
        return redirect(url_for("admin.password_requests"))

    req.status = "rejected"
    req.reviewed_at = datetime.now()
    req.reviewed_by = "admin"
    db.session.commit()
    flash(f"Password change request rejected for {req.user.username}.", "info")
    return redirect(url_for("admin.password_requests"))
