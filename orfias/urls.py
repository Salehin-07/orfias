from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path, re_path
from core import views

urlpatterns = [
    path("healthz/", views.health),
    path("admin/", admin.site.urls),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("dashboard/login/", LoginView.as_view(template_name="login.html"), name="login"),
    path("dashboard/logout/", LogoutView.as_view(next_page="/dashboard/login/"), name="logout"),
    path("dashboard/orders/", views.orders, name="orders"),
    path("dashboard/orders/<int:pk>/", views.order_detail, name="order"),
    path("dashboard/products/", views.products, name="products"),
    path("dashboard/products/add/", views.product_edit, name="product_add"),
    path("dashboard/products/<int:pk>/", views.product_edit, name="product_edit"),
    path("api/catalog/", views.catalog),
    path("checkout/", views.checkout, name="checkout"),
    path("checkout/done/", views.success, name="success"),
    re_path(r"^media/(?P<path>.*)$", views.media),
    # App prefixes are excluded so APPEND_SLASH can turn /admin into /admin/.
    re_path(r"^(?P<path>(?!(?:static|admin|dashboard|checkout)(?:/|$)).*)$", views.storefront),
]
