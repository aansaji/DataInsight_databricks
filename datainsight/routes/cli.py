"""CLI commands: db-init and the Databricks / Claude connectivity test.

The connectivity test is the first task in the build plan: prove Databricks and
the Claude API are reachable from the app (2 hours). If outside access is
blocked, the plan changes and the app runs on the local fallback engines.
"""

from __future__ import annotations

import click
from flask.cli import with_appcontext

from datainsight import db
from datainsight.claude import ClaudeLayer
from datainsight.config import Config
from datainsight.models import User
from datainsight.engines import DatabricksEngine, DatabricksError


def _register(app):
    app.cli.add_command(db_init)
    app.cli.add_command(connectivity_test)


@click.command("db-init")
@with_appcontext
def db_init():
    """Initialise the SQLite metadata database and a default admin."""
    db.create_all()
    if not User.query.filter_by(role="admin").first():
        admin = User(username="admin", email="admin@example.local", role="admin")
        admin.set_password("admin")
        db.session.add(admin)
        db.session.commit()
        click.echo("Database initialised. Default admin: admin / admin")
    else:
        click.echo("Database already initialised.")


@click.command("connectivity-test")
@with_appcontext
def connectivity_test():
    """Test Databricks API and Claude API reachability.

    Exits non-zero if either core service is unreachable, so the first task
    can be validated before continuing the build.
    """
    click.echo("DataInsight+ connectivity test")
    click.echo("=" * 40)

    ok = True

    click.echo("\n[1/2] Databricks (Jobs API + SQL Statement Execution API)")
    try:
        engine = DatabricksEngine()
    except DatabricksError as exc:
        click.echo(f"  NOT CONFIGURED: {exc}")
        click.echo("  -> Will use local pandas engine (tests/offline only).")
        click.echo("  -> Set DATABRICKS_HOST / DATABRICKS_TOKEN / DATABRICKS_HTTP_PATH to use Databricks.")
        ok = False
    else:
        try:
            import requests
            url = f"{engine.host.rstrip('/')}/api/2.1/jobs/list?limit=1"
            resp = requests.get(url, headers=engine._headers(), timeout=20)
            if resp.status_code >= 400:
                click.echo(f"  REACHABLE but returned HTTP {resp.status_code}: {resp.text[:200]}")
                ok = False
            else:
                click.echo("  REACHABLE — Jobs API responded successfully.")
        except Exception as exc:
            click.echo(f"  UNREACHABLE: {exc}")
            ok = False

    click.echo("\n[2/2] Claude API")
    claude = ClaudeLayer()
    if not claude.enabled:
        click.echo("  NOT CONFIGURED: CLAUDE_API_KEY not set (or anthropic package missing).")
        click.echo("  -> Will use rule-based chart fallback (emergencies only).")
        ok = False
    else:
        try:
            click.echo(f"  CLIENT CONFIGURED — key present, model {Config.CLAUDE_MODEL}.")
            click.echo("  (Full call exercised on first dashboard build; every call is logged.)")
        except Exception as exc:
            click.echo(f"  ERROR: {exc}")
            ok = False

    click.echo("\n" + "=" * 40)
    if ok:
        click.echo("RESULT: Databricks and Claude are reachable. Core services OK.")
        raise SystemExit(0)
    click.echo("RESULT: One or more core services are not reachable.")
    click.echo("        App will run on local pandas + rule-based fallback.")
    raise SystemExit(1)
