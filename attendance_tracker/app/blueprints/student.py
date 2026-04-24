import glob
import os
from datetime import datetime

from flask import Blueprint, flash, jsonify, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename

from app.decorators import role_required
from app.extensions import db
from app.models import Attendance, StudentSelfMarkWindow, VerificationRequest
from app.services import attendance_percentage, build_student_daily_workbook


student_bp = Blueprint("student", __name__, url_prefix="/student")

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def _student_upload_dir():
    return os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "uploads", "students")


def _student_photo_url(student):
    if not student.photo_url:
        return None
    if student.photo_url.startswith("http://") or student.photo_url.startswith("https://"):
        return student.photo_url
    return url_for("static", filename=student.photo_url)


def _wants_json():
    return request.headers.get("X-Requested-With") == "XMLHttpRequest"


def _attendance_export_filename(label, selected_date):
    safe_label = " ".join(str(label).split()).replace("/", "-").replace("\\", "-")
    return f"{safe_label} attendance {selected_date.strftime('%d-%m-%y')}.xlsx"


@student_bp.route("/dashboard")
@login_required
@role_required("student")
def dashboard():
    student = current_user.student_profile
    if not student:
        return redirect(url_for("auth.logout"))

    percentage, present, total = attendance_percentage(student.id)
    recent_records = (
        Attendance.query.filter_by(student_id=student.id)
        .order_by(Attendance.attendance_date.desc())
        .limit(10)
        .all()
    )

    active_window = StudentSelfMarkWindow.query.filter_by(class_id=student.class_id).first()
    window_end_iso = None
    window_remaining_seconds = 0
    now = datetime.now()
    if active_window and active_window.expires_at > now:
        window_end_iso = active_window.expires_at.isoformat()
        window_remaining_seconds = int((active_window.expires_at - now).total_seconds())

    student_photo_url = _student_photo_url(student)

    return render_template(
        "student/dashboard.html",
        student=student,
        percentage=percentage,
        present=present,
        total=total,
        recent_records=recent_records,
        window_end_iso=window_end_iso,
        window_remaining_seconds=window_remaining_seconds,
        student_photo_url=student_photo_url,
    )


@student_bp.route("/profile-photo", methods=["POST"])
@login_required
@role_required("student")
def upload_profile_photo():
    student = current_user.student_profile
    if not student:
        return redirect(url_for("auth.logout"))

    file = request.files.get("profile_photo")
    if not file or not file.filename:
        flash("Please choose an image file to upload.", "warning")
        return redirect(url_for("student.dashboard"))

    filename = secure_filename(file.filename)
    extension = os.path.splitext(filename)[1].lower()
    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        flash("Invalid image format. Use JPG, JPEG, PNG, or WEBP.", "danger")
        return redirect(url_for("student.dashboard"))

    upload_dir = _student_upload_dir()
    os.makedirs(upload_dir, exist_ok=True)

    for old_path in glob.glob(os.path.join(upload_dir, f"student_{student.id}.*")):
        if os.path.isfile(old_path):
            os.remove(old_path)

    save_name = f"student_{student.id}{extension}"
    file.save(os.path.join(upload_dir, save_name))

    student.photo_url = f"uploads/students/{save_name}"
    db.session.commit()
    flash("Student profile photo updated successfully.", "success")
    return redirect(url_for("student.dashboard"))


@student_bp.route("/profile-photo/remove", methods=["POST"])
@login_required
@role_required("student")
def remove_profile_photo():
    student = current_user.student_profile
    if not student:
        return redirect(url_for("auth.logout"))

    removed = False
    for old_path in glob.glob(os.path.join(_student_upload_dir(), f"student_{student.id}.*")):
        if os.path.isfile(old_path):
            os.remove(old_path)
            removed = True

    if student.photo_url:
        student.photo_url = None
        db.session.commit()

    message = "Student profile photo removed successfully." if removed else "No student profile photo found to remove."
    category = "success" if removed else "info"

    if _wants_json():
        return jsonify({"success": True, "removed": removed, "message": message})

    flash(message, category)
    return redirect(url_for("student.dashboard"))


@student_bp.route("/attendance/export")
@login_required
@role_required("student")
def export_own_attendance():
    student = current_user.student_profile
    stream = build_student_daily_workbook(student)
    download_name = _attendance_export_filename(
        f"{student.school_class.name}-{student.school_class.section}",
        datetime.today().date(),
    )

    return send_file(
        stream,
        as_attachment=True,
        download_name=download_name,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@student_bp.route("/contact", methods=["GET", "POST"])
@login_required
@role_required("student")
def update_contact():
    student = current_user.student_profile
    if not student:
        return redirect(url_for("auth.logout"))
    
    if request.method == "POST":
        new_email = request.form.get("parent_email", "").strip()
        new_phone = request.form.get("parent_phone", "").strip()

        if new_phone and (len(new_phone) != 10 or not new_phone.isdigit()):
            flash("Please enter number correctly (10 digits only).", "danger")
            return redirect(url_for("student.update_contact"))
        
        if new_email and new_email != student.parent_email:
            verification = VerificationRequest(
                student_id=student.id,
                request_type="parent_contact",
                field_name="parent_email",
                old_value=student.parent_email,
                new_value=new_email,
                requested_by="student",
                status="pending_teacher",
            )
            db.session.add(verification)
        
        if new_phone and new_phone != student.parent_phone:
            verification = VerificationRequest(
                student_id=student.id,
                request_type="parent_contact",
                field_name="parent_phone",
                old_value=student.parent_phone,
                new_value=new_phone,
                requested_by="student",
                status="pending_teacher",
            )
            db.session.add(verification)
        
        db.session.commit()
        flash("Contact change request submitted for teacher verification.", "success")
        return redirect(url_for("student.dashboard"))
    
    pending_reqs = (
        VerificationRequest.query.filter(
            VerificationRequest.student_id == student.id,
            VerificationRequest.status.in_(["pending_teacher", "pending_admin"]),
        )
        .order_by(VerificationRequest.created_at.desc())
        .all()
    )
    return render_template("student/update_contact.html", student=student, pending_reqs=pending_reqs)


@student_bp.route("/attendance/mark-present", methods=["POST"])
@login_required
@role_required("student")
def mark_present():
    student = current_user.student_profile
    if not student:
        return jsonify({"success": False, "error": "Student profile not found"}), 404
    
    now = datetime.now()
    today = now.date()
    window = StudentSelfMarkWindow.query.filter_by(class_id=student.class_id).first()

    if not window or now > window.expires_at:
        return jsonify({"success": False, "error": "Teacher has not enabled self-attendance window or it has expired."}), 403
    
    record = Attendance.query.filter_by(
        student_id=student.id,
        attendance_date=today
    ).first()
    
    if record and record.marked_at and record.marked_at > window.expires_at:
        return jsonify({"success": False, "error": "Attendance already finalized by teacher. Tell your teacher for changes."}), 403

    teacher = student.school_class.teachers[0] if student.school_class.teachers else None
    if not teacher:
        return jsonify({"success": False, "error": "No teacher assigned to class."}), 400
    
    if not record:
        record = Attendance(
            student_id=student.id,
            attendance_date=today,
            present=True,
            on_duty=False,
            teacher_id=teacher.id,
            marked_at=now,
        )
        db.session.add(record)
    else:
        record.present = True
        record.on_duty = False
        record.teacher_id = teacher.id
        record.marked_at = now
    
    db.session.commit()
    return jsonify({"success": True, "message": "Present marked successfully!"})
