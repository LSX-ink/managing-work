"""News and blog cards: a "Latest news" section for a business website, in the brand colour.

make_news_section turns 1 to 6 posts (title, link, and optionally a date, short summary, photo, tag and reading time)
into a paste-in HTML block. Posts are sorted newest first, dates show as "7 Dec 2026" inside a machine-readable <time>
tag, and the whole card is clickable through its title link (one link per card, so screen readers don't hear "Read
more" six times). Photos load lazily and keep a 16:10 shape so the cards line up. Cards sit three across on a laptop
and stack on a phone, with an optional "See all posts" link. Every colour pair passes WCAG AA. If the newest post is
more than six months old, Alfred says so, because old news makes a business look closed. No JavaScript. Saves news.html
and news-preview.html in Kinetic Web Designs/<name>/web.
"""

import datetime
import html
import re

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on

NAMES = {"make_news_section"}
MAX_POSTS = 6
LINK = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]*)$")
SRC = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]+)$")
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
STALE_DAYS = 183


def when(text: str, i: int) -> datetime.date | None:
    if not text:
        return None
    try:
        return datetime.date.fromisoformat(text[:10])
    except ValueError:
        raise ValueError(f"Give post {i}'s date as year-month-day, e.g. 2026-12-07.") from None


def nice(d: datetime.date) -> str:
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def card(p: dict) -> str:
    e = html.escape
    img = (f'\n    <img class="nw-img" src="{e(p["image"])}" alt="" loading="lazy" decoding="async">'
           if p["image"] else "")
    tag = f'<span class="nw-tag">{e(p["tag"])}</span>' if p["tag"] else ""
    bits = []
    if p["date"]:
        bits.append(f'<time datetime="{p["date"].isoformat()}">{nice(p["date"])}</time>')
    if p["minutes"]:
        bits.append(f'{p["minutes"]} min read')
    meta = f'\n      <p class="nw-meta">{tag}{" · ".join(bits)}</p>' if (tag or bits) else ""
    summary = f'\n      <p class="nw-sum">{e(p["summary"])}</p>' if p["summary"] else ""
    return f"""  <article class="nw-card">{img}
    <div class="nw-body">{meta}
      <h3><a href="{e(p["link"])}">{e(p["title"])}</a></h3>{summary}
    </div>
  </article>"""


def block(d: dict) -> str:
    e = html.escape
    brand = d["brand"]
    tag_bg = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    accent = brand if ratio(brand, "#ffffff") >= AA else fix(brand, "#ffffff", AA)
    cards = "\n".join(card(p) for p in d["posts"])
    intro = f'\n  <p class="nw-intro">{e(d["intro"])}</p>' if d["intro"] else ""
    more = (f'\n  <p class="nw-more"><a href="{e(d["all_link"])}">See all posts</a></p>' if d["all_link"] else "")
    return f"""<!-- News for {e(d["name"])}: paste this block where the latest posts should show. -->
<section class="news" aria-labelledby="nw-title"
         style="--nw-accent:{accent};--nw-tag:{tag_bg};--nw-tag-on:{on(tag_bg)}">
  <style>
    .news {{ font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: #18181b;
            max-width: 72rem; margin: 0 auto; padding: 0 1rem; }}
    .news h2 {{ text-align: center; font-size: clamp(1.75rem, 4.5vw, 2.5rem); margin: 0 0 .5rem; text-wrap: balance; }}
    .nw-intro {{ text-align: center; color: #52525b; margin: 0 auto; max-width: 40rem; line-height: 1.6; }}
    .nw-grid {{ margin-top: 2rem; display: grid; gap: 1.5rem;
               grid-template-columns: repeat(auto-fit, minmax(min(100%, 18rem), 1fr)); }}
    .nw-card {{ position: relative; display: flex; flex-direction: column; background: #fff; border-radius: 1.25rem;
               border: 1px solid #e4e4e7; overflow: hidden; box-shadow: 0 10px 30px rgb(0 0 0 / .06);
               transition: transform .2s, box-shadow .2s; }}
    .nw-card:hover {{ transform: translateY(-4px); box-shadow: 0 18px 40px rgb(0 0 0 / .12); }}
    .nw-card:focus-within {{ outline: 3px solid var(--nw-accent); outline-offset: 3px; }}
    .nw-img {{ width: 100%; aspect-ratio: 16 / 10; object-fit: cover; display: block; background: #f4f4f5; }}
    .nw-body {{ padding: 1.25rem 1.25rem 1.5rem; }}
    .nw-meta {{ margin: 0 0 .6rem; font-size: .875rem; color: #52525b; display: flex; flex-wrap: wrap;
               align-items: center; gap: .5rem; }}
    .nw-tag {{ background: var(--nw-tag); color: var(--nw-tag-on); font-weight: 700; font-size: .75rem;
              padding: .2rem .6rem; border-radius: 999px; letter-spacing: .02em; }}
    .nw-card h3 {{ margin: 0; font-size: 1.2rem; line-height: 1.35; }}
    .nw-card h3 a {{ color: inherit; text-decoration: none; }}
    .nw-card h3 a::after {{ content: ""; position: absolute; inset: 0; }}
    .nw-card h3 a:focus {{ outline: none; }}
    .nw-card:hover h3 a {{ color: var(--nw-accent); }}
    .nw-sum {{ margin: .6rem 0 0; color: #3f3f46; line-height: 1.6; }}
    .nw-more {{ text-align: center; margin: 2rem 0 0; }}
    .nw-more a {{ color: var(--nw-accent); font-weight: 700; }}
    .nw-more a:focus-visible {{ outline: 3px solid var(--nw-accent); outline-offset: 3px; border-radius: 4px; }}
    @media (prefers-reduced-motion: reduce) {{ .nw-card {{ transition: none; }} .nw-card:hover {{ transform: none; }} }}
  </style>
  <h2 id="nw-title">{e(d["title"])}</h2>{intro}
  <div class="nw-grid">
{cards}
  </div>{more}
</section>
"""


def run(settings: Settings, args: dict, today: datetime.date | None = None) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))
    if not name:
        raise ValueError("Give the business name for the news section.")
    brand = colour(args.get("colour") or "")
    raw = args.get("posts") or []
    if isinstance(raw, dict):
        raw = [raw]
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_POSTS:
        raise ValueError(f"Give 1 to {MAX_POSTS} posts.")
    posts = []
    for i, item in enumerate(raw, 1):
        if not isinstance(item, dict):
            raise ValueError(f"Give post {i} as a title and a link.")
        title = clean(item.get("title"))[:120]
        if not title:
            raise ValueError(f"Give post {i} a title.")
        link = clean(item.get("link"))
        if not LINK.match(link):
            raise ValueError(f"Give post {i}'s link as https://... or a site path like /blog/my-post.")
        image = clean(item.get("image"))
        if image and not SRC.match(image):
            raise ValueError(f"Give post {i}'s photo as a https:// address or a site path like /img/post.webp.")
        summary = clean(item.get("summary"))
        if len(summary) > 220:
            raise ValueError(f"Keep post {i}'s summary under 220 letters (one or two sentences).")
        minutes = item.get("minutes") or 0
        if isinstance(minutes, bool) or not isinstance(minutes, int) or not 0 <= minutes <= 90:
            raise ValueError(f"Give post {i}'s reading time as whole minutes (1 to 90).")
        posts.append({"title": title, "link": link, "image": image, "summary": summary, "minutes": minutes,
                      "tag": clean(item.get("tag"))[:24], "date": when(clean(item.get("date")), i)})
    posts.sort(key=lambda p: p["date"] or datetime.date.min, reverse=True)
    all_link = clean(args.get("all_link"))
    if all_link and not LINK.match(all_link):
        raise ValueError("Give the 'see all posts' link as https://... or a site path like /blog.")
    d = {"name": name, "brand": brand, "posts": posts, "all_link": all_link,
         "title": clean(args.get("title"))[:80] or "Latest news", "intro": clean(args.get("intro"))[:240]}
    code = block(d)
    preview = (f"<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               f"content=\"width=device-width, initial-scale=1\">\n<title>{html.escape(name)} | News</title>\n"
               "</head>\n<body style=\"margin:0;padding:56px 0;background:#fafafa\">\n" + code + "</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "news.html").write_text(code, encoding="utf-8")
    (path / "news-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    tips = []
    today = today or datetime.date.today()
    newest = posts[0]["date"]
    if newest and (today - newest).days > STALE_DAYS:
        tips.append(f"The newest post is from {nice(newest)}; old news can make a business look closed, so add a "
                    "fresh post or hide this section.")
    if not any(p["image"] for p in posts):
        tips.append("Add a photo to each post; cards with pictures get far more clicks.")
    word = "post" if len(posts) == 1 else "posts"
    return (f"Made a news section for {name} with {len(posts)} {word}, newest first, in {where}: news.html to paste "
            "into the page and news-preview.html to check it. " + " ".join(tips)).strip()


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_news_section",
        "description": "Make a paste-in 'Latest news' or blog section for a website in the brand colour from 1-6 "
                       "posts (title, link, optional date, summary, photo, tag, reading time). Newest first, whole "
                       "card clickable, three across on laptops and stacked on phones, optional 'See all posts' "
                       "link, no JavaScript. Warns if the newest post is over six months old. Saves news.html and a "
                       "preview in Kinetic Web Designs/<name>/web. Answer in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#c2410c'."},
                "title": {"type": "string", "description": "Heading (default 'Latest news')."},
                "intro": {"type": "string"},
                "all_link": {"type": "string", "description": "Optional link to the full blog, e.g. /blog."},
                "posts": {"type": "array", "description": "1-6 posts.", "items": {
                    "type": "object", "properties": {
                        "title": {"type": "string"},
                        "link": {"type": "string", "description": "https://... or /blog/post-name."},
                        "date": {"type": "string", "description": "YYYY-MM-DD."},
                        "summary": {"type": "string", "description": "One or two sentences."},
                        "image": {"type": "string", "description": "Photo address (https:// or /img/...)."},
                        "tag": {"type": "string", "description": "Short label, e.g. 'Tips'."},
                        "minutes": {"type": "integer", "description": "Reading time in minutes."}},
                    "required": ["title", "link"]}},
            },
            "required": ["name", "colour", "posts"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
