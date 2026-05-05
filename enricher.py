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
_LINKEDIN_RE = re.compile(r'https?://(?:[\w-]+\.)?linkedin\.com/in/[\w%\-]+/?', re.IGNORECASE)
_NAME_TOKEN_RE = re.compile(r"^[A-Za-z][A-Za-z'.-]*$")

_SKIP_EMAIL_LOCALS = {
    'noreply', 'no-reply', 'donotreply', 'notifications',
    'unsubscribe', 'bounce', 'mailer-daemon',
}
_NON_PERSON_NAME_WORDS = {
    'air', 'conditioning', 'company', 'contracting', 'contractor', 'contractors',
    'cooling', 'electric', 'electrical', 'heating', 'hvac', 'inc', 'llc',
    'plumbing', 'repair', 'roofing', 'service', 'services',
}
_IGNORE_COMPANY_TOKENS = {
    'and', 'co', 'company', 'group', 'home', 'inc', 'llc', 'of', 'services',
    'solutions', 'systems', 'the',
}
_FREE_EMAIL_DOMAINS = {
    'aol.com', 'gmail.com', 'hotmail.com', 'icloud.com', 'outlook.com', 'yahoo.com',
}
_OWNER_KEYWORDS = tuple(t.lower() for t in config.OWNER_TITLES)

_OWNER_QUERY_TITLES = " OR ".join(
    f'"{t}"' for t in config.OWNER_TITLES
)


# ---------------------------------------------------------------------------
# Extraction helpers
# ---------------------------------------------------------------------------

def _is_suspicious_email_domain(domain: str) -> bool:
    return bool(re.search(r'\.(?:com|net|org|co|us|biz|info|io)[a-z]{2,}$', domain.lower()))


def _extract_emails(text: str) -> list[str]:
    if not text:
        return []
    text = text.replace("%40", "@")
    emails: list[str] = []
    seen: set[str] = set()
    for match in _EMAIL_RE.finditer(text):
        e = match.group()
        local = e.split("@")[0].lower()
        domain = e.split("@")[-1].lower()
        if local in _SKIP_EMAIL_LOCALS or _is_suspicious_email_domain(domain):
            continue
        dedupe_key = e.lower()
        if dedupe_key not in seen:
            seen.add(dedupe_key)
            emails.append(e)
    return emails


def _extract_email(text: str, preferred_domain: str = "") -> str | None:
    return _choose_best_email(_extract_emails(text), preferred_domain)


def _extract_linkedin(text: str) -> str | None:
    match = _LINKEDIN_RE.search(text)
    return match.group() if match else None


def _clean_domain(domain: str) -> str:
    return domain.lower().removeprefix("www.")


def _choose_best_email(candidates: list[str], preferred_domain: str = "") -> str | None:
    if not candidates:
        return None

    cleaned_domain = _clean_domain(preferred_domain)
    unique: list[str] = []
    seen: set[str] = set()
    for email in candidates:
        key = email.lower()
        if key not in seen:
            seen.add(key)
            unique.append(email)

    if cleaned_domain:
        for email in unique:
            if _clean_domain(email.split("@", 1)[1]) == cleaned_domain:
                return email

    for email in unique:
        if _clean_domain(email.split("@", 1)[1]) not in _FREE_EMAIL_DOMAINS:
            return email

    return unique[0]


def _looks_like_person_name(text: str) -> bool:
    words = [w.strip(" ,.-") for w in text.split() if w.strip(" ,.-")]
    if not (2 <= len(words) <= 4):
        return False
    lowered = {w.lower() for w in words}
    if lowered & _NON_PERSON_NAME_WORDS:
        return False
    return all(_NAME_TOKEN_RE.match(w) for w in words)


def _looks_like_owner_title(text: str) -> bool:
    lowered = text.lower()
    return any(keyword in lowered for keyword in _OWNER_KEYWORDS)


def _company_tokens(company: str) -> set[str]:
    tokens = set(re.findall(r"[a-z0-9]+", company.lower()))
    return {
        t for t in tokens
        if len(t) >= 3 and t not in _IGNORE_COMPANY_TOKENS
    }


def _company_overlap(text: str, company: str) -> int:
    text_tokens = set(re.findall(r"[a-z0-9]+", text.lower()))
    return sum(1 for token in _company_tokens(company) if token in text_tokens)


def _linkedin_result_score(result: dict[str, Any], company: str) -> int:
    text = _result_text(result).lower()
    score = 0
    overlap = _company_overlap(text, company)

    if _extract_linkedin(result.get("link", "")) or _extract_linkedin(result.get("snippet", "")):
        score += 1
    if _looks_like_owner_title(text):
        score += 3
    if overlap >= 2:
        score += 2
    elif overlap == 1:
        score += 1

    return score


def _parse_linkedin_title(title: str) -> tuple[str, str, str]:
    """
    Parse a LinkedIn search-result title into (first_name, last_name, job_title).
    Typical format: "John Smith - Owner at ABC HVAC | LinkedIn"
    """
    clean = re.sub(r'\s*[|]\s*LinkedIn.*$', '', title, flags=re.IGNORECASE).strip()
    parts = [p.strip() for p in re.split(r'\s+-\s+', clean) if p.strip()]
    if not parts:
        return "", "", ""

    name_part = parts[0]
    if not _looks_like_person_name(name_part):
        return "", "", ""

    job_part = ""
    for raw_part in parts[1:]:
        candidate = re.sub(r'\s+(?:at|@)\s+.+$', '', raw_part, flags=re.IGNORECASE).strip(" ,")
        if candidate:
            job_part = candidate if _looks_like_owner_title(candidate) else ""
            break

    words = name_part.split()
    return words[0], " ".join(words[1:]), job_part


def _result_text(result: dict[str, Any]) -> str:
    parts = [
        result.get("title", ""),
        result.get("snippet", ""),
        result.get("link", ""),
        result.get("displayed_link", ""),
    ]
    return " ".join(str(p) for p in parts if p)


def _email_queries(company: str, domain: str) -> list[str]:
    queries: list[str] = []
    if domain:
        queries.append(f'site:{domain} (contact OR email)')
        queries.append(f'"{company}" "@{domain}"')
    queries.append(f'"{company}" (contact OR email)')
    return queries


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
        snippet_emails: list[str] = []
        best_linkedin_score = -1
        best_name_score = -1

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
            score   = _linkedin_result_score(result, company)
            title_overlap = _company_overlap(rtitle, company)

            # Check for LinkedIn /in/ profile URLs
            li_match = _extract_linkedin(link) or _extract_linkedin(snippet)
            if li_match and score > best_linkedin_score and (
                title_overlap >= 2 or _looks_like_owner_title(rtitle)
            ):
                linkedin_url = li_match
                best_linkedin_score = score

            # Try to parse name + title from LinkedIn result title
            if score >= 3 and (li_match or "linkedin" in rtitle.lower()):
                f, l, jt = _parse_linkedin_title(rtitle)
                if f and score > best_name_score and (jt or title_overlap >= 2):
                    first_name, last_name, job_title = f, l, jt
                    best_name_score = score

            # Also try extracting email from snippet (rare but possible)
            snippet_emails.extend(_extract_emails(snippet))

        email = _choose_best_email(snippet_emails, domain) or ""

        # -- Step 2: Search for email address --
        if not email:
            for email_q in _email_queries(company, domain):
                email_results = self.searcher.search_google(email_q, num=8)
                time.sleep(self.delay)
                query_emails: list[str] = []

                for result in email_results[:8]:
                    query_emails.extend(_extract_emails(_result_text(result)))

                found = _choose_best_email(query_emails, domain)
                if found:
                    email = found

                if email:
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
