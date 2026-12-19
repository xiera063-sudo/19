from __future__ import annotations

import threading
from datetime import datetime
from pathlib import Path

import click
from flask import Flask, render_template
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from app.config import Config
from app.extensions import csrf, db

BASE_DIR = Path(__file__).resolve().parent.parent


def create_app(config_class: type[Config] = Config) -> Flask:
    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "templates"),
        static_folder=str(BASE_DIR / "static"),
    )
    app.config.from_object(config_class)

    db.init_app(app)
    csrf.init_app(app)

    # One-time idempotent schema & seed bootstrap for fresh serverless DBs
    bootstrap_lock = threading.Lock()
    bootstrap_state = {"done": False}

    def ensure_db_ready() -> None:
        if app.config.get("TESTING") or bootstrap_state["done"]:
            return
        with bootstrap_lock:
            if bootstrap_state["done"]:
                return
            from app.models import ServicePlan
            from app.seed import seed_all

            inspector = inspect(db.engine)
            needs_tables = not inspector.has_table("service_plans")
            if needs_tables:
                try:
                    db.create_all()
                except IntegrityError:
                    db.session.rollback()
            if needs_tables or db.session.query(ServicePlan.id).first() is None:
                try:
                    seed_all()
                except IntegrityError:
                    db.session.rollback()
            bootstrap_state["done"] = True

    @app.before_request
    def _bootstrap_before_first_request():
        from flask import request

        if request.endpoint in ("static", "health"):
            return
        ensure_db_ready()

    # Register blueprints
    from app.routes.admin import admin_bp
    from app.routes.booking import booking_bp
    from app.routes.main import main_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(booking_bp)
    app.register_blueprint(admin_bp)

    @app.context_processor
    def inject_brand_context():
        return {
            "brand_name": app.config["BRAND_NAME"],
            "brand_phone": app.config["BRAND_PHONE"],
            "brand_line_id": app.config["BRAND_LINE_ID"],
            "brand_email": app.config["BRAND_EMAIL"],
            "brand_hours": app.config["BRAND_HOURS"],
            "current_year": datetime.now().year,
        }

    @app.template_filter("twd")
    def format_twd(value) -> str:
        try:
            return f"NT${int(value):,}"
        except (TypeError, ValueError):
            return "NT$0"

    @app.template_filter("hours")
    def format_hours(value) -> str:
        try:
            num = float(value)
            if num.is_integer():
                return f"{int(num)} 小時"
            return f"{num:.1f} 小時"
        except (TypeError, ValueError):
            return "0 小時"

    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(_error):
        db.session.rollback()
        return render_template("errors/500.html"), 500

    @app.route("/health")
    def health():
        return {"status": "ok"}

    # CLI helpers for local & Neon setup
    @app.cli.command("init-db")
    def init_db_command():
        """Create tables and seed demo records idempotently."""
        from app.seed import seed_all

        db.create_all()
        seed_all()
        click.echo("Database initialized and seeded successfully.")

    @app.cli.command("seed-db")
    def seed_db_command():
        """Seed demo records idempotently."""
        from app.seed import seed_all

        seed_all()
        click.echo("Demo data seeded successfully.")

    return app
