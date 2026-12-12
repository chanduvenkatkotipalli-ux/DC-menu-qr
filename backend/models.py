from datetime import datetime, timezone
from decimal import Decimal

from backend.extensions import db


def utc_now():
    return datetime.now(timezone.utc)


class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False, index=True)
    description = db.Column(db.String(240), nullable=False, default="")
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    seed_key = db.Column(db.String(80), unique=True, nullable=True)
    items = db.relationship(
        "FoodItem",
        back_populates="category",
        order_by="FoodItem.sort_order, FoodItem.name",
        lazy="selectin",
    )


class FoodItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(
        db.Integer, db.ForeignKey("category.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    name = db.Column(db.String(120), nullable=False, index=True)
    description = db.Column(db.String(300), nullable=False, default="")
    price = db.Column(db.Numeric(8, 2), nullable=False)
    image_filename = db.Column(db.String(255), nullable=True)
    is_available = db.Column(db.Boolean, nullable=False, default=True, index=True)
    dietary_type = db.Column(db.String(12), nullable=True)
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    seed_key = db.Column(db.String(120), unique=True, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    category = db.relationship("Category", back_populates="items")

    @property
    def formatted_price(self):
        amount = Decimal(self.price)
        if amount == amount.to_integral_value():
            return f"₹{amount:.0f}"
        return f"₹{amount:.2f}"
