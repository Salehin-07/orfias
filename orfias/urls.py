from django.contrib import admin
from django.contrib.auth.views import LogoutView
from django.urls import path, re_path
from core import seo, views

urlpatterns = [
    path("healthz/", views.health),
    path("robots.txt", seo.robots),
    path("sitemap.xml", seo.sitemap),
    path("admin/", admin.site.urls),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("dashboard/login/", views.Login.as_view(), name="login"),
    path("dashboard/logout/", LogoutView.as_view(next_page="/dashboard/login/"), name="logout"),
    path("dashboard/orders/", views.orders, name="orders"),
    path("dashboard/orders/<int:pk>/", views.order_detail, name="order"),
    path("dashboard/products/", views.products, name="products"),
    path("dashboard/products/arrange/", views.arrange, name="arrange"),
    path("dashboard/products/add/", views.product_edit, name="product_add"),
    path("dashboard/products/<int:pk>/", views.product_edit, name="product_edit"),
    path("dashboard/settings/", views.site_settings, name="settings"),
    path("dashboard/coupons/", views.coupons, name="coupons"),
    path("dashboard/coupons/add/", views.coupon_edit, name="coupon_add"),
    path("dashboard/coupons/<int:pk>/", views.coupon_edit, name="coupon_edit"),
    path("api/catalog/", views.catalog),
    path("api/coupon/", views.apply_coupon),
    path("checkout/", views.checkout, name="checkout"),
    path("cart/", views.cart, name="cart"),
    path("order-complete/", views.success, name="success"),
    re_path(r"^media/(?P<path>.*)$", views.media),
    # App prefixes are excluded so APPEND_SLASH can turn /admin into /admin/.
    re_path(r"^(?P<path>(?!(?:static|admin|dashboard|checkout|cart|order-complete)(?:/|$)).*)$", views.storefront),
]
