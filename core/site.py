"""Dashboard settings applied to every page: colours, announcement bar, delivery prices, social links."""
import re

from django.utils.html import escape

from .models import SiteSettings

# Other shades of a colour that the design uses, with how much darker or lighter each is
SHADES = {
    "primary": {"#6c1622": .8},
    "secondary": {"#d78f36": .93, "#dc9814": .9, "#ee9e13": 1},
    "accent": {"#c1913f": 1.12},
    "banner": {"#482e17": .68},
}
MAPPED = ("primary", "secondary", "accent", "link", "badge", "banner")
# Colours too common in the design to swap by value, so they are set by selector
RULES = {
    "page_bg": "body,.site,.site-header,.header-4-container{{background-color:{}!important}}",
    "text": "body,body p,.entry-content{{color:{}}}",
    "button_text": ".button,.button:hover,button[type=submit],input[type=submit],.of .of-btn,ul.products li.product .button{{color:{}!important}}",
    "menu_text": ".main-navigation ul.menu>li>a,.main-navigation ul.menu>li>a span{{color:{}!important}}",
    "announcement_bg": ".header-widget-region{{background-color:{}!important}}",
    "announcement_fg": ".header-widget-region,.header-widget-region p,.header-widget-region a,.header-widget-region strong{{color:{}!important}}",
    "footer_bg": "footer.site-footer,footer.copyright,.dp-cf{{background:{}!important}}",
    "topbar_bg": ".col-full.topbar-wrapper{{background-color:{}!important}}",
    "topbar_text": ".top-bar,.top-bar a,.top-bar p{{color:{}!important}}",
    "footer_text": "footer.site-footer,footer.site-footer a:not(.button),footer.site-footer .widget-title,footer.copyright,footer.copyright a,.dp-cf,.dp-cf a,.dp-cf h4{{color:{}!important}}",
}


def default(name):
    return SiteSettings._meta.get_field(name).default


def rgb(colour):
    return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))


def shade(colour, factor):
    return "#" + "".join(f"{min(255, round(c * factor)):02x}" for c in rgb(colour))


def swaps(site):
    """{design colour: chosen colour} for the colours that were changed."""
    table = {}
    for name in MAPPED:
        old, new = default(name), getattr(site, name).lower()
        if new != old:
            table[old] = new
            table.update({o: shade(new, f) for o, f in SHADES.get(name, {}).items()})
    return table


def recolour(text, site):
    table = swaps(site)
    if not table:
        return text
    channels = {rgb(old): rgb(new) for old, new in table.items()}
    # value="..." is skipped so the dashboard's colour pickers keep what was saved
    text = re.sub(r'(?<!value=")#[0-9a-fA-F]{6}\b', lambda m: table.get(m[0].lower(), m[0]), text)

    def triplet(m):
        new = channels.get((int(m[2]), int(m[3]), int(m[4])))
        return f"{m[1]}{new[0]},{new[1]},{new[2]}" if new else m[0]

    return re.sub(r"(rgba?\(\s*)(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", triplet, text)


def version(site):
    return "".join(getattr(site, n)[1:] for n in MAPPED) if swaps(site) else ""


def styles(site):
    css = [":root{--of-primary:%s;--of-secondary:%s}" % (site.primary, site.secondary)]
    css += [rule.format(getattr(site, n)) for n, rule in RULES.items() if getattr(site, n).lower() != default(n)]
    if not site.announcement_on:
        css.append(".header-widget-region{display:none!important}")
    return f'<style id="of-theme">{"".join(css)}</style>'


def social(html, site):
    """Fill the social placeholders in the design; a link with no address set is removed."""
    page = re.match(r"https?://(?:www\.)?facebook\.com/([\w.]+)/?$", site.facebook)
    links = {"facebook": site.facebook, "instagram": site.instagram,
             "messenger": f"https://m.me/{page[1]}" if page else site.facebook}
    for name, url in links.items():
        mark = f'href="#of-{name}"'
        if url:
            html = html.replace(mark, f'href="{escape(url)}"')
        else:
            html = re.sub(rf'(?:<li>\s*)?<a\b[^>]*{mark}[^>]*>.*?</a>(?:\s*</li>)?', "", html, flags=re.S)
    return html


def apply(html, site):
    html = recolour(html, site)
    if swaps(site):  # a new address for each palette, so browsers drop the cached stylesheets
        html = re.sub(r'(href="[^"?]+\.css)(\?[^"]*)?"', lambda m: f'{m[1]}?theme={version(site)}"', html)
    text = escape(site.announcement_text)
    if site.announcement_link:
        text = f'<a href="{escape(site.announcement_link)}">{text}</a>'
    for block, content in ((r'class="header-widget-region".*?<div class="textwidget">', f"<strong>{text}</strong>"),
                           (r'class="top-bar-left\s+widget_text">\s*<div class="textwidget">', escape(site.tagline))):
        html = re.sub(rf"({block}).*?(</div>)", lambda m: f"{m[1]}<p>{content}</p>{m[2]}", html, count=1, flags=re.S)
    html = social(html, site)
    charges = {default("delivery_inside"): site.delivery_inside, default("delivery_outside"): site.delivery_outside}
    html = re.sub(r'(class="dp-price"[^>]*>\s*৳)(\d+)', lambda m: f"{m[1]}{charges.get(int(m[2]), m[2])}", html)
    return html.replace("</head>", styles(site) + "</head>", 1)


class Customise:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if (not response.streaming and response.get("Content-Type", "").startswith("text/html")
                and not request.path.startswith("/admin/")):
            response.content = apply(response.content.decode(), SiteSettings.load())
            if response.has_header("Content-Length"):
                response["Content-Length"] = str(len(response.content))
        return response
