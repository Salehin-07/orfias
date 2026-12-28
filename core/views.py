import json, logging, mimetypes, posixpath
from django.conf import settings
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import F, Q, Sum
from django.http import FileResponse, Http404, HttpResponse, HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils._os import safe_join
from django.views.decorators.http import require_POST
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
    q = request.GET.get("s")
    if q is not None:
        found = Product.objects.filter(Q(name__icontains=q) | Q(category__icontains=q), active=True)
        return render(request, "search.html", {"products": found, "q": q})
    if any(part.startswith(".") for part in path.split("/")):
        raise Http404
    file = settings.FRONTEND_DIR / safe_join(str(settings.FRONTEND_DIR), path)
    if file.is_dir():
        if path and not path.endswith("/"):
            return HttpResponseRedirect(request.path + "/")
        file = file / "index.html"
    ext = file.suffix[1:].lower()
    if not file.is_file() or ext not in WEB:
        # Without a static storefront, the home and shop pages list the products
        if path in ("", "shop/"):
            return render(request, "search.html", {"products": Product.objects.filter(active=True)})
        # Products added from the dashboard have no static page
        if path.startswith("product/"):
            p = get_object_or_404(Product, slug=path.split("/")[1], active=True)
            return render(request, "product.html", {"p": p})
        raise Http404
    if ext == "html":
        html = file.read_text(encoding="utf-8")
        return HttpResponse(html.replace("</body>", '<script src="/static/shop.js"></script></body>'))
    response = FileResponse(file.open("rb"), content_type=mimetypes.guess_type(file.name)[0])
    response["Cache-Control"] = "public, max-age=604800"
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
    return render(request, "checkout.html", {"form": form})


def success(request):
    order = get_object_or_404(Order, pk=request.session.get("order"))
    return render(request, "success.html", {"order": order})


@staff
def dashboard(request):
    done = Order.objects.filter(status="delivered").aggregate(s=Sum("subtotal"))["s"] or 0
    return render(request, "dashboard.html", {
        "stats": [("Pending orders", Order.objects.filter(status="pending").count()),
                  ("All orders", Order.objects.count()), ("Delivered sales", f"৳{done:,}"),
                  ("Out of stock", Product.objects.filter(stock=0, active=True).count())],
        "orders": Order.objects.all()[:10],
        "low": Product.objects.filter(stock__lte=2, active=True).order_by("stock")})


@staff
def orders(request):
    qs, q, status = Order.objects.all(), request.GET.get("q", "").strip(), request.GET.get("status", "")
    if q:
        qs = qs.filter(Q(phone__icontains=q) | Q(name__icontains=q) | Q(pk=int(q) if q.isdecimal() and len(q) < 10 else 0))
    if status:
        qs = qs.filter(status=status)
    return render(request, "orders.html", {"orders": qs[:200], "statuses": Order.STATUSES, "q": q, "status": status})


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
    return render(request, "order.html", {"order": order, "statuses": Order.STATUSES})


@staff
def products(request):
    q = request.GET.get("q", "")
    return render(request, "products.html", {"products": Product.objects.filter(name__icontains=q), "q": q})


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
    return render(request, "product_form.html", {"form": form, "product": product})
