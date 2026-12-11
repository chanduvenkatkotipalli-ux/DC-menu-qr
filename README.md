# DC Foods Digital Menu

A mobile-first public restaurant menu and a private Flask admin dashboard. Menu data is stored in SQLAlchemy models, with SQLite as the local default and `DATABASE_URL` available for another SQLAlchemy-supported database such as MySQL.

## What is included

- Customer menu with category navigation, search, prices in INR and availability badges.
- Private admin login, overview, menu item/category management, search and availability controls.
- CSRF-protected admin forms and POST-only actions; Werkzeug password hashing and Flask-Login sessions.
- Image upload, replacement and removal. Uploads are verified with Pillow, normalized to JPEG, and limited to 5 MB.
- Distinct per-item image placeholders until restaurant photos are uploaded.
- A stable public menu URL encoded into an admin-viewable/downloadable QR code.
- Idempotent menu seeding: rerunning the seed command adds missing seed rows without resetting existing edits.

## Project layout

```text
backend/
  __init__.py        Flask app factory and CLI commands
  config.py          Environment-based configuration
  extensions.py      SQLAlchemy, CSRF, login manager
  forms.py           Validated Flask-WTF forms
  models.py          Admin, Category and FoodItem models
  seed_data.py       Extracted DC Foods menu and seed helper
  utils.py           Image validation and processing
  routes/
    admin.py         Authenticated admin endpoints
    public.py        Read-only customer menu and image endpoints
  instance/          Created at runtime: SQLite database and uploads
frontend/
  templates/         Customer and admin Jinja templates
  static/            CSS, JavaScript and restaurant mark
run.py               Local entry point
requirements.txt
.env.example
```

## Run locally (Windows PowerShell)

1. Install Python 3.10 or later.
2. From the project root, create and activate a virtual environment:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

3. Create `.env` from the example and set a fresh secret key:

   ```powershell
   Copy-Item .env.example .env
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

   Paste the generated value into `SECRET_KEY`. Do not use the example value in production.

4. Create the tables, seed the menu and create an administrator:

   ```powershell
   flask --app run.py init-db
   flask --app run.py seed-menu
   flask --app run.py create-admin
   ```

   `create-admin` securely prompts for a username and password (minimum 12 characters). No default admin account or password is shipped.

5. Start the server:

   ```powershell
   python run.py
   ```

   Visit `http://127.0.0.1:5000/` for the public menu and `http://127.0.0.1:5000/admin/login` to sign in.

## QR code and deployment

Set `PUBLIC_MENU_URL` in `.env` to the permanent HTTPS URL customers will open, for example `https://menu.example.com/`. The QR code encodes that exact URL and does not change when menu content changes. For local development, the admin QR screen uses the current host URL; a localhost QR is not usable by customers on other devices.

When deployed behind HTTPS, configure `COOKIE_SECURE=true`, use a long random `SECRET_KEY`, and set the database connection string in `DATABASE_URL`. Set `UPLOAD_FOLDER` to durable storage if the deployment platform has an ephemeral filesystem. Back up the database and uploaded images together.

## Menu data and edits

The initial menu seed contains 133 food/drink rows. It follows the verified photo transcription and accepted spelling corrections; two Biryani half/full sizes are represented as separate selectable menu entries. Pizza extras are recorded as the Pizzas category note. `seed-menu` only inserts missing seed keys and leaves administrator changes intact.

The default SQLite database is `backend/instance/dcfoods.sqlite3`. To use MySQL, install the chosen SQLAlchemy MySQL driver (for example `pymysql`) and set `DATABASE_URL` to a SQLAlchemy URL such as `mysql+pymysql://user:password@host/database`. Schema migration tooling is not configured in this initial version; use Alembic/Flask-Migrate before applying future production schema changes.

Images are uploaded from the admin item editor. An item without a photo gets its own generated branded placeholder. Customers only receive read-only routes; every admin mutation requires a signed-in admin and a valid CSRF token.

## Validation

Run the application checks with:

```powershell
python -m compileall backend run.py
python -m unittest discover -s tests -v
flask --app run.py check-menu-seed
```
