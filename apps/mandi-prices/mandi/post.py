"""The Marathi WhatsApp messages: the headline crops' prices, one line per crop,
and a separate weather alert block. To post both, the admin pastes both."""
from __future__ import annotations

import datetime as dt
from collections import Counter

from mandi import marathi
from mandi.api import norm
from mandi.rows import Price


def kind_labels(cfg: dict, names: marathi.Names, prices: list[Price]) -> list[str]:
    """What tells one market's prices for a crop apart: "" when there is only one.

    The variety if they differ, the grade if that is all that differs, or both.
    """
    if len(prices) < 2:
        return [""] * len(prices)
    hidden = {norm(v) for v in cfg.get("hide_varieties") or []}
    grades = {norm(k): v for k, v in (cfg["page_mr"].get("grades") or {}).items()}

    def word(value: str) -> str:
        if not value or norm(value) in hidden:
            return ""
        return grades.get(norm(value)) or names.variety(value)

    varieties = [word(p.variety) for p in prices]
    if len(set(varieties)) == 1:
        return [word(p.grade) for p in prices]
    seen = Counter(varieties)
    return [v if v and seen[v] == 1 else ", ".join(dict.fromkeys(w for w in (v, word(p.grade)) if w))
            for v, p in zip(varieties, prices)]


def build_post(cfg: dict, names: marathi.Names, latest: dict[tuple, tuple[Price, Price | None]],
               now: dt.datetime, note: str = "", jumps: set = frozenset()) -> str:
    """The prices message: highest price first, crops without prices left out."""
    text = cfg["text_mr"]
    crops: list[tuple[str, list[tuple[str, Price, Price | None]]]] = []
    for crop in cfg.get("headline_crops") or []:
        wanted = {norm(c) for c in cfg["crops"][crop]}
        items = []
        for mandi in cfg.get("mandis") or []:
            markets = {norm(m) for m in mandi["market"]}
            found = [(p, prev) for series, (p, prev) in latest.items()
                     if series[1] in markets and series[2] in wanted]
            for (price, prev), kind in zip(found, kind_labels(cfg, names, [p for p, _ in found])):
                place = mandi.get("mr") or names.market(price.market)
                items.append((place + (f" ({kind})" if kind else ""), price, prev))
        if items:
            items.sort(key=lambda item: (-item[1].modal, item[0]))
            crops.append((crop, items))

    # The heading carries the date most prices share; only the others repeat theirs.
    dates = Counter(price.date for _, items in crops for _, price, _ in items)
    heading = max(dates, key=lambda d: (dates[d], d)) if dates else now.date()
    lines = [text["post_header"].format(date=marathi.long_date(heading))]
    if note:
        lines += ["", note]
    lines.append("")
    for crop, items in crops:
        shown = []
        for place, price, prev in items:
            parts = [place, marathi.rupees(price.modal),
                     marathi.change(price.modal - prev.modal if prev else None),
                     "⚠" if price.series in jumps else "",
                     f"({marathi.short_date(price.date)})" if price.date != heading else ""]
            shown.append(" ".join(p for p in parts if p))
        lines.append(f"*{names.crop(crop)}:* " + " · ".join(shown))
    if not crops:
        lines.append(text["post_none"])

    lines.append("")
    base = str((cfg.get("site") or {}).get("base_url") or "").rstrip("/")
    if base:
        lines.append(text["post_links"].format(url=base + "/"))
    lines.append(text["post_footer"])
    if text.get("post_channel"):
        lines.append(text["post_channel"])
    return "\n".join(lines).strip() + "\n"


def build_weather_post(weather: list[str], note: str = "") -> str:
    """The weather message: the alert block, with the admin's note under its title."""
    return "\n".join(weather[:1] + (["", note, ""] if note else []) + weather[1:]).strip() + "\n"
