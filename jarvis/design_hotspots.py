"""Image hotspots: a photo with numbered dots that open a short note when tapped, like "Hand-built oak counter".

make_image_hotspots turns one photo (a salon floor, a kitchen fit, a product, a garden makeover) and 1-8 points on it
into a paste-in block in the brand colour. Each point is a numbered 44px dot placed by how far across and down the
photo it sits (in %); tapping or clicking it opens a small card with a title and a line of text, placed so it never
runs off the photo, and Esc, tapping elsewhere or the same dot again closes it. A numbered list of the same notes
sits under the photo, so it works on small phones, for screen readers and with JavaScript off, and the open dot's
note is picked out there too. Dots gently pulse to show they can be tapped (still for people who prefer less motion).
Every colour pair passes WCAG AA. Saves hotspots.html and hotspots-preview.html in Kinetic Web Designs/<name>/web.
"""

import html
import re

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on

NAMES = {"make_image_hotspots"}
IMAGE = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]*|[\w./-]+\.(?:jpe?g|png|webp|avif|gif))$", re.I)
MAX_SPOTS = 8


def percent(value, what: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 100:
        raise ValueError(f"Give {what} as a number from 0 to 100 (per cent of the photo).")
    return round(float(value), 1)


def parse_spots(spots) -> list[dict]:
    if not isinstance(spots, list) or not spots:
        raise ValueError("Give 1-8 hotspots, each with x and y (in %), a title and a short line of text.")
    if len(spots) > MAX_SPOTS:
        raise ValueError(f"Keep it to {MAX_SPOTS} hotspots or fewer; more gets crowded on a phone.")
    out = []
    for i, s in enumerate(spots, 1):
        if not isinstance(s, dict):
            raise ValueError("Give each hotspot as x, y, a title and text.")
        title = " ".join(str(s.get("title") or "").split())[:60]
        if not title:
            raise ValueError(f"Hotspot {i} needs a title, e.g. 'Hand-built oak counter'.")
        text = " ".join(str(s.get("text") or "").split())[:200]
        out.append({"x": percent(s.get("x"), f"hotspot {i}'s x"), "y": percent(s.get("y"), f"hotspot {i}'s y"),
                    "title": title, "text": text})
    for i, a in enumerate(out):
        for j, b in enumerate(out[i + 1:], i + 2):
            if abs(a["x"] - b["x"]) < 6 and abs(a["y"] - b["y"]) < 6:
                raise ValueError(f"Hotspots {i + 1} and {j} are almost on top of each other; move one a bit.")
    return out


def block(d: dict) -> str:
    e = html.escape
    brand = d["brand"]
    dot = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    accent = brand if ratio(brand, "#ffffff") >= AA else fix(brand, "#ffffff", AA)
    uid = d["uid"]
    dots, notes, legend = [], [], []
    for n, s in enumerate(d["spots"], 1):
        side = " hs-left" if s["x"] > 55 else ""
        up = " hs-up" if s["y"] > 60 else ""
        body = f"<p>{e(s['text'])}</p>" if s["text"] else ""
        dots.append(f'    <button type="button" class="hs-dot" style="left:{s["x"]}%;top:{s["y"]}%" '
                    f'aria-expanded="false" aria-controls="{uid}-n{n}" aria-label="{n}: {e(s["title"])}">{n}</button>')
        notes.append(f'    <div class="hs-card{side}{up}" id="{uid}-n{n}" style="left:{s["x"]}%;top:{s["y"]}%" '
                     f'hidden><strong>{e(s["title"])}</strong>{body}</div>')
        legend.append(f'    <li id="{uid}-l{n}"><strong>{e(s["title"])}</strong>'
                      f'{" " + e(s["text"]) if s["text"] else ""}</li>')
    heading = f'  <h2 class="hs-h">{e(d["heading"])}</h2>\n' if d["heading"] else ""
    return f"""<section class="hs" id="{uid}"{f' aria-labelledby="{uid}-h"' if d["heading"] else ""}>
<style>
#{uid}{{--hs:{dot};--hs-on:{on(dot)};--hs-ink:{accent};box-sizing:border-box;max-width:60rem;margin:2rem auto;
padding:0 1rem;color:#18181b;font:1rem/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}}
#{uid} *{{box-sizing:border-box}}
#{uid} .hs-h{{margin:0 0 1rem;font-size:clamp(1.4rem,3vw,2rem);line-height:1.2}}
#{uid} .hs-pic{{position:relative;margin:0;border-radius:14px;overflow:visible}}
#{uid} .hs-pic img{{display:block;width:100%;height:auto;border-radius:14px}}
#{uid} .hs-dot{{position:absolute;width:44px;height:44px;margin:-22px 0 0 -22px;border:3px solid #fff;
border-radius:50%;background:var(--hs);color:var(--hs-on);font-family:inherit;font-size:1rem;font-weight:700;
line-height:1;cursor:pointer;
box-shadow:0 2px 10px rgba(0,0,0,.35);animation:{uid}-pulse 2.4s ease-out infinite}}
#{uid} .hs-dot[aria-expanded="true"]{{animation:none;transform:scale(1.1)}}
#{uid} .hs-dot:focus-visible{{outline:3px solid #fff;outline-offset:3px;box-shadow:0 0 0 7px var(--hs)}}
@keyframes {uid}-pulse{{0%{{box-shadow:0 0 0 0 color-mix(in srgb,var(--hs) 60%,transparent)}}
70%{{box-shadow:0 0 0 14px transparent}}100%{{box-shadow:0 0 0 0 transparent}}}}
#{uid} .hs-card{{position:absolute;z-index:2;width:min(16rem,70vw);margin:28px 0 0 -22px;padding:.75rem .9rem;
border-radius:12px;background:#fff;color:#18181b;box-shadow:0 10px 30px rgba(0,0,0,.25)}}
#{uid} .hs-card.hs-left{{transform:translateX(-100%);margin-left:22px}}
#{uid} .hs-card.hs-up{{margin-top:-28px;transform:translateY(-100%)}}
#{uid} .hs-card.hs-left.hs-up{{transform:translate(-100%,-100%)}}
#{uid} .hs-card strong{{display:block;color:var(--hs-ink)}}
#{uid} .hs-card p{{margin:.25rem 0 0;font-size:.95rem}}
#{uid} ol{{margin:1rem 0 0;padding-left:1.5rem}}
#{uid} li{{margin:.35rem 0;padding:.25rem .5rem;border-radius:8px}}
#{uid} li::marker{{color:var(--hs-ink);font-weight:700}}
#{uid} li.hs-on{{background:color-mix(in srgb,var(--hs) 12%,#fff)}}
@media (max-width:599px){{#{uid} .hs-card{{display:none}}}}
@media (prefers-reduced-motion:reduce){{#{uid} .hs-dot{{animation:none}}}}
</style>
{heading}  <figure class="hs-pic">
    <img src="{e(d['image'])}" alt="{e(d['alt'])}" loading="lazy" decoding="async">
{chr(10).join(dots)}
{chr(10).join(notes)}
  </figure>
  <ol class="hs-list">
{chr(10).join(legend)}
  </ol>
<script>
(function () {{
  var box = document.getElementById("{uid}");
  if (!box) return;
  var dots = box.querySelectorAll(".hs-dot");
  function close() {{
    dots.forEach(function (b, i) {{
      b.setAttribute("aria-expanded", "false");
      document.getElementById(b.getAttribute("aria-controls")).hidden = true;
      document.getElementById("{uid}-l" + (i + 1)).classList.remove("hs-on");
    }});
  }}
  dots.forEach(function (b, i) {{
    b.addEventListener("click", function (ev) {{
      ev.stopPropagation();
      var open = b.getAttribute("aria-expanded") === "true";
      close();
      if (open) return;
      b.setAttribute("aria-expanded", "true");
      document.getElementById(b.getAttribute("aria-controls")).hidden = false;
      document.getElementById("{uid}-l" + (i + 1)).classList.add("hs-on");
    }});
  }});
  document.addEventListener("click", function (ev) {{ if (!ev.target.closest(".hs-card")) close(); }});
  document.addEventListener("keydown", function (ev) {{
    if (ev.key !== "Escape") return;
    var open = box.querySelector('.hs-dot[aria-expanded="true"]');
    close();
    if (open) open.focus();
  }});
}})();
</script>
</section>
"""


def run(settings: Settings, args: dict) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))[:60]
    if not name:
        raise ValueError("Give the business name for the hotspot photo.")
    brand = colour(args.get("colour") or "")
    image = clean(args.get("image"))
    if not IMAGE.match(image):
        raise ValueError("Give the photo as an https:// link, a site path like /img/shop.jpg, or a file name.")
    alt = clean(args.get("alt"))[:160]
    if not alt:
        raise ValueError("Describe the photo in a few words (alt text), e.g. 'Inside the salon, looking to the "
                         "window'.")
    spots = parse_spots(args.get("hotspots"))
    heading = clean(args.get("heading"))[:80]
    uid = "hotspots-" + (re.sub(r"[^a-z0-9]+", "-", (heading or alt).lower()).strip("-")[:24] or "photo")
    d = {"brand": brand, "image": image, "alt": alt, "spots": spots, "heading": heading, "uid": uid}
    html_block = block(d)
    preview = ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               "content=\"width=device-width, initial-scale=1\">\n"
               f"<title>{html.escape(name)} | Photo hotspots</title>\n</head>\n<body style=\"margin:0;padding:1rem 0;"
               f"background:#fafafa\">\n{html_block}</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "hotspots.html").write_text(html_block, encoding="utf-8")
    (path / "hotspots-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    tips = []
    if not heading:
        tips.append("Add a heading like 'Take a look around' so people know to tap the dots.")
    if not image.startswith("https://") and not image.startswith("/"):
        tips.append(f"Put {image} next to the page (or give its full link) so the photo shows.")
    return (f"Made a photo with {len(spots)} tap-to-open hotspot{'s' if len(spots) != 1 else ''} for {name} in "
            f"{where}: hotspots.html to paste into the page and hotspots-preview.html to try it. The same notes are "
            f"listed under the photo for phones and screen readers. " + " ".join(tips)).strip()


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_image_hotspots",
        "description": "Make a paste-in photo with numbered tap-to-open hotspots for a website in the brand colour "
                       "(show off a salon, kitchen fit, product or garden): 1-8 dots placed by % across and down, "
                       "each opening a small card with a title and a line of text; Esc or tapping elsewhere closes "
                       "it. A numbered list of the notes sits under the photo for phones, screen readers and no-JS. "
                       "Saves hotspots.html and a preview in Kinetic Web Designs/<name>/web. Answer in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#7c3aed'."},
                "image": {"type": "string", "description": "Photo: https:// link, /site/path.jpg or file name."},
                "alt": {"type": "string", "description": "A few words describing the photo."},
                "heading": {"type": "string", "description": "Optional heading, e.g. 'Take a look around'."},
                "hotspots": {
                    "type": "array",
                    "description": "1-8 points on the photo.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "x": {"type": "number", "description": "% from the left (0-100)."},
                            "y": {"type": "number", "description": "% from the top (0-100)."},
                            "title": {"type": "string", "description": "Short title."},
                            "text": {"type": "string", "description": "One line of detail."},
                        },
                        "required": ["x", "y", "title"],
                    },
                },
            },
            "required": ["name", "colour", "image", "alt", "hotspots"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
