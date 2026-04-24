from datetime import datetime

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.extensions import db
from app.models import PasswordResetRequest, Student, User


auth_bp = Blueprint("auth", __name__)


def _role_dashboard(role):
    if role == "admin":
        return "admin.dashboard"
    if role == "teacher":
        return "teacher.dashboard"
    return "student.dashboard"


def _normalize_teacher_verification_id(value):
    cleaned = (value or "").strip().upper()
    if cleaned.startswith("TCH-"):
        cleaned = cleaned[4:]
    return cleaned.lstrip("0") or "0"


@auth_bp.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for(_role_dashboard(current_user.role)))
    return redirect(url_for("auth.login"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        if current_user.must_change_password and current_user.role in ["student", "teacher"]:
            return redirect(url_for("auth.password_update_required"))
        return redirect(url_for(_role_dashboard(current_user.role)))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter_by(username=username).first()

        if user and user.check_password(password):
            user.last_login = datetime.now()
            db.session.commit()
            login_user(user)
            if user.must_change_password and user.role in ["student", "teacher"]:
                flash("Password update required by admin approval request.", "warning")
                return redirect(url_for("auth.password_update_required"))
            flash("Login successful.", "success")
            return redirect(url_for(_role_dashboard(user.role)))

        flash("Invalid username or password.", "danger")

    return render_template("auth/login.html")


@auth_bp.route("/forgot-password", methods=["POST"])
def forgot_password():
    username = request.form.get("username", "").strip()
    if not username:
        flash("Enter your username first to request password change.", "warning")
        return redirect(url_for("auth.login"))

    user = User.query.filter_by(username=username).first()
    if not user:
        flash("User account not found or not fully registered. Please register first.", "danger")
        return redirect(url_for("auth.login"))
        
    if user.role not in ["student", "teacher"]:
        flash("Only student/teacher accounts can request password change from this form.", "danger")
        return redirect(url_for("auth.login"))

    existing_pending = PasswordResetRequest.query.filter_by(user_id=user.id, status="pending").first()
    if existing_pending:
        flash("Your password reset request is already pending admin approval.", "info")
        return redirect(url_for("auth.login"))

    req = PasswordResetRequest(user_id=user.id, status="pending")
    db.session.add(req)
    db.session.commit()
    flash("Request sent to admin. Once approved, sign in and update your password.", "success")
    return redirect(url_for("auth.login"))


@auth_bp.route("/password-update-required")
@login_required
def password_update_required():
    if not current_user.must_change_password or current_user.role not in ["student", "teacher"]:
        return redirect(url_for(_role_dashboard(current_user.role)))
    return render_template("auth/password_update_required.html")


@auth_bp.route("/update-password", methods=["GET", "POST"])
@login_required
def update_password():
    if current_user.role not in ["student", "teacher"]:
        return redirect(url_for(_role_dashboard(current_user.role)))

    if request.method == "POST":
        verify_value = request.form.get("verify_value", "").strip()
        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")

        if new_password != confirm_password:
            flash("New password and confirm password do not match.", "danger")
            return render_template("auth/update_password.html")

        if len(new_password) < 6:
            flash("Password must be at least 6 characters.", "warning")
            return render_template("auth/update_password.html")

        valid = False
        if current_user.role == "student":
            student = current_user.student_profile
            valid = bool(student and student.parent_phone and verify_value == student.parent_phone)
            if not valid:
                flash("Verification failed. Enter the correct registered mobile number.", "danger")
                return render_template("auth/update_password.html")

        if current_user.role == "teacher":
            teacher = current_user.teacher_profile
            entered_teacher_id = _normalize_teacher_verification_id(verify_value)
            valid = bool(teacher and entered_teacher_id == str(teacher.id))
            if not valid:
                flash("Verification failed. Enter the correct teacher ID.", "danger")
                return render_template("auth/update_password.html")

        if valid:
            current_user.set_password(new_password)
            current_user.must_change_password = False

            latest_approved = (
                PasswordResetRequest.query.filter_by(user_id=current_user.id, status="approved")
                .order_by(PasswordResetRequest.id.desc())
                .first()
            )
            if latest_approved:
                latest_approved.status = "completed"

            db.session.commit()
            flash("Password updated successfully.", "success")
            return redirect(url_for(_role_dashboard(current_user.role)))

    return render_template("auth/update_password.html")


@auth_bp.route("/student-register", methods=["GET", "POST"])
def student_register():
    if request.method == "POST":
        roll_number = request.form.get("roll_number", "").strip()
        dob_str = request.form.get("date_of_birth", "")
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if password != confirm_password:
            flash("Password and confirm password do not match.", "danger")
            return render_template("auth/student_register.html")

        try:
            dob = datetime.strptime(dob_str, "%Y-%m-%d").date()
        except ValueError:
            flash("Invalid date of birth format.", "danger")
            return render_template("auth/student_register.html")

        student = Student.query.filter_by(roll_number=roll_number, date_of_birth=dob).first()
        if not student:
            flash("Student record not found. Contact admin.", "warning")
            return render_template("auth/student_register.html")

        if student.user_id:
            flash("Student account already registered. Please login.", "info")
            return redirect(url_for("auth.login"))

        existing_user = User.query.filter_by(username=roll_number, role="student").first()
        if existing_user:
            # Recover from legacy/unlinked data where the student user exists but student.user_id is empty.
            if existing_user.student_profile and existing_user.student_profile.id != student.id:
                flash("This roll number is already used as username.", "danger")
                return render_template("auth/student_register.html")

            student.user_id = existing_user.id
            db.session.commit()
            flash("Student registration complete. Please login.", "success")
            return redirect(url_for("auth.login"))

        user = User(username=roll_number, role="student")
        user.set_password(password)

        db.session.add(user)
        db.session.flush()
        student.user_id = user.id
        db.session.commit()

        flash("Student registration complete. Please login.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/student_register.html")


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have logged out.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/session-expired")
def session_expired():
    if current_user.is_authenticated:
        logout_user()
    flash("Session over due to 5 minutes inactivity. Try to login again.", "warning")
    return redirect(url_for("auth.login"))
