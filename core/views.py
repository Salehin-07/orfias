import json, logging, mimetypes, posixpath
from django.conf import settings
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.views import LoginView
from django.core.files.storage import default_storage
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import F, Q, Sum
from django.http import FileResponse, Http404, HttpResponse, HttpResponseRedirect, JsonResponse
from django.middleware.csrf import get_token
from django.template.loader import render_to_string
from django.templatetags.static import static
from django.shortcuts import get_object_or_404, redirect, render
from django.utils._os import safe_join
from django.views.decorators.http import require_POST
from . import pages
from . import storefront as store
from .speed import tune
from .forms import CheckoutForm, ProductForm
from .models import Order, OrderItem, Product

logger = logging.getLogger(__name__)
staff = staff_member_required(login_url="/dashboard/login/")
WEB = {"html", "css", "js", "jpg", "jpeg", "png", "webp", "gif", "svg", "ico", "woff", "woff2", "ttf", "eot"}


def health(request):
    return HttpResponse("ok", content_type="text/plain")


def media(request, path):
    # Only product images are public; nothing else in the storage repo is reachable.
    if not path.startswith("products/") or posixpath.normpath(path) != path or "\\" in path:
        raise Http404
    content_type = mimetypes.guess_type(path)[0] or ""
    if not content_type.startswith("image/") or content_type == "image/svg+xml":
        raise Http404
    try:
        file = default_storage.open(path)
    except FileNotFoundError:
        raise Http404
    response = FileResponse(file, content_type=content_type)
    response["Cache-Control"] = "public, max-age=604800"
    return response


def catalog(request):
    return JsonResponse({p.slug: {"name": p.name, "price": p.price, "regular": p.regular_price,
                                  "stock": p.stock if p.active else 0, "image": p.image}
                         for p in Product.objects.all()})


def storefront(request, path=""):
    # Without a static storefront there is no design to fill: use the plain templates
    designed = (settings.FRONTEND_DIR / "shop/index.html").is_file()
    q = request.GET.get("s")
    if q is not None:
        found = Product.objects.filter(Q(name__icontains=q) | Q(category__icontains=q), active=True)
        if designed:
            return HttpResponse(store.search(q, found))
        return themed(request, "Search results", "search.html", {"products": found, "q": q})
    if any(part.startswith(".") for part in path.split("/")):
        raise Http404
    file = settings.FRONTEND_DIR / safe_join(str(settings.FRONTEND_DIR), path)
    ext = file.suffix[1:].lower()
    if ext in ("", "html"):
        if not ext and path and not path.endswith("/"):
            return HttpResponseRedirect(request.path + "/")
        if designed:
            html = store.page(path)
            if html is None:
                raise Http404
            if html:
                return HttpResponse(html)
        file = file if ext else file / "index.html"
        if not file.is_file():
            raise Http404
        html = file.read_text(encoding="utf-8")
        return HttpResponse(tune(html).replace("</body>", f'<script src="{static("shop.js")}"></script></body>'))
    if ext not in WEB or not file.is_file():
        raise Http404
    content_type = mimetypes.guess_type(file.name)[0]
    webp = file.with_name(file.name + ".webp")  # made at build time
    has_webp = ext in ("jpg", "jpeg", "png") and webp.is_file()
    if has_webp and "image/webp" in request.headers.get("Accept", ""):
        file, content_type = webp, "image/webp"
    response = FileResponse(file.open("rb"), content_type=content_type)
    response["Cache-Control"] = "public, max-age=604800"
    if has_webp:
        response["Vary"] = "Accept"
    return response


def read_cart(raw):
    try:
        data = json.loads(raw or "{}")
        return {str(k): min(int(v), 100) for k, v in data.items() if int(v) > 0}
    except (ValueError, TypeError, AttributeError, OverflowError, RecursionError):
        return {}


def checkout(request):
    form = CheckoutForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        cart = read_cart(request.POST.get("cart"))
        with transaction.atomic():
            lines, error = [], "" if cart else "Your cart is empty."
            for slug, qty in cart.items():
                p = Product.objects.filter(slug=slug, active=True).first()
                if not p or not Product.objects.filter(pk=p.pk, stock__gte=qty).update(stock=F("stock") - qty):
                    error = f"{p.name if p else slug}: only {p.stock if p else 0} available. Please update your cart."
                    break
                lines.append((p, qty))
            if error:
                transaction.set_rollback(True)
            else:
                order = form.save(commit=False)
                order.subtotal = sum(p.price * n for p, n in lines)
                order.delivery = settings.DELIVERY_CHARGES[order.area]
                order.save()
                OrderItem.objects.bulk_create(OrderItem(order=order, product=p, name=p.name, price=p.price, quantity=n) for p, n in lines)
        if not error:
            request.session["order"] = order.pk
            return redirect("success")
        form.add_error(None, error)
    return themed(request, "Checkout", "checkout.html", {"form": form})


def success(request):
    order = get_object_or_404(Order, pk=request.session.get("order"))
    return themed(request, "Order confirmed", "success.html", {"order": order})


def themed(request, title, template, context=None):
    context = {"charges": settings.DELIVERY_CHARGES, **(context or {})}
    return HttpResponse(pages.shell(title, render_to_string(template, context, request)))


def cart(request):
    return themed(request, "Your cart", "cart.html")


def panel(request, template, context=None, title="Dashboard"):
    body = render_to_string(template, context, request)
    current = request.resolver_match.url_name
    current = {"order": "orders", "product_add": "products", "product_edit": "products"}.get(current, current)
    return HttpResponse(pages.panel(title, body, current, get_token(request)))


class Login(LoginView):
    def render_to_response(self, context, **kwargs):
        return panel(self.request, "login.html", context, "Staff login")


@staff
def arrange(request):
    if request.method == "POST":
        ids = list(dict.fromkeys(int(i) for i in request.POST.get("order", "").split(",") if i.isdecimal()))
        found = Product.objects.in_bulk(ids)
        for n, pk in enumerate((i for i in ids if i in found), 1):
            found[pk].position = n
        Product.objects.bulk_update(found.values(), ["position"])
        messages.success(request, "Shop order saved.")
        return redirect("arrange")
    return panel(request, "arrange.html", {"products": Product.objects.all()}, "Arrange products")


@staff
def dashboard(request):
    done = Order.objects.filter(status="delivered").aggregate(s=Sum("subtotal"))["s"] or 0
    return panel(request, "dashboard.html", {
        "stats": [("Pending orders", Order.objects.filter(status="pending").count()),
                  ("To ship", Order.objects.filter(status="confirmed").count()), ("Delivered sales", f"৳{done:,}"),
                  ("Out of stock", Product.objects.filter(stock=0, active=True).count())],
        "orders": Order.objects.all()[:10],
        "low": Product.objects.filter(stock__lte=2, active=True).order_by("stock")})


@staff
def orders(request):
    qs, q, status = Order.objects.all(), request.GET.get("q", "").strip(), request.GET.get("status", "")
    if q:
        qs = qs.filter(Q(phone__icontains=q) | Q(email__icontains=q) | Q(name__icontains=q) | Q(pk=int(q) if q.isdecimal() and len(q) < 10 else 0))
    if status:
        qs = qs.filter(status=status)
    return panel(request, "orders.html", {"orders": Paginator(qs, 25).get_page(request.GET.get("page")), "statuses": Order.STATUSES, "q": q, "status": status})


@staff
def order_detail(request, pk):
    order = get_object_or_404(Order, pk=pk)
    new = request.POST.get("status")
    if new in dict(Order.STATUSES) and order.status != "cancelled":
        with transaction.atomic():
            # Conditional update so a double submit cannot restock twice
            if Order.objects.filter(pk=pk).exclude(status="cancelled").update(status=new) and new == "cancelled":
                for i in order.items.exclude(product=None):
                    Product.objects.filter(pk=i.product_id).update(stock=F("stock") + i.quantity)
        messages.success(request, "Status updated.")
        return redirect("order", pk)
    return panel(request, "order.html", {"order": order, "statuses": Order.STATUSES})


@staff
def products(request):
    q = request.GET.get("q", "")
    return panel(request, "products.html", {"products": Paginator(Product.objects.filter(name__icontains=q), 25).get_page(request.GET.get("page")), "q": q})


@staff
def product_edit(request, pk=None):
    product = get_object_or_404(Product, pk=pk) if pk else None
    form = ProductForm(request.POST or None, request.FILES or None, instance=product)
    if form.is_valid():
        try:
            form.save()
        except OSError:
            logger.exception("Image upload failed")
            form.add_error("upload", "Could not store the image. Please try again.")
        else:
            messages.success(request, "Product saved.")
            return redirect("products")
    return panel(request, "product_form.html", {"form": form, "product": product})
