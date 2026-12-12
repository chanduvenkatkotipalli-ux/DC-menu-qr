import json
from pathlib import Path

import click
from flask import Flask, render_template, url_for
from flask.cli import with_appcontext
from flask_wtf.csrf import CSRFError

from backend.config import Config
from backend.extensions import csrf, db, login_manager
from backend.models import Admin, Category, FoodItem
from backend.seed_data import MENU_DATA, seed_menu


def create_app(config_object=Config):
    root = Path(__file__).resolve().parent.parent
    app = Flask(
        __name__,
        template_folder=str(root / "frontend" / "templates"),
        static_folder=str(root / "frontend" / "static"),
    )
    app.config.from_object(config_object)
    if not app.config.get("SECRET_KEY"):
        raise RuntimeError("Set SECRET_KEY in your .env file before starting DC Foods.")
    image_credits_path = Path(app.static_folder) / "images" / "menu" / "credits.json"
    with image_credits_path.open(encoding="utf-8") as image_credits_file:
        app.config["MENU_IMAGE_CREDITS"] = json.load(image_credits_file)
    Path(app.config["INSTANCE_PATH"]).mkdir(parents=True, exist_ok=True)
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)

    from backend.routes.admin import admin_bp
    from backend.routes.public import public_bp

    app.register_blueprint(public_bp)
    app.register_blueprint(admin_bp)

    with app.app_context():
        db.create_all()
        seed_menu(db.session, Category, FoodItem, MENU_DATA)

    @app.context_processor
    def inject_template_helpers():
        def food_image_url(item):
            if item.image_filename:
                return url_for("public.uploaded_image", filename=item.image_filename)
            image_credit = app.config["MENU_IMAGE_CREDITS"].get(item.seed_key)
            if image_credit:
                return url_for("static", filename=image_credit["path"])
            return url_for("public.placeholder_image", item_id=item.id)

        return {
            "food_image_url": food_image_url,
            "restaurant_name": app.config["RESTAURANT_NAME"],
        }

    @app.errorhandler(CSRFError)
    def handle_csrf_error(error):
        return render_template("errors/csrf.html", reason=error.description), 400

    @app.errorhandler(413)
    def handle_upload_too_large(_error):
        return "Upload is too large. Maximum size is 5 MB.", 413

    @app.cli.command("init-db")
    def init_db_command():
        """Create the database tables."""
        db.create_all()
        click.echo("Database tables created.")

    @app.cli.command("seed-menu")
    def seed_menu_command():
        """Insert missing categories and original menu items."""
        db.create_all()
        added = seed_menu(db.session, Category, FoodItem, MENU_DATA)
        click.echo(f"Menu seed complete: {added} new items added.")

    @app.cli.command("create-admin")
    def create_admin_command():
        """Create an administrator account interactively."""
        db.create_all()
        username = click.prompt("Admin username").strip()
        if not username or Admin.query.filter_by(username=username).first():
            raise click.ClickException("Username is empty or already exists.")
        password = click.prompt("Admin password", hide_input=True, confirmation_prompt=True)
        if len(password) < 12:
            raise click.ClickException("Password must contain at least 12 characters.")
        admin = Admin(username=username)
        admin.set_password(password)
        db.session.add(admin)
        db.session.commit()
        click.echo(f"Administrator '{username}' created.")

    @app.cli.command("reset-admin-password")
    def reset_admin_password_command():
        """Reset an existing administrator password interactively."""
        db.create_all()
        username = click.prompt("Admin username").strip()
        if not username:
            raise click.ClickException("Username is required.")
        admin = Admin.query.filter_by(username=username).first()
        if admin is None:
            raise click.ClickException(f"Administrator '{username}' was not found.")
        password = click.prompt(
            "New admin password", hide_input=True, confirmation_prompt=True
        )
        if len(password) < 12:
            raise click.ClickException("Password must contain at least 12 characters.")
        admin.set_password(password)
        db.session.commit()
        click.echo(f"Password updated for administrator '{username}'.")

    @app.cli.command("check-menu-seed")
    @with_appcontext
    def check_menu_seed_command():
        """Show the number of menu entries represented by the seed."""
        click.echo(f"Seed contains {sum(len(c['items']) for c in MENU_DATA)} food items.")

    return app


@login_manager.user_loader
def load_user(user_id):
    try:
        return db.session.get(Admin, int(user_id))
    except (TypeError, ValueError):
        return None
