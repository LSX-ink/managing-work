"""Deep research: Alfred searches the web several ways, reads the best pages at once and hands back clean excerpts
with numbered sources, so his answer can say where every fact came from.

Owner, 22 Dec 2026: "get everything on github that improves alfreds research and communication".
Searching uses Claude's free search (claudetools.search: DuckDuckGo, Wikipedia as backup). Each page's main text
comes from trafilatura (Apache-2.0, github.com/adbar/trafilatura), which drops menus, adverts and cookie banners and
also finds the page's date and author; if it isn't installed, Alfred's own reader (webread_extract) is used.
Every link is re-checked as public (webview_common.get_public). Nothing is posted or sent anywhere.
"""

import asyncio
import re
from urllib.parse import urlparse

import httpx

import claudetools
import webread_extract
import webview_common as web
from config import Settings

MAX_PAGES = 6
EXCERPT = 2500
SKIP_HOSTS = ("youtube.com", "youtu.be", "tiktok.com", "instagram.com", "facebook.com", "x.com", "twitter.com",
              "pinterest.", "linkedin.com")


def queries(question: str, extra: list | None = None) -> list[str]:
    """The question itself, any extra angles Alfred gave, and a 'latest' angle for news-like questions."""
    out = [question]
    for q in extra or []:
        q = str(q or "").strip()[:300]
        if q and q.lower() not in {o.lower() for o in out}:
            out.append(q)
    if re.search(r"\b(latest|today|this (week|month|year)|news|current|now|price|202\d)\b", question, re.I) \
            and len(out) < 3:
        out.append(question + " latest")
    return out[:4]


def host(url: str) -> str:
    return urlparse(url).netloc.lower().removeprefix("www.")


def pick(results: list[list[dict]], limit: int) -> list[dict]:
    """Best results across the searches: round-robin so each angle counts, one page per site, no video/social."""
    seen_url, seen_host, out = set(), set(), []
    for i in range(max((len(r) for r in results), default=0)):
        for found in results:
            if i >= len(found):
                continue
            r = found[i]
            url, h = r.get("url", ""), host(r.get("url", ""))
            if not url or url in seen_url or h in seen_host or any(s in h for s in SKIP_HOSTS):
                continue
            seen_url.add(url)
            seen_host.add(h)
            out.append(r)
            if len(out) >= limit:
                return out
    return out


def extract(markup: str, url: str) -> dict | None:
    """Main text, title, date and author of a page with trafilatura, or None if it isn't installed or finds nothing."""
    try:
        import trafilatura
    except ImportError:
        return None
    try:
        text = trafilatura.extract(markup, url=url, include_comments=False, include_tables=True, favor_precision=True)
        meta = trafilatura.extract_metadata(markup, default_url=url)
    except Exception:  # trafilatura is defensive, but a broken page must never stop the research
        return None
    if not text:
        return None
    return {"text": text.strip(), "title": getattr(meta, "title", "") or "", "date": getattr(meta, "date", "") or "",
            "author": getattr(meta, "author", "") or ""}


async def read(http: httpx.AsyncClient, result: dict) -> dict:
    url = result["url"]
    page = {"url": url, "title": result.get("title", ""), "snippet": result.get("snippet", ""), "date": "",
            "author": "", "text": ""}
    try:
        r = await web.get_public(http, url, "web page")
        if "html" not in r.headers.get("content-type", "html").lower():
            return page
        got = await asyncio.to_thread(extract, r.text, str(r.url))
        if got:
            page.update({k: v for k, v in got.items() if v})
        else:
            parsed = await webread_extract.fetch_page(http, url)
            page["text"] = webread_extract.plain(parsed["blocks"])
            page["title"] = parsed.get("title") or page["title"]
    except (ValueError, httpx.HTTPError, KeyError):
        pass
    page["text"] = re.sub(r"\n{3,}", "\n\n", page["text"]).strip()
    return page


def best_part(text: str, question: str, size: int = EXCERPT) -> str:
    """The paragraphs that share the most words with the question, in page order, up to `size` characters."""
    if len(text) <= size:
        return text
    words = {w for w in re.findall(r"[a-z0-9£$%]{3,}", question.lower())}
    paras = [p.strip() for p in text.split("\n") if p.strip()]
    scored = sorted(range(len(paras)), key=lambda i: -len(words & set(re.findall(r"[a-z0-9£$%]{3,}",
                                                                                  paras[i].lower()))))
    keep, total = set(), 0
    for i in scored:
        if total + len(paras[i]) > size and keep:
            continue
        keep.add(i)
        total += len(paras[i])
        if total >= size:
            break
    return "\n".join(paras[i] for i in sorted(keep))[:size]


async def deep_research(http: httpx.AsyncClient, args: dict) -> str:
    question = web.need(args.get("question"), "what to research", 300)
    pages_wanted = min(max(int(args.get("pages") or 4), 1), MAX_PAGES)
    searches = queries(question, args.get("angles"))
    results = await asyncio.gather(*(claudetools.search(http, q, 6) for q in searches), return_exceptions=True)
    results = [r for r in results if isinstance(r, list)]
    chosen = pick(results, pages_wanted)
    if not chosen:
        return f"The free web search found nothing for {question!r} (or it isn't answering). Try other words."
    pages = await asyncio.gather(*(read(http, r) for r in chosen))
    parts = []
    for n, p in enumerate(pages, 1):
        about = " | ".join(x for x in (p["date"] and f"dated {p['date']}", p["author"] and f"by {p['author']}") if x)
        body = best_part(p["text"], question) if p["text"] else f"(Couldn't read the page. Search snippet: {p['snippet']})"
        parts.append(f"[{n}] {p['title'] or host(p['url'])} - {p['url']}" + (f" ({about})" if about else "")
                     + f"\n{body}")
    read_ok = sum(1 for p in pages if p["text"])
    return (f"Research on {question!r}: searched {len(searches)} way{'s' if len(searches) > 1 else ''}, read "
            f"{read_ok} of {len(pages)} pages.\nINSTRUCTION for Alfred: answer from these excerpts only, cite each "
            "fact with its [number], say when sources disagree or look old (check the dates), and say plainly if "
            "they don't answer the question. Never invent a figure.\n\n" + "\n\n".join(parts))


def tool_definitions() -> list[dict]:
    return [{
        "name": "deep_research",
        "description": "Research a question properly: searches the web a few ways at once, reads the best pages "
                       "(one per site, no videos or social media), and returns their main text with dates and "
                       "numbered sources. Use for anything that needs real, current facts: comparisons, prices, "
                       "rules and laws, 'find out about', 'look into', 'research', business or lead research. Cite "
                       "the [numbers] in your answer. Free, nothing is sent anywhere.",
        "input_schema": {
            "type": "object",
            "properties": {
                "question": {"type": "string", "description": "What to find out, in plain words."},
                "angles": {"type": "array", "items": {"type": "string"},
                           "description": "Up to 3 other ways to search for it (other words, a site name, 'UK')."},
                "pages": {"type": "integer", "description": f"How many pages to read, 1-{MAX_PAGES} (default 4)."},
            },
            "required": ["question"],
            "additionalProperties": False,
        },
    }]


NAMES = {"deep_research"}


async def run_tool(name: str, args: dict, settings: Settings, http: httpx.AsyncClient):
    return await deep_research(http, args)
