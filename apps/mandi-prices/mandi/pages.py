"""Static Marathi price pages: an index plus one page per district.

Looks like the rest of शेतकरी शाळा (www and havaman): deep green, cream
cards, marigold for the price a farmer sells by. One market is one card, one
crop and variety is one row, and the modal price is the biggest thing in it.

Security: plain HTML and one stylesheet, no JavaScript of our own, no forms, and
a Content-Security-Policy that forbids everything outside except Cloudflare Web
Analytics. Every value that came from the API or from config passes through
`esc` on its way in.
The crop picker works without JavaScript: each chip links to an empty anchor
(`#k-onion`) and the stylesheet hides other crops while that anchor is the
`:target`. Browsers without `:has()` simply show every crop. Range bars use
classes (a 20-step scale), not style attributes, which the CSP would block.
"""
from __future__ import annotations

import datetime as dt
import html
import re
import shutil
from pathlib import Path

from mandi import marathi
from mandi.api import norm
from mandi.rows import Price

MARKER = ".mandi-site"
ASSETS = Path(__file__).resolve().parents[1] / "site_assets"
ASSET_FILES = ("logo.webp", "favicon.png", "shala-display-900.woff2", "shala-display-OFL.txt")
# Cloudflare Pages adds its Web Analytics script to the pages when it serves them.
# The two cloudflareinsights.com addresses let it load and report; nothing else may.
CSP = ("default-src 'none'; style-src 'self'; img-src 'self'; font-src 'self'; "
       "script-src https://static.cloudflareinsights.com; "
       "connect-src 'self' https://cloudflareinsights.com; "
       "base-uri 'none'; form-action 'none'")
BAR_STEPS = 20
MAX_CHIPS = 7          # crop chips shown before "आणखी N पिके"
FALLBACK_EMOJI = "🌾"

# The only outside addresses a page links to (never loads).
MAIN_URL = "https://www.shetkarishala.com/"
HAVAMAN_URL = "https://havaman.shetkarishala.com/"
YOUTUBE_URL = "https://www.youtube.com/@shetkarishalaMH"
WHATSAPP_URL = "https://whatsapp.com/channel/0029Vb9XoMeCBtxALIaPTG0G"

STYLE = """\
@font-face { font-family: "Shala Display"; font-style: normal; font-weight: 900;
  font-display: swap; src: url("shala-display-900.woff2") format("woff2"); }
:root { --green: #162719; --deep: #0f1d12; --cream: #FBF4E9; --sand: #F4E6D3;
  --amber: #F2A007; --amber-ink: #9A5800; --leaf: #14512C; --ink: #1A2E1A;
  --muted: #5A5040; --on-green-muted: #B9B5A8; --line: #E6D6BF;
  --up-bg: #DCEFDF; --up: #14512C; --down-bg: #FBE3DE; --down: #9B1C1C;
  --display: "Shala Display", system-ui, "Noto Sans Devanagari", "Nirmala UI", sans-serif;
  color-scheme: dark; }
* { box-sizing: border-box; }
html { background: var(--green); -webkit-text-size-adjust: 100%; }
body { margin: 0; color: var(--cream); background: var(--green); min-height: 100vh;
  display: flex; flex-direction: column;
  font: 500 17px/1.5 system-ui, "Noto Sans Devanagari", "Nirmala UI", "Mangal", sans-serif; }
main.wrap { flex: 1 0 auto; width: 100%; }
a { color: inherit; }
:focus-visible { outline: 3px solid var(--amber); outline-offset: 3px; border-radius: 8px; }
h1, h2, h3, p { margin: 0; }
.wrap { max-width: 720px; margin: 0 auto; padding: 0 16px; }

/* Slim header, as on www.shetkarishala.com */
.top { position: sticky; top: 0; z-index: 20; background: rgba(15, 29, 18, .97);
  border-bottom: 1px solid rgba(251, 244, 233, .12); }
.top .wrap { display: flex; align-items: center; justify-content: space-between; gap: 8px;
  height: 60px; }
.brand { display: flex; align-items: center; gap: 10px; min-height: 48px; text-decoration: none;
  font-family: var(--display); font-weight: 900; font-size: 18px; }
.brand img { border-radius: 50%; box-shadow: 0 0 0 1px rgba(251, 244, 233, .4); }
.pills { display: flex; gap: 8px; }
.pill { display: inline-flex; align-items: center; min-height: 44px; padding: 0 14px;
  border-radius: 999px; text-decoration: none; font-size: 15px;
  box-shadow: inset 0 0 0 1.5px rgba(251, 244, 233, .6); }
.pill.yt { background: var(--amber); color: var(--green); box-shadow: none; font-weight: 700; }
@media (max-width: 359px) { .brand span { display: none; } }

/* Hero band */
.hero { padding: 28px 0 22px; }
.hero h1 { font-family: var(--display); font-weight: 900; font-size: clamp(34px, 10vw, 52px);
  line-height: 1.22; text-wrap: balance; }
.hero .lead { font-size: 19px; margin-top: 8px; }
.muted { color: var(--on-green-muted); font-size: 14px; }
.hero .muted { margin-top: 6px; }
.crumb { font-size: 15px; padding-top: 18px; }
.crumb a { display: inline-flex; align-items: center; min-height: 44px;
  text-decoration: underline; text-decoration-color: rgba(251, 244, 233, .4);
  text-underline-offset: 5px; }
.crumb span[aria-hidden] { margin: 0 6px; }
.district .hero { padding-top: 4px; }

/* District grid, as on havaman */
.dg { list-style: none; margin: 0; padding: 0 0 8px; display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
@media (max-width: 359px) { .dg { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
.dc { display: flex; flex-direction: column; align-items: center; justify-content: center;
  min-height: 64px; padding: 10px 8px; border-radius: 20px; text-align: center;
  background: var(--cream); color: var(--ink); text-decoration: none; font-weight: 700;
  font-size: 16px; line-height: 1.3; box-shadow: 0 6px 18px rgba(0, 0, 0, .25); }
a.dc:hover { background: #fff; }
.dc.off { background: rgba(251, 244, 233, .08); color: var(--on-green-muted); box-shadow: none;
  font-weight: 500; }
.dc.off small { font-size: 13px; }

/* Context bar: district, crop, time. Sticks under the header. */
.ctx { position: sticky; top: 60px; z-index: 10; display: flex; align-items: center; gap: 8px;
  margin: 0 -16px; padding: 8px 16px; min-height: 52px; background: rgba(22, 39, 25, .97);
  border-bottom: 1px solid rgba(251, 244, 233, .12); font-size: 15px; }
.ctx b { font-family: var(--display); font-weight: 900; font-size: 17px; }
.ctx .when { margin-left: auto; color: var(--on-green-muted); font-size: 13px; text-align: right; }
.tag { display: inline-flex; align-items: center; gap: 4px; padding: 3px 10px;
  border-radius: 999px; background: var(--amber); color: var(--green); font-weight: 700;
  font-size: 14px; text-decoration: none; }
.tag.all { background: var(--leaf); color: var(--cream); font-weight: 500; }
.ctx .sb { display: none; }
.ctx .sb .x { display: inline-flex; align-items: center; justify-content: center;
  margin-left: 2px; text-decoration: none; }

/* Crop picker */
.pick { padding: 18px 0 6px; }
.pick h2, .lbl { font-size: 15px; color: var(--on-green-muted); font-weight: 500; margin-bottom: 10px; }
.chips { display: flex; flex-wrap: wrap; gap: 8px; }
.chip { display: inline-flex; align-items: center; gap: 6px; min-height: 56px; padding: 0 18px;
  border-radius: 999px; background: var(--leaf); color: var(--cream); text-decoration: none;
  font-size: 17px; font-weight: 700; }
.chip.ch-all { background: var(--amber); color: var(--green); }
details.more { margin-top: 8px; }
details.more summary { display: inline-flex; align-items: center; min-height: 56px; padding: 0 18px;
  border-radius: 999px; cursor: pointer; list-style: none;
  box-shadow: inset 0 0 0 1.5px rgba(251, 244, 233, .5); font-weight: 700; }
details.more summary::-webkit-details-marker { display: none; }
details.more[open] summary { margin-bottom: 8px; }
.tg { display: block; height: 0; scroll-margin-top: 124px; }

/* Market card */
.m { background: var(--cream); color: var(--ink); border-radius: 24px; padding: 18px 18px 8px;
  margin: 14px 0; box-shadow: 0 10px 28px rgba(0, 0, 0, .28); }
.mh { display: flex; align-items: baseline; justify-content: space-between; gap: 12px;
  padding-bottom: 6px; }
.mh h2 { font-family: var(--display); font-weight: 900; font-size: 22px; line-height: 1.3; }
.mh .d { color: var(--muted); font-size: 14px; white-space: nowrap; }
.r { border-top: 1px solid var(--line); padding: 14px 0 12px; }
.rt { display: flex; flex-wrap: wrap; align-items: baseline; gap: 2px 10px; }
.rt h3 { font-size: 19px; font-weight: 800; }
.rt .v { color: var(--muted); font-size: 14px; }
.lb { display: none; color: var(--muted); font-size: 13px; margin-top: 8px; }
.mh + .r .lb { display: block; }
.mp { font-family: var(--display); font-weight: 900; color: var(--amber-ink);
  font-size: 38px; line-height: 1.2; margin-top: 2px; }
.mp small { font-family: system-ui, "Noto Sans Devanagari", sans-serif; font-weight: 600;
  font-size: 15px; color: var(--muted); margin-left: 4px; }
.rg { margin-top: 10px; }
.bar { position: relative; display: block; height: 10px; margin: 0 9px; border-radius: 5px;
  background: linear-gradient(90deg, #F7DDA3, var(--amber)); }
.bar i { position: absolute; top: -6px; width: 22px; height: 22px; margin-left: -11px;
  border-radius: 50%; background: var(--leaf); box-shadow: 0 0 0 3px var(--cream); }
.ends { display: flex; justify-content: space-between; gap: 8px; margin-top: 8px;
  color: var(--muted); font-size: 14px; }
.ends .hi { text-align: right; }
.one { color: var(--muted); font-size: 14px; margin-top: 6px; }
.st { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
.st:empty { display: none; }
.st span { display: inline-flex; align-items: center; min-height: 30px; padding: 2px 12px;
  border-radius: 999px; font-size: 14px; font-weight: 600; background: var(--sand); color: var(--ink); }
.st .up { background: var(--up-bg); color: var(--up); }
.st .down { background: var(--down-bg); color: var(--down); }
.st .jmp { background: #FCE8C2; color: #6B3D00; }
.st .old { color: var(--muted); font-weight: 500; }

/* Friendly empty state */
.empty { background: var(--sand); color: var(--ink); border-radius: 24px; padding: 22px 20px;
  margin: 14px 0; text-align: center; }
.empty .ico { font-size: 40px; line-height: 1; }
.empty p { font-size: 18px; font-weight: 700; margin-top: 8px; text-wrap: balance; }
.empty .sub { font-size: 15px; font-weight: 500; color: var(--muted); }
.go { display: flex; flex-wrap: wrap; justify-content: center; gap: 8px; margin-top: 14px; }
.go a { display: inline-flex; align-items: center; min-height: 56px; padding: 0 20px;
  border-radius: 999px; background: var(--leaf); color: var(--cream); text-decoration: none;
  font-weight: 700; }

/* Join the WhatsApp channel */
.join { display: flex; align-items: center; gap: 14px; min-height: 64px; margin: 14px 0;
  padding: 12px 18px; border-radius: 20px; background: var(--leaf); color: var(--cream);
  text-decoration: none; }
.join .ico { font-size: 26px; line-height: 1; }
.join b { display: block; font-size: 18px; line-height: 1.35; }
.join small { display: block; font-size: 14px; }
.join .go-on { margin-left: auto; font-size: 22px; }

/* How to read the prices: closed by default, at the very bottom */
details.how { margin: 26px 0 8px; background: rgba(251, 244, 233, .06); border-radius: 20px; }
details.how summary { display: flex; align-items: center; min-height: 56px; padding: 0 18px;
  cursor: pointer; font-weight: 700; }
details.how dl { margin: 0; padding: 0 18px 14px; }
details.how dt { font-weight: 700; margin-top: 10px; }
details.how dd { margin: 0; color: var(--on-green-muted); font-size: 15px; }

/* Footer */
.foot { margin-top: 28px; background: var(--deep); padding: 26px 0 34px;
  border-top: 1px solid rgba(251, 244, 233, .12); }
.fb { display: flex; align-items: center; gap: 12px; }
.fb img { border-radius: 50%; flex: none; box-shadow: 0 0 0 1px rgba(251, 244, 233, .4); }
.fb b { font-family: var(--display); font-weight: 900; font-size: 18px; display: block; }
.foot nav { display: flex; flex-wrap: wrap; gap: 0 22px; margin-top: 10px; }
.foot nav a { display: inline-flex; align-items: center; min-height: 48px;
  text-decoration: underline; text-decoration-color: rgba(251, 244, 233, .4);
  text-underline-offset: 6px; }
.src { color: var(--on-green-muted); font-size: 13px; margin-top: 8px; }

@media (min-width: 768px) {
  .hero { padding: 44px 0 28px; }
  .m { padding: 22px 24px 10px; }
}
@media (prefers-reduced-motion: reduce) { * { scroll-behavior: auto !important;
  transition: none !important; animation: none !important; } }
@media (prefers-reduced-motion: no-preference) { html { scroll-behavior: smooth; } }
"""


def esc(value) -> str:
    return html.escape(str(value), quote=True)


class Districts:
    """Find a district's config entry from any spelling the data uses."""

    def __init__(self, cfg: dict):
        self.items = list(cfg["districts"])
        self._by_name = {}
        for d in self.items:
            for name in [d["name"]] + list(d.get("aliases") or []):
                self._by_name[norm(name)] = d

    def find(self, name: str) -> dict | None:
        return self._by_name.get(norm(name))


def crop_slug(commodity: str) -> str:
    """A safe class and anchor name for a crop: "Red gram/Arhar/Tur(whole)" -> red-gram-arhar-tur-whole."""
    return re.sub(r"[^a-z0-9]+", "-", commodity.lower()).strip("-") or "crop"


def bar_step(price: Price) -> int:
    """Where the modal price sits between min and max, on a 0-20 scale."""
    if price.max == price.min:
        return BAR_STEPS // 2
    return round((price.modal - price.min) / (price.max - price.min) * BAR_STEPS)


def crop_rules(slugs) -> str:
    """Per-crop filter rules: while #k-<crop> is the target, hide other crops."""
    out = []
    for s in sorted(slugs):
        out.append(f"body:has(#k-{s}:target) :is(.r:not(.k-{s}),.m:not(.h-{s})){{display:none}}"
                   f"body:has(#k-{s}:target) .ch-{s}{{background:var(--amber);color:var(--green)}}"
                   f"body:has(#k-{s}:target) .sb-{s}{{display:inline-flex}}\n")
    return ("body:has(.tgc:target) .ch-all{background:var(--leaf);color:var(--cream)}"
            "body:has(.tgc:target) .sb-all{display:none}"
            "body:has(.tgc:target) .r .lb{display:block}\n" + "".join(out))


def bar_rules() -> str:
    return "".join(f".bar .p{i}{{left:{i * 100 // BAR_STEPS}%}}" for i in range(BAR_STEPS + 1)) + "\n"


class View:
    """Everything a page needs to turn a price into Marathi on screen."""

    def __init__(self, cfg: dict, names: marathi.Names):
        self.cfg, self.names = cfg, names
        self.text = cfg["text_mr"]
        self.page = cfg["page_mr"]
        self.hidden = {norm(v) for v in cfg.get("hide_varieties") or []}
        self.grades = {norm(k): v for k, v in (self.page.get("grades") or {}).items()}
        produce = cfg.get("produce_names_mr") or {}
        self.emoji = {norm(k): v for k, v in (produce.get("emoji") or {}).items()}
        markets = cfg.get("market_names_mr") or {}
        self.apmc = (markets.get("apmc_suffix") or "").strip()
        self.private = {norm(k): v for k, v in (markets.get("private_short") or {}).items()}

    def crop(self, commodity: str) -> str:
        return self.names.commodity(commodity)

    def icon(self, commodity: str) -> str:
        return self.emoji.get(norm(commodity), FALLBACK_EMOJI)

    def kind(self, price: Price) -> str:
        """Variety and grade as one plain line, never blank: "लाल · स्थानिक"."""
        variety = price.variety if price.variety and norm(price.variety) not in self.hidden else ""
        parts = [self.names.variety(variety) if variety else self.page["any_variety"]]
        if price.grade and norm(price.grade) not in self.hidden:
            grade = self.grades.get(norm(price.grade)) or self.names.variety(price.grade)
            if grade not in parts:
                parts.append(grade)
        return " · ".join(parts)

    def market(self, market: str, district_mr: str) -> str:
        """The market's name for a heading: no "कृषी उत्पन्न बाजार समिती", no repeated district.

        Private markets use their short town-first heading from private_short.
        """
        if norm(market) in self.private:
            return self.private[norm(market)]
        name = self.names.market(market)
        if self.apmc:
            name = name.replace(" " + self.apmc, "")
        for tail in (f", जि. {district_mr}", f", {district_mr}"):
            if name.endswith(tail) and len(name) > len(tail):
                name = name[: -len(tail)]
        return re.sub(r", ता\. ([^,()]+)$", r" (\1)", name)   # taluka in brackets


def _header(root: str, text: dict) -> str:
    return (f'<header class="top"><div class="wrap">'
            f'<a class="brand" href="{esc(root or "./")}"><img src="{esc(root)}logo.webp" width="38" '
            f'height="38" alt=""><span>{esc(text["brand"])}</span></a>'
            f'<nav class="pills" aria-label="{esc(text["nav_label"])}">'
            f'<a class="pill" href="{HAVAMAN_URL}">{esc(text["nav_weather"])}</a>'
            f'<a class="pill yt" href="{YOUTUBE_URL}">YouTube</a></nav></div></header>')


def _footer(root: str, text: dict) -> str:
    return (f'<footer class="foot"><div class="wrap"><div class="fb">'
            f'<img src="{esc(root)}logo.webp" width="52" height="52" alt="" loading="lazy">'
            f'<p><b>{esc(text["brand"])}</b>{esc(text["footer_line"])}</p></div>'
            f'<nav aria-label="{esc(text["footer_nav"])}"><a href="{MAIN_URL}">{esc(text["footer_main"])}</a>'
            f'<a href="{HAVAMAN_URL}">{esc(text["nav_weather"])}</a></nav>'
            f'<p class="src">{esc(text["source"])}</p></div></footer>')


def _page(title: str, description: str, root: str, body_class: str, main: str, page_text: dict) -> str:
    return f"""<!doctype html>
<html lang="mr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{esc(CSP)}">
<meta name="referrer" content="no-referrer">
<meta name="theme-color" content="#162719">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="icon" href="{esc(root)}favicon.png" type="image/png">
<link rel="preload" href="{esc(root)}shala-display-900.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{esc(root)}style.css">
</head>
<body class="{esc(body_class)}">
{_header(root, page_text)}
<main class="wrap">
{main}
</main>
{_footer(root, page_text)}
</body>
</html>
"""


def _join(page: dict) -> str:
    return (f'<a class="join" href="{WHATSAPP_URL}"><span class="ico" aria-hidden="true">💬</span>'
            f'<span><b>{esc(page["join_title"])}</b><small>{esc(page["join_text"])}</small></span>'
            f'<span class="go-on" aria-hidden="true">→</span></a>')


def _how_to_read(view: View) -> str:
    items = "".join(f"<dt>{esc(term)}</dt><dd>{esc(meaning)}</dd>"
                    for term, meaning in (view.page.get("how_to_read") or {}).items())
    return (f'<details class="how"><summary>{esc(view.page["how_title"])}</summary>'
            f"<dl>{items}</dl></details>")


def _row(price: Price, prev: Price | None, card_date: dt.date, view: View, jumps: set, slug: str) -> str:
    page = view.page
    if price.min == price.max:
        spread = f'<p class="one">{esc(page["one_price"])}</p>'
    else:
        spread = (f'<div class="rg"><span class="bar" aria-hidden="true"><i class="p{bar_step(price)}"></i></span>'
                  f'<p class="ends"><span class="lo">{esc(page["min"])} {esc(marathi.rupees(price.min))}</span>'
                  f'<span class="hi">{esc(page["max"])} {esc(marathi.rupees(price.max))}</span></p></div>')
    chips = []
    if prev is not None:
        delta = price.modal - prev.modal
        if delta > 0:
            chips.append(f'<span class="up">{esc(page["up"].format(amount=marathi.rupees(delta)))}</span>')
        elif delta < 0:
            chips.append(f'<span class="down">{esc(page["down"].format(amount=marathi.rupees(-delta)))}</span>')
        else:
            chips.append(f'<span class="same">{esc(page["same"])}</span>')
    if price.series in jumps:
        chips.append(f'<span class="jmp">⚠ {esc(view.text["jump_mark"])}</span>')
    if price.date < card_date:
        chips.append(f'<span class="old">{esc(page["older"].format(date=marathi.short_date(price.date)))}</span>')
    return (f'<div class="r k-{slug}"><div class="rt"><h3><span aria-hidden="true">{view.icon(price.commodity)}</span> '
            f'{esc(view.crop(price.commodity))}</h3><span class="v">{esc(view.kind(price))}</span></div>'
            f'<p class="lb">{esc(page["modal_label"])}</p>'
            f'<p class="mp">{esc(marathi.rupees(price.modal))}<small>{esc(page["per_quintal"])}</small></p>'
            f'{spread}<p class="st">{"".join(chips)}</p></div>')


def _district_main(name_mr: str, markets: dict[str, list], view: View, jumps: set,
                   now: dt.datetime, short_when: str) -> tuple[str, list[str], set]:
    """The district page body, the crops it lists (for the description) and their slugs."""
    page, text = view.page, view.text
    today = now.date()
    crumb = (f'<nav class="crumb" aria-label="{esc(page["crumb_label"])}"><a href="../">'
             f'{esc(text["all_districts"])}</a><span aria-hidden="true">›</span>'
             f'<span aria-current="page">{esc(name_mr)}</span></nav>')
    hero = f'<div class="hero"><h1>{esc(page["district_heading"].format(district=name_mr))}</h1></div>'

    # Crops by how many markets report them; the same order is used for rows.
    crop_markets: dict[str, set] = {}
    crop_slugs: dict[str, str] = {}
    crop_icon: dict[str, str] = {}
    for market, rows in markets.items():
        for price, _ in rows:
            shown = view.crop(price.commodity)
            crop_markets.setdefault(shown, set()).add(market)
            slug = crop_slug(price.commodity)
            if shown not in crop_slugs or slug < crop_slugs[shown]:
                crop_slugs[shown] = slug
            crop_icon.setdefault(shown, view.icon(price.commodity))
    order = sorted(crop_markets, key=lambda c: (-len(crop_markets[c]), c))
    rank = {c: i for i, c in enumerate(order)}

    sticky = [f'<div class="ctx"><b>{esc(name_mr)}</b>']
    if len(order) > 1:
        sticky.append(f'<span class="tag all sb-all">{esc(page["all_crops"])}</span>')
        for crop in order:
            sticky.append(f'<span class="tag sb sb-{crop_slugs[crop]}">{crop_icon[crop]} {esc(crop)}'
                          f'<a class="x" href="#all" aria-label="{esc(page["clear_crop"])}">✕</a></span>')
    sticky.append(f'<span class="when">{esc(short_when)}</span></div>')

    parts = [crumb, hero, "".join(sticky)]
    if not markets:
        parts.append(f'<section class="empty"><div class="ico" aria-hidden="true">🌾</div>'
                     f'<p>{esc(page["none_today"])}</p><p class="sub">{esc(page["none_at_all"])}</p>'
                     f'<div class="go"><a href="../">{esc(page["see_other"])}</a>'
                     f'<a href="{HAVAMAN_URL}">{esc(page["see_weather"])}</a></div></section>')
        parts.append(_join(page))
        return "\n".join(parts), [], set()

    newest = max(p.date for rows in markets.values() for p, _ in rows)
    if newest < today:
        line = page["none_today_yet"] if now.hour < 12 else page["none_today"]
        parts.append(f'<section class="empty"><div class="ico" aria-hidden="true">🌾</div>'
                     f'<p>{esc(line)}</p><p class="sub">'
                     f'{esc(page["showing_date"].format(date=marathi.short_date(newest)))}</p></section>')

    if len(order) > 1:
        def chip(crop: str) -> str:
            return (f'<a class="chip ch-{crop_slugs[crop]}" href="#k-{crop_slugs[crop]}">'
                    f'<span aria-hidden="true">{crop_icon[crop]}</span>{esc(crop)}</a>')
        first, rest = order[:MAX_CHIPS], order[MAX_CHIPS:]
        picker = (f'<section class="pick" id="pick"><h2>{esc(page["pick_crop"])}</h2><div class="chips">'
                  f'<a class="chip ch-all" href="#all">{esc(page["all_crops"])}</a>'
                  + "".join(chip(c) for c in first) + "</div>")
        if rest:
            picker += (f'<details class="more"><summary>{esc(page["more_crops"].format(n=marathi.digits(len(rest))))}'
                       f'</summary><div class="chips">' + "".join(chip(c) for c in rest) + "</div></details>")
        parts.append(picker + "</section>")
        parts.append('<span id="all" class="tg"></span>'
                     + "".join(f'<span id="k-{crop_slugs[c]}" class="tg tgc"></span>' for c in order))

    def market_key(m: str):
        return (-len(markets[m]), view.market(m, name_mr), m)

    for i, market in enumerate(sorted(markets, key=market_key)):
        if i == 1:   # after the first market's prices: some districts list many markets
            parts.append(_join(page))
        rows = sorted(markets[market], key=lambda r: (rank[view.crop(r[0].commodity)], r[0].commodity,
                                                       r[0].variety, r[0].grade))
        card_date = max(p.date for p, _ in rows)
        has = " ".join(sorted({f"h-{crop_slugs[view.crop(p.commodity)]}" for p, _ in rows}))
        # Two spellings that share a Marathi name share one chip and one slug.
        body = "".join(_row(p, prev, card_date, view, jumps, crop_slugs[view.crop(p.commodity)])
                       for p, prev in rows)
        parts.append(f'<section class="m {has}"><div class="mh"><h2>{esc(view.market(market, name_mr))}</h2>'
                     f'<p class="d">{esc(marathi.short_date(card_date))}</p></div>{body}</section>')
    if len(markets) == 1:
        parts.append(_join(page))
    parts.append(_how_to_read(view))
    return "\n".join(parts), order, set(crop_slugs.values())


def build_site(site_dir: Path, cfg: dict, names: marathi.Names,
               latest: dict[tuple, tuple[Price, Price | None]], changed: set, jumps: set,
               now: dt.datetime) -> dict:
    """Write the whole site from scratch. Returns counts and unknown districts.

    `changed` (new or corrected prices) is no longer marked on the pages, which
    show today's price and its change from yesterday instead; the post still
    lists what changed.
    """
    view = View(cfg, names)
    text, page = view.text, view.page
    districts = Districts(cfg)
    if site_dir.exists():
        if any(site_dir.iterdir()) and not (site_dir / MARKER).exists():
            raise RuntimeError(f"refusing to clear {site_dir}: the pipeline did not create it")
        shutil.rmtree(site_dir)
    site_dir.mkdir(parents=True)
    (site_dir / MARKER).write_text("built by mandi-prices; safe to delete\n", encoding="utf-8")
    for name in ASSET_FILES:
        shutil.copyfile(ASSETS / name, site_dir / name)

    grouped: dict[str, dict[str, list]] = {d["slug"]: {} for d in districts.items}
    grouped["other"] = {}
    unknown: set[str] = set()
    for price, prev in latest.values():
        d = districts.find(price.district)
        slug = d["slug"] if d else "other"
        if not d:
            unknown.add(price.district)
        grouped[slug].setdefault(price.market, []).append((price, prev))

    day, part = marathi.day_part(now, cfg.get("day_parts_mr"))
    updated = text["updated"].format(when=marathi.when(now, cfg.get("day_parts_mr")))
    short_when = f"{marathi.short_date(day)}, {part} {marathi.clock(now)}"
    entries = [(d["slug"], d["mr"], text["district_title"].format(district=d["mr"]))
               for d in districts.items]
    if grouped["other"]:
        entries.append(("other", text["other_title"], text["other_title"]))

    tiles, pages, all_slugs = [], 0, set()
    for slug, short, title in entries:
        markets = grouped[slug]
        main, crops, slugs = _district_main(short, markets, view, jumps, now, short_when)
        all_slugs |= slugs
        if crops:
            description = page["district_description"].format(
                district=short, crops=", ".join(crops[:5]))
        else:
            description = page["district_description_empty"].format(district=short)
        page_dir = site_dir / slug
        page_dir.mkdir()
        (page_dir / "index.html").write_text(
            _page(title, description, "../", "district", main, page), encoding="utf-8")
        pages += 1
        if markets:
            tiles.append(f'<li><a class="dc" href="{esc(slug)}/">{esc(short)}</a></li>')
        else:
            tiles.append(f'<li><span class="dc off">{esc(short)}<small>{esc(page["no_prices_tile"])}</small>'
                         f"</span></li>")

    home = (f'<div class="hero"><h1>{esc(text["site_title"])}</h1>'
            f'<p class="lead">{esc(page["home_lead"])}</p><p class="muted">{esc(updated)}</p></div>'
            f'<h2 class="lbl">{esc(page["pick_district"])}</h2>'
            f'<ul class="dg">{"".join(tiles)}</ul>{_join(page)}')
    (site_dir / "index.html").write_text(
        _page(text["site_title"], page["home_description"], "", "home", home, page), encoding="utf-8")
    (site_dir / "style.css").write_text(STYLE + bar_rules() + crop_rules(all_slugs), encoding="utf-8")
    return {"pages": pages, "unknown_districts": sorted(unknown)}
