"""Blog article pages: a ready-to-upload, easy-to-read blog post page for a business website, in the brand colour.

make_article_page turns a title, a date, an author and the post's words into one finished HTML page. The words are
written simply: a blank line starts a new paragraph, "## " starts a heading, "- " a bullet point, "> " a quote, and
**bold** and [link words](https://...) work inside a line. The page gets a comfy reading width and size, the date
and reading time under the title, an optional cover photo, a "Jump to" contents list when there are three or more
headings (each heading gets its own link), a pull-quote style, share links for WhatsApp, Facebook, X, LinkedIn and
email (plain links, no tracking scripts) plus a Copy link button, and a call-to-action box at the end. For Google it
writes the page description, social preview tags and schema.org BlogPosting data. Every colour pair passes WCAG AA.
Saves blog/<post-name>.html in Kinetic Web Designs/<name>/web.
"""

import datetime
import html
import json
import re
from urllib.parse import quote

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on

NAMES = {"make_article_page"}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
LINK = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]*|#[\w-]+)$")
IMAGE = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]+|[\w./-]+\.(?:jpe?g|png|webp|avif))$", re.I)
INLINE = re.compile(r"\*\*(.+?)\*\*|\[([^\]]+)\]\(([^)\s]+)\)")


def slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s if len(s) <= 60 else s[:61].rsplit("-", 1)[0]


def inline(text: str) -> str:
    out, last = [], 0
    for m in INLINE.finditer(text):
        out.append(html.escape(text[last:m.start()]))
        if m.group(1):
            out.append(f"<strong>{html.escape(m.group(1))}</strong>")
        elif LINK.match(m.group(3)):
            ext = ' rel="noopener"' if m.group(3).startswith("https://") else ""
            out.append(f'<a href="{html.escape(m.group(3))}"{ext}>{html.escape(m.group(2))}</a>')
        else:
            raise ValueError(f"The link '{m.group(3)}' should start with https:// or /.")
        last = m.end()
    out.append(html.escape(text[last:]))
    return "".join(out)


def parse(body: str) -> tuple[list[str], list[tuple[str, str]], int]:
    """Turns the simple text into HTML pieces, the list of headings and the word count."""
    parts, heads, words, used = [], [], 0, set()
    for chunk in re.split(r"\n\s*\n", body.strip()):
        lines = [ln.strip() for ln in chunk.strip().splitlines() if ln.strip()]
        if not lines:
            continue
        words += len(re.findall(r"\w+", " ".join(lines)))
        if len(lines) == 1 and lines[0].startswith("## "):
            text = lines[0][3:].strip()
            hid = slug(text) or "part"
            while hid in used:
                hid += "-2"
            used.add(hid)
            heads.append((hid, text))
            parts.append(f'<h2 id="{hid}">{inline(text)}</h2>')
        elif all(ln.startswith("- ") for ln in lines):
            parts.append("<ul>" + "".join(f"<li>{inline(ln[2:].strip())}</li>" for ln in lines) + "</ul>")
        elif all(ln.startswith(">") for ln in lines):
            parts.append(f"<blockquote><p>{inline(' '.join(ln.lstrip('> ').strip() for ln in lines))}</p>"
                         "</blockquote>")
        elif any(ln.startswith("## ") for ln in lines):
            raise ValueError("Put a blank line before and after each '## ' heading.")
        else:
            parts.append(f"<p>{inline(' '.join(lines))}</p>")
    return parts, heads, words


def page(d: dict) -> str:
    e = html.escape
    brand = d["brand"]
    btn = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    btn_on = on(btn)
    accent = brand if ratio(brand, "#ffffff") >= AA else fix(brand, "#ffffff", AA)
    url = d["url"]
    share = quote(url or "", safe="")
    title_q = quote(d["title"], safe="")
    shares = ""
    if url:
        items = [("WhatsApp", f"https://wa.me/?text={title_q}%20{share}"),
                 ("Facebook", f"https://www.facebook.com/sharer/sharer.php?u={share}"),
                 ("X", f"https://x.com/intent/post?text={title_q}&url={share}"),
                 ("LinkedIn", f"https://www.linkedin.com/sharing/share-offsite/?url={share}"),
                 ("Email", f"mailto:?subject={title_q}&body={share}")]
        links = "".join(f'<li><a href="{e(h)}" rel="noopener" target="_blank">{n}'
                        f'<span class="ar-sr"> (opens in a new tab)</span></a></li>' if n != "Email" else
                        f'<li><a href="{e(h)}">{n}</a></li>' for n, h in items)
        shares = (f'\n  <nav class="ar-share" aria-label="Share this post"><p>Share this post</p><ul>{links}'
                  f'<li><button type="button" class="ar-copy" data-url="{e(url)}" hidden>Copy link</button></li>'
                  "</ul></nav>")
    toc = ""
    if len(d["heads"]) >= 3:
        items = "".join(f'<li><a href="#{h}">{inline(t)}</a></li>' for h, t in d["heads"])
        toc = f'\n  <nav class="ar-toc" aria-label="Contents"><p>Jump to</p><ol>{items}</ol></nav>'
    cover = (f'\n  <img class="ar-cover" src="{e(d["image"])}" alt="{e(d["alt"])}" width="1200" height="675" '
             'fetchpriority="high">' if d["image"] else "")
    cta = ""
    if d["cta_link"]:
        cta = (f'\n  <aside class="ar-cta"><p>{e(d["cta_text"])}</p>'
               f'<a href="{e(d["cta_link"])}">{e(d["cta_button"])}</a></aside>')
    author = f' · By {e(d["author"])}' if d["author"] else ""
    ld = {"@context": "https://schema.org", "@type": "BlogPosting", "headline": d["title"],
          "description": d["summary"], "datePublished": d["date"].isoformat(),
          "publisher": {"@type": "Organization", "name": d["name"]}, "wordCount": d["words"]}
    if d["author"]:
        ld["author"] = {"@type": "Person", "name": d["author"]}
    if url:
        ld["mainEntityOfPage"] = url
    if d["image"]:
        ld["image"] = d["image"]
    ld_text = json.dumps(ld, ensure_ascii=False).replace("<", "\\u003c")
    meta = [f'<meta name="description" content="{e(d["summary"])}">',
            '<meta property="og:type" content="article">',
            f'<meta property="og:title" content="{e(d["title"])}">',
            f'<meta property="og:description" content="{e(d["summary"])}">']
    if url:
        meta += [f'<link rel="canonical" href="{e(url)}">', f'<meta property="og:url" content="{e(url)}">']
    if d["image"]:
        meta.append(f'<meta property="og:image" content="{e(d["image"])}">')
    meta.append('<meta name="twitter:card" content="summary_large_image">')
    nice = f"{d['date'].day} {MONTHS[d['date'].month - 1]} {d['date'].year}"
    body = "\n    ".join(d["parts"])
    meta_line = (f'<p class="ar-meta"><time datetime="{d["date"].isoformat()}">{nice}</time> · {d["minutes"]} min '
                 f'read{author}</p>')
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(d["title"])} | {e(d["name"])}</title>
{chr(10).join(meta)}
<script type="application/ld+json">{ld_text}</script>
<style>
  :root {{ --ar-btn: {btn}; --ar-btn-on: {btn_on}; --ar-accent: {accent}; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: #fff; color: #27272a;
         font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }}
  .article {{ max-width: 42rem; margin: 0 auto; padding: 2.5rem 1.25rem 4rem; font-size: 1.125rem;
             line-height: 1.75; overflow-wrap: anywhere; }}
  .ar-back {{ display: inline-block; margin-bottom: 1.5rem; color: var(--ar-accent); font-weight: 600;
             font-size: 1rem; }}
  .article h1 {{ margin: 0 0 .75rem; font-size: clamp(2rem, 6vw, 2.75rem); line-height: 1.15; color: #18181b;
                text-wrap: balance; }}
  .ar-meta {{ margin: 0 0 1.75rem; color: #52525b; font-size: .95rem; }}
  .ar-cover {{ display: block; width: 100%; height: auto; aspect-ratio: 16 / 9; object-fit: cover;
              border-radius: 1rem; margin: 0 0 2rem; }}
  .ar-toc {{ margin: 0 0 2rem; padding: 1rem 1.25rem; border-radius: .9rem; background: #f4f4f5; font-size: 1rem; }}
  .ar-toc p, .ar-share p {{ margin: 0 0 .4rem; font-weight: 700; color: #18181b; }}
  .ar-toc ol {{ margin: 0; padding-left: 1.25rem; }}
  .article h2 {{ margin: 2.25rem 0 .75rem; font-size: 1.6rem; line-height: 1.25; color: #18181b;
                scroll-margin-top: 1.5rem; }}
  .article p {{ margin: 0 0 1.25rem; }}
  .article ul {{ margin: 0 0 1.25rem; padding-left: 1.4rem; }}
  .article li {{ margin: .3rem 0; }}
  .article a {{ color: var(--ar-accent); text-underline-offset: .2em; }}
  .article blockquote {{ margin: 2rem 0; padding: .25rem 0 .25rem 1.25rem; border-left: 4px solid var(--ar-accent);
                        font-size: 1.3rem; line-height: 1.5; font-style: italic; color: #18181b; }}
  .article blockquote p {{ margin: 0; }}
  .ar-cta {{ margin: 2.5rem 0 0; padding: 1.5rem; border-radius: 1rem; background: #f4f4f5; text-align: center; }}
  .ar-cta p {{ margin: 0 0 1rem; font-weight: 600; color: #18181b; }}
  .ar-cta a {{ display: inline-flex; align-items: center; min-height: 3rem; padding: 0 1.5rem; border-radius: 999px;
              background: var(--ar-btn); color: var(--ar-btn-on); font-weight: 700; text-decoration: none; }}
  .ar-share {{ margin: 2.5rem 0 0; padding-top: 1.5rem; border-top: 1px solid #e4e4e7; font-size: 1rem; }}
  .ar-share ul {{ display: flex; flex-wrap: wrap; gap: .5rem; margin: 0; padding: 0; list-style: none; }}
  .ar-share a, .ar-copy {{ display: inline-flex; align-items: center; min-height: 2.75rem; padding: 0 1rem;
                          border: 2px solid #d4d4d8; border-radius: 999px; background: #fff; color: #27272a;
                          font: inherit; font-weight: 600; text-decoration: none; cursor: pointer; }}
  .article a:focus-visible, .ar-copy:focus-visible {{ outline: 3px solid var(--ar-accent); outline-offset: 3px; }}
  .ar-sr {{ position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%);
           white-space: nowrap; }}
  @media print {{ .ar-share, .ar-cta, .ar-back {{ display: none; }} }}
</style>
</head>
<body>
<main>
<article class="article">
  <a class="ar-back" href="{e(d["back"])}">&larr; All posts</a>
  <h1>{e(d["title"])}</h1>
  {meta_line}{cover}{toc}
  <div class="ar-body">
    {body}
  </div>{cta}{shares}
</article>
</main>
<script>
  (() => {{
    const b = document.querySelector(".ar-copy");
    if (!b || !navigator.clipboard) return;
    b.hidden = false;
    b.addEventListener("click", () => navigator.clipboard.writeText(b.dataset.url).then(() => {{
      b.textContent = "Link copied"; setTimeout(() => {{ b.textContent = "Copy link"; }}, 2000);
    }}));
  }})();
</script>
</body>
</html>
"""


def run(settings: Settings, args: dict, today: datetime.date | None = None) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))[:60]
    if not name:
        raise ValueError("Give the business name for the blog post.")
    brand = colour(args.get("colour") or "")
    title = clean(args.get("title"))[:110]
    if not title:
        raise ValueError("Give the post a title, e.g. '5 signs your boiler needs a service'.")
    body = str(args.get("body") or "").replace("\r\n", "\n")[:40000]
    parts, heads, words = parse(body)
    if words < 30:
        raise ValueError("Give the post's words in 'body' (at least a few sentences).")
    today = today or datetime.date.today()
    raw_date = clean(args.get("date"))
    try:
        date = datetime.date.fromisoformat(raw_date[:10]) if raw_date else today
    except ValueError:
        raise ValueError("Give the date as year-month-day, e.g. 2026-12-17.") from None
    summary = clean(args.get("summary"))[:160]
    if not summary:
        first = html.unescape(re.sub(r"<[^>]+>", "", next((p for p in parts if p.startswith("<p>")), "")))
        summary = first if len(first) <= 160 else first[:157].rsplit(" ", 1)[0] + "..."
    url = clean(args.get("url"))
    if url and not url.startswith("https://"):
        raise ValueError("Give the post's full web address, starting https://.")
    image = clean(args.get("image"))
    alt = clean(args.get("alt"))[:140]
    if image and not IMAGE.match(image):
        raise ValueError("Give the cover photo as https://..., /images/... or a file name like cover.jpg.")
    if image and not alt:
        raise ValueError("Describe the cover photo in 'alt' for people who can't see it.")
    cta_link = clean(args.get("cta_link"))
    if cta_link and not LINK.match(cta_link):
        raise ValueError("Give the button link as https://..., /page or #section.")
    back = clean(args.get("back")) or "/blog"
    if not LINK.match(back):
        raise ValueError("Give the 'All posts' link as https://... or /blog.")
    d = {"name": name, "brand": brand, "title": title, "parts": parts, "heads": heads, "words": words,
         "minutes": max(1, round(words / 200)), "date": date, "summary": summary, "url": url, "image": image,
         "alt": alt, "author": clean(args.get("author"))[:60], "cta_link": cta_link, "back": back,
         "cta_text": clean(args.get("cta_text"))[:140] or f"Need a hand? {name} can help.",
         "cta_button": clean(args.get("cta_button"))[:30] or "Get in touch"}
    code = page(d)
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web/blog", create=True)
    file = f"{slug(title) or 'post'}.html"
    (path / file).write_text(code, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    tips = []
    if not url:
        tips.append("Give the post's web address (url) to add share buttons and tell Google which page is the "
                    "real one.")
    if not image:
        tips.append("Add a cover photo; posts with one get far more clicks when shared.")
    if not cta_link:
        tips.append("Add a button link (cta_link, like /contact) so readers can get in touch at the end.")
    if words > 300 and len(heads) < 2:
        tips.append("Break the post up with a few '## ' headings so it's easy to skim.")
    if date > today:
        tips.append("The date is in the future; check it before it goes live.")
    toc = " with a 'Jump to' list" if len(heads) >= 3 else ""
    return (f"Made the blog post '{title}' for {name} ({words} words, {d['minutes']} min read{toc}) as "
            f"{where}/{file}, ready to upload. " + " ".join(tips)).strip()


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_article_page",
        "description": "Make a finished, easy-to-read blog post page for a business website in the brand colour. "
                       "Body is simple text: blank line = new paragraph, '## ' heading, '- ' bullet, '> ' quote, "
                       "**bold**, [words](https://link). Adds date and reading time, cover photo, 'Jump to' list "
                       "(3+ headings), share links + Copy link, an end button, and Google/social tags with "
                       "BlogPosting data. Saves blog/<post>.html in Kinetic Web Designs/<name>/web. Answer in plain "
                       "words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#0f766e'."},
                "title": {"type": "string"},
                "body": {"type": "string", "description": "The post's words in the simple format."},
                "date": {"type": "string", "description": "YYYY-MM-DD (default today)."},
                "author": {"type": "string"},
                "summary": {"type": "string", "description": "One line for Google (default: first paragraph)."},
                "url": {"type": "string", "description": "The post's full https:// address (for sharing)."},
                "image": {"type": "string", "description": "Cover photo (https://, /images/x.jpg or file name)."},
                "alt": {"type": "string", "description": "What the cover photo shows."},
                "cta_text": {"type": "string", "description": "Line in the end box."},
                "cta_link": {"type": "string", "description": "End button link (https://, /page or #section)."},
                "cta_button": {"type": "string", "description": "End button words (default 'Get in touch')."},
                "back": {"type": "string", "description": "'All posts' link (default /blog)."},
            },
            "required": ["name", "colour", "title", "body"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
