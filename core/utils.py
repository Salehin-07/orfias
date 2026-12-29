def client_ip(request):
    """First X-Forwarded-For entry (set by the hosting proxy), else the socket address."""
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip()
    return forwarded or request.META.get("REMOTE_ADDR")
