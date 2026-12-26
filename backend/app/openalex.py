"""OpenAlex adapter: fetching and normalization only. No qualification rules."""
import random
import re
import time
from datetime import date

import httpx
from pydantic import BaseModel, Field


class Institution(BaseModel):
    id: str | None = None
    display_name: str = Field(min_length=1)
    country_code: str | None = None
    ror: str | None = None


class Person(BaseModel):
    id: str | None = None
    display_name: str = Field(min_length=1)
    orcid: str | None = None


class Authorship(BaseModel):
    author: Person
    institutions: list[Institution] = []
    is_corresponding: bool = False


class SourceWork(BaseModel):
    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    type: str = Field(min_length=1)
    publication_year: int | None = None
    language: str | None = None
    doi: str | None = None
    updated_date: str | None = None
    abstract_inverted_index: dict[str, list[int]] | None = None
    authorships: list[Authorship] = []
    primary_location: dict | None = None
    best_oa_location: dict | None = None
    open_access: dict | None = None


def normalize_doi(value: str | None) -> str | None:
    doi = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", (value or "").strip().lower())
    return doi if re.fullmatch(r"10\.[^/\s]+/\S+", doi) else None


def normalize_name(value: str) -> str:
    return " ".join(value.casefold().split())


def abstract_text(index: dict[str, list[int]] | None) -> str | None:
    if not index:
        return None
    words = sorted((position, word) for word, places in index.items() for position in places)
    return " ".join(word for _, word in words)


class OpenAlexClient:
    def __init__(self, api_key: str, transport=None, sleep=time.sleep):
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self.http = httpx.Client(base_url="https://api.openalex.org", headers=headers,
                                 timeout=30, transport=transport)
        self.sleep = sleep

    def get(self, params: dict, retries: int = 5, path: str = "/works") -> dict:
        for attempt in range(retries + 1):
            try:
                response = self.http.get(path, params=params)
                if response.status_code != 429 and response.status_code < 500:
                    response.raise_for_status()  # other 4xx: fail, do not retry
                    return response.json()
                error = f"HTTP {response.status_code}"
            except httpx.TransportError as exc:
                error = type(exc).__name__
            if attempt < retries:
                self.sleep(min(2 ** attempt, 60) + random.random())
        raise RuntimeError(f"OpenAlex failed after {retries} retries: {error}")

    def complete(self, raw: dict) -> dict:
        """List results cut long author lists. Fetch the full record when that happens."""
        if not raw.get("is_authors_truncated"):
            return raw
        work_id = raw["id"].rsplit("/", 1)[-1]
        return self.get({}, path=f"/works/{work_id}")

    def pages(self, cursor: str = "*", since: date | None = None,
              scope: str = "affiliated"):
        filters = {"affiliated": "authorships.institutions.country_code:ng",
                   "about": "title_and_abstract.search:nigeria|nigerian"}[scope]
        if since:
            filters += f",from_publication_date:{since.isoformat()}"
        while cursor:
            body = self.get({"filter": filters, "per_page": 100, "cursor": cursor})
            cursor = body["meta"].get("next_cursor")
            if not body["results"]:
                cursor = None
            yield body["results"], cursor
