"""Online reference lookup and MLA 9 Works Cited formatting.

Online matches are evidence of indexed metadata, not a guarantee that every
field in the submitted citation is correct. Editors approve each match before
it replaces the submitted reference.
"""
from __future__ import annotations

import re
import urllib.error
import urllib.parse
import urllib.request
from difflib import SequenceMatcher

DOI = re.compile(r"\b10\.\d{4,9}/[-._;()/:A-Z0-9]+", re.I)
YEAR = re.compile(r"\b(?:1[5-9]\d{2}|20\d{2}|21\d{2})\b")


def _get_json(url: str, timeout: float = 12) -> dict:
    request = urllib.request.Request(url, headers={
        "Accept": "application/json",
        "User-Agent": "JournalIssueBuilder/0.9 (bibliographic metadata lookup)",
    })
    with urllib.request.urlopen(request, timeout=timeout) as response:
        import json
        return json.loads(response.read().decode("utf-8", errors="replace"))


def _norm(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (value or "").casefold()).strip()


def _tokens(value: str) -> set[str]:
    return {token for token in _norm(value).split() if len(token) > 2}


def _authors_crossref(items: list[dict]) -> list[str]:
    result = []
    for item in items or []:
        name = " ".join(x for x in (item.get("given", ""), item.get("family", "")) if x).strip()
        if name:
            result.append(name)
    return result


def _crossref_candidate(item: dict) -> dict:
    title = (item.get("title") or [""])[0]
    container = (item.get("container-title") or [""])[0]
    issued = item.get("issued", {}).get("date-parts", [[None]])
    year = str(issued[0][0]) if issued and issued[0] and issued[0][0] else ""
    return {
        "provider": "Crossref", "type": item.get("type", ""), "title": title,
        "subtitle": (item.get("subtitle") or [""])[0], "authors": _authors_crossref(item.get("author", [])),
        "editors": _authors_crossref(item.get("editor", [])), "container": container,
        "publisher": item.get("publisher", ""), "year": year,
        "volume": item.get("volume", ""), "issue": item.get("issue", ""),
        "pages": item.get("page", ""), "edition": (item.get("edition") or ""),
        "doi": item.get("DOI", ""), "url": item.get("URL", ""),
    }


def _google_candidate(item: dict) -> dict:
    info = item.get("volumeInfo", {})
    return {
        "provider": "Google Books", "type": "book", "title": info.get("title", ""),
        "subtitle": info.get("subtitle", ""), "authors": info.get("authors", []), "editors": [],
        "container": "", "publisher": info.get("publisher", ""),
        "year": (info.get("publishedDate", "") or "")[:4], "volume": "", "issue": "",
        "pages": "", "edition": "", "doi": "", "url": info.get("canonicalVolumeLink", "") or info.get("infoLink", ""),
    }


def _openalex_candidate(item: dict) -> dict:
    location = item.get("primary_location") or {}
    source = location.get("source") or {}
    biblio = item.get("biblio") or {}
    authors = []
    for authorship in item.get("authorships", []):
        name = (authorship.get("author") or {}).get("display_name", "")
        if name:
            authors.append(name)
    raw_type = (item.get("type") or "").casefold()
    mapped_type = "journal-article" if raw_type == "article" else raw_type
    doi = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", item.get("doi") or "", flags=re.I)
    pages = "-".join(x for x in (biblio.get("first_page", ""), biblio.get("last_page", "")) if x)
    work_id = item.get("id", "")
    return {
        "provider": "OpenAlex", "type": mapped_type, "title": item.get("display_name", ""),
        "subtitle": "", "authors": authors, "editors": [],
        "container": source.get("display_name", ""),
        "publisher": source.get("host_organization_name", ""),
        "year": str(item.get("publication_year") or ""), "volume": biblio.get("volume", ""),
        "issue": biblio.get("issue", ""), "pages": pages, "edition": "", "doi": doi,
        "url": location.get("landing_page_url") or ("https://doi.org/" + doi if doi else work_id),
    }


def _score(citation: str, candidate: dict) -> float:
    ref = _norm(citation)
    title = _norm(candidate.get("title", ""))
    title_tokens = _tokens(title)
    if not title_tokens:
        return 0.0
    ref_tokens = _tokens(ref)
    overlap = len(title_tokens & ref_tokens) / len(title_tokens)
    ratio = SequenceMatcher(None, title, ref).ratio()
    title_score = max(overlap, ratio)
    authors = candidate.get("authors", [])
    if authors:
        surnames = [_tokens(name.split()[-1]) for name in authors[:2] if name.split()]
        author_score = sum(1 for parts in surnames if parts & ref_tokens) / max(1, len(surnames))
    else:
        author_score = 0.35
    year = candidate.get("year", "")
    year_score = 1.0 if year and year in citation else 0.0
    return min(1.0, 0.72 * title_score + 0.20 * author_score + 0.08 * year_score)


def _author_text(authors: list[str]) -> str:
    clean = [re.sub(r"\s+", " ", str(a)).strip().rstrip(".,") for a in authors if str(a).strip()]
    if not clean:
        return ""
    if len(clean) == 1:
        if "," in clean[0]:
            return clean[0]
        parts = clean[0].rsplit(" ", 1)
        return f"{parts[-1]}, {parts[0]}" if len(parts) == 2 else clean[0]
    first = clean[0]
    if "," not in first:
        parts = first.rsplit(" ", 1)
        first = f"{parts[-1]}, {parts[0]}" if len(parts) == 2 else first
    if len(clean) > 2:
        return first + ", et al."
    return first + ", and " + clean[1]


def format_mla(candidate: dict) -> tuple[str, list[str]]:
    """Return an MLA 9 Works Cited string and title/container italics terms."""
    authors = _author_text(candidate.get("authors", []))
    title = (candidate.get("title", "") or "").strip().rstrip("., ")
    subtitle = (candidate.get("subtitle", "") or "").strip().rstrip("., ")
    if subtitle:
        title = f"{title}: {subtitle}"
    year = str(candidate.get("year", "") or "")
    doi = candidate.get("doi", "")
    url = "https://doi.org/" + doi if doi else candidate.get("url", "")
    provider_type = (candidate.get("type", "") or "").casefold()
    container = (candidate.get("container", "") or "").strip().rstrip("., ")
    italics: list[str] = []
    author_part = authors + " " if authors else ""

    if "book-chapter" in provider_type or (container and "book" in provider_type):
        text = f'{author_part}“{title}.”'
        if container:
            text += f" {container}."
            italics.append(container)
        if candidate.get("editors"):
            text += " Edited by " + _author_text(candidate["editors"]) + ","
        publisher = candidate.get("publisher", "")
        if publisher:
            text += f" {publisher},"
        if year:
            text += f" {year},"
        if candidate.get("pages"):
            text += f" pp. {candidate['pages']},"
        text = text.rstrip(",") + "."
        if container:
            # The book title is the MLA italicized container.
            pass
    elif "journal-article" in provider_type or "proceedings" in provider_type or "posted-content" in provider_type:
        text = f'{author_part}“{title}.”'
        if container:
            text += f" {container},"
            italics.append(container)
        if candidate.get("volume"):
            text += f" vol. {candidate['volume']},"
        if candidate.get("issue"):
            text += f" no. {candidate['issue']},"
        if year:
            text += f" {year},"
        if candidate.get("pages"):
            text += f" pp. {candidate['pages']},"
        text = text.rstrip(",") + "."
    else:
        text = f"{author_part}{title}."
        italics.append(title)
        if candidate.get("edition"):
            text += f" {candidate['edition']} ed."
        publisher = candidate.get("publisher", "")
        if publisher:
            text += f" {publisher},"
        if year:
            text += f" {year},"
        text = text.rstrip(",") + "."

    if url:
        text += f" {url}."
    return re.sub(r"\s+", " ", text).strip(), italics


def check_reference(citation: str) -> dict:
    """Search Crossref, OpenAlex and Google Books; return the best metadata candidate."""
    citation = citation.strip()
    if not citation:
        return {"status": "empty", "provider": "", "match": "", "url": "", "score": 0.0}
    candidates: list[dict] = []
    errors = []
    doi_match = DOI.search(citation)
    try:
        if doi_match:
            doi = doi_match.group(0).rstrip(".,;)")
            encoded = urllib.parse.quote(doi, safe="/")
            item = _get_json(f"https://api.crossref.org/works/{encoded}").get("message", {})
            candidates.append(_crossref_candidate(item))
        else:
            query = urllib.parse.urlencode({"query.bibliographic": citation, "rows": 5})
            items = _get_json("https://api.crossref.org/works?" + query).get("message", {}).get("items", [])
            candidates.extend(_crossref_candidate(item) for item in items)
    except (OSError, ValueError, urllib.error.URLError) as error:
        errors.append(f"Crossref: {error}")

    # Crossref is not comprehensive. Use OpenAlex as a journal and scholarly
    # work fallback whenever Crossref has no close bibliographic match.
    if not candidates or max(_score(citation, item) for item in candidates) < 0.78:
        try:
            search_text = DOI.sub(" ", citation) if doi_match else citation
            query = urllib.parse.urlencode({"search": search_text, "per_page": 5})
            items = _get_json("https://api.openalex.org/works?" + query).get("results", [])
            candidates.extend(_openalex_candidate(item) for item in items)
        except (OSError, ValueError, urllib.error.URLError) as error:
            errors.append(f"OpenAlex: {error}")

    # Book lookup supplements scholarly indexes, whose book coverage varies.
    if not candidates or max(_score(citation, item) for item in candidates) < 0.78:
        try:
            search_text = DOI.sub(" ", citation) if doi_match else citation
            query = urllib.parse.urlencode({"q": search_text, "maxResults": 5, "printType": "books"})
            items = _get_json("https://www.googleapis.com/books/v1/volumes?" + query).get("items", [])
            candidates.extend(_google_candidate(item) for item in items)
        except (OSError, ValueError, urllib.error.URLError) as error:
            errors.append(f"Google Books: {error}")

    ranked = sorted((( _score(citation, candidate), candidate) for candidate in candidates),
                    key=lambda pair: pair[0], reverse=True)
    if not ranked:
        return {"status": "unavailable" if errors else "no match", "provider": "", "match": "",
                "url": "", "score": 0.0, "detail": "; ".join(errors)}
    score, candidate = ranked[0]
    if doi_match and candidate.get("doi", "").casefold() == doi_match.group(0).rstrip(".,;)").casefold():
        score = max(score, 0.5)
        status = "DOI record found" if score >= 0.78 else "DOI found; check title and authors"
    elif score >= 0.78:
        status = "Close metadata match"
    elif score >= 0.5:
        status = "Possible match"
    else:
        status = "Weak match"
    formatted, italic_terms = format_mla(candidate)
    return {"status": status, "provider": candidate["provider"],
            "match": candidate.get("title", ""), "url": candidate.get("url", ""),
            "score": round(score, 3), "formatted": formatted, "italic_terms": italic_terms,
            "candidate": candidate, "detail": "; ".join(errors)}
