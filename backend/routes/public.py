from html import escape
from io import BytesIO

import qrcode
from flask import (
    Blueprint,
    Response,
    abort,
    current_app,
    render_template,
    send_file,
    url_for,
)
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from backend.extensions import db
from backend.models import Category, FoodItem


public_bp = Blueprint("public", __name__)


@public_bp.get("/")
def menu():
    categories = db.session.scalars(
        select(Category).options(selectinload(Category.items)).order_by(Category.sort_order, Category.name)
    ).all()
    return render_template("menu.html", categories=categories)


@public_bp.get("/photo-credits")
def photo_credits():
    credits = sorted(
        current_app.config["MENU_IMAGE_CREDITS"].values(),
        key=lambda credit: (credit["category"], credit["item"]),
    )
    return render_template("photo_credits.html", credits=credits)


@public_bp.get("/qr")
def qr_page():
    return render_template("qr.html", menu_url=_menu_url())


@public_bp.get("/qr/image")
def qr_image():
    return _make_qr_file(download=False)


@public_bp.get("/qr/download")
def download_qr_code():
    return _make_qr_file(download=True)


@public_bp.get("/food-image/<int:item_id>.svg")
def placeholder_image(item_id):
    item = db.session.get(FoodItem, item_id)
    if item is None:
        abort(404)
    hue = (item.id * 47 + 28) % 360
    safe_name = escape(item.name[:28])
    safe_category = escape(item.category.name[:24])
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="640" height="420" viewBox="0 0 640 420">
      <defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
        <stop stop-color="hsl({hue}, 34%, 18%)"/><stop offset="1" stop-color="hsl({(hue + 36) % 360}, 42%, 32%)"/>
      </linearGradient></defs>
      <rect width="640" height="420" rx="26" fill="url(#bg)"/>
      <circle cx="320" cy="170" r="96" fill="none" stroke="#f6d69d" stroke-width="8" opacity=".8"/>
      <circle cx="320" cy="170" r="72" fill="none" stroke="#f6d69d" stroke-width="3" opacity=".7"/>
      <path d="M254 178h132c-5 34-31 56-66 56s-61-22-66-56Z" fill="#f6d69d" opacity=".85"/>
      <path d="M254 178h132" fill="none" stroke="#fff9ee" stroke-width="5" stroke-linecap="round"/>
      <path d="M286 150c-12-12 12-18 0-30m34 30c-12-12 12-18 0-30m34 30c-12-12 12-18 0-30" fill="none" stroke="#f6d69d" stroke-width="5" stroke-linecap="round" opacity=".8"/>
      <text x="320" y="316" text-anchor="middle" fill="#fff9ee" font-family="Arial,sans-serif" font-size="25" font-weight="700">{safe_name}</text>
      <text x="320" y="354" text-anchor="middle" fill="#f6d69d" font-family="Arial,sans-serif" font-size="16" letter-spacing="3">{safe_category.upper()}</text>
    </svg>"""
    return Response(svg, mimetype="image/svg+xml", headers={"Cache-Control": "public, max-age=3600"})


def _menu_url():
    return current_app.config["PUBLIC_MENU_URL"] or url_for("public.menu", _external=True)


def _make_qr_file(download):
    code = qrcode.QRCode(version=None, box_size=12, border=4)
    code.add_data(_menu_url())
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
