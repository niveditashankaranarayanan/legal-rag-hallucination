"""CourtListener API client: authenticated GET with retries, court check,
date-window search with cursor paging, and opinion text extraction.
Used by step 1 (collection) and step 0 (pre-flight checks)."""

import time
from html.parser import HTMLParser

import requests

API = "https://www.courtlistener.com/api/rest/v4"
BLOCK_TAGS = {"p", "br", "div", "li", "h1", "h2", "h3", "h4", "blockquote", "pre", "tr"}


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        self.parts.append(data)


def html_to_text(html):
    parser = _TextExtractor()
    parser.feed(html)
    lines = (" ".join(line.split()) for line in "".join(parser.parts).splitlines())
    return "\n".join(line for line in lines if line)


class RateLimited(Exception):
    """Raised when CourtListener asks us to wait longer than we are willing to."""

    def __init__(self, wait_seconds):
        super().__init__(f"rate limited for {wait_seconds} seconds")
        self.wait_seconds = wait_seconds


def make_getter(token, requests_per_minute=4, max_wait=600, network_retries=8):
    """Authenticated GET that paces itself under the per-minute limit (free
    accounts get 5/minute, 50/hour, 125/day; memberships get more).

    - Rate-limit waits up to `max_wait` seconds are sat through, checking back
      every 5 minutes, so a membership upgrade mid-wait is picked up quickly.
      Longer waits raise RateLimited so the caller can save and stop.
    - Network drops and server errors are retried with backoff, so an
      overnight run survives a Wi-Fi blip."""
    session = requests.Session()
    session.headers["Authorization"] = f"Token {token}"
    min_interval = 60.0 / requests_per_minute
    last_call = [0.0]

    def get(url, params=None):
        failures = 0
        while True:
            wait = min_interval - (time.time() - last_call[0])
            if wait > 0:
                time.sleep(wait)
            last_call[0] = time.time()
            try:
                r = session.get(url, params=params, timeout=60)
            except requests.RequestException as e:
                failures += 1
                if failures >= network_retries:
                    raise
                pause = min(300, 15 * 2 ** failures)
                print(f"  network error ({type(e).__name__}); retrying in {pause}s")
                time.sleep(pause)
                continue
            if r.status_code == 429:
                retry_after = int(r.headers.get("Retry-After", 0) or 0) or 60
                if retry_after > max_wait:
                    raise RateLimited(retry_after)
                nap = min(retry_after, 300)
                print(f"  rate limited ({retry_after}s left); checking again in {nap}s")
                time.sleep(nap)
                continue
            if r.status_code >= 500:
                failures += 1
                if failures >= network_retries:
                    raise RuntimeError(f"Server error {r.status_code} after {failures} tries: {url}")
                pause = min(300, 15 * 2 ** failures)
                print(f"  HTTP {r.status_code}; retrying in {pause}s")
                time.sleep(pause)
                continue
            r.raise_for_status()
            return r.json()

    return get


def week_windows(after, before):
    """Split the date window into consecutive 7-day windows (ISO date strings)."""
    from datetime import date, timedelta

    start, end = date.fromisoformat(after), date.fromisoformat(before)
    windows = []
    while start <= end:
        stop = min(start + timedelta(days=6), end)
        windows.append((start.isoformat(), stop.isoformat()))
        start = stop + timedelta(days=1)
    return windows


def check_court(get, court):
    try:
        info = get(f"{API}/courts/{court}/")
    except requests.HTTPError as e:
        raise SystemExit(
            f"Court ID '{court}' not found ({e}). Look up the right ID at "
            f"{API}/courts/ and set corpus.court in config.yaml.")
    return info.get("full_name", court)


def search_clusters(get, court, after, before, cap):
    """Page through search results for the court and date window. The date
    range is applied in the query and checked again here, so a bad filter
    can't silently pull in cases from outside the window."""
    params = {
        "type": "o",
        "court": court,
        "q": f"dateFiled:[{after} TO {before}]",
        "order_by": "dateFiled desc",
    }
    url, found, outside = f"{API}/search/", [], 0
    while url and len(found) < cap:
        data = get(url, params)
        params = None  # the "next" URL already carries the query and cursor
        for r in data.get("results", []):
            date = (r.get("dateFiled") or "")[:10]
            if not (after <= date <= before):
                outside += 1
                continue
            found.append({
                "cluster_id": r["cluster_id"],
                "case_name": r.get("caseName") or r.get("caseNameFull") or "",
                "date_filed": date,
                "docket_number": r.get("docketNumber"),
                "court_id": r.get("court_id"),
                "url": "https://www.courtlistener.com" + (r.get("absolute_url") or ""),
                "opinions": [{"id": o["id"], "type": o.get("type")}
                             for o in r.get("opinions", [])],
            })
        print(f"  {len(found)} clusters so far")
        url = data.get("next")
    if outside:
        print(f"  note: dropped {outside} results outside {after} to {before}")
    return found[:cap]


def fetch_opinion_text(get, opinion_id):
    """CourtListener recommends html_with_citations as the most reliable text
    field; fall back to the others when it is empty."""
    op = get(f"{API}/opinions/{opinion_id}/")
    for field in ("html_with_citations", "html", "xml_harvard", "html_lawbox",
                  "html_columbia"):
        if op.get(field):
            return html_to_text(op[field])
    return (op.get("plain_text") or "").strip()
