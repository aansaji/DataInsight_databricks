"""DataInsight+ application factory."""

from __future__ import annotations

import logging

from flask import Flask
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import CSRFProtect

from config import Config

db = SQLAlchemy()
csrf = CSRFProtect()
limiter = Limiter(key_func=get_remote_address)


def create_app(config_object=Config) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_object)

    db.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)

    # Blueprints
    from datainsight.routes.auth import auth_bp
    from datainsight.routes.upload import upload_bp
    from datainsight.routes.cleaning import cleaning_bp
    from datainsight.routes.dashboard import dashboard_bp
    from datainsight.routes.export import export_bp
    from datainsight.routes.admin import admin_bp
    from datainsight.routes import cli as cli_module

    app.register_blueprint(auth_bp)
    app.register_blueprint(upload_bp)
    app.register_blueprint(cleaning_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(export_bp)
    app.register_blueprint(admin_bp)
    cli_module._register(app)

    # Error handlers
    @app.errorhandler(413)
    def too_large(e):
        return _render("error.html", title="File too large",
                       message="The uploaded file exceeds the size limit."), 413

    @app.errorhandler(429)
    def rate_limited(e):
        return _render("error.html", title="Too many requests",
                       message="Please slow down and try again."), 429

    # Create tables + a default admin on first boot
    with app.app_context():
        from datainsight.models import User  # noqa: F401
        db.create_all()
        _ensure_default_admin(app)

    return app


def _render(template, **context):
    from flask import render_template
    return render_template(template, **context)


def _ensure_default_admin(app: Flask) -> None:
    from datainsight.models import User
    with app.app_context():
        if not User.query.filter_by(role="admin").first():
            admin = User(username="admin", email="admin@example.local", role="admin")
            admin.set_password("admin")  # change on first login
            db.session.add(admin)
            db.session.commit()
            logging.getLogger("datainsight").info("Default admin created")
