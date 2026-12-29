from django.core.validators import MaxValueValidator, RegexValidator
from django.db import models
from django.utils import timezone

HEX = RegexValidator(r"^#[0-9a-fA-F]{6}\Z", "Use a colour like #8a1f2c.")


def colour(label, default):
    return models.CharField(label, max_length=7, default=default, validators=[HEX])


class SiteSettings(models.Model):
    """One row, edited from the dashboard. Colour defaults are the ones in the design."""
    announcement_on = models.BooleanField("Show the announcement bar", default=True)
    announcement_text = models.CharField(max_length=200, default="☀️ অর্ফিয়াস SHAWL Collection is Live ☀️")
    announcement_link = models.URLField("Announcement link", blank=True)
    tagline = models.CharField("Top line beside the social icons", max_length=200, default="Handcrafted Elegance, Woven with Tradition.")
    delivery_inside = models.PositiveIntegerField("Delivery inside Dhaka (৳)", default=80)
    delivery_outside = models.PositiveIntegerField("Delivery outside Dhaka (৳)", default=150)
    free_delivery_over = models.PositiveIntegerField("Free delivery from (৳)", default=0, help_text="0 turns this off")
    facebook = models.URLField(default="https://www.facebook.com/dipontybangladesh/", blank=True)
    instagram = models.URLField(default="https://www.instagram.com/diponty.bd/", blank=True)

    primary = colour("Primary", "#8a1f2c")
    secondary = colour("Secondary (buttons, prices)", "#e3983c")
    accent = colour("Accent gold", "#a8802a")
    link = colour("Links", "#1e68c4")
    badge = colour("Sale badge", "#3bb54a")
    banner = colour("Home banner brown", "#6b4726")
    page_bg = colour("Page background", "#ffffff")
    text = colour("Body text", "#444444")
    button_text = colour("Button text", "#ffffff")
    menu_text = colour("Menu text", "#222222")
    announcement_bg = colour("Announcement background", "#603e11")
    announcement_fg = colour("Announcement text", "#ffffff")
    topbar_bg = colour("Top line background", "#ffffff")
    topbar_text = colour("Top line text", "#323232")
    footer_bg = colour("Footer background", "#603e11")
    footer_text = colour("Footer text", "#ffffff")

    COLOURS = ("primary", "secondary", "accent", "link", "badge", "banner", "page_bg", "text", "button_text",
               "menu_text", "announcement_bg", "announcement_fg", "topbar_bg", "topbar_text", "footer_bg", "footer_text")

    @classmethod
    def load(cls):
        return cls.objects.filter(pk=1).first() or cls(pk=1)

    def charge(self, area, subtotal):
        if self.free_delivery_over and subtotal >= self.free_delivery_over:
            return 0
        return self.delivery_inside if area == "inside" else self.delivery_outside


class Coupon(models.Model):
    KINDS = [("percent", "Percent off"), ("amount", "Taka off"), ("delivery", "Free delivery")]
    code = models.CharField(max_length=30, unique=True)
    kind = models.CharField(max_length=8, choices=KINDS, default="percent")
    value = models.PositiveIntegerField(default=0, validators=[MaxValueValidator(1_000_000)], help_text="Percent or taka. Ignored for free delivery")
    min_subtotal = models.PositiveIntegerField("Minimum order (৳)", default=0)
    max_uses = models.PositiveIntegerField("Total uses allowed", null=True, blank=True, help_text="Empty for no limit")
    used = models.PositiveIntegerField(default=0, editable=False)
    expires = models.DateField("Last valid day", null=True, blank=True)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return self.code

    def problem(self, subtotal):
        """Why this coupon cannot be used now, or an empty string."""
        if not self.active:
            return "This coupon is not active."
        if self.expires and self.expires < timezone.localdate():
            return "This coupon has expired."
        if self.max_uses is not None and self.used >= self.max_uses:
            return "This coupon has been used up."
        if subtotal < self.min_subtotal:
            return f"This coupon needs an order of at least ৳{self.min_subtotal:,}."
        return ""

    def discount(self, subtotal):
        if self.kind == "percent":
            return subtotal * min(self.value, 100) // 100
        return min(self.value, subtotal) if self.kind == "amount" else 0


class Product(models.Model):
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True, allow_unicode=True)
    category = models.CharField(max_length=60, blank=True)
    price = models.PositiveIntegerField()
    regular_price = models.PositiveIntegerField(null=True, blank=True, help_text="Set only when on sale")
    stock = models.PositiveIntegerField(default=0)
    upload = models.ImageField("Image", upload_to="products/", blank=True)
    image_url = models.CharField(max_length=500, blank=True, editable=False)
    position = models.PositiveIntegerField(default=0, editable=False)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["position", "-id"]  # new products (position 0) come first

    def __str__(self):
        return self.name

    @property
    def image(self):
        return self.upload.url if self.upload else self.image_url


class Order(models.Model):
    STATUSES = [(s, s.title()) for s in ("pending", "confirmed", "shipped", "delivered", "cancelled")]
    name = models.CharField(max_length=100)
    phone = models.CharField(max_length=14)
    email = models.EmailField(blank=True)
    address = models.TextField(max_length=500)
    area = models.CharField(max_length=7, choices=[("inside", "Inside Dhaka City"), ("outside", "Outside Dhaka City")])
    note = models.TextField(max_length=500, blank=True)
    status = models.CharField(max_length=10, choices=STATUSES, default="pending")
    subtotal = models.PositiveIntegerField(default=0)
    delivery = models.PositiveIntegerField(default=0)
    coupon_code = models.CharField(max_length=30, blank=True)
    discount = models.PositiveIntegerField(default=0)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]

    @property
    def total(self):
        return self.subtotal - self.discount + self.delivery


class OrderItem(models.Model):
    order = models.ForeignKey(Order, models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, models.SET_NULL, null=True)
    name = models.CharField(max_length=200)
    price = models.PositiveIntegerField()
    quantity = models.PositiveIntegerField()

    @property
    def total(self):
        return self.price * self.quantity
