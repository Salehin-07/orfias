"""Storefront pages filled from the database, using the static HTML as the design."""
import copy
from functools import lru_cache
from urllib.parse import unquote

from bs4 import BeautifulSoup
from django.conf import settings
from django.templatetags.static import static
from django.utils.text import slugify

from .models import Product
from .speed import tune

GRID_ITEM = "ul.products > li.product"


def soup(file):
    return BeautifulSoup((settings.FRONTEND_DIR / file).read_text(encoding="utf-8"), "html.parser")


def has_page(*parts):
    return (settings.FRONTEND_DIR.joinpath(*parts) / "index.html").is_file()


def slug_of(li):
    link = li.select_one('a[href*="product/"]')
    return unquote(link["href"].split("product/")[1].split("/")[0]) if link else ""


@lru_cache
def cards():
    """The shop page's own card for each product, so photos and markup stay as designed."""
    return {slug_of(li): li for li in soup("shop/index.html").select(GRID_ITEM)}


def render(doc):
    doc.body.append(doc.new_tag("script", src=static("shop.js")))
    return tune(str(doc))


def fill(el, content):
    if el:
        el.clear()
        el.append(content)


def fragment(markup):
    return BeautifulSoup(markup, "html.parser")


def price(p):
    def amount(n):
        return ('<span class="woocommerce-Price-amount amount"><bdi><span class="woocommerce-Price-currencySymbol">৳</span>'
                f"{n:,}</bdi></span>")
    now = amount(p.price) if p.price else '<span class="amount">Free</span>'
    old = f"<del>{amount(p.regular_price)}</del> " if p.regular_price else ""
    return fragment(old + (f"<ins>{now}</ins>" if old else now))


def badge(p):
    """Sale label, worked out from the prices."""
    if not p.price:
        return "Free"
    percent = (p.regular_price - p.price) * 100 // p.regular_price if p.regular_price else 0
    return f"-{percent}%" if percent > 0 else ""


def category_url(name):
    return f"/product-category/{slugify(name, allow_unicode=True)}/"


def card(p, up):
    """`up` leads from the target page back to the site root."""
    own = cards().get(p.slug)
    li = copy.copy(own or next(iter(cards().values())))
    stale = {"instock", "outofstock", "sale", "first", "last"} | ({"product_cat-shawl"} if not own else set())
    li["class"] = [c for c in li["class"] if c not in stale] + ["instock" if p.stock else "outofstock"] + (["sale"] if p.regular_price else [])
    for old in li.select(".product-out-of-stock, .onsale"):
        old.decompose()
    for el in li.find_all(True):  # the shop page's photo paths are one level deep
        for key in ("src", "srcset", "data-src", "data-srcset"):
            if el.get(key):
                el[key] = el[key].replace("../", up)
    url = f"/product/{p.slug}/"
    for a in li.select('a[href*="product/"]'):
        a["href"] = url
        for key in ("title", "aria-label"):
            if a.get(key):
                a[key] = p.name
    if p.upload or not own:  # uploaded photo replaces the designed ones
        images = li.select(".shoptimizer-plp-image-wrapper img")
        for img in images[1:]:
            img.decompose()
        for img in images[:1]:
            img["src"], img["alt"] = p.image, p.name
            for key in ("srcset", "sizes"):
                img.attrs.pop(key, None)
        for dots in li.select(".shoptimizer-plp-carousel--pagination"):
            dots.decompose()
    if label := badge(p):
        li.select_one("a").insert(0, fragment(f'<span class="onsale">{label}</span>'))
    if not p.stock:
        li.select_one("a").insert(0, fragment('<span class="product-out-of-stock"><em>Out of stock</em></span>'))
    link = li.select_one(".product__categories a")
    if link:
        link.string, link["href"] = p.category, category_url(p.category)
    fill(li.select_one(".woocommerce-loop-product__title a"), p.name)
    fill(li.select_one("span.price"), price(p))
    return li


def grid(ul, products, up):
    if ul:
        ul.clear()
        for p in products:
            ul.append(card(p, up))


def listing(file, products, title=None, up=None):
    doc = soup(file)
    if up is None:
        up = "../" * file.count("/")  # the page is served at the same depth as its file
    grid(doc.select_one("ul.products"), products, up)
    fill(doc.select_one(".woocommerce-result-count"), f"Showing all {len(products)} results")
    if title:
        fill(doc.select_one("h1"), title)
        fill(doc.title, f"{title} – অর্ফিয়াস")
    return render(doc)


def category(slug, active):
    """None when there is nothing to show for this category."""
    known = slug.isascii() and slug.replace("-", "").isalnum() and has_page("product-category", slug)
    found = [p for p in active if (p.regular_price if slug == "sale" else slugify(p.category, allow_unicode=True) == slug)]
    if known:
        return listing(f"product-category/{slug}/index.html", found)
    return listing("product-category/shawl/index.html", found, found[0].category) if found else None


def home(active):
    doc = soup("index.html")
    by_slug = {p.slug: p for p in active}  # already in dashboard order
    grids = doc.select("ul.products")
    for n, ul in enumerate(grids):
        keep = {slug_of(li) for li in ul.select(":scope > li.product")}
        if n == len(grids) - 1:  # the main grid also gets new products
            keep |= {s for s in by_slug if not has_page("product", s)}
        grid(ul, [p for s, p in by_slug.items() if s in keep], "")
    heading = '<h1 class="screen-reader-text">অর্ফিয়াস – Hand block print sarees and shawls</h1>'
    doc.select_one("main").insert(0, fragment(heading))
    return render(doc)


def product(p, active):
    own = has_page("product", p.slug)
    doc = soup(f"product/{p.slug if own else 'bari'}/index.html")
    summary = doc.select_one(".summary")
    fill(doc.title, f"{p.name} – অর্ফিয়াস")
    fill(summary.select_one("h1.product_title"), p.name)
    fill(summary.select_one("p.price"), price(p))
    # Prices frozen into the static page would go stale
    for el in doc.select('.prevnext_price, script[type="application/ld+json"], meta[property^="product:price"], .summary .onsale, .woocommerce-product-gallery .onsale'):
        el.decompose()
    if label := badge(p):
        summary.select_one("p.price").insert_before(fragment(f'<span class="onsale">{label}</span>'))
    stock, form = summary.select_one("p.stock"), summary.select_one("form.cart")
    if not stock:
        stock = doc.new_tag("p")
        summary.select_one("p.price").insert_after(stock)
    fill(stock, f"{p.stock} in stock" if p.stock else "Out of stock")
    stock["class"] = ["stock", "in-stock" if p.stock else "out-of-stock"]
    if not form:  # this page was designed while sold out: borrow the form
        form = soup("product/bari/index.html").select_one(".summary form.cart")
        stock.insert_after(form)
    if p.stock:
        form.select_one("input.qty")["max"] = str(p.stock)
        form.select_one("button[type=submit]")["value"] = str(p.pk)
    else:
        form.decompose()
        for el in doc.select(".dp-buy-extra"):
            el.decompose()
    if not own:  # remove the borrowed product's details
        for el in doc.select('meta[property^="og:"], meta[name^="twitter:"], meta[name="description"], script[type="application/ld+json"], link[rel="canonical"], .product_meta .sku_wrapper'):
            el.decompose()
        fill(summary.select_one(".woocommerce-product-details__short-description"), "")
    if p.upload or not own:
        box = doc.new_tag("div", attrs={"class": "woocommerce-product-gallery__image", "data-thumb": p.image})
        link = doc.new_tag("a", href=p.image)
        link.append(doc.new_tag("img", attrs={"class": "wp-post-image", "src": p.image, "alt": p.name, "data-src": p.image,
                                              "data-large_image": p.image, "data-large_image_width": "1200",
                                              "data-large_image_height": "1600", "width": "800", "height": "1067"}))
        box.append(link)
        fill(doc.select_one(".woocommerce-product-gallery__wrapper"), box)
    url = category_url(p.category)
    link = doc.select_one(".product_meta .posted_in a")
    if link:
        link.string, link["href"] = p.category, url
    crumbs = doc.select_one(".woocommerce-breadcrumb")
    if crumbs:
        link = crumbs.select("a")[-1]
        link.string, link["href"] = p.category, url
        list(crumbs.strings)[-1].replace_with(p.name)
    grid(doc.select_one("section.related ul.products"),
         [r for r in active if r.category == p.category and r.pk != p.pk][:3], "../../")
    return render(doc)


@lru_cache(maxsize=128)
def cached(parts, version):
    """Rebuilt whenever any product changes; `version` keeps every server worker in step."""
    active = list(Product.objects.filter(active=True))
    if not parts:
        return home(active)
    if parts == ("shop",):
        return listing("shop/index.html", active)
    if len(parts) == 2 and parts[0] == "product-category":
        return category(parts[1], active)
    if len(parts) == 2 and parts[0] == "product":
        p = next((p for p in active if p.slug == parts[1]), None)
        return product(p, active) if p else None
    return None


def page(path):
    parts = tuple(p for p in path.split("/") if p and p != "index.html")
    is_store = not parts or parts == ("shop",) or (len(parts) == 2 and parts[0] in ("product", "product-category"))
    if not is_store:
        return False  # not a database page
    return cached(parts, hash(tuple(Product.objects.values_list())))


def search(q, products):
    return listing("shop/index.html", list(products), f"Search results for “{q}”", up="")
