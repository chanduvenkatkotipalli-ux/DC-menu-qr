# DC Foods Digital Menu

A mobile-first public restaurant menu and a private Flask admin dashboard. Menu data is stored in SQLAlchemy models, with SQLite as the local default and `DATABASE_URL` available for another SQLAlchemy-supported database such as MySQL.

## What is included

- Customer menu with category navigation, search, prices in INR and availability badges.
- Private admin login, overview, menu item/category management, search and availability controls.
- CSRF-protected admin forms and POST-only actions; Werkzeug password hashing and Flask-Login sessions.
- Image upload, replacement and removal. Uploads are verified with Pillow, normalized to JPEG, and limited to 5 MB.
- Reviewed, attributed Wikimedia Commons food photos where a suitable match is available; unmatched items use distinct branded placeholders.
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

   To rotate an existing administrator password, run `flask --app run.py reset-admin-password`. The command prompts for the username and accepts the new password without echoing it.

5. Start the server:

   ```powershell
   python run.py
   ```

   Visit `http://127.0.0.1:5000/` for the public menu and `http://127.0.0.1:5000/admin/login` to sign in.

## QR code and deployment

Set `PUBLIC_MENU_URL` in `.env` to the permanent HTTPS URL customers will open, for example `https://menu.example.com/`. The QR code encodes that exact URL and does not change when menu content changes. For local development, the admin QR screen uses the current host URL; a localhost QR is not usable by customers on other devices. On Vercel, `PUBLIC_MENU_URL` may be omitted and the configured `VERCEL_URL` is used as a fallback.

When deployed behind HTTPS, configure `COOKIE_SECURE=true`, use a long random `SECRET_KEY`, and set the database connection string in `DATABASE_URL`. If no database service is configured, Vercel uses temporary SQLite under `/tmp`; the public menu and seed data work, but admin edits and uploaded images may disappear after cold starts or deployments. For a production menu that must preserve edits, set `DATABASE_URL` to a PostgreSQL URL (Neon, Supabase, or a similar provider), or to another SQLAlchemy-supported database. Set `UPLOAD_FOLDER` to durable storage if the deployment platform has an ephemeral filesystem. Back up the database and uploaded images together.

### Connect a Supabase database

1. In the Supabase project dashboard, open **Connect** and copy a PostgreSQL connection URI. Use the supplied pooler URI if your network or deployment platform cannot connect directly. This app needs the **database connection URI**, not a Supabase anon key or service-role key.
2. Put the URI in the root `.env` file as `DATABASE_URL=...` (replace the empty value in `.env.example` when creating `.env`). Keep `.env` private; it is ignored by Git. The URI should include `sslmode=require` if Supabase's connection details specify it.
   The default PostgreSQL driver is `psycopg`. If it is unavailable in a local environment, set `POSTGRES_DRIVER=pg8000`. Keep SSL certificate verification enabled; only set `POSTGRES_SSL_VERIFY=false` for local development behind a TLS-inspecting proxy, never in deployment.
3. From the project root, initialize the Supabase tables and create your admin account:

   ```powershell
   flask --app run.py init-db
   flask --app run.py seed-menu
   flask --app run.py create-admin
   ```

   The last command securely prompts for an admin username and password. It writes the account to the database selected by `DATABASE_URL`; no admin credentials need to be added to source code. For Vercel, set the same `DATABASE_URL` and a persistent `SECRET_KEY` in the project's environment variables, then run `create-admin` locally with that same database URL before signing in.

## Menu data and edits

The initial menu seed contains 133 food/drink rows. It follows the verified photo transcription and accepted spelling corrections; two Biryani half/full sizes are represented as separate selectable menu entries. Pizza extras are recorded as the Pizzas category note. `seed-menu` only inserts missing seed keys and leaves administrator changes intact.

The default SQLite database is `backend/instance/dcfoods.sqlite3`. To use MySQL, install the chosen SQLAlchemy MySQL driver (for example `pymysql`) and set `DATABASE_URL` to a SQLAlchemy URL such as `mysql+pymysql://user:password@host/database`. Schema migration tooling is not configured in this initial version; use Alembic/Flask-Migrate before applying future production schema changes.

Some seeded menu items use reviewed illustrative food photos from Wikimedia Commons; the public photo-credits page lists each source and license. Items without a verified match use a generated branded placeholder. Images uploaded in the admin item editor override either default. Customers only receive read-only routes; every admin mutation requires a signed-in admin and a valid CSRF token.

## Validation

Run the application checks with:

```powershell
python -m compileall backend run.py
python -m unittest discover -s tests -v
flask --app run.py check-menu-seed
```
