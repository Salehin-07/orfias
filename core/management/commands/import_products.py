import html, re
from urllib.parse import unquote
from django.conf import settings
from django.core.management.base import BaseCommand
from core.models import Product


def amounts(block):
    return [int(float(a.replace(",", ""))) for a in re.findall(r"</span>\s*([\d,.]+)\s*</bdi>", block)]


class Command(BaseCommand):
    help = "Create products from the static pages. Existing products are left alone."

    def handle(self, *args, **options):
        made = 0
        for file in sorted(settings.FRONTEND_DIR.glob("product/*/index.html")):
            s = file.read_text(encoding="utf-8")
            title = re.search(r'<h1 class="product_title[^>]*>(.*?)</h1>', s, re.S)
            price = re.search(r'<p class="price">(.*?)</p>', s, re.S)
            if not title or not price or not amounts(price[1]):
                self.stderr.write(f"Skipped {file.parent.name}")
                continue
            values = amounts(price[1])
            stock = re.search(r'<p class="stock in-stock">\D*(\d+)', s)
            cat = re.search(r'class="posted_in">[^<]*<a[^>]*>(.*?)</a>', s)
            img = re.search(r'woocommerce-product-gallery__image.*?<img[^>]*?src="([^"]+)"', s, re.S)
            _, new = Product.objects.get_or_create(slug=file.parent.name, defaults={
                "name": html.unescape(title[1]).strip(), "price": values[-1],
                "regular_price": values[0] if len(values) > 1 else None,
                "stock": int(stock[1]) if stock else 0,
                "category": html.unescape(cat[1]) if cat else "",
                "image_url": "/" + img[1].replace("../", "") if img else ""})
            made += new
        self.stdout.write(f"Imported {made} products; {Product.objects.count()} total")
