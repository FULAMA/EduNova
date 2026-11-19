import json
from io import BytesIO
from urllib.request import Request

import pytest

from src.integrations.infrastructure.services import open_library_book_catalog as catalog_module
from src.integrations.infrastructure.services.open_library_book_catalog import (
    BookCatalogRateLimited,
    CatalogBook,
    OpenLibraryBookCatalog,
)


class FakeResponse:
    def __init__(self, body: bytes):
        self._body = BytesIO(body)

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self):
        return self._body.read()


def test_search_maps_only_safe_work_metadata_and_caches_result(monkeypatch):
    requests: list[Request] = []

    def fake_urlopen(request: Request, timeout: int):
        requests.append(request)
        assert timeout == 5
        return FakeResponse(json.dumps({"docs": [
            {"key": "/works/OL123W", "title": "Maths", "author_name": ["A. Auteur"],
             "first_publish_year": 1998, "cover_i": 42, "language": ["fre"], "has_fulltext": True},
            {"key": "https://evil.example/book", "title": "Invalid link"},
        ]}).encode())

    monkeypatch.setattr(catalog_module, "urlopen", fake_urlopen)
    service = OpenLibraryBookCatalog()

    result = service.search("  maths  ")
    assert result == (CatalogBook(
        provider_id="OL123W", title="Maths", authors=("A. Auteur",),
        first_publish_year=1998, cover_id=42, languages=("fre",), has_fulltext=True,
        source_url="https://openlibrary.org/works/OL123W",
    ),)
    assert service.search("maths") == result
    assert len(requests) == 1
    assert "EduNova-Student-Portal" in requests[0].get_header("User-agent")


def test_search_limits_uncached_requests_to_one_per_second(monkeypatch):
    monkeypatch.setattr(catalog_module, "urlopen", lambda *_args, **_kwargs: FakeResponse(b'{"docs": []}'))
    service = OpenLibraryBookCatalog()
    service.search("physics")
    with pytest.raises(BookCatalogRateLimited):
        service.search("chemistry")
