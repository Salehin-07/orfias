"""Our own content inside the storefront's header (and footer)."""
import re
from bs4 import BeautifulSoup
from django.conf import settings
from django.templatetags.static import static


def theme():
    raw = (settings.FRONTEND_DIR / "privacy-policy/index.html").read_text(encoding="utf-8")
    return BeautifulSoup(re.sub(r"""(?<=["' ,(])(\.\./)+""", "/", raw), "html.parser")  # works at any URL depth


def fill(el, content):
    if el:
        el.clear()
        el.append(content)


def finish(doc, title, body, script):
    fill(doc.title, f"{title} – অর্ফিয়াস")
    fill(doc.select_one("main"), BeautifulSoup(body, "html.parser"))
    doc.head.append(doc.new_tag("link", rel="stylesheet", href=static("shop.css")))
    doc.body.append(script)
    return str(doc)


def shell(title, body):
    doc = theme()
    fill(doc.select_one("h1.entry-title"), title)
    crumbs = doc.select_one(".woocommerce-breadcrumb")
    if crumbs:
        list(crumbs.strings)[-1].replace_with(title)
    return finish(doc, title, body, doc.new_tag("script", src=static("shop.js")))


def panel(title, body, current, token):
    """Dashboard: the storefront header with dashboard links as its menu."""
    doc = theme()
    for el in doc.select(".site-search, .search-trigger, .site-header-cart, .header-widget-region, .topbar-wrapper, footer, .archive-header, header.entry-header"):
        el.decompose()
    for img in doc.select("#masthead img"):
        img.attrs.pop("srcset", None)
    links = [("", "/", "View shop")]
    if current != "login":
        links = [("dashboard", "/dashboard/", "Overview"), ("orders", "/dashboard/orders/", "Orders"),
                 ("products", "/dashboard/products/", "Products"), ("arrange", "/dashboard/products/arrange/", "Arrange"),
                 ("coupons", "/dashboard/coupons/", "Coupons"), ("settings", "/dashboard/settings/", "Settings"),
                 *links, ("logout", "#of-logout", "Log out")]
        body += f'<form id="of-logout" method="post" action="/dashboard/logout/" hidden><input type="hidden" name="csrfmiddlewaretoken" value="{token}"></form>'
    items = "".join(f'<li class="menu-item{" current-menu-item" if key == current else ""}"><a class="cg-menu-link main-menu-link" href="{url}"><span>{text}</span></a></li>'
                    for key, url, text in links)
    for menu in doc.select("#menu-primary-menu"):
        fill(menu, BeautifulSoup(items, "html.parser"))
    script = doc.new_tag("script")
    script.string = 'addEventListener("click",e=>{if(e.target.closest(\'a[href="#of-logout"]\')){e.preventDefault();document.getElementById("of-logout").submit()}},true)'
    return finish(doc, title, body, script)
