"""Minimal Django storage backend on the GitHub Contents API (public or private repo)."""

import base64
import json
import posixpath
import uuid
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible


@deconstructible
class GitHubStorage(Storage):
    def _request(self, method, name, body=None, accept="application/vnd.github+json"):
        url = f"https://api.github.com/repos/{settings.GITHUB_STORAGE_REPO}/contents/{quote(name)}"
        if method == "GET":
            url += f"?ref={quote(settings.GITHUB_STORAGE_BRANCH)}"
        request = Request(url, method=method, data=json.dumps(body).encode() if body else None, headers={
            "Authorization": f"Bearer {settings.GITHUB_STORAGE_TOKEN}",
            "Accept": accept,
            "User-Agent": "orfias",
        })
        try:
            with urlopen(request, timeout=20) as response:
                return response.read()
        except HTTPError as error:
            if error.code == 404 and method == "GET":
                raise FileNotFoundError(name) from error
            raise OSError(f"GitHub storage {method} failed with HTTP {error.code}") from error

    def _open(self, name, mode="rb"):
        data = self._request("GET", name, accept="application/vnd.github.raw+json")
        return ContentFile(data, name=name)

    def _save(self, name, content):
        content.seek(0)
        self._request("PUT", name, {
            "message": f"Upload {name} [skip render]",
            "content": base64.b64encode(content.read()).decode(),
            "branch": settings.GITHUB_STORAGE_BRANCH,
        })
        return name

    def get_available_name(self, name, max_length=None):
        # A random suffix avoids collisions without an API call per upload.
        folder, filename = posixpath.split(name.replace("\\", "/"))
        stem, ext = posixpath.splitext(filename)
        return posixpath.join(folder, f"{stem[:40]}-{uuid.uuid4().hex[:10]}{ext.lower()}")

    def exists(self, name):
        try:
            self._request("GET", name)
        except FileNotFoundError:
            return False
        return True

    def delete(self, name):
        try:
            sha = json.loads(self._request("GET", name))["sha"]
        except FileNotFoundError:
            return
        self._request("DELETE", name, {"message": f"Delete {name} [skip render]", "sha": sha,
                                       "branch": settings.GITHUB_STORAGE_BRANCH})

    def url(self, name):
        # Served through Django, so private repos work and the token stays on the server.
        return settings.MEDIA_URL + quote(name)
