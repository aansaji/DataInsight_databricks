"""Pytest fixtures: in-memory SQLite, Flask test client, temp upload dir."""

from __future__ import annotations

import os
import tempfile

import pytest

from datainsight import create_app, db as _db


@pytest.fixture
def app():
    db_fd, db_path = tempfile.mkstemp(suffix=".sqlite")
    upload_dir = tempfile.mkdtemp()
    os.environ["DATABASE_URL"] = f"sqlite:///{db_path}"
    os.environ["DATA_ENGINE"] = "local"
    os.environ["UPLOAD_FOLDER"] = upload_dir

    app = create_app()
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024
    app.config["UPLOAD_FOLDER"] = upload_dir
    # point the configured upload folder at the temp dir
    app.config["UPLOAD_FOLDER"] = upload_dir

    with app.app_context():
        _db.create_all()

    yield app

    os.close(db_fd)
    os.unlink(db_path)


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def runner(app):
    return app.test_cli_runner()


@pytest.fixture
def auth_client(client):
    """Register + log in a user; return the client."""
    client.post("/auth/register", data=dict(
        username="alice", email="alice@example.com", password="password123"))
    client.post("/auth/login", data=dict(username="alice", password="password123"))
    return client
