"""Page weight: compression and lazy images."""
import re

from django.middleware.gzip import GZipMiddleware

TEXT = ("text/", "application/javascript", "application/json", "image/svg+xml")
EAGER = 4  # the first images are above the fold


class CompressText(GZipMiddleware):
    def process_response(self, request, response):
        if not response.get("Content-Type", "").startswith(TEXT):
            return response  # photos and fonts are already compressed
        return super().process_response(request, response)


def tune(html):
    seen = 0

    def lazy(match):
        nonlocal seen
        seen += 1
        tag = match[0]
        if seen <= EAGER or "loading=" in tag:
            return tag
        return tag[:4] + ' loading="lazy" decoding="async"' + tag[4:]

    return re.sub(r"<img\b[^>]*>|<iframe\b[^>]*>", lazy, html)
