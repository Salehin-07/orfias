# Storefront (static design)

Plain HTML, CSS and JS pages that Django fills from the database.

- Pages are `*/index.html`; assets are local under `wp-content/`, `wp-includes/` and `assets/external/`.
- Serve them through Django, not a plain file server: cart, search, social links and all SEO tags are added there.
- Do not add `<meta>` SEO tags, canonical links, icons or JSON-LD to these files. `core/seo.py` creates them for every page.
- Social links are the placeholders `#of-facebook`, `#of-instagram` and `#of-messenger`. They are filled from
  Dashboard → Settings, and hidden while the setting is empty.
