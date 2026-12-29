import json
from io import BytesIO, StringIO
from unittest.mock import patch
from urllib.parse import unquote, urljoin, urlparse
from bs4 import BeautifulSoup
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from .forms import ProductForm
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings
from .models import Order, Product
from .storage import GitHubStorage


class ShopTests(TestCase):
    def setUp(self):
        self.p = Product.objects.create(name="Test", slug="test", price=500, stock=3)
        self.data = {"name": "A", "phone": "+8801712345678", "address": "Tangail", "area": "outside"}

    def buy(self, qty):
        return self.client.post("/checkout/", {**self.data, "cart": json.dumps({"test": qty})})

    def test_order_and_cancel(self):
        self.assertRedirects(self.buy(2), "/order-complete/")
        order = Order.objects.get()
        self.p.refresh_from_db()
        self.assertEqual((order.total, self.p.stock), (1150, 1))
        self.client.force_login(User.objects.create_user("s", password="x", is_staff=True))
        for _ in range(2):
            self.client.post(f"/dashboard/orders/{order.pk}/", {"status": "cancelled"})
        self.p.refresh_from_db()
        self.assertEqual(self.p.stock, 3)
        for url in ["/dashboard/", "/dashboard/orders/?q=017", "/dashboard/products/", "/dashboard/products/arrange/", "/dashboard/products/add/", f"/dashboard/products/{self.p.pk}/", f"/dashboard/orders/{order.pk}/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_oversell_and_auth(self):
        self.assertContains(self.buy(9), "only 3 available")
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(self.client.get("/dashboard/").status_code, 302)

    def test_storefront(self):
        for url in ["/", "/shop/", "/product/test/", "/?s=te", "/checkout/", "/cart/", "/api/catalog/", "/dashboard/login/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertEqual(self.client.get("/README.md").status_code, 404)

    def test_dynamic_storefront(self):
        call_command("loaddata", "products", verbosity=0)
        new = Product.objects.create(name="Brand New", slug="brand-new", category="Scarf", price=900, stock=1)
        for url in ["/", "/shop/", "/product-category/scarf/", "/?s=brand", "/product/brand-new/"]:
            self.assertContains(self.client.get(url), "Brand New")
        Product.objects.filter(slug="aanya").update(name="Renamed One", price=1111, stock=0)
        for url in ["/", "/shop/", "/product-category/sharee/", "/product/aanya/"]:
            self.assertContains(self.client.get(url), "Renamed One")
        self.assertContains(self.client.get("/product/aanya/"), "Out of stock")
        self.assertContains(self.client.get("/product/%E0%A6%95%E0%A7%81%E0%A6%AE%E0%A7%81%E0%A6%A6-kumud/"), "in stock")
        new.active = False
        new.save()
        self.assertNotContains(self.client.get("/shop/"), "Brand New")
        self.assertEqual(self.client.get("/product/brand-new/").status_code, 404)

    def test_script_and_photo_paths(self):
        # Production renames shop.js to shop.<hash>.js
        js = (settings.BASE_DIR / "core/static/shop.js").read_text()
        self.assertIn(r"replace(/\/static\/[^/]+$/", js)
        call_command("loaddata", "products", verbosity=0)
        for url in ["/", "/shop/", "/product-category/sharee/", "/product/aanya/", "/?s=a"]:
            doc = BeautifulSoup(self.client.get(url).content, "html.parser")
            for img in doc.select("li.product img"):
                for src in [img["src"], *(c.split()[0] for c in img.get("srcset", "").split(",") if c.strip())]:
                    path = unquote(urlparse(urljoin("http://x" + url, src)).path)
                    self.assertTrue((settings.FRONTEND_DIR / path.lstrip("/")).is_file(), (url, src))

    def test_speed(self):
        r = self.client.get("/shop/", headers={"accept-encoding": "gzip"})
        self.assertEqual(r["Content-Encoding"], "gzip")
        self.assertContains(self.client.get("/"), 'loading="lazy"')
        photo = BytesIO()
        Image.new("RGB", (3000, 4000)).save(photo, "PNG")
        form = ProductForm({"name": "Big", "slug": "big", "price": 1, "stock": 1},
                           {"upload": SimpleUploadedFile("big.png", photo.getvalue(), "image/png")})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(Image.open(form.cleaned_data["upload"]).size, (1200, 1600))

    def test_arrange(self):
        b = Product.objects.create(name="B", slug="b", price=1, stock=1)
        self.client.force_login(User.objects.create_user("s", password="x", is_staff=True))
        self.client.post("/dashboard/products/arrange/", {"order": f"{self.p.pk},{b.pk}"})
        self.assertEqual(list(Product.objects.all()), [self.p, b])

    def test_health_and_media_guard(self):
        self.assertEqual(self.client.get("/healthz/").status_code, 200)
        for url in ["/media/secret.txt", "/media/products/../x.png", "/media/products/missing.png"]:
            self.assertEqual(self.client.get(url).status_code, 404, url)

    def test_weak_admin_password_does_not_stop_deploy(self):
        with patch.dict("os.environ", {"ADMIN_USERNAME": "boss", "ADMIN_PASSWORD": "1234"}):
            call_command("bootstrap", stdout=StringIO(), stderr=StringIO())
        self.assertFalse(User.objects.filter(username="boss").exists())

    def test_missing_trailing_slash_redirects(self):
        for url in ["/admin", "/dashboard", "/dashboard/orders", "/checkout"]:
            self.assertRedirects(self.client.get(url), url + "/", 301, fetch_redirect_response=False)


@override_settings(GITHUB_STORAGE_REPO="o/r", GITHUB_STORAGE_TOKEN="t", GITHUB_STORAGE_BRANCH="main")
class GitHubStorageTests(SimpleTestCase):
    def test_save_and_open(self):
        with patch("core.storage.urlopen") as urlopen:
            urlopen.return_value.__enter__.return_value.read.return_value = b"img"
            storage = GitHubStorage()
            name = storage.save("products/a.png", ContentFile(b"img"))
            self.assertRegex(name, r"^products/a-[0-9a-f]{10}\.png$")
            self.assertEqual(urlopen.call_args[0][0].get_method(), "PUT")
            self.assertEqual(storage.open(name).read(), b"img")
            self.assertEqual(storage.url(name), "/media/" + name)
