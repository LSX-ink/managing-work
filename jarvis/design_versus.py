"""Comparison tables: an "Us vs the others" table for a business website, in the brand colour.

make_comparison_table turns 2 to 10 rows (what's compared) and 1 or 2 other options ("Other builders", "DIY") into a
paste-in HTML table where the business's own column is highlighted in the brand colour. Each cell is a tick, a cross or
a short bit of text (e.g. "2 hours" or "£20 a month"). Ticks and crosses are drawn as small SVG icons with words for
screen readers ("Yes" / "No"), so the meaning never relies on colour alone. It's a real <table> with a caption, column
and row headers, so screen readers read each cell with its row and column. On a phone the table keeps its shape and
slides sideways inside its own box (the page itself never scrolls sideways), and the first column stays pinned. Every
colour pair passes WCAG AA. Alfred warns if the business's own column has fewer ticks than a rival, since that table
would argue against them. No JavaScript. Saves comparison.html and comparison-preview.html in
Kinetic Web Designs/<name>/web.
"""

import html

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on

NAMES = {"make_comparison_table"}
MAX_ROWS = 10
YES = {"yes", "y", "true", "tick", "✓", "✔"}
NO = {"no", "n", "false", "cross", "x", "✗", "✘", "-", "—"}
TICK = ('<svg class="cp-icon" viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" focusable="false">'
        '<circle cx="12" cy="12" r="11" fill="{bg}"/><path d="M7 12.5l3.2 3.2L17 9" fill="none" stroke="{fg}" '
        'stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg><span class="cp-sr">Yes</span>')
CROSS = ('<svg class="cp-icon" viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" focusable="false">'
         '<circle cx="12" cy="12" r="11" fill="#f4f4f5"/><path d="M8.5 8.5l7 7M15.5 8.5l-7 7" fill="none" '
         'stroke="#52525b" stroke-width="2.2" stroke-linecap="round"/></svg><span class="cp-sr">No</span>')


def value(v) -> object:
    """True for a tick, False for a cross, otherwise short text."""
    if isinstance(v, bool):
        return v
    text = " ".join(str(v if v is not None else "").split())
    if text.lower() in YES:
        return True
    if text.lower() in NO or not text:
        return False
    if len(text) > 40:
        raise ValueError(f"Keep each cell short (under 40 letters): '{text[:40]}...'")
    return text


def cell(v, tick: str) -> str:
    if v is True:
        return tick
    if v is False:
        return CROSS
    return html.escape(v)


def block(d: dict) -> str:
    e = html.escape
    brand = d["brand"]
    head = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    head_on = on(head)
    accent = brand if ratio(brand, "#ffffff") >= AA else fix(brand, "#ffffff", AA)
    tick = TICK.format(bg=head, fg=head_on)
    cols = [d["name"]] + d["others"]
    th = "".join(f'\n        <th scope="col"{" class=\"cp-us\"" if i == 0 else ""}>{e(c)}</th>'
                 for i, c in enumerate(cols))
    rows = []
    for r in d["rows"]:
        tds = "".join(f'<td{" class=\"cp-us\"" if i == 0 else ""}>{cell(v, tick)}</td>'
                      for i, v in enumerate(r["values"]))
        rows.append(f'      <tr>\n        <th scope="row">{e(r["label"])}</th>{tds}\n      </tr>')
    body = "\n".join(rows)
    intro = f'\n  <p class="cp-intro">{e(d["intro"])}</p>' if d["intro"] else ""
    note = f'\n  <p class="cp-note">{e(d["note"])}</p>' if d["note"] else ""
    return f"""<!-- Comparison table for {e(d["name"])}: paste this block where the comparison should show. -->
<section class="compare" aria-labelledby="cp-title"
         style="--cp-head:{head};--cp-head-on:{head_on};--cp-accent:{accent}">
  <style>
    .compare {{ font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: #18181b;
               max-width: {44 + 12 * len(d["others"])}rem; margin: 0 auto; padding: 0 1rem; }}
    .compare h2 {{ text-align: center; font-size: clamp(1.75rem, 4.5vw, 2.5rem); margin: 0 0 .5rem;
                  text-wrap: balance; }}
    .cp-intro {{ text-align: center; color: #52525b; margin: 0 auto; max-width: 40rem; line-height: 1.6; }}
    .cp-wrap {{ position: relative; margin-top: 2rem; overflow-x: auto; border-radius: 1.25rem;
               border: 1px solid #e4e4e7; background: #fff; box-shadow: 0 10px 30px rgb(0 0 0 / .06); }}
    .cp-wrap:focus-visible {{ outline: 3px solid var(--cp-accent); outline-offset: 3px; }}
    .compare table {{ width: 100%; border-collapse: collapse; min-width: {9 + 7 * len(cols)}rem; }}
    .compare caption {{ position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }}
    .compare th, .compare td {{ padding: .9rem 1rem; text-align: center; border-bottom: 1px solid #e4e4e7;
                               line-height: 1.4; }}
    .compare tbody tr:last-child > * {{ border-bottom: 0; }}
    .compare thead th {{ font-size: .95rem; color: #3f3f46; background: #fafafa; }}
    .compare tbody th {{ text-align: left; font-weight: 600; }}
    .compare tbody th, .compare thead td {{ position: sticky; left: 0; background: #fff; z-index: 1; }}
    .compare thead td {{ background: #fafafa; border-bottom: 1px solid #e4e4e7; }}
    .compare thead th.cp-us {{ background: var(--cp-head); color: var(--cp-head-on); font-size: 1.05rem; }}
    .compare td.cp-us {{ background: color-mix(in srgb, var(--cp-head) 7%, #fff); font-weight: 700; }}
    .compare td {{ color: #3f3f46; }}
    .cp-icon {{ display: inline-block; vertical-align: middle; }}
    .cp-sr {{ position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%);
             white-space: nowrap; }}
    @media (max-width: 40rem) {{
      .compare th, .compare td {{ padding: .75rem .6rem; font-size: .875rem; }}
      .compare tbody th, .compare thead td {{ width: 8.5rem; min-width: 8.5rem; }}
    }}
    .cp-note {{ text-align: center; color: #52525b; font-size: .875rem; margin: 1rem 0 0; }}
  </style>
  <h2 id="cp-title">{e(d["title"])}</h2>{intro}
  <div class="cp-wrap" role="region" aria-labelledby="cp-title" tabindex="0">
    <table>
      <caption>{e(d["title"])}: {e(d["name"])} compared with {e(", ".join(d["others"]))}</caption>
      <thead>
      <tr>
        <td></td>{th}
      </tr>
      </thead>
      <tbody>
{body}
      </tbody>
    </table>
  </div>{note}
</section>
"""


def run(settings: Settings, args: dict) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))[:40]
    if not name:
        raise ValueError("Give the business name for the comparison table.")
    brand = colour(args.get("colour") or "")
    others = args.get("others") or []
    if isinstance(others, str):
        others = [others]
    others = [clean(o)[:30] for o in others if clean(o)] if isinstance(others, list) else []
    if not 1 <= len(others) <= 2:
        raise ValueError("Give 1 or 2 things to compare against, e.g. 'Other builders' and 'DIY'.")
    raw = args.get("rows") or []
    if not isinstance(raw, list) or not 2 <= len(raw) <= MAX_ROWS:
        raise ValueError(f"Give 2 to {MAX_ROWS} rows to compare.")
    rows = []
    for i, item in enumerate(raw, 1):
        if not isinstance(item, dict):
            raise ValueError(f"Give row {i} as a label and a value for each column.")
        label = clean(item.get("label"))[:60]
        if not label:
            raise ValueError(f"Give row {i} a label, e.g. 'Changes live within 2 hours'.")
        vals = item.get("values")
        if not isinstance(vals, list) or len(vals) != len(others) + 1:
            raise ValueError(f"Row {i} needs {len(others) + 1} values: {name} first, then "
                             f"{' and '.join(others)}.")
        rows.append({"label": label, "values": [value(v) for v in vals]})
    d = {"name": name, "brand": brand, "others": others, "rows": rows,
         "title": clean(args.get("title"))[:80] or f"Why choose {name}?",
         "intro": clean(args.get("intro"))[:240], "note": clean(args.get("note"))[:200]}
    code = block(d)
    preview = (f"<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               f"content=\"width=device-width, initial-scale=1\">\n<title>{html.escape(name)} | Comparison</title>\n"
               "</head>\n<body style=\"margin:0;padding:56px 0;background:#fafafa\">\n" + code + "</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "comparison.html").write_text(code, encoding="utf-8")
    (path / "comparison-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    tips = []
    ticks = [sum(r["values"][c] is True for r in rows) for c in range(len(others) + 1)]
    if max(ticks[1:]) > ticks[0]:
        tips.append(f"Careful: {others[ticks[1:].index(max(ticks[1:]))]} gets more ticks than {name}, so this "
                    "table argues against you. Swap in rows where you're stronger.")
    if not d["note"]:
        tips.append("Add a short note saying what the comparison is based on, e.g. 'Typical UK prices, Dec 2026'; "
                    "it keeps the claims fair.")
    return (f"Made a comparison table for {name} against {' and '.join(others)} with {len(rows)} rows in {where}: "
            "comparison.html to paste into the page and comparison-preview.html to check it. "
            + " ".join(tips)).strip()


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_comparison_table",
        "description": "Make a paste-in 'us vs others' comparison table for a website in the brand colour: the "
                       "business's own column is highlighted, cells are ticks, crosses or short text. Real, "
                       "accessible table; slides sideways in its own box on phones with the first column pinned; "
                       "no JavaScript. Warns if a rival gets more ticks. Saves comparison.html and a preview in "
                       "Kinetic Web Designs/<name>/web. Answer in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder and the highlighted column)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#c2410c'."},
                "others": {"type": "array", "items": {"type": "string"},
                           "description": "1-2 things compared against, e.g. ['Other builders', 'DIY']."},
                "rows": {"type": "array", "description": "2-10 rows.", "items": {
                    "type": "object", "properties": {
                        "label": {"type": "string", "description": "What's compared."},
                        "values": {"type": "array", "description": "The business first, then each other option: "
                                   "'yes', 'no' or short text like '2 hours'."}},
                    "required": ["label", "values"]}},
                "title": {"type": "string", "description": "Heading (default 'Why choose <name>?')."},
                "intro": {"type": "string"},
                "note": {"type": "string", "description": "What the comparison is based on."},
            },
            "required": ["name", "colour", "others", "rows"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
