# অর্ফিয়াস (orfias)

Django shop with cash on delivery, a staff dashboard and optional image storage in a GitHub repo.

Needs Python 3.15 (uv installs it) and uv.

## Local development
    cp .env.example .env        # keep DEBUG=1; delete the GitHub lines to store uploads locally
    uv sync
    uv run --env-file .env manage.py migrate
    uv run --env-file .env manage.py bootstrap
    uv run --env-file .env manage.py runserver

Tests: `DEBUG=1 uv run manage.py test core`

## Deploy on Render
**Recommended: Blueprint.** It creates the web service and Postgres from `render.yaml`.

1. Dashboard → **New → Blueprint** → pick this repo.
2. Enter `ADMIN_USERNAME`, a strong `ADMIN_PASSWORD`, and the storage variables below.
3. Open `/dashboard/`. For a custom domain, add it to `ALLOWED_HOSTS` and `https://domain` to `CSRF_TRUSTED_ORIGINS`.

**Or: New → Web Service.** Render detects the `Dockerfile` but ignores `render.yaml`,
so create a Postgres database yourself and set `DATABASE_URL`, `SECRET_KEY`
(a long random string), `ADMIN_USERNAME` and `ADMIN_PASSWORD`.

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

## Shop flow and dashboard
- `/cart/` → `/checkout/` → `/order-complete/`, inside the storefront header and footer (`core/pages.py`, `core/static/shop.css`). Email is optional; no mail is sent.
- Home, shop, category, search and product pages are built from the database (`core/storefront.py`) on the static design, so additions and edits show there. A new category gets `/product-category/<name>/`, but no menu link. Home keeps the designed featured picks.
- Dashboard → **Arrange** sets the order of the product grids.
- Staff: `manage.py createsuperuser` for the owner. For employees, `/admin/` → Users → Add, then tick **Staff status** (not Superuser).

## Dashboard settings, discounts and coupons
- **Settings**: announcement bar (text, link, on/off), the top line beside the social icons, delivery charges, free-delivery threshold, Facebook and Instagram links, and theme colours, with a button to restore the original colours. Applied to every page by `core/site.py`.
- **Discounts**: edit a product and pick *Percent off*, *Taka off* or *Make it free*. Enter the normal price; the sale price is worked out. Delivery is still charged on free products unless it is waived.
- **Coupons**: percent off, taka off or free delivery, with optional minimum order, use limit and last day. Customers apply the code at checkout.
- Every staff account can change settings and coupons.
- The written policy pages are static text. If delivery charges change, edit them in `frontend/` too.

## Speed
- The Docker build (`optimize_images.py`) caps storefront photos at 1600px and adds WebP copies. Originals in the repo are untouched, so local development serves them as they are.
- Text responses are gzipped, images below the fold load lazily (`core/speed.py`), and dashboard uploads are resized.

## SEO and share previews
`core/seo.py` gives every page its title, description, canonical link, Open Graph/Twitter tags and icons,
adds product and store structured data, and serves `/robots.txt` and `/sitemap.xml`.
Cart, checkout, dashboard and search pages are marked `noindex`.

- Set `SITE_URL` (for example `https://example.com`) to your public address. Without it the address of each request is used.
- The share image and icons are in `core/static/seo/`.
- After deploying, add the site to Google Search Console and submit `/sitemap.xml`.
- Messenger and Instagram remember old previews. Refresh a link with Meta's Sharing Debugger.

## Social links
Enter the Facebook and Instagram addresses in Dashboard → **Settings**. Until then their icons and Messenger buttons are hidden.

## Static storefront
The site's pages and assets live in `frontend/` (override with `FRONTEND_DIR`). Django serves them and adds the cart script.

## Notes
- Cancelling an order returns its stock and is final. It also gives back the coupon use.
