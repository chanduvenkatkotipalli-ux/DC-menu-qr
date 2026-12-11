from decimal import Decimal
from io import BytesIO
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import qrcode
from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload
from wtforms import SelectChoice

from backend.extensions import db
from backend.forms import CategoryForm, ItemForm, LoginForm
from backend.models import Admin, Category, FoodItem
from backend.utils import save_food_image


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def _item_form_choices(form):
    categories = db.session.scalars(select(Category).order_by(Category.sort_order, Category.name)).all()
    form.category_id.choices = [
        SelectChoice(str(category.id), category.name) for category in categories
    ]
    return categories


def _safe_next_url(target):
    if not target:
        return None
    ref = urlsplit(urljoin(request.host_url, target))
    return ref.scheme in {"http", "https"} and ref.netloc == request.host


@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("admin.dashboard"))
    form = LoginForm()
    if form.validate_on_submit():
        admin = db.session.scalar(select(Admin).where(Admin.username == form.username.data.strip()))
        if admin and admin.check_password(form.password.data):
            login_user(admin, remember=form.remember.data, fresh=True)
            flash("Welcome back.", "success")
            target = request.args.get("next")
            return redirect(target if _safe_next_url(target) else url_for("admin.dashboard"))
        flash("Username or password is incorrect.", "error")
    return render_template("admin/login.html", form=form)


@admin_bp.post("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been signed out.", "success")
    return redirect(url_for("admin.login"))


@admin_bp.get("/")
@login_required
def dashboard():
    total = db.session.scalar(select(func.count(FoodItem.id))) or 0
    available = db.session.scalar(
        select(func.count(FoodItem.id)).where(FoodItem.is_available.is_(True))
    ) or 0
    categories = db.session.scalar(select(func.count(Category.id))) or 0
    latest = db.session.scalars(
        select(FoodItem).options(selectinload(FoodItem.category)).order_by(FoodItem.updated_at.desc()).limit(6)
    ).all()
    return render_template(
        "admin/dashboard.html",
        total=total or 0,
        available=available,
        unavailable=(total or 0) - available,
        category_count=categories,
        latest=latest,
    )


@admin_bp.get("/items")
@login_required
def items():
    search = request.args.get("q", "").strip()
    availability = request.args.get("availability", "").strip()
    statement = select(FoodItem).join(Category).options(selectinload(FoodItem.category))
    if search:
        pattern = f"%{search}%"
        statement = statement.where(
            or_(FoodItem.name.ilike(pattern), Category.name.ilike(pattern), FoodItem.description.ilike(pattern))
        )
    if availability == "available":
        statement = statement.where(FoodItem.is_available.is_(True))
    elif availability == "over":
        statement = statement.where(FoodItem.is_available.is_(False))
    found_items = db.session.scalars(
        statement.order_by(Category.sort_order, FoodItem.sort_order, FoodItem.name)
    ).all()
    return render_template("admin/items.html", items=found_items, search=search, availability=availability)


@admin_bp.route("/items/new", methods=["GET", "POST"])
@login_required
def create_item():
    form = ItemForm()
    categories = _item_form_choices(form)
    if not categories:
        flash("Create a category before adding menu items.", "warning")
        return redirect(url_for("admin.categories"))

    if form.validate_on_submit():
        filename = None
        if form.image.data and form.image.data.filename:
            filename, error = save_food_image(form.image.data, current_app.config["UPLOAD_FOLDER"])
            if error:
                flash(error, "error")
                return render_template("admin/item_form.html", form=form, item=None, page_title="Add item")
        category = db.session.get(Category, form.category_id.data)
        next_order = db.session.scalar(
            select(func.coalesce(func.max(FoodItem.sort_order), 0)).where(FoodItem.category_id == category.id)
        ) + 10
        item = FoodItem(
            name=form.name.data.strip(),
            description=(form.description.data or "").strip(),
            price=Decimal(form.price.data),
            category=category,
            dietary_type=form.dietary_type.data or None,
            is_available=form.is_available.data,
            image_filename=filename,
            sort_order=next_order,
        )
        db.session.add(item)
        db.session.commit()
        flash(f"{item.name} was added.", "success")
        return redirect(url_for("admin.items"))
    return render_template("admin/item_form.html", form=form, item=None, page_title="Add item")


@admin_bp.route("/items/<int:item_id>/edit", methods=["GET", "POST"])
@login_required
def edit_item(item_id):
    item = db.get_or_404(FoodItem, item_id)
    form = ItemForm(obj=item)
    _item_form_choices(form)
    if request.method == "GET":
        form.category_id.data = item.category_id
    if form.validate_on_submit():
        replacement = None
        if form.image.data and form.image.data.filename:
            replacement, error = save_food_image(form.image.data, current_app.config["UPLOAD_FOLDER"])
            if error:
                flash(error, "error")
                return render_template("admin/item_form.html", form=form, item=item, page_title="Edit item")
        old_image = item.image_filename
        item.name = form.name.data.strip()
        item.description = (form.description.data or "").strip()
        item.price = Decimal(form.price.data)
        item.category_id = form.category_id.data
        item.dietary_type = form.dietary_type.data or None
        item.is_available = form.is_available.data
        if replacement:
            item.image_filename = replacement
        elif form.remove_image.data:
            item.image_filename = None
        db.session.commit()
        if old_image and (replacement or form.remove_image.data):
            _delete_image(old_image)
        flash(f"{item.name} was updated.", "success")
        return redirect(url_for("admin.items"))
    return render_template("admin/item_form.html", form=form, item=item, page_title="Edit item")


@admin_bp.post("/items/<int:item_id>/delete")
@login_required
def delete_item(item_id):
    item = db.get_or_404(FoodItem, item_id)
    image_filename = item.image_filename
    name = item.name
    db.session.delete(item)
    db.session.commit()
    if image_filename:
        _delete_image(image_filename)
    flash(f"{name} was deleted.", "success")
    return redirect(url_for("admin.items"))


@admin_bp.post("/items/<int:item_id>/availability")
@login_required
def toggle_availability(item_id):
    item = db.get_or_404(FoodItem, item_id)
    item.is_available = not item.is_available
    db.session.commit()
    state = "available" if item.is_available else "marked over"
    flash(f"{item.name} is now {state}.", "success")
    return redirect(request.referrer or url_for("admin.items"))


@admin_bp.get("/categories")
@login_required
def categories():
    all_categories = db.session.scalars(
        select(Category).options(selectinload(Category.items)).order_by(Category.sort_order, Category.name)
    ).all()
    return render_template("admin/categories.html", categories=all_categories)


@admin_bp.route("/categories/new", methods=["GET", "POST"])
@login_required
def create_category():
    form = CategoryForm()
    if form.validate_on_submit():
        name = form.name.data.strip()
        if db.session.scalar(select(Category.id).where(func.lower(Category.name) == name.lower())):
            form.name.errors.append("A category with this name already exists.")
        else:
            order = db.session.scalar(select(func.coalesce(func.max(Category.sort_order), 0))) + 10
            db.session.add(Category(name=name, description=(form.description.data or "").strip(), sort_order=order))
            db.session.commit()
            flash(f"{name} was created.", "success")
            return redirect(url_for("admin.categories"))
    return render_template("admin/category_form.html", form=form, page_title="Add category")


@admin_bp.route("/categories/<int:category_id>/edit", methods=["GET", "POST"])
@login_required
def edit_category(category_id):
    category = db.get_or_404(Category, category_id)
    form = CategoryForm(obj=category)
    if form.validate_on_submit():
        name = form.name.data.strip()
        duplicate = db.session.scalar(
            select(Category.id).where(func.lower(Category.name) == name.lower(), Category.id != category.id)
        )
        if duplicate:
            form.name.errors.append("A category with this name already exists.")
        else:
            category.name = name
            category.description = (form.description.data or "").strip()
            db.session.commit()
            flash(f"{name} was updated.", "success")
            return redirect(url_for("admin.categories"))
    return render_template(
        "admin/category_form.html", form=form, page_title="Edit category", category=category
    )


@admin_bp.post("/categories/<int:category_id>/delete")
@login_required
def delete_category(category_id):
    category = db.get_or_404(Category, category_id)
    if category.items:
        flash("Move or delete this category's items before deleting the category.", "error")
        return redirect(url_for("admin.categories"))
    name = category.name
    db.session.delete(category)
    db.session.commit()
    flash(f"{name} was deleted.", "success")
    return redirect(url_for("admin.categories"))


@admin_bp.get("/qr")
@login_required
def qr_code():
    menu_url = current_app.config["PUBLIC_MENU_URL"] or url_for("public.menu", _external=True)
    return render_template("admin/qr.html", menu_url=menu_url)


@admin_bp.get("/qr/image")
@login_required
def qr_image():
    return _make_qr_file(download=False)


@admin_bp.get("/qr/download")
@login_required
def download_qr_code():
    return _make_qr_file(download=True)


def _make_qr_file(download):
    menu_url = current_app.config["PUBLIC_MENU_URL"] or url_for("public.menu", _external=True)
    code = qrcode.QRCode(version=None, box_size=12, border=4)
    code.add_data(menu_url)
    code.make(fit=True)
    image = code.make_image(fill_color="#231b15", back_color="#fffaf2")
    stream = BytesIO()
    image.save(stream, format="PNG")
    stream.seek(0)
    return send_file(
        stream,
        mimetype="image/png",
        as_attachment=download,
        download_name="dc-foods-menu-qr.png" if download else None,
        max_age=300,
    )


def _delete_image(filename):
    upload_folder = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    target = (upload_folder / filename).resolve()
    if target.parent == upload_folder and target.is_file():
        target.unlink()
