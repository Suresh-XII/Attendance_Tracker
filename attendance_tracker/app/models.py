from datetime import date, datetime

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db, login_manager


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    last_login = db.Column(db.DateTime, nullable=True)
    must_change_password = db.Column(db.Boolean, nullable=False, default=False)

    teacher_profile = db.relationship("Teacher", back_populates="user", uselist=False)
    student_profile = db.relationship("Student", back_populates="user", uselist=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


class SchoolClass(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    section = db.Column(db.String(10), nullable=False)

    students = db.relationship("Student", back_populates="school_class", cascade="all, delete-orphan")
    teachers = db.relationship("Teacher", back_populates="school_class")

    __table_args__ = (
        db.UniqueConstraint("name", "section", name="uq_class_section"),
    )


class Teacher(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    date_of_birth = db.Column(db.Date, nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), unique=True, nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey("school_class.id"), nullable=False)

    user = db.relationship("User", back_populates="teacher_profile")
    school_class = db.relationship("SchoolClass", back_populates="teachers")
    attendance_records = db.relationship("Attendance", back_populates="teacher")


class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    roll_number = db.Column(db.String(30), unique=True, nullable=False)
    date_of_birth = db.Column(db.Date, nullable=False)
    parent_name = db.Column(db.String(120), nullable=True)
    parent_phone = db.Column(db.String(20), nullable=True)
    parent_email = db.Column(db.String(120), nullable=True)
    photo_url = db.Column(db.String(255), nullable=True)

    class_id = db.Column(db.Integer, db.ForeignKey("school_class.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), unique=True, nullable=True)

    school_class = db.relationship("SchoolClass", back_populates="students")
    user = db.relationship("User", back_populates="student_profile")
    attendance_records = db.relationship("Attendance", back_populates="student", cascade="all, delete-orphan")
    alerts = db.relationship("LowAttendanceAlert", back_populates="student", cascade="all, delete-orphan")


class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("student.id"), nullable=False)
    attendance_date = db.Column(db.Date, nullable=False, default=date.today)
    present = db.Column(db.Boolean, nullable=False, default=False)
    on_duty = db.Column(db.Boolean, nullable=False, default=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey("teacher.id"), nullable=False)
    marked_at = db.Column(db.DateTime, nullable=True)

    student = db.relationship("Student", back_populates="attendance_records")
    teacher = db.relationship("Teacher", back_populates="attendance_records")

    __table_args__ = (
        db.UniqueConstraint("student_id", "attendance_date", name="uq_student_attendance_date"),
    )


class LowAttendanceAlert(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("student.id"), nullable=False)
    threshold = db.Column(db.Float, nullable=False)
    percentage = db.Column(db.Float, nullable=False)
    sent_to = db.Column(db.String(120), nullable=False)
    note = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())

    student = db.relationship("Student", back_populates="alerts")


class VerificationRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("student.id"), nullable=False)
    request_type = db.Column(db.String(50), nullable=False)
    field_name = db.Column(db.String(50), nullable=False)
    old_value = db.Column(db.String(255), nullable=True)
    new_value = db.Column(db.String(255), nullable=False)
    requested_by = db.Column(db.String(20), nullable=False)
    status = db.Column(db.String(20), default="pending_teacher")
    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
    reviewed_at = db.Column(db.DateTime, nullable=True)
    reviewed_by = db.Column(db.String(20), nullable=True)

    student = db.relationship("Student")


class PasswordResetRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    requested_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
    status = db.Column(db.String(20), nullable=False, default="pending")
    reviewed_at = db.Column(db.DateTime, nullable=True)
    reviewed_by = db.Column(db.String(80), nullable=True)

    user = db.relationship("User")

class LeaveRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("student.id"), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    reason = db.Column(db.String(500), nullable=False)
    status = db.Column(db.String(20), default="pending") # pending, approved, rejected
    created_at = db.Column(db.DateTime, server_default=db.func.now())
    reviewed_by = db.Column(db.Integer, db.ForeignKey("teacher.id"), nullable=True)

    student = db.relationship("Student")
    teacher = db.relationship("Teacher")


class StudentSelfMarkWindow(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    class_id = db.Column(db.Integer, db.ForeignKey("school_class.id"), unique=True, nullable=False)
    enabled_by_teacher_id = db.Column(db.Integer, db.ForeignKey("teacher.id"), nullable=False)
    enabled_at = db.Column(db.DateTime, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)

    school_class = db.relationship("SchoolClass")
    enabled_by_teacher = db.relationship("Teacher")

class AuditLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    action = db.Column(db.String(255), nullable=False)
    details = db.Column(db.Text, nullable=True)
    timestamp = db.Column(db.DateTime, server_default=db.func.now())
    
    user = db.relationship("User")
