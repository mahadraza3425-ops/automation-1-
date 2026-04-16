"""
enricher.py
Finds owner/founder email and LinkedIn profile for each business
by running supplementary Google searches via SerpAPI.
"""
from __future__ import annotations

import re
import time
from typing import Any

import config

# ---------------------------------------------------------------------------
# Regex patterns
# ---------------------------------------------------------------------------

_EMAIL_RE    = re.compile(r'\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b')
_LINKEDIN_RE = re.compile(r'https?://(?:www\.)?linkedin\.com/in/[\w%\-]+/?', re.IGNORECASE)

_SKIP_EMAIL_LOCALS = {
    'noreply', 'no-reply', 'donotreply', 'notifications',
    'unsubscribe', 'bounce', 'mailer-daemon',
}

_OWNER_QUERY_TITLES = " OR ".join(
    f'"{t}"' for t in config.OWNER_TITLES
)


# ---------------------------------------------------------------------------
# Extraction helpers
# ---------------------------------------------------------------------------

def _extract_email(text: str) -> str | None:
    if not text:
        return None
    for match in _EMAIL_RE.finditer(text):
        e = match.group()
        local = e.split("@")[0].lower()
        if local not in _SKIP_EMAIL_LOCALS:
            return e
    return None


def _extract_linkedin(text: str) -> str | None:
    match = _LINKEDIN_RE.search(text)
    return match.group() if match else None


def _parse_linkedin_title(title: str) -> tuple[str, str, str]:
    """
    Parse a LinkedIn search-result title into (first_name, last_name, job_title).
    Typical format: "John Smith - Owner at ABC HVAC | LinkedIn"
    """
    # Strip " | LinkedIn" suffix
    clean = re.sub(r'\s*[|]\s*LinkedIn.*$', '', title, flags=re.IGNORECASE).strip()
    # Split on first " - "
    parts = clean.split(" - ", 1)
    if len(parts) == 2:
        name_part = parts[0].strip()
        job_part  = re.sub(r'\s+at\s+.+$', '', parts[1], flags=re.IGNORECASE).strip()
        words     = name_part.split()
        first     = words[0] if words else ""
        last      = " ".join(words[1:]) if len(words) > 1 else ""
        return first, last, job_part
    return "", "", ""


def _domain_from_url(url: str) -> str:
    if not url:
        return ""
    match = re.search(r'https?://(?:www\.)?([^/\s]+)', url)
    return match.group(1) if match else ""


# ---------------------------------------------------------------------------
# Main enricher class
# ---------------------------------------------------------------------------

class ContactEnricher:
    def __init__(self, searcher: Any, delay: float = config.REQUEST_DELAY_SEC):
        self.searcher = searcher
        self.delay    = delay

    def enrich(self, record: dict[str, Any]) -> dict[str, Any]:
        """Add first_name, last_name, job_title, email, linkedin_url to record."""
        r       = dict(record)
        company = r.get("title", "")
        domain  = _domain_from_url(r.get("website", ""))

        first_name   = ""
        last_name    = ""
        job_title    = ""
        linkedin_url = ""
        email        = ""

        # -- Step 1: Search LinkedIn for owner/founder --
        linkedin_q = (
            f'"{company}" ({_OWNER_QUERY_TITLES}) site:linkedin.com'
        )
        li_results = self.searcher.search_google(linkedin_q)
        time.sleep(self.delay)

        for result in li_results[:5]:
            link    = result.get("link", "")
            snippet = result.get("snippet", "")
            rtitle  = result.get("title", "")

            # Check for LinkedIn /in/ profile URLs
            li_match = _extract_linkedin(link) or _extract_linkedin(snippet)
            if li_match and not linkedin_url:
                linkedin_url = li_match

            # Try to parse name + title from LinkedIn result title
            if not first_name and "linkedin.com/in/" in link:
                f, l, jt = _parse_linkedin_title(rtitle)
                if f:
                    first_name, last_name, job_title = f, l, jt

            # Also try extracting email from snippet (rare but possible)
            if not email:
                email = _extract_email(snippet) or ""

        # -- Step 2: Search for email address --
        if not email:
            if domain:
                email_q = f"site:{domain} email"
            else:
                email_q = f'"{company}" contact email'

            email_results = self.searcher.search_google(email_q)
            time.sleep(self.delay)

            for result in email_results[:8]:
                text = (
                    result.get("snippet", "") + " "
                    + result.get("link", "")
                )
                found = _extract_email(text)
                if found:
                    email = found
                    break

        r.update({
            "first_name":   first_name,
            "last_name":    last_name,
            "job_title":    job_title,
            "linkedin_url": linkedin_url,
            "email":        email,
        })
        return r

    def enrich_all(
        self,
        records: list[dict[str, Any]],
        max_count: int = config.MAX_ENRICH,
        callback: Any = None,
    ) -> list[dict[str, Any]]:
        """
        Enrich up to max_count records with contact info.
        callback(current, total) is called before each enrichment.
        """
        to_enrich = records[:max_count]
        enriched: list[dict[str, Any]] = []

        for i, rec in enumerate(to_enrich):
            if callback:
                callback(i + 1, len(to_enrich))
            enriched.append(self.enrich(rec))

        # Append any records beyond max_count without enrichment
        for rec in records[max_count:]:
            r = dict(rec)
            r.update({
                "first_name": "", "last_name": "", "job_title": "",
                "linkedin_url": "", "email": "",
            })
            enriched.append(r)

        return enriched
