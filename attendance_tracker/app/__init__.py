from datetime import date

from flask import Flask, session
from flask_login import current_user

from app.config import Config
from app.extensions import db, login_manager, migrate
from app.models import User


def create_app():
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)

    with app.app_context():
        db.create_all()
        _create_default_admin()

    from app.blueprints.admin import admin_bp
    from app.blueprints.auth import auth_bp
    from app.blueprints.student import student_bp
    from app.blueprints.teacher import teacher_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(teacher_bp)
    app.register_blueprint(student_bp)

    @app.before_request
    def _enforce_session_timeout():
        if current_user.is_authenticated:
            session.permanent = True

    @app.context_processor
    def inject_today():
        return {"today": date.today}

    return app


def _create_default_admin():
    existing = User.query.filter_by(role="admin").first()
    if existing:
        return

    admin = User(username="admin", role="admin")
    admin.set_password("Admin@123")
    db.session.add(admin)
    db.session.commit()
