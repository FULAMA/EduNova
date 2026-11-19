"""Low-volume, human-initiated book discovery through Open Library."""

from __future__ import annotations

import json
import re
import threading
import time
from dataclasses import dataclass
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class CatalogBook:
    provider_id: str
    title: str
    authors: tuple[str, ...]
    first_publish_year: int | None
    cover_id: int | None
    languages: tuple[str, ...]
    has_fulltext: bool
    source_url: str


class BookCatalogUnavailable(RuntimeError):
    pass


class BookCatalogRateLimited(RuntimeError):
    pass


class OpenLibraryBookCatalog:
    """Searches metadata only; reading/borrowing is handled by Open Library."""

    _fields = "key,title,author_name,first_publish_year,cover_i,language,has_fulltext"
    _cache_ttl_seconds = 300

    def __init__(self) -> None:
        self._cache: dict[str, tuple[float, tuple[CatalogBook, ...]]] = {}
        self._lock = threading.Lock()
        self._last_request_at = 0.0

    def search(self, query: str, limit: int = 10) -> tuple[CatalogBook, ...]:
        normalized_query = " ".join(query.split())
        cache_key = f"{normalized_query.casefold()}:{limit}"
        now = time.monotonic()
        with self._lock:
            cached = self._cache.get(cache_key)
            if cached and now - cached[0] < self._cache_ttl_seconds:
                return cached[1]
            if now - self._last_request_at < 1.0:
                raise BookCatalogRateLimited("Please wait before making another book search.")
            self._last_request_at = now

        params = urlencode({"q": normalized_query, "fields": self._fields, "limit": limit})
        request = Request(
            f"https://openlibrary.org/search.json?{params}",
            headers={"User-Agent": "EduNova-Student-Portal/1.0"},
        )
        try:
            with urlopen(request, timeout=5) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (URLError, TimeoutError, OSError, ValueError) as exc:
            raise BookCatalogUnavailable("The external book catalogue is temporarily unavailable.") from exc

        books: list[CatalogBook] = []
        for item in payload.get("docs", []):
            key = item.get("key")
            title = item.get("title")
            if not isinstance(key, str) or not re.fullmatch(r"/works/OL[0-9]+W", key):
                continue
            if not isinstance(title, str) or not title.strip():
                continue
            cover_id = item.get("cover_i")
            year = item.get("first_publish_year")
            books.append(CatalogBook(
                provider_id=key.rsplit("/", 1)[-1],
                title=title[:300],
                authors=tuple(x[:160] for x in item.get("author_name", [])[:5] if isinstance(x, str)),
                first_publish_year=year if isinstance(year, int) else None,
                cover_id=cover_id if isinstance(cover_id, int) and cover_id > 0 else None,
                languages=tuple(x[:8] for x in item.get("language", [])[:8] if isinstance(x, str)),
                has_fulltext=item.get("has_fulltext") is True,
                source_url=f"https://openlibrary.org{key}",
            ))

        results = tuple(books)
        with self._lock:
            self._cache[cache_key] = (time.monotonic(), results)
            if len(self._cache) > 100:
                oldest = sorted(self._cache.items(), key=lambda entry: entry[1][0])[:25]
                for key, _ in oldest:
                    self._cache.pop(key, None)
        return results
