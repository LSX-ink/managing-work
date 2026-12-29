"""Scrolling strip: a band of words or logos gliding slowly across the page ("Skin fades * Beard trims * Hot towels").

make_scrolling_strip turns 3-20 short items (services, places served, promises, or client and supplier logos) into a
paste-in band in the brand colour that loops smoothly and endlessly. It is pure CSS movement (no jumps at the loop
point, because the list is shown twice and the second copy is hidden from screen readers), it pauses while the mouse
is over it or keyboard focus is inside it, and it has a small Pause button, because anything that moves on its own
for more than five seconds must be stoppable (WCAG 2.2.2). For people who prefer less motion it doesn't move at all
and the items simply wrap onto lines. Speed, direction and a light or brand-coloured band can be chosen. Every colour
pair passes WCAG AA. Saves scrolling-strip.html and scrolling-strip-preview.html in Kinetic Web Designs/<name>/web.
"""

import html
import re

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on

NAMES = {"make_scrolling_strip"}
IMAGE = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]+|[\w./-]+\.(?:svg|png|webp|jpe?g|avif))$", re.I)
MIN_ITEMS, MAX_ITEMS = 3, 20
SPEEDS = {"slow": 60, "normal": 40, "fast": 25}  # seconds for one loop of about 8 items
REPEAT_TO = 14  # items in each half of the loop, so it is wider than a big screen


def parse_items(items, kind: str) -> list[dict]:
    if not isinstance(items, list) or not MIN_ITEMS <= len(items) <= MAX_ITEMS:
        raise ValueError(f"Give {MIN_ITEMS}-{MAX_ITEMS} items for the strip.")
    out = []
    for i, item in enumerate(items, 1):
        if kind == "logos":
            if not isinstance(item, dict):
                raise ValueError("Give each logo as an image and the company name.")
            image = " ".join(str(item.get("image") or "").split())
            if not IMAGE.match(image):
                raise ValueError(f"Logo {i} needs an image: an https:// link, a site path or a file like logo.svg.")
            name = " ".join(str(item.get("name") or "").split())[:60]
            if not name:
                raise ValueError(f"Logo {i} needs the company name, so screen readers can say it.")
            out.append({"image": image, "name": name})
        else:
            text = " ".join(str(item.get("text") if isinstance(item, dict) else item or "").split())[:40]
            if not text:
                raise ValueError(f"Item {i} is empty; give a few words like 'Skin fades'.")
            out.append({"text": text})
    return out


def block(d: dict) -> str:
    e = html.escape
    brand = d["brand"]
    uid = d["uid"]
    if d["band"]:
        bg = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
        ink, dot = on(bg), on(bg)
    else:
        bg, ink = "#ffffff", "#18181b"
        dot = brand if ratio(brand, "#ffffff") >= 3 else fix(brand, "#ffffff", 3)  # a shape, so 3:1 is enough
    if d["kind"] == "logos":
        said = "".join(f'<li><img src="{e(x["image"])}" alt="{e(x["name"])}" loading="lazy" decoding="async"></li>'
                       for x in d["items"])
        quiet = "".join(f'<li aria-hidden="true"><img src="{e(x["image"])}" alt="" loading="lazy" decoding="async">'
                        f"</li>" for x in d["items"])
    else:
        said = "".join(f"<li>{e(x['text'])}</li>" for x in d["items"])
        quiet = "".join(f'<li aria-hidden="true">{e(x["text"])}</li>' for x in d["items"])
    # each half must be wider than the widest screen or a gap shows, so short lists repeat (quietly) inside it
    reps = -(-REPEAT_TO // len(d["items"]))
    cells = said + quiet * (reps - 1)
    copy = quiet * reps
    label = f' aria-label="{e(d["label"])}"' if d["label"] else ""
    way = "reverse" if d["direction"] == "right" else "normal"
    return f"""<section class="ms" id="{uid}"{label}>
<style>
#{uid}{{--ms-bg:{bg};--ms-ink:{ink};--ms-dot:{dot};position:relative;box-sizing:border-box;overflow:hidden;
background:var(--ms-bg);color:var(--ms-ink);padding:.9rem 0;font:600 1.05rem/1.3 system-ui,-apple-system,"Segoe UI",
sans-serif;{'' if d['band'] else 'border-block:1px solid #e4e4e7;'}}}
#{uid} *{{box-sizing:border-box}}
#{uid} .ms-track{{display:flex;width:max-content;animation:{uid}-go {d['seconds']}s linear infinite {way}}}
#{uid}:hover .ms-track,#{uid}:focus-within .ms-track,#{uid}.ms-paused .ms-track{{animation-play-state:paused}}
#{uid} ul{{display:flex;align-items:center;gap:0;margin:0;padding:0;list-style:none;flex-shrink:0}}
#{uid} li{{display:flex;align-items:center;white-space:nowrap;padding:0 1.25rem}}
#{uid} li::after{{content:"";width:.45rem;height:.45rem;margin-left:2.5rem;border-radius:50%;background:var(--ms-dot)}}
#{uid} li img{{display:block;height:2.25rem;width:auto;max-width:9rem;object-fit:contain;
{'filter:grayscale(1);opacity:.8' if d['grey'] else ''}}}
#{uid} .ms-logos li::after{{display:none}}
#{uid} .ms-logos li{{padding:0 2rem}}
#{uid} .ms-pause{{position:absolute;z-index:1;right:.5rem;top:50%;transform:translateY(-50%);display:grid;
place-items:center;width:44px;height:44px;border:0;border-radius:50%;background:var(--ms-bg);color:var(--ms-ink);
box-shadow:0 0 0 2px color-mix(in srgb,var(--ms-ink) 35%,transparent);cursor:pointer}}
#{uid} .ms-pause:focus-visible{{outline:3px solid var(--ms-ink);outline-offset:2px}}
#{uid} .ms-pause .ms-play,#{uid}.ms-paused .ms-pause .ms-stop{{display:none}}
#{uid}.ms-paused .ms-pause .ms-play{{display:block}}
@keyframes {uid}-go{{from{{transform:translateX(0)}}to{{transform:translateX(-50%)}}}}
@media (prefers-reduced-motion:reduce){{
#{uid} .ms-track{{animation:none;width:auto}}
#{uid} ul{{flex:1 1 auto;flex-wrap:wrap;justify-content:center;row-gap:.6rem}}
#{uid} .ms-copy,#{uid} .ms-pause,#{uid} li[aria-hidden]{{display:none}}
}}
</style>
  <div class="ms-track">
    <ul class="{'ms-logos' if d['kind'] == 'logos' else 'ms-words'}">{cells}</ul>
    <ul class="ms-copy {'ms-logos' if d['kind'] == 'logos' else 'ms-words'}" aria-hidden="true">{copy}</ul>
  </div>
  <button type="button" class="ms-pause" aria-pressed="false" aria-label="Pause the scrolling strip">\
<svg class="ms-stop" viewBox="0 0 24 24" width="18" height="18" fill="currentColor" aria-hidden="true">\
<rect x="6" y="5" width="4" height="14" rx="1"/><rect x="14" y="5" width="4" height="14" rx="1"/></svg>\
<svg class="ms-play" viewBox="0 0 24 24" width="18" height="18" fill="currentColor" aria-hidden="true">\
<path d="M8 5v14l11-7z"/></svg></button>
<script>
(function () {{
  var box = document.getElementById("{uid}");
  if (!box) return;
  var btn = box.querySelector(".ms-pause");
  btn.addEventListener("click", function () {{
    var paused = box.classList.toggle("ms-paused");
    btn.setAttribute("aria-pressed", paused ? "true" : "false");
    btn.setAttribute("aria-label", paused ? "Play the scrolling strip" : "Pause the scrolling strip");
  }});
}})();
</script>
</section>
"""


def run(settings: Settings, args: dict) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))[:60]
    if not name:
        raise ValueError("Give the business name for the scrolling strip.")
    brand = colour(args.get("colour") or "")
    kind = clean(args.get("kind")).lower() or "words"
    if kind not in ("words", "logos"):
        raise ValueError("Give kind as 'words' (default) or 'logos'.")
    items = parse_items(args.get("items"), kind)
    speed = clean(args.get("speed")).lower() or "normal"
    if speed not in SPEEDS:
        raise ValueError(f"Give speed as {', '.join(SPEEDS)}.")
    direction = clean(args.get("direction")).lower() or "left"
    if direction not in ("left", "right"):
        raise ValueError("Give direction as 'left' (default) or 'right'.")
    style = clean(args.get("style")).lower() or ("light" if kind == "logos" else "band")
    if style not in ("band", "light"):
        raise ValueError("Give style as 'band' (brand colour) or 'light' (white).")
    count = len(items)
    shown = count * -(-REPEAT_TO // count)
    seconds = round(SPEEDS[speed] * shown / 8)  # the pace stays the same however many items there are
    label = clean(args.get("label"))[:80] or ("Some of the people we work with" if kind == "logos" else "")
    uid = "strip-" + (re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:24] or "band")
    d = {"brand": brand, "kind": kind, "items": items, "seconds": seconds, "direction": direction,
         "band": style == "band", "grey": kind == "logos" and args.get("greyscale", True) is not False,
         "label": label, "uid": uid}
    html_block = block(d)
    preview = ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               "content=\"width=device-width, initial-scale=1\">\n"
               f"<title>{html.escape(name)} | Scrolling strip</title>\n</head>\n<body style=\"margin:0;padding:2rem 0;"
               f"background:#fafafa\">\n{html_block}</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "scrolling-strip.html").write_text(html_block, encoding="utf-8")
    (path / "scrolling-strip-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    what = "logos" if kind == "logos" else "items"
    tips = []
    if kind == "logos":
        tips.append("Only show logos of clients or suppliers who are happy to be named.")
        local = [x["image"] for x in items if not x["image"].startswith(("https://", "/"))]
        if local:
            tips.append(f"Put {', '.join(local[:3])}{'...' if len(local) > 3 else ''} next to the page so they show.")
    return (f"Made a scrolling strip for {name} with {count} {what} in {where}: scrolling-strip.html to paste into "
            f"the page and scrolling-strip-preview.html to try it. It glides {direction} ({speed}, {seconds}s a "
            f"loop), pauses on hover, focus or its Pause button, and stays still for people who prefer less motion. "
            + " ".join(tips)).strip()


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_scrolling_strip",
        "description": "Make a paste-in scrolling strip (marquee) for a website in the brand colour: 3-20 short words "
                       "(services, areas, promises) or client/supplier logos gliding slowly in an endless smooth "
                       "loop. Pauses on hover/focus, has a Pause button (WCAG 2.2.2), and stays still and wraps for "
                       "reduced motion. Choose speed, direction and band or light style. Saves scrolling-strip.html "
                       "and a preview in Kinetic Web Designs/<name>/web. Answer in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#b45309'."},
                "kind": {"type": "string", "description": "'words' (default) or 'logos'."},
                "items": {"type": "array", "description": "3-20 short phrases, or logos as {image, name}.",
                          "items": {"anyOf": [{"type": "string"}, {
                              "type": "object", "properties": {"image": {"type": "string"},
                                                               "name": {"type": "string"},
                                                               "text": {"type": "string"}}}]}},
                "speed": {"type": "string", "description": "slow, normal (default) or fast."},
                "direction": {"type": "string", "description": "'left' (default) or 'right'."},
                "style": {"type": "string", "description": "'band' (brand colour, default for words) or 'light'."},
                "greyscale": {"type": "boolean", "description": "Logos in grey (default on)."},
                "label": {"type": "string", "description": "What screen readers hear for the strip."},
            },
            "required": ["name", "colour", "items"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
