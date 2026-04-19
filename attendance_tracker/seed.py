"""
Seed script to populate demo data.
Run: python seed.py
"""

from datetime import date, timedelta
from app import create_app, db
from app.models import Attendance, LowAttendanceAlert, PasswordResetRequest, SchoolClass, Student, Teacher, User, VerificationRequest


def seed_demo_data():
    app = create_app()
    with app.app_context():
        print("Clearing previous records (students, teachers, classes, attendance)...")
        Attendance.query.delete()
        LowAttendanceAlert.query.delete()
        PasswordResetRequest.query.delete()
        VerificationRequest.query.delete()
        Student.query.delete()
        Teacher.query.delete()
        SchoolClass.query.delete()
        User.query.filter(User.role.in_(["teacher", "student"])).delete(synchronize_session=False)
        db.session.commit()
        print("✓ Previous academic records deleted")

        print("Creating classes...")
        class_10a = SchoolClass.query.filter_by(name="10", section="A").first()
        if not class_10a:
            class_10a = SchoolClass(name="10", section="A")
            db.session.add(class_10a)

        class_10b = SchoolClass.query.filter_by(name="10", section="B").first()
        if not class_10b:
            class_10b = SchoolClass(name="10", section="B")
            db.session.add(class_10b)

        db.session.flush()
        print(f"✓ Classes created: 10-A (id={class_10a.id}), 10-B (id={class_10b.id})")

        print("Creating teachers...")
        teacher_a_user = User.query.filter_by(username="teacher_10a").first()
        if not teacher_a_user:
            teacher_a_user = User(username="teacher_10a", role="teacher")
            teacher_a_user.set_password("Teacher@123")
            db.session.add(teacher_a_user)
            db.session.flush()
            teacher_a = Teacher(
                full_name="Rajesh Kumar",
                date_of_birth=date(1988, 3, 12),
                user_id=teacher_a_user.id,
                class_id=class_10a.id,
            )
            db.session.add(teacher_a)
            print("✓ Teacher created: Rajesh Kumar (10-A)")

        teacher_b_user = User.query.filter_by(username="teacher_10b").first()
        if not teacher_b_user:
            teacher_b_user = User(username="teacher_10b", role="teacher")
            teacher_b_user.set_password("Teacher@123")
            db.session.add(teacher_b_user)
            db.session.flush()
            teacher_b = Teacher(
                full_name="Priya Sharma",
                date_of_birth=date(1990, 7, 25),
                user_id=teacher_b_user.id,
                class_id=class_10b.id,
            )
            db.session.add(teacher_b)
            print("✓ Teacher created: Priya Sharma (10-B)")

        db.session.flush()

        print("Creating 50 students (registration numbers 0-49) with student profiles...")
        base_dob = date(2008, 6, 15)
        generated_credentials = []

        for reg_num in range(0, 50):
            class_obj = class_10a if reg_num < 25 else class_10b
            class_label = "10-A" if reg_num < 25 else "10-B"
            roll = f"REG{reg_num:03d}"
            dob = base_dob - timedelta(days=reg_num * 7)
            parent_index = reg_num + 1

            user = User(username=roll, role="student")
            password_plain = f"{roll}{dob.strftime('%Y%m%d')}"
            user.set_password(password_plain)
            db.session.add(user)
            db.session.flush()

            student = Student(
                full_name=f"Student {parent_index} ({class_label})",
                roll_number=roll,
                date_of_birth=dob,
                parent_name=f"Parent {parent_index}",
                parent_phone=f"9{reg_num:09d}",
                parent_email=f"parent{parent_index}@example.com",
                class_id=class_obj.id,
                user_id=user.id,
            )
            db.session.add(student)

            generated_credentials.append((roll, password_plain))

        db.session.flush()
        print("✓ 50 students created with user profiles (25 in 10-A, 25 in 10-B)")

        # Add sample attendance records for demo (past 10 days)
        print("Adding sample attendance records...")
        students_all = Student.query.all()
        today = date.today()
        teacher_a = Teacher.query.filter_by(class_id=class_10a.id).first()
        teacher_b = Teacher.query.filter_by(class_id=class_10b.id).first()

        for j in range(1, 11):
            current_date = today - timedelta(days=j)
            for student in students_all:
                record = Attendance.query.filter_by(
                    student_id=student.id, attendance_date=current_date
                ).first()
                if not record:
                    present = (student.id + j) % 3 != 0
                    teacher = teacher_a if student.class_id == class_10a.id else teacher_b
                    attendance = Attendance(
                        student_id=student.id,
                        attendance_date=current_date,
                        present=present,
                        teacher_id=teacher.id,
                    )
                    db.session.add(attendance)
        db.session.flush()
        print("✓ 10 days of attendance records added (random present/absent)")

        db.session.commit()
        print("\n✅ Demo data seeded successfully!")
        print("\nLogin credentials:")
        print("  Admin: username=admin, password=Admin@123")
        print("  Teacher 10-A: username=teacher_10a, password=Teacher@123")
        print("  Teacher 10-B: username=teacher_10b, password=Teacher@123")
        print("  Student user format:")
        print("    username: REG000 to REG049")
        print("    password: <roll_number><DOB_YYYYMMDD>")
        print("  Examples:")
        for roll, pwd in generated_credentials[:3]:
            print(f"    {roll} / {pwd}")


if __name__ == "__main__":
    seed_demo_data()
