from django.db import models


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
    area = models.CharField(max_length=7, choices=[("inside", "Inside Dhaka City (৳80)"), ("outside", "Outside Dhaka City (৳150)")])
    note = models.TextField(max_length=500, blank=True)
    status = models.CharField(max_length=10, choices=STATUSES, default="pending")
    subtotal = models.PositiveIntegerField(default=0)
    delivery = models.PositiveIntegerField(default=0)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]

    @property
    def total(self):
        return self.subtotal + self.delivery


class OrderItem(models.Model):
    order = models.ForeignKey(Order, models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, models.SET_NULL, null=True)
    name = models.CharField(max_length=200)
    price = models.PositiveIntegerField()
    quantity = models.PositiveIntegerField()

    @property
    def total(self):
        return self.price * self.quantity
