# অর্ফিয়াস (orfias)

Django shop with cash on delivery, a staff dashboard and optional image storage in a GitHub repo.

## Local development
    cp .env.example .env        # keep DEBUG=1; delete the GitHub lines to store uploads locally
    uv sync
    uv run --env-file .env manage.py migrate
    uv run --env-file .env manage.py bootstrap
    uv run --env-file .env manage.py runserver

Tests: `DEBUG=1 uv run manage.py test core`

## Deploy on Render
1. Dashboard → **New → Blueprint** → pick this repo. `render.yaml` creates the web service and Postgres.
2. Enter `ADMIN_USERNAME`, a strong `ADMIN_PASSWORD`, and the storage variables below.
3. Open `/dashboard/`. For a custom domain, add it to `ALLOWED_HOSTS` and `https://domain` to `CSRF_TRUSTED_ORIGINS`.

Free Render Postgres expires, so use a paid plan (or another `DATABASE_URL`) for real orders.

## GitHub image storage
| Variable | Value |
|---|---|
| `GITHUB_STORAGE_REPO` | `owner/name` |
| `GITHUB_STORAGE_TOKEN` | fine-grained token, that repo only, **Contents: Read and write** |
| `GITHUB_STORAGE_BRANCH` | existing branch, default `main` |

- Create a **separate** repo with at least one commit (a README is enough). Don't use this code repo: each upload is a commit and would trigger a redeploy.
- Public and private repos both work; images are served through `/media/`.
- Without these variables uploads go to local disk, which Render wipes on each deploy.

## Static storefront (optional)
Put the exported static site in `frontend/` (or set `FRONTEND_DIR`). Without it, `/` and `/shop/` show a plain product grid and the seeded products' `/wp-content/...` images will not load.

## Notes
- Delivery: ৳80 inside Dhaka, ৳150 outside (`DELIVERY_CHARGES`; also update labels in `core/models.py` and `checkout.html`).
- Cancelling an order returns its stock and is final.
