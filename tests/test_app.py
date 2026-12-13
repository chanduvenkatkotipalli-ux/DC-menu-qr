import os
import ssl
import tempfile
import unittest

from backend import create_app
from backend.config import _database_uri, _postgres_ssl_context, _public_menu_url
from backend.extensions import db
from backend.models import Category, FoodItem
from backend.seed_data import MENU_DATA, seed_menu


class TestConfig:
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    INSTANCE_PATH = tempfile.gettempdir()
    PUBLIC_MENU_URL = "https://dcfoods.example/"
    RESTAURANT_NAME = "DC Foods"


class DigitalMenuTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(TestConfig)
        self.client = self.app.test_client()
        with self.app.app_context():
            db.create_all()
            seed_menu(db.session, Category, FoodItem, MENU_DATA)

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.engine.dispose()

    def test_seed_is_complete_and_idempotent(self):
        expected = sum(len(category["items"]) for category in MENU_DATA)
        with self.app.app_context():
            self.assertEqual(db.session.query(FoodItem).count(), expected)
            self.assertEqual(db.session.query(Category).count(), len(MENU_DATA))
            self.assertEqual(seed_menu(db.session, Category, FoodItem, MENU_DATA), 0)
            self.assertEqual(db.session.query(FoodItem).count(), expected)

    def test_public_menu_is_categorized_read_only_and_contains_seeded_items(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Veg Fried Maggie", response.data)
        self.assertIn(b"Chicken Lollipop Biryani", response.data)
        self.assertIn(b"/static/images/menu/soups/veg_manchow_soup.jpg", response.data)
        self.assertIn(b'class="food-image food-image--contain"', response.data)
        self.assertIn(b"Menu QR", response.data)
        self.assertIn(b"Maggies", response.data)
        self.assertEqual(self.client.post("/").status_code, 405)

    def test_photo_credits_are_public_and_list_the_image_license(self):
        response = self.client.get("/photo-credits")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Photos provided by Wikimedia Commons", response.data)
        self.assertIn(b"creativecommons.org/licenses/", response.data)
        self.assertIn(b"Usage rights not specified", response.data)
        self.assertIn(b"DC Foods", response.data)

    def test_supplied_menu_photos_are_served_for_the_matching_items(self):
        with self.app.app_context():
            for seed_key in (
                "biryanis-012",
                "biryanis-006",
                "biryanis-007",
                "biryanis-008",
                "biryanis-010",
                "noodles-003",
                "fried-rice-008",
                "fried-rice-012",
                "pizzas-007",
                "starters-010",
                "starters-013",
                "sandwich-009",
                "maggies-001",
                "maggies-003",
                "maggies-004",
            ):
                with self.subTest(seed_key=seed_key):
                    image = self.app.config["MENU_IMAGE_CREDITS"][seed_key]
                    response = self.client.get(f"/static/{image['path']}")
                    self.assertEqual(response.status_code, 200)
                    response.close()

    def test_items_without_a_people_free_photo_use_the_placeholder(self):
        seed_keys = ("pastas-003", "pastas-006")
        with self.app.app_context():
            item_ids = {}
            for seed_key in seed_keys:
                item = db.session.scalar(
                    db.select(FoodItem).where(FoodItem.seed_key == seed_key)
                )
                item_ids[seed_key] = item.id
                self.assertNotIn(seed_key, self.app.config["MENU_IMAGE_CREDITS"])
        response = self.client.get("/")
        for item_id in item_ids.values():
            with self.subTest(item_id=item_id):
                self.assertIn(f"/food-image/{item_id}.svg".encode(), response.data)
                image_response = self.client.get(f"/food-image/{item_id}.svg")
                self.assertEqual(image_response.status_code, 200)
                self.assertEqual(image_response.mimetype, "image/svg+xml")

    def test_uploaded_image_override_is_not_served_or_used(self):
        with self.app.app_context():
            item = db.session.scalar(
                db.select(FoodItem).where(FoodItem.seed_key == "soups-002")
            )
            item.image_filename = "unreviewed-person.jpg"
            db.session.commit()

        response = self.client.get("/")
        self.assertIn(b"/static/images/menu/soups/veg_manchow_soup.jpg", response.data)
        self.assertNotIn(b"/uploads/unreviewed-person.jpg", response.data)
        self.assertEqual(self.client.get("/uploads/unreviewed-person.jpg").status_code, 404)

    def test_public_qr_page_image_and_download_work(self):
        page = self.client.get("/qr")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"https://dcfoods.example/", page.data)
        self.assertIn(b"/qr/image", page.data)

        image = self.client.get("/qr/image")
        self.assertEqual(image.status_code, 200)
        self.assertEqual(image.mimetype, "image/png")
        self.assertTrue(image.data.startswith(b"\x89PNG\r\n\x1a\n"))

        download = self.client.get("/qr/download")
        self.assertEqual(download.status_code, 200)
        self.assertEqual(download.mimetype, "image/png")
        self.assertIn("attachment", download.headers["Content-Disposition"])

    def test_admin_routes_are_unavailable(self):
        for path in ("/admin", "/admin/", "/admin/login", "/admin/items", "/admin/qr"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(
            self.client.post("/admin/items/new", data={"name": "Unauthorized Dish"}).status_code,
            404,
        )
        self.assertNotIn("create-admin", self.app.cli.commands)
        self.assertNotIn("reset-admin-password", self.app.cli.commands)


class DeploymentConfigTests(unittest.TestCase):
    def test_postgres_urls_are_normalized_for_sqlalchemy(self):
        from unittest.mock import patch

        with patch.dict(
            "os.environ",
            {"DATABASE_URL": "postgres://user:pass@host/db", "VERCEL": ""},
            clear=False,
        ):
            self.assertEqual(
                _database_uri(),
                "postgresql+psycopg://user:pass@host/db",
            )

    def test_vercel_uses_seed_database_instead_of_remote_database(self):
        from unittest.mock import patch

        with patch.dict(
            "os.environ",
            {"DATABASE_URL": "postgres://user:pass@host/db", "VERCEL": "1"},
            clear=False,
        ):
            self.assertIsNone(_database_uri())

    def test_vercel_public_url_falls_back_to_deployment_host(self):
        from unittest.mock import patch

        with patch.dict(
            "os.environ",
            {"PUBLIC_MENU_URL": "", "VERCEL_URL": "dc-menu.example.vercel.app"},
            clear=False,
        ):
            self.assertEqual(_public_menu_url(), "https://dc-menu.example.vercel.app")

    def test_pg8000_ssl_verification_is_enabled_unless_local_override_is_explicit(self):
        from unittest.mock import patch

        with patch.dict(
            os.environ, {"POSTGRES_SSL_VERIFY": "", "VERCEL": ""}, clear=False
        ):
            context = _postgres_ssl_context()
            self.assertTrue(context.check_hostname)
            self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)

        with patch.dict(
            os.environ, {"POSTGRES_SSL_VERIFY": "false", "VERCEL": "1"}, clear=False
        ):
            context = _postgres_ssl_context()
            self.assertTrue(context.check_hostname)
            self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)

        with patch.dict(
            os.environ, {"POSTGRES_SSL_VERIFY": "false", "VERCEL": ""}, clear=False
        ):
            context = _postgres_ssl_context()
            self.assertFalse(context.check_hostname)
            self.assertEqual(context.verify_mode, ssl.CERT_NONE)


if __name__ == "__main__":
    unittest.main()
