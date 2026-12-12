from io import BytesIO
from pathlib import Path
import os
import ssl
import tempfile
import unittest

from PIL import Image

from backend import create_app
from backend.config import _database_uri, _postgres_ssl_context, _public_menu_url
from backend.extensions import db
from backend.models import Admin, Category, FoodItem
from backend.seed_data import MENU_DATA, seed_menu


class TestConfig:
    SECRET_KEY = "test-secret-key"
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    WTF_CSRF_ENABLED = False
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024
    INSTANCE_PATH = tempfile.gettempdir()
    UPLOAD_FOLDER = tempfile.gettempdir()
    PUBLIC_MENU_URL = "https://dcfoods.example/"
    RESTAURANT_NAME = "DC Foods"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"


class DigitalMenuTests(unittest.TestCase):
    def setUp(self):
        self.upload_dir = tempfile.TemporaryDirectory()

        class AppTestConfig(TestConfig):
            UPLOAD_FOLDER = self.upload_dir.name

        self.app = create_app(AppTestConfig)
        self.client = self.app.test_client()
        with self.app.app_context():
            db.create_all()
            admin = Admin(username="manager")
            admin.set_password("a-secure-test-password")
            db.session.add(admin)
            seed_menu(db.session, Category, FoodItem, MENU_DATA)

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.engine.dispose()
        self.upload_dir.cleanup()

    def _login(self):
        return self.client.post(
            "/admin/login",
            data={"username": "manager", "password": "a-secure-test-password", "submit": "Sign in"},
            follow_redirects=False,
        )

    def test_seed_is_complete_and_idempotent(self):
        expected = sum(len(category["items"]) for category in MENU_DATA)
        with self.app.app_context():
            self.assertEqual(db.session.query(FoodItem).count(), expected)
            self.assertEqual(db.session.query(Category).count(), len(MENU_DATA))
            self.assertEqual(seed_menu(db.session, Category, FoodItem, MENU_DATA), 0)
            self.assertEqual(db.session.query(FoodItem).count(), expected)

    def test_public_menu_is_read_only_and_contains_seeded_items(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Veg Fried Maggie", response.data)
        self.assertIn(b"Chicken Lollipop Biryani", response.data)
        self.assertIn(b"/static/images/menu/soups/veg_manchow_soup.jpg", response.data)
        self.assertEqual(self.client.post("/").status_code, 405)

    def test_photo_credits_are_public_and_list_the_image_license(self):
        response = self.client.get("/photo-credits")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Photos provided by Wikimedia Commons", response.data)
        self.assertIn(b"creativecommons.org/licenses/", response.data)

    def test_items_without_a_people_free_photo_use_the_placeholder(self):
        seed_keys = ("starters-009", "milk-shakes-008")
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

    def test_customer_cannot_open_admin_data_routes(self):
        response = self.client.get("/admin/items")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login", response.headers["Location"])
        with self.app.app_context():
            item = db.session.scalar(db.select(FoodItem))
            category = db.session.scalar(db.select(Category))
            item_id = item.id
            category_id = category.id
            original_name = item.name
            self.assertEqual(db.session.query(FoodItem).count(), sum(len(c["items"]) for c in MENU_DATA))
        mutation_requests = (
            ("/admin/items/new", {"name": "Unauthorized Dish"}),
            (f"/admin/items/{item_id}/edit", {"name": "Unauthorized Edit"}),
            (f"/admin/items/{item_id}/delete", {}),
            (f"/admin/items/{item_id}/availability", {}),
            ("/admin/categories/new", {"name": "Unauthorized Category"}),
            (f"/admin/categories/{category_id}/edit", {"name": "Unauthorized Category Edit"}),
            (f"/admin/categories/{category_id}/delete", {}),
        )
        for path, data in mutation_requests:
            with self.subTest(path=path):
                response = self.client.post(path, data=data)
                self.assertEqual(response.status_code, 302)
                self.assertIn("/admin/login", response.headers["Location"])
        with self.app.app_context():
            item = db.session.get(FoodItem, item_id)
            self.assertEqual(item.name, original_name)
            self.assertEqual(db.session.query(Category).count(), len(MENU_DATA))

    def test_admin_can_toggle_availability_and_customer_sees_latest_state(self):
        self._login()
        with self.app.app_context():
            item = db.session.scalar(db.select(FoodItem).where(FoodItem.seed_key == "maggies-001"))
            item_id = item.id
        response = self.client.post(f"/admin/items/{item_id}/availability")
        self.assertEqual(response.status_code, 302)
        menu_response = self.client.get("/")
        self.assertIn(b"OVER", menu_response.data)
        with self.app.app_context():
            item = db.session.get(FoodItem, item_id)
            self.assertFalse(item.is_available)

    def test_admin_pages_render_and_item_crud_updates_public_menu(self):
        self._login()
        for path in ("/admin/", "/admin/items", "/admin/items/new", "/admin/categories", "/admin/categories/new"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

        with self.app.app_context():
            category_id = db.session.scalar(
                db.select(Category.id).where(Category.seed_key == "maggies")
            )
        response = self.client.post(
            "/admin/items/new",
            data={
                "name": "Test Dish",
                "description": "Freshly made",
                "price": "77.50",
                "category_id": str(category_id),
                "dietary_type": "veg",
                "is_available": "y",
                "submit": "Save item",
            },
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Test Dish", response.data)
        with self.app.app_context():
            item = db.session.scalar(db.select(FoodItem).where(FoodItem.name == "Test Dish"))
            item_id = item.id
        response = self.client.post(
            f"/admin/items/{item_id}/edit",
            data={
                "name": "Updated Dish",
                "description": "",
                "price": "88",
                "category_id": str(category_id),
                "dietary_type": "veg",
                "submit": "Save item",
            },
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Updated Dish", self.client.get("/").data)
        with self.app.app_context():
            item = db.session.get(FoodItem, item_id)
            self.assertEqual(item.price, 88)
            self.assertFalse(item.is_available)

    def test_admin_password_reset_uses_hidden_prompt_and_hashes_new_password(self):
        new_password = "another-secure-test-password"
        result = self.app.test_cli_runner().invoke(
            args=["reset-admin-password"],
            input=f"manager\n{new_password}\n{new_password}\n",
        )
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertNotIn(new_password, result.output)
        with self.app.app_context():
            admin = Admin.query.filter_by(username="manager").one()
            self.assertTrue(admin.check_password(new_password))
            self.assertFalse(admin.check_password("a-secure-test-password"))

    def test_admin_password_reset_rejects_short_password(self):
        result = self.app.test_cli_runner().invoke(
            args=["reset-admin-password"],
            input="manager\nshort\nshort\n",
        )
        self.assertNotEqual(result.exit_code, 0)
        with self.app.app_context():
            admin = Admin.query.filter_by(username="manager").one()
            self.assertTrue(admin.check_password("a-secure-test-password"))

    def test_food_image_upload_replace_and_remove(self):
        self._login()
        with self.app.app_context():
            category_id = db.session.scalar(
                db.select(Category.id).where(Category.seed_key == "maggies")
            )

        def image_file(color):
            stream = BytesIO()
            Image.new("RGB", (24, 24), color).save(stream, format="PNG")
            stream.seek(0)
            return stream

        form_data = {
            "name": "Photo Dish",
            "price": "60",
            "category_id": str(category_id),
            "dietary_type": "veg",
            "is_available": "y",
            "image": (image_file((200, 30, 30)), "dish.png"),
        }
        response = self.client.post(
            "/admin/items/new", data=form_data, content_type="multipart/form-data"
        )
        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            item = db.session.scalar(db.select(FoodItem).where(FoodItem.name == "Photo Dish"))
            item_id = item.id
            first_image = item.image_filename
        self.assertTrue(first_image.endswith(".jpg"))
        first_path = Path(self.upload_dir.name) / first_image
        self.assertTrue(first_path.is_file())
        image_response = self.client.get(f"/uploads/{first_image}")
        self.assertEqual(image_response.mimetype, "image/jpeg")
        image_response.close()

        response = self.client.post(
            f"/admin/items/{item_id}/edit",
            data={
                "name": "Photo Dish",
                "price": "60",
                "category_id": str(category_id),
                "dietary_type": "veg",
                "is_available": "y",
                "image": (image_file((20, 40, 200)), "replacement.png"),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            item = db.session.get(FoodItem, item_id)
            second_image = item.image_filename
        self.assertNotEqual(first_image, second_image)
        self.assertFalse(first_path.exists())

        response = self.client.post(
            f"/admin/items/{item_id}/edit",
            data={
                "name": "Photo Dish",
                "price": "60",
                "category_id": str(category_id),
                "dietary_type": "veg",
                "is_available": "y",
                "remove_image": "y",
            },
        )
        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            item = db.session.get(FoodItem, item_id)
            self.assertIsNone(item.image_filename)
        self.assertFalse((Path(self.upload_dir.name) / second_image).exists())

    def test_admin_qr_endpoints_are_protected_and_downloadable(self):
        self.assertEqual(self.client.get("/admin/qr").status_code, 302)
        self._login()
        image = self.client.get("/admin/qr/image")
        download = self.client.get("/admin/qr/download")
        self.assertEqual(image.status_code, 200)
        self.assertEqual(image.mimetype, "image/png")
        self.assertEqual(download.status_code, 200)
        self.assertIn("attachment", download.headers["Content-Disposition"])


class DeploymentConfigTests(unittest.TestCase):
    def test_postgres_urls_are_normalized_for_sqlalchemy(self):
        from unittest.mock import patch

        with patch.dict("os.environ", {"DATABASE_URL": "postgres://user:pass@host/db"}, clear=False):
            self.assertEqual(
                _database_uri(),
                "postgresql+psycopg://user:pass@host/db",
            )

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


class CsrfTests(unittest.TestCase):
    def test_login_post_requires_csrf_token(self):
        class ProtectedConfig(TestConfig):
            WTF_CSRF_ENABLED = True

        app = create_app(ProtectedConfig)
        response = app.test_client().post(
            "/admin/login", data={"username": "manager", "password": "secret"}
        )
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
