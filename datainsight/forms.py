"""WTForms for DataInsight+."""

from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import (BooleanField, PasswordField, SelectField, StringField,
                     SubmitField, TextAreaField)
from wtforms.validators import DataRequired, Email, Length, Optional


class LoginForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired()])
    password = PasswordField("Password", validators=[DataRequired()])
    submit = SubmitField("Log in")


class RegisterForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired(), Length(min=3, max=80)])
    email = StringField("Email", validators=[DataRequired(), Email()])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=6)])
    submit = SubmitField("Register")


class UploadForm(FlaskForm):
    file = StringField("file", validators=[DataRequired()])  # handled via request.files
    sheet_name = StringField("Sheet name (Excel)", validators=[Optional()])
    submit = SubmitField("Upload")


class MissingValueForm(FlaskForm):
    column = StringField("Column", validators=[DataRequired()])
    strategy = SelectField("Strategy", choices=[
        ("drop", "Drop rows with missing values"),
        ("mean", "Fill with column mean"),
        ("median", "Fill with column median"),
        ("mode", "Fill with column mode"),
        ("constant", "Fill with a constant value"),
    ], validators=[DataRequired()])
    value = StringField("Constant value", validators=[Optional()])
    submit = SubmitField("Apply")


class PrivacyForm(FlaskForm):
    column = StringField("Column", validators=[DataRequired()])
    hide = BooleanField("Hide this column")
    submit = SubmitField("Apply")


class DashboardForm(FlaskForm):
    role = SelectField("Role", choices=[(r, r) for r in []], validators=[DataRequired()])
    request_text = TextAreaField("What do you want to see?", validators=[DataRequired()],
                                 render_kw={"rows": 4})
    submit = SubmitField("Build dashboard")
