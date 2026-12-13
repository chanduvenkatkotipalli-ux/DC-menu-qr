# DC Foods Digital Menu

A mobile-first, read-only restaurant menu. Customers can browse dishes by category, search the menu, view prices and availability, and open a public QR page to download the menu code. There is no admin login or menu-editing interface.

## Features

- Category navigation and search across the menu.
- Menu items, prices in INR, dietary labels, and availability.
- Restaurant-provided and reviewed, attributed Wikimedia Commons food photos where a suitable match is available; unmatched items use generated food-themed placeholders.
- Public QR page at `/qr`, with a downloadable PNG that points to the menu.
- SQLAlchemy-backed menu data, seeded from the included 133-item menu.

The app no longer exposes admin routes or uses administrator accounts. Existing database records are left untouched; no admin table or records are automatically deleted. Uploaded-image overrides are ignored so only the reviewed menu photos or placeholders are displayed.

## Project layout

```text
backend/
  __init__.py        Flask app factory and menu CLI commands
  config.py          Environment-based database and URL configuration
  extensions.py      SQLAlchemy
  models.py          Category and FoodItem models
  seed_data.py       DC Foods menu and seed helper
  routes/public.py   Read-only menu, photo credits, and QR endpoints
  instance/          Created at runtime for the local SQLite database
frontend/
  templates/         Public menu, QR, and photo credits pages
  static/            CSS, JavaScript, and restaurant imagery
run.py               Local entry point
requirements.txt
```

## Run locally (Windows PowerShell)

1. Install Python 3.10 or later.
2. From the project root, create and activate a virtual environment:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

3. Optionally create `.env` from the example and set `PUBLIC_MENU_URL` to the permanent HTTPS address customers should scan:

   ```powershell
   Copy-Item .env.example .env
   ```

   `DATABASE_URL` is optional. Without it, the app uses local SQLite. The app creates its tables and seeds missing menu rows when it starts.

4. Start the server:

   ```powershell
   python run.py
   ```

   Open `http://127.0.0.1:5000/` for the menu or `http://127.0.0.1:5000/qr` for the QR page.

## QR code and deployment

Set `PUBLIC_MENU_URL` to the permanent public menu URL before downloading and printing the QR code. If it is unset, the app uses the current request URL, or `VERCEL_URL` on Vercel; a local development URL will not work for customers.

The app uses `DATABASE_URL` locally when configured and otherwise uses SQLite. A local SQLite database persists in `backend/instance`. On Vercel, `DATABASE_URL` is intentionally ignored and the app uses the included seed menu in temporary SQLite under `/tmp`; it is restored on cold starts. Custom menu edits stored only in Supabase will not appear in this seed-only deployment. The Supabase database and its records are not changed or deleted.

## Menu and photos

The included seed contains 133 food and drink items. It inserts missing seed rows without replacing existing menu values. Restaurant-provided and reviewed Wikimedia Commons photos are mapped to matching items; the public photo-credits page identifies their sources and any known licenses. Items without a matching photo use generated placeholders.

## Validation

Run the application checks with:

```powershell
python -m compileall backend run.py
python -m unittest discover -s tests -v
flask --app run.py check-menu-seed
```
