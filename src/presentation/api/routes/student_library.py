from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from src.integrations.infrastructure.services.open_library_book_catalog import (
    BookCatalogRateLimited,
    BookCatalogUnavailable,
    OpenLibraryBookCatalog,
)
from src.presentation.api.dependencies.auth import require_role


router = APIRouter(prefix="/me/student/library", tags=["Student Library"])
_catalog = OpenLibraryBookCatalog()


class BookSearchItem(BaseModel):
    provider_id: str
    title: str
    authors: list[str]
    first_publish_year: int | None
    cover_url: str | None
    languages: list[str]
    has_fulltext: bool
    source_url: str


class BookSearchResponse(BaseModel):
    provider: str
    items: list[BookSearchItem]


def get_open_library_catalog() -> OpenLibraryBookCatalog:
    return _catalog


@router.get("/books", response_model=BookSearchResponse, dependencies=[Depends(require_role("STUDENT"))])
def search_student_books(
    q: str = Query(min_length=2, max_length=100),
    limit: int = Query(default=10, ge=1, le=12),
    catalog: OpenLibraryBookCatalog = Depends(get_open_library_catalog),
) -> BookSearchResponse:
    try:
        books = catalog.search(q, limit)
    except BookCatalogRateLimited as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Attendez un instant avant une nouvelle recherche.") from exc
    except BookCatalogUnavailable as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Le catalogue de livres est temporairement indisponible.") from exc

    return BookSearchResponse(
        provider="Open Library",
        items=[BookSearchItem(
            provider_id=book.provider_id,
            title=book.title,
            authors=list(book.authors),
            first_publish_year=book.first_publish_year,
            cover_url=f"https://covers.openlibrary.org/b/id/{book.cover_id}-M.jpg?default=false" if book.cover_id else None,
            languages=list(book.languages),
            has_fulltext=book.has_fulltext,
            source_url=book.source_url,
        ) for book in books],
    )
