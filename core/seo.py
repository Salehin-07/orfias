"""Search and share-preview tags for every page, plus robots.txt and the sitemap.

Chat apps and search engines need absolute addresses, so tags are made per request.
"""
import html
import json
import re
from urllib.parse import quote, unquote, urljoin

from django.conf import settings
from django.http import HttpResponse, HttpResponsePermanentRedirect
from django.templatetags.static import static
from django.utils.text import slugify

from .models import Product, SiteSettings

NAME = "অর্ফিয়াস"
DESCRIPTION = ("অর্ফিয়াস (Orfias): hand block print sarees and shawls from Bangladesh. "
               "Natural colours, cash on delivery and delivery all over the country.")
# path: (title, description)
PAGES = {
    "/": (f"{NAME} (Orfias) – Hand block print sarees and shawls", DESCRIPTION),
    "/shop/": (f"Shop – {NAME}", "Browse all hand block print sarees and shawls from অর্ফিয়াস, with prices in taka and cash on delivery."),
    "/about-us/": (f"About us – {NAME}", "অর্ফিয়াস is a Dhaka-based online brand of hand block printed products made by skilled artisans."),
    "/contact/": (f"Contact – {NAME}", "Contact অর্ফিয়াস about products, orders and delivery in Bangladesh."),
    "/delivery-policy/": (f"Delivery policy – {NAME}", "Delivery areas, times and charges for অর্ফিয়াস orders inside and outside Dhaka."),
    "/return-policy/": (f"Return policy – {NAME}", "How to return or exchange a product bought from অর্ফিয়াস."),
    "/refund-policy/": (f"Refund policy – {NAME}", "When and how অর্ফিয়াস refunds a payment."),
    "/privacy-policy/": (f"Privacy policy – {NAME}", "What information অর্ফিয়াস collects, why, and the choices you have."),
    "/terms-and-conditions/": (f"Terms and conditions – {NAME}", "The terms that apply when you order from অর্ফিয়াস."),
}
PRIVATE = ("/cart", "/checkout", "/order-complete", "/dashboard", "/sslcommerzipn")
ICONS = (("icon", "favicon-48.png", "48x48"), ("icon", "favicon-192.png", "192x192"), ("apple-touch-icon", "favicon-180.png", "180x180"))


def base(request):
    return settings.SITE_URL or request.build_absolute_uri("/").rstrip("/")


def text(markup):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", markup)).split())


def specs(page):
    """"Color: White, Fabric: ..." from a designed product page."""
    pairs = re.findall(r'class="dp-spec-l">(.*?)</span>\s*<span class="dp-spec-v">(.*?)</span>', page, re.S)
    return ", ".join(f"{text(k)}: {text(v)}" for k, v in pairs)


def product_for(path):
    match = re.fullmatch(r"/product/([^/]+)/", path)
    return match and Product.objects.filter(slug=match[1], active=True).first()


def head(request, page):
    path, root, q = request.path, base(request), request.GET.get("s")
    url = root + quote(path)
    found = re.search(r"<title>(.*?)</title>", page, re.S)
    title, description = PAGES.get(path, (text(found[1]) if found else NAME, DESCRIPTION))
    image, size, alt = urljoin(root, static("seo/share.jpg")), (1200, 630), NAME
    kind, data, extra = "website", [], []
    product = product_for(path)
    if product:
        price = f"৳{product.price:,}" if product.price else "Free"
        details = specs(page)
        title = f"{product.name} – {price} | {NAME}"
        description = f"{product.name}, {price}. " + (f"{details}. " if details else "") + "Cash on delivery in Bangladesh."
        kind = "product"
        if product.image:
            image, size, alt = urljoin(root, quote(unquote(product.image))), None, product.name
        stock = "InStock" if product.stock else "OutOfStock"
        extra = [("product:price:amount", product.price), ("product:price:currency", "BDT")]
        data.append({"@type": "Product", "name": product.name, "image": image, "description": description,
                     "sku": product.slug, "brand": {"@type": "Brand", "name": NAME},
                     "offers": {"@type": "Offer", "url": url, "price": product.price, "priceCurrency": "BDT",
                                "availability": f"https://schema.org/{stock}"}})
        crumbs = [("Home", root + "/")]
        if product.category:
            crumbs.append((product.category, f"{root}/product-category/{quote(slugify(product.category, allow_unicode=True))}/"))
        crumbs.append((product.name, url))
        data.append({"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": n, "name": name, "item": item} for n, (name, item) in enumerate(crumbs, 1)]})
    elif match := re.fullmatch(r"/product-category/([^/]+)/", path):
        label = match[1].replace("-", " ").title()
        title = f"{label} – {NAME}"
        description = f"{label} from {NAME}: hand block print pieces with cash on delivery all over Bangladesh."
    if path == "/":
        site = SiteSettings.load()
        data.append({"@type": "OnlineStore", "@id": root + "/#store", "name": NAME, "alternateName": "Orfias",
                     "url": root + "/", "logo": urljoin(root, static("seo/favicon-512.png")),
                     "telephone": "+8801745037223",
                     "sameAs": [link for link in (site.facebook, site.instagram) if link]})
        data.append({"@type": "WebSite", "name": NAME, "alternateName": "Orfias", "url": root + "/"})

    hidden = q is not None or path.startswith(PRIVATE)
    tags = [("name", "description", description),
            ("name", "robots", "noindex, follow" if hidden else "index, follow, max-image-preview:large"),
            ("property", "og:site_name", NAME), ("property", "og:type", kind), ("property", "og:title", title),
            ("property", "og:description", description), ("property", "og:url", url), ("property", "og:image", image),
            ("property", "og:image:alt", alt), ("property", "og:locale", "en_US"),
            ("name", "twitter:card", "summary_large_image"), ("name", "twitter:title", title),
            ("name", "twitter:description", description), ("name", "twitter:image", image)]
    if size:
        tags += [("property", "og:image:width", size[0]), ("property", "og:image:height", size[1])]
    tags += [("property", key, value) for key, value in extra]
    out = [f'<meta {attr}="{key}" content="{html.escape(str(value))}">' for attr, key, value in tags]
    if not hidden:
        out.append(f'<link rel="canonical" href="{html.escape(url)}">')
        if data:
            graph = json.dumps({"@context": "https://schema.org", "@graph": data}, ensure_ascii=False).replace("<", "\\u003c")
            out.append(f'<script type="application/ld+json">{graph}</script>')
    out += [f'<link rel="{rel}" href="{static("seo/" + file)}" sizes="{sizes}">' for rel, file, sizes in ICONS]
    return title, "\n".join(out) + "\n"


class Seo:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path
        if request.method in ("GET", "HEAD") and path.endswith("/index.html"):  # one address per page
            query = request.META.get("QUERY_STRING")
            target = "/" + path[: -len("index.html")].lstrip("/")
            return HttpResponsePermanentRedirect(quote(target) + (f"?{query}" if query else ""))
        response = self.get_response(request)
        if (response.streaming or response.status_code != 200 or path.startswith("/admin/")
                or not response.get("Content-Type", "").startswith("text/html")):
            return response
        page = response.content.decode()
        title, tags = head(request, page)
        page = re.sub(r"<title>.*?</title>", lambda m: f"<title>{html.escape(title)}</title>", page, count=1, flags=re.S)
        response.content = page.replace("</head>", tags + "</head>", 1)
        return response


def robots(request):
    lines = ["User-agent: *", "Disallow: /admin/", "Disallow: /dashboard/", "Disallow: /api/",
             f"Sitemap: {base(request)}/sitemap.xml"]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain")


def sitemap(request):
    products = list(Product.objects.filter(active=True))
    paths = [p for p in PAGES if (settings.FRONTEND_DIR / p.strip("/") / "index.html").is_file()]
    categories = {slugify(p.category, allow_unicode=True) for p in products if p.category}
    categories |= {"sale"} if any(p.regular_price for p in products) else set()
    paths += [f"/product-category/{c}/" for c in sorted(categories)]
    paths += [f"/product/{p.slug}/" for p in products]
    urls = "".join(f"<url><loc>{html.escape(base(request) + quote(p))}</loc></url>" for p in paths)
    return HttpResponse(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>',
                        content_type="application/xml")
