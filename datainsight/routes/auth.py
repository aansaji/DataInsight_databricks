from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from datainsight import db
from datainsight.forms import LoginForm, RegisterForm
from datainsight.models import User
from datainsight.utils import log_activity

auth_bp = Blueprint("auth", __name__, url_prefix="")


def _current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    return db.session.get(User, uid)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    form = RegisterForm()
    if form.validate_on_submit():
        if User.query.filter_by(username=form.username.data).first():
            flash("Username already taken.", "error")
            return render_template("register.html", form=form)
        if db.session.query(User).filter_by(email=form.email.data).first():
            flash("Email already registered.", "error")
            return render_template("register.html", form=form)
        user = User(username=form.username.data, email=form.email.data, role="user")
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        log_activity(user.id, "register", "New account registered")
        flash("Account created. Please log in.", "success")
        return redirect(url_for("auth.login"))
    return render_template("register.html", form=form)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("upload.index"))
    form = LoginForm()
    if form.validate_on_submit():
        user = db.session.query(User).filter_by(username=form.username.data).first()
        if not user or not user.check_password(form.password.data):
            flash("Invalid username or password.", "error")
            return render_template("login.html", form=form)
        if not user.is_active:
            flash("This account has been disabled by an admin.", "error")
            return render_template("login.html", form=form)
        session["user_id"] = user.id
        session["role"] = user.role
        log_activity(user.id, "login", "User logged in")
        return redirect(url_for("upload.index"))
    return render_template("login.html", form=form)


@auth_bp.route("/logout")
def logout():
    uid = session.get("user_id")
    if uid:
        log_activity(uid, "logout", "User logged out")
    session.clear()
    flash("Logged out.", "success")
    return redirect(url_for("upload.index"))


@auth_bp.route("/")
def index():
    if session.get("user_id"):
        return redirect(url_for("upload.index"))
    return redirect(url_for("auth.login"))
