from __future__ import annotations

from html.parser import HTMLParser
from urllib.parse import quote

import httpx


class AcademicResourcesUnavailable(Exception):
    """The public resource catalogue could not be reached or read."""


class _PlainTextSnippet(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


class WikiversityResourceSearch:
    """Search French Wikiversity pages without copying their full content."""

    endpoint = "https://fr.wikiversity.org/w/api.php"
    source_name = "Wikiversité"
    source_url = "https://fr.wikiversity.org/"
    license_name = "CC BY-SA 3.0 (conditions propres à chaque page à vérifier)"
    license_url = "https://creativecommons.org/licenses/by-sa/3.0/deed.fr"

    def search(self, query: str, limit: int = 6) -> dict[str, object]:
        normalized_query = " ".join(query.split())
        if len(normalized_query) < 2 or len(normalized_query) > 120:
            raise ValueError("Le thème doit contenir entre 2 et 120 caractères.")

        try:
            response = httpx.get(
                self.endpoint,
                params={
                    "action": "query",
                    "list": "search",
                    "srsearch": normalized_query,
                    "srnamespace": 0,
                    "srprop": "snippet",
                    "srlimit": min(max(limit, 1), 8),
                    "format": "json",
                    "formatversion": 2,
                    "maxlag": 5,
                },
                headers={
                    "User-Agent": "EduNova/0.1 (https://github.com/FULAMA/EduNova)",
                },
                timeout=5.0,
            )
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise AcademicResourcesUnavailable from exc

        if not isinstance(payload, dict):
            raise AcademicResourcesUnavailable
        if payload.get("error"):
            raise AcademicResourcesUnavailable

        query_payload = payload.get("query")
        search_results = query_payload.get("search") if isinstance(query_payload, dict) else None
        resources: list[dict[str, str]] = []
        if isinstance(search_results, list):
            for result in search_results[: min(max(limit, 1), 8)]:
                if not isinstance(result, dict):
                    continue
                title = result.get("title")
                if not isinstance(title, str) or not title.strip():
                    continue
                snippet = result.get("snippet")
                page_path = quote(title.replace(" ", "_"), safe="()'")
                resources.append({
                    "title": title,
                    "url": f"{self.source_url}wiki/{page_path}",
                    "excerpt": self._plain_excerpt(snippet) if isinstance(snippet, str) else "",
                })

        return {
            "query": normalized_query,
            "source": self.source_name,
            "source_url": self.source_url,
            "license_name": self.license_name,
            "license_url": self.license_url,
            "resources": resources,
        }

    @staticmethod
    def _plain_excerpt(snippet: str) -> str:
        parser = _PlainTextSnippet()
        parser.feed(snippet)
        return " ".join("".join(parser.parts).split())[:240]
