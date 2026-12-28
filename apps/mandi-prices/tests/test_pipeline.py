"""Tests for the Phase 1 pipeline: checks, snapshot, pages, post, email, CLI."""
import copy
import datetime as dt
import email
import email.policy
import html
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
import unittest.mock
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]  # the monorepo: workflows live at its root
sys.path.insert(0, str(ROOT))

import fetch_mandi_prices  # noqa: E402
from mandi import fetched, marathi, notify, pages, pipeline, rows, state  # noqa: E402
from mandi import api  # noqa: E402
from mandi.api import ApiError  # noqa: E402
from mandi.config import ConfigError, load_config, validate_config  # noqa: E402

CFG = load_config(ROOT / "config.yaml")
IST = pipeline.IST
TODAY = dt.date(2026, 11, 25)


def rec(market="APMC Lasalgaon ", commodity="Onion", variety="Red", grade="Local",
        day=TODAY, modal=4250, lo=None, hi=None, district="Nashik", state_="Maharashtra"):
    return {"state": state_, "district": district, "market": market, "commodity": commodity,
            "variety": variety, "grade": grade, "arrival_date": day.strftime("%d/%m/%Y"),
            "min_price": str(lo if lo is not None else modal - 500),
            "max_price": str(hi if hi is not None else modal + 500),
            "modal_price": str(modal)}


def base_records():
    y = TODAY - dt.timedelta(days=1)
    return [
        rec(day=y, modal=4100), rec(modal=4250),
        rec(variety="Unhali", modal=4000),
        rec(market="APMC Akola", district="Akola", commodity="Soyabean", variety="Yellow",
            grade="FAQ", modal=7900),
        rec(market="APMC  Latur", district="Latur", commodity="Red gram/Arhar/Tur(whole)",
            variety="Other", grade="FAQ", modal=10000),
        rec(market="Pune(Moshi)", district="Pune", commodity="Tomato", variety="Local", modal=1050),
    ]


class Run:
    """A temp workspace that runs the pipeline like the CLI does."""

    def __init__(self, test):
        tmp = tempfile.TemporaryDirectory()
        test.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def __call__(self, records, at="07:00", cfg=CFG, force=False, note="", day=TODAY, weather=None):
        hh, mm = (int(x) for x in at.split(":"))
        opts = pipeline.Options(now=dt.datetime.combine(day, dt.time(hh, mm), IST),
                                site_dir=self.dir / "site", state_path=self.dir / "state.json",
                                force_post=force, note=note, weather=weather)
        source = records if callable(records) else (lambda today, r=records: copy.deepcopy(r))
        return pipeline.run(cfg, source, opts)

    def page(self, slug):
        return (self.dir / "site" / slug / "index.html").read_text(encoding="utf-8")


class MarathiTests(unittest.TestCase):
    def test_indian_grouping_and_digits(self):
        self.assertEqual(marathi.rupees(4250), "₹४,२५०")
        self.assertEqual(marathi.rupees(1234567), "₹१२,३४,५६७")
        self.assertEqual(marathi.rupees(999), "₹९९९")
        self.assertEqual(marathi.change(150), "▲₹१५०")
        self.assertEqual(marathi.change(-1500), "▼₹१,५००")
        self.assertEqual(marathi.change(0), "")
        self.assertEqual(marathi.change(None), "")
        self.assertEqual(marathi.short_date(dt.date(2026, 11, 24)), "२४ नोव्हें")
        self.assertEqual(marathi.long_date(dt.date(2026, 11, 24)), "२४ नोव्हेंबर")

    def test_names_fall_back_to_source_spelling(self):
        names = marathi.Names(CFG)
        self.assertEqual(names.market("APMC  Latur "), "लातूर कृषी उत्पन्न बाजार समिती")
        self.assertEqual(names.market("Brand New Mandi"), "Brand New Mandi")
        self.assertEqual(names.commodity("Dragon fruit"), "Dragon fruit")

    def test_market_names_are_built_in_devanagari(self):
        names = marathi.Names(CFG)
        self.assertEqual(names.market("APMC Akole"), "अकोले कृषी उत्पन्न बाजार समिती")
        self.assertEqual(names.market("Pune(Moshi)"), "पुणे (मोशी)")
        self.assertEqual(names.market("APMC Kalamb (Dharashiv)"), "कळंब (धाराशिव) कृषी उत्पन्न बाजार समिती")
        self.assertEqual(names.market("Dahanu APMC"), "डहाणू कृषी उत्पन्न बाजार समिती")
        self.assertIsNone(names.market_devanagari("APMC Atlantis"))

    def test_every_official_maharashtra_market_has_a_devanagari_name(self):
        names = marathi.Names(CFG)
        lines = (ROOT / "tests" / "fixtures" / "maharashtra_markets.txt").read_text(encoding="utf-8")
        markets = [x for x in lines.splitlines() if x.strip() and not x.startswith("#")]
        self.assertEqual(len(markets), 429)
        missing = [m for m in markets if names.market_devanagari(m) is None]
        self.assertEqual(missing, [])
        latin = [m for m in markets if re.search(r"[A-Za-z]{4,}", names.market(m))]
        self.assertEqual(latin, [], "names should be Devanagari, apart from short initials")

    def test_every_reported_produce_and_variety_has_a_marathi_name(self):
        names = marathi.Names(CFG)
        lines = (ROOT / "tests" / "fixtures" / "maharashtra_produce.txt").read_text(encoding="utf-8")
        entries = [line.split("\t", 1) for line in lines.splitlines() if line and not line.startswith("#")]
        self.assertEqual(len(entries), 113 + 39)
        missing = [(kind, value) for kind, value in entries
                   if not names.has_name("commodities" if kind == "commodity" else "varieties", value)]
        self.assertEqual(missing, [])
        shown = [names.commodity(v) if k == "commodity" else names.variety(v) for k, v in entries]
        latin = [x for x in shown if re.search(r"[A-Za-z]{4,}", x)]
        self.assertEqual(latin, [])

    def test_admin_given_produce_names(self):
        names = marathi.Names(CFG)
        given = {"Seetapal": "सीताफळ", "Bottle gourd": "दुधी भोपळा", "Chikoos(Sapota)": "चिकू",
                 "Chilly Capsicum": "शिमला मिरची", "Drumstick": "शेवगा", "Green Peas": "वाटाणा",
                 "Guar": "गवार", "Mousambi(Sweet Lime)": "मोसंबी", "Pineapple": "अननस",
                 "Sugarcane": "ऊस", "Mango(Raw-Ripe)": "आंबा", "Water Melon": "कलिंगड",
                 "Dry Grapes": "बेदाणे", "Plum": "प्लम"}
        for english, marathi_name in given.items():
            self.assertEqual(names.commodity(english), marathi_name, english)
        self.assertEqual((names.variety("Paddy"), names.variety("Varalaxmi")), ("भात", "वरलक्ष्मी"))

    def test_runs_are_named_by_part_of_day(self):
        parts = CFG["day_parts_mr"]
        at = lambda day, hh, mm=0: dt.datetime(2026, 11, day, hh, mm, tzinfo=IST)
        self.assertEqual(marathi.when(at(26, 0), parts), "२६ नोव्हें २०२६, सकाळ १२:००")
        self.assertEqual(marathi.when(at(25, 6), parts), "२५ नोव्हें २०२६, सकाळ ६:००")
        self.assertEqual(marathi.when(at(25, 11, 59), parts), "२५ नोव्हें २०२६, सकाळ ११:५९")
        self.assertEqual(marathi.when(at(25, 12), parts), "२५ नोव्हें २०२६, दुपार १२:००")
        self.assertEqual(marathi.when(at(25, 17, 45), parts), "२५ नोव्हें २०२६, दुपार ५:४५")
        self.assertEqual(marathi.when(at(25, 18), parts), "२५ नोव्हें २०२६, संध्याकाळ ६:००")
        self.assertEqual(marathi.when(at(25, 23, 30), parts), "२५ नोव्हें २०२६, संध्याकाळ ११:३०")


class ValidationTests(unittest.TestCase):
    def check(self, record):
        return rows.validate([record], CFG, TODAY)

    def test_good_row_passes(self):
        good, bad = self.check(rec())
        self.assertEqual((len(good), bad), (1, []))
        self.assertEqual(good[0].numbers, (3750, 4250, 4750))

    def test_bad_rows_are_rejected_with_reasons(self):
        cases = {
            "modal above max": rec(modal=5000, lo=4000, hi=4500),
            "zero price": rec(modal=0, lo=0, hi=0),
            "not a number": dict(rec(), modal_price="abc"),
            "infinite": dict(rec(), max_price="inf"),
            "above cap": rec(modal=2_000_000, lo=1_900_000, hi=2_100_000),
            "future date": rec(day=TODAY + dt.timedelta(days=1)),
            "too old": rec(day=TODAY - dt.timedelta(days=30)),
            "bad date": dict(rec(), arrival_date="31/02/2026"),
            "other state": rec(state_="Gujarat"),
            "control char": rec(market="APMC\x00Lasalgaon"),
            "too long": rec(market="X" * 200),
            "missing market": rec(market="  "),
        }
        for label, record in cases.items():
            with self.subTest(label):
                good, bad = self.check(record)
                self.assertEqual(good, [], label)
                self.assertEqual(len(bad), 1, label)

    def test_only_today_and_yesterday_are_kept(self):
        self.assertEqual((CFG["fetch"]["days"], CFG["fetch"]["keep_days"]), (2, 2))
        yesterday, two_ago = TODAY - dt.timedelta(days=1), TODAY - dt.timedelta(days=2)
        good, bad = rows.validate([rec(), rec(day=yesterday), rec(day=two_ago)], CFG, TODAY)
        self.assertEqual(sorted(p.date for p in good), [yesterday, TODAY])
        self.assertEqual(len(bad), 1)
        old = rows.Price("Nashik", "M", "Onion", "", "", two_ago, 1, 2, 3)
        merged = state.merge({old.key: old}, good, TODAY, CFG["fetch"]["keep_days"])
        self.assertNotIn(old.key, merged)

    def test_conflicting_duplicates_are_reported(self):
        good, bad = rows.validate([rec(modal=4000), rec(modal=4200)], CFG, TODAY)
        self.assertEqual(len(good), 1)
        self.assertEqual(good[0].modal, 4200)
        self.assertIn("listed twice", bad[0])


class SnapshotTests(unittest.TestCase):
    def test_compare_merge_and_round_trip(self):
        old, _ = rows.validate([rec(modal=4000), rec(variety="Unhali", modal=3900)], CFG, TODAY)
        cur, _ = rows.validate([rec(modal=4100), rec(variety="Unhali", modal=3900),
                                rec(variety="White", modal=4700)], CFG, TODAY)
        prev = {p.key: p for p in old}
        new, changed = state.compare(prev, cur)
        self.assertEqual([p.variety for p in new], ["White"])
        self.assertEqual([(a.modal, b.modal) for a, b in changed], [(4000, 4100)])
        ancient = rows.Price("Nashik", "X", "Onion", "", "", TODAY - dt.timedelta(days=20), 1, 2, 3)
        merged = state.merge({**prev, ancient.key: ancient}, cur, TODAY, 7)
        self.assertNotIn(ancient.key, merged)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "s" / "prices.json"
            state.save(path, merged, "2026-11-25", dt.datetime(2026, 11, 25, 7, tzinfo=IST))
            loaded = state.load(path)
            self.assertEqual(loaded.prices, merged)
            self.assertEqual(loaded.last_post_date, "2026-11-25")

    def test_jump_rule(self):
        a = rows.Price("N", "M", "C", "", "", TODAY, 1, 1000, 2000)
        self.assertTrue(state.is_jump(a, rows.Price("N", "M", "C", "", "", TODAY, 1, 300, 400), 3))
        self.assertTrue(state.is_jump(a, rows.Price("N", "M", "C", "", "", TODAY, 1, 3000, 4000), 3))
        self.assertFalse(state.is_jump(a, rows.Price("N", "M", "C", "", "", TODAY, 1, 600, 900), 3))
        self.assertFalse(state.is_jump(a, None, 3))


class PipelineTests(unittest.TestCase):
    def test_first_run_saves_baseline_and_posts_once(self):
        run = Run(self)
        result = run(base_records(), at="07:00")
        self.assertEqual(result.status, "WARN")
        self.assertIn("baseline", result.warnings[0])
        self.assertIsNotNone(result.post)
        # 13:00, same data: nothing new and the morning post is done.
        later = run(base_records(), at="13:00")
        self.assertIsNone(later.post)
        self.assertEqual(later.summary, ["Nothing new. Nothing to post."])

    def test_new_and_changed_prices_make_a_post(self):
        run = Run(self)
        run(base_records(), at="07:00")
        changed = base_records()
        changed[1] = rec(modal=4400)                                     # corrected
        changed.append(rec(market="APMC Akola", district="Akola", commodity="Cotton",
                           variety="Desi", modal=9600))                  # new
        result = run(changed, at="13:00")
        self.assertIsNotNone(result.post)
        self.assertEqual(result.summary, ["1 new and 1 corrected prices, 2 districts."])
        self.assertIn("₹४,४०० ▲₹३००", result.post)        # 4400 vs yesterday's 4100
        self.assertIn("*कापूस:* अकोला ₹९,६००", result.post)
        # The page shows the corrected price and its change from yesterday.
        self.assertIn("₹४,४००<small>", run.page("nashik"))
        self.assertIn("▲ ₹३०० कालपेक्षा जास्त", run.page("nashik"))

    def test_morning_post_happens_without_changes(self):
        run = Run(self)
        run(base_records(), at="01:00")             # before 07:00: baseline, no post
        result = run(base_records(), at="07:00")
        self.assertIsNotNone(result.post)
        self.assertIn("First message of the day", result.summary[-1])
        self.assertIsNone(run(base_records(), at="19:00").post)

    def test_admin_post_in_the_night_does_not_replace_the_mornings(self):
        run = Run(self)
        run(base_records(), at="01:00")
        self.assertIsNotNone(run(base_records(), at="02:00", force=True).post)
        self.assertIsNotNone(run(base_records(), at="06:00").post)
        self.assertIsNone(run(base_records(), at="06:10").post)

    def test_admin_run_always_posts_with_clean_note(self):
        run = Run(self)
        run(base_records(), at="07:00")
        result = run(base_records(), at="15:00", force=True,
                     note="नवीन व्हिडिओ\x00 आला\x1b[31m")
        self.assertIn("नवीन व्हिडिओ आला[31m", result.post)
        self.assertNotIn("\x00", result.post)
        self.assertNotIn("\x1b", result.post)

    def test_api_failure_is_a_fail_without_post(self):
        def broken(today):
            raise ApiError("HTTP 503: down [https://api.data.gov.in/...api-key=REDACTED]")
        result = Run(self)(broken)
        self.assertEqual(result.status, "FAIL")
        self.assertIsNone(result.post)

    def test_failure_email_names_the_cause(self):
        cases = {403: "REJECTED THE API KEY", 401: "REJECTED THE API KEY", 429: "too many requests",
                 503: "having problems", None: "Could not reach", 400: "returned an error"}
        for status, words in cases.items():
            def source(today, status=status):
                raise ApiError(f"HTTP {status}: x [api-key=REDACTED]", status)
            result = Run(self)(source)
            with self.subTest(status=status):
                self.assertEqual(result.status, "FAIL")
                self.assertIn(words, result.summary[0])
                self.assertIsNone(result.post)

    def test_rejected_key_is_not_retried(self):
        calls = []
        def fetch(url):
            calls.append(url)
            return 403, b'{"error": "Key not authorised"}'
        client = api.Client("secret-key-123456", fetch=fetch, sleep=lambda s: None)
        with self.assertRaises(ApiError) as caught:
            client.get("res", {})
        self.assertEqual((len(calls), caught.exception.status), (1, 403))
        self.assertNotIn("secret-key-123456", str(caught.exception))

    def test_no_usable_rows_is_a_fail(self):
        result = Run(self)([rec(modal=0, lo=0, hi=0)])
        self.assertEqual(result.status, "FAIL")

    def test_run_reports_coverage_stats(self):
        run = Run(self)
        run(base_records())
        result = run(base_records() + [rec(market="APMC Akola", district="Akola",
                                           commodity="Soyabean", variety="Yellow", grade="FAQ",
                                           modal=8100, day=TODAY - dt.timedelta(days=1))], at="13:00")
        self.assertEqual(result.stats["today"], 5)
        self.assertEqual(result.stats["yesterday"], 2)
        self.assertEqual(result.stats["districts_today"], 4)
        self.assertEqual((result.stats["new"], result.stats["corrected"]), (1, 0))
        self.assertEqual(result.stats["post"], "yes")

    def test_unusual_jump_is_flagged(self):
        run = Run(self)
        run(base_records(), at="07:00")
        records = base_records()
        records[1] = rec(modal=41000, lo=40000, hi=42000)   # ten times yesterday
        result = run(records, at="13:00")
        self.assertTrue(any("Unusual jump" in w for w in result.warnings))
        self.assertIn("₹४१,००० ▲₹३६,९०० ⚠", result.post)
        self.assertIn("असामान्य बदल", run.page("nashik"))

    def test_unknown_district_goes_to_other_page_with_warning(self):
        run = Run(self)
        result = run(base_records() + [rec(market="New Mandi", district="Newdistrict")])
        self.assertTrue(any("Unknown district" in w for w in result.warnings))
        self.assertIn("New Mandi", run.page("other"))

    def test_site_folder_not_made_by_pipeline_is_never_deleted(self):
        run = Run(self)
        (run.dir / "site").mkdir()
        (run.dir / "site" / "precious.txt").write_text("keep me")
        with self.assertRaises(RuntimeError):
            run(base_records())
        self.assertTrue((run.dir / "site" / "precious.txt").exists())


class TagCollector(HTMLParser):
    """Parse a page the way a browser would and record every tag and attribute."""

    def __init__(self):
        super().__init__()
        self.tags, self.attrs = set(), []

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)
        self.attrs += [(tag, name, value) for name, value in attrs]


def parse(text):
    collector = TagCollector()
    collector.feed(text)
    return collector


ALLOWED_TAGS = {"html", "head", "meta", "title", "link", "body", "header", "main", "footer",
                "nav", "a", "img", "h1", "h2", "h3", "p", "b", "i", "section", "div", "span",
                "small", "ul", "li", "details", "summary", "dl", "dt", "dd"}
ALLOWED_ATTRS = {"lang", "charset", "name", "content", "http-equiv", "rel", "href", "class", "id",
                 "type", "src", "alt", "width", "height", "loading", "as", "crossorigin",
                 "aria-label", "aria-hidden", "aria-current"}
# The only outside addresses a page may link to. Pages never load anything from outside.
OUTSIDE_LINKS = {"https://www.shetkarishala.com/", "https://havaman.shetkarishala.com/",
                 "https://www.youtube.com/@shetkarishalaMH",
                 "https://whatsapp.com/channel/0029Vb9XoMeCBtxALIaPTG0G"}


class PageSecurityTests(unittest.TestCase):
    HOSTILE = '<script>alert("x")</script><img src=x onerror=alert(1)>'

    def test_hostile_values_are_escaped_everywhere(self):
        run = Run(self)
        hostile = rec(market=self.HOSTILE, commodity='"><svg onload=alert(1)>',
                      variety="<b>", district="Nashik")
        run(base_records() + [hostile])
        for path in (run.dir / "site").rglob("*.html"):
            page = parse(path.read_text(encoding="utf-8"))
            self.assertLessEqual(page.tags, ALLOWED_TAGS, path)
            for tag, name, value in page.attrs:
                self.assertFalse(name.startswith("on"), (path, tag, name))
                self.assertIn(name, ALLOWED_ATTRS, (path, tag, name))
                if name in ("href", "src"):
                    self.assertFalse(re.match(r"^\s*(javascript|data):", value or "", re.I))
                    if re.match(r"^\s*(https?:)?//", value or "", re.I):
                        self.assertEqual(tag, "a", (path, tag, value))
                        self.assertIn(value, OUTSIDE_LINKS, path)
        self.assertIn("&lt;script&gt;", run.page("nashik"))

    def test_every_page_has_csp_and_no_outside_resources(self):
        run = Run(self)
        run(base_records())
        site = run.dir / "site"
        htmls = list(site.rglob("*.html"))
        self.assertEqual(len(htmls), len(CFG["districts"]) + 1)
        for path in htmls:
            text = path.read_text(encoding="utf-8")
            csp = [v for t, n, v in parse(text).attrs if t == "meta" and n == "content"
                   and "default-src" in (v or "")]
            self.assertEqual(len(csp), 1, path)
            self.assertIn("default-src 'none'", csp[0])
            self.assertIn("form-action 'none'", csp[0])
            # Only Cloudflare Web Analytics may run or be contacted.
            self.assertIn("script-src https://static.cloudflareinsights.com;", csp[0])
            self.assertIn("connect-src 'self' https://cloudflareinsights.com;", csp[0])
            self.assertNotRegex(text, r'(src|href)="(https?:)?//(?!(www|havaman)\.shetkarishala\.com/|www\.youtube\.com/@shetkarishalaMH"'
                                      r'|whatsapp\.com/channel/0029Vb9XoMeCBtxALIaPTG0G")', path)
            for tag, name, value in parse(text).attrs:
                if tag in ("link", "img") and name in ("href", "src"):
                    self.assertNotRegex(value, r"^(https?:)?//", path)
            self.assertNotIn("<script", text)
            self.assertNotIn("<form", text)
            self.assertNotIn("style=", text)   # the CSP would block inline styles

    def test_site_brings_its_own_logo_font_and_stylesheet(self):
        run = Run(self)
        run(base_records())
        site = run.dir / "site"
        for name in ("style.css", "logo.webp", "favicon.png", "shala-display-900.woff2",
                     "shala-display-OFL.txt"):
            self.assertTrue((site / name).is_file(), name)
        self.assertIn('url("shala-display-900.woff2")', (site / "style.css").read_text(encoding="utf-8"))


def cards(page):
    """Each market card's heading and its rows' text, in page order."""
    return re.findall(r'<section class="m [^"]*"><div class="mh"><h2>([^<]*)</h2>', page)


class CardTests(unittest.TestCase):
    """One market is one card; one crop and variety is one row with the modal price as hero."""

    def test_market_card_has_modal_price_with_unit_range_and_change(self):
        run = Run(self)
        run(base_records(), at="13:00")
        page = run.page("nashik")
        self.assertEqual(cards(page), ["लासलगाव"])
        self.assertIn('<p class="mp">₹४,२५०<small>/क्विंटल</small></p>', page)
        self.assertIn("किमान ₹३,७५०", page)
        self.assertIn("जास्तीत जास्त ₹४,७५०", page)
        self.assertIn('<i class="p10"></i>', page)          # modal halfway between min and max
        self.assertIn("▲ ₹१५० कालपेक्षा जास्त", page)       # 4,100 yesterday -> 4,250 today
        self.assertEqual(page.count('class="d"'), 1, "the date is written once per card")

    def test_no_previous_price_means_no_change_chip(self):
        run = Run(self)
        run(base_records(), at="13:00")
        page = run.page("akola")
        self.assertNotIn("कालपेक्षा", page)
        self.assertNotIn("कालइतकाच", page)
        self.assertIn('<p class="st"></p>', page)

    def test_falling_and_unchanged_prices(self):
        y = TODAY - dt.timedelta(days=1)
        run = Run(self)
        run([rec(day=y, modal=4100), rec(modal=3900),
             rec(market="APMC Akola", district="Akola", commodity="Wheat", day=y, modal=2500),
             rec(market="APMC Akola", district="Akola", commodity="Wheat", modal=2500)], at="13:00")
        self.assertIn("▼ ₹२०० कालपेक्षा कमी", run.page("nashik"))
        self.assertIn("कालइतकाच भाव", run.page("akola"))

    def test_one_price_shows_no_bar(self):
        run = Run(self)
        run([rec(modal=4000, lo=4000, hi=4000)], at="13:00")
        page = run.page("nashik")
        self.assertIn(CFG["page_mr"]["one_price"], page)
        self.assertNotIn('class="bar"', page)

    def test_row_from_an_older_day_says_so(self):
        y = TODAY - dt.timedelta(days=1)
        run = Run(self)
        run([rec(modal=4250), rec(commodity="Tomato", variety="Local", day=y, modal=900)], at="13:00")
        page = run.page("nashik")
        self.assertIn("२४ नोव्हें चा भाव", page)
        self.assertEqual(re.findall(r'<p class="d">([^<]*)</p>', page), ["२५ नोव्हें"])

    def test_page_shows_short_devanagari_market_name_only(self):
        run = Run(self)
        run(base_records())
        page = run.page("nashik")
        self.assertIn("<h2>लासलगाव</h2>", page)
        self.assertNotIn("APMC", page)
        self.assertNotIn("कृषी उत्पन्न बाजार समिती", page)

    def test_private_markets_get_short_town_first_headings(self):
        run = Run(self)
        run([rec(market="Premium Krushi Utpanna Bazar, Nashik", modal=4000),
             rec(market="Perfect Krishi Market Yard Pvt Ltd, Dist Nashik", modal=4100),
             rec(market="Baphana Agro Market Inc, Niphad, Nashik", modal=4200),
             rec(market="APMC Talegaon Dabhade Tal Mawal Dist Pune", district="Pune", modal=3900)],
            at="13:00")
        self.assertEqual(sorted(cards(run.page("nashik"))),
                         sorted(["नाशिक (प्रीमियम खाजगी बाजार)", "नाशिक (परफेक्ट खाजगी बाजार)",
                                 "निफाड (बाफना खाजगी बाजार)"]))
        self.assertEqual(cards(run.page("pune")), ["तळेगाव दाभाडे (मावळ)"])

    def test_every_market_heading_is_short_and_unique(self):
        view = pages.View(CFG, marathi.Names(CFG))
        lines = (ROOT / "tests" / "fixtures" / "maharashtra_markets.txt").read_text(encoding="utf-8")
        markets = [x for x in lines.splitlines() if x.strip() and not x.startswith("#")]
        heads = {}
        for m in markets:
            heads.setdefault(view.market(m, ""), set()).add(api.norm(m))
        self.assertLessEqual(max(len(h) for h in heads), 40, max(heads, key=len))
        self.assertEqual([h for h, ms in heads.items() if len(ms) > 1], [])
        known = {api.norm(k) for k in CFG["market_names_mr"]["full"]}
        self.assertLessEqual({api.norm(k) for k in CFG["market_names_mr"]["private_short"]}, known)

    def test_biggest_market_comes_first(self):
        run = Run(self)
        run([rec(market="APMC Nasik", modal=4000),
             rec(modal=4100), rec(commodity="Tomato", variety="Local", modal=900)], at="13:00")
        self.assertEqual(cards(run.page("nashik")), ["लासलगाव", "नाशिक"])


class CropPickerTests(unittest.TestCase):
    def records(self):
        return [rec(modal=4250), rec(commodity="Tomato", variety="Local", modal=900),
                rec(market="APMC Nasik", modal=4000), rec(market="APMC Nasik", commodity="Soyabean",
                                                          variety="Yellow", grade="FAQ", modal=4800)]

    def test_chips_link_to_anchors_that_the_stylesheet_filters(self):
        run = Run(self)
        run(self.records(), at="13:00")
        page = run.page("nashik")
        css = (run.dir / "site" / "style.css").read_text(encoding="utf-8")
        chips = re.findall(r'<a class="chip ch-([a-z0-9-]+)" href="#k-\1">', page)
        self.assertEqual(chips[0], "onion", "the crop most markets report comes first")
        self.assertEqual(set(chips), {"onion", "tomato", "soyabean"})
        for slug in chips:
            self.assertIn(f'<span id="k-{slug}" class="tg tgc"></span>', page)
            self.assertIn(f"body:has(#k-{slug}:target) :is(.r:not(.k-{slug}),.m:not(.h-{slug}))", css)
            self.assertIn(f'class="tag sb sb-{slug}"', page)   # the sticky bar names the crop
        self.assertIn('href="#all">' + CFG["page_mr"]["all_crops"], page)
        self.assertIn('class="m h-onion h-soyabean"', page)
        self.assertIn('🧅', page)

    def test_one_crop_needs_no_picker(self):
        run = Run(self)
        run(base_records())
        self.assertNotIn('class="pick"', run.page("akola"))
        self.assertIn('class="ctx"', run.page("akola"))


class EmptyStateTests(unittest.TestCase):
    def test_district_without_any_prices_gets_a_friendly_card_and_links(self):
        run = Run(self)
        run(base_records(), at="13:00")
        page = run.page("gadchiroli")
        self.assertIn('class="empty"', page)
        self.assertIn(CFG["page_mr"]["none_today"], page)
        self.assertIn('href="../"', page)
        self.assertIn('href="https://havaman.shetkarishala.com/"', page)
        home = (run.dir / "site" / "index.html").read_text(encoding="utf-8")
        self.assertIn('<span class="dc off">गडचिरोली<small>भाव नाहीत</small></span>', home)
        self.assertIn('<a class="dc" href="nashik/">नाशिक</a>', home)
        self.assertNotRegex(home, r"बाजार, .* भाव")   # no "N बाजार · N भाव" counts

    def test_no_prices_today_shows_yesterdays_labelled(self):
        y = TODAY - dt.timedelta(days=1)
        run = Run(self)
        run([rec(day=y, modal=4100), rec(market="APMC Akola", district="Akola",
                                         commodity="Wheat", modal=2500)], at="16:00")
        page = run.page("nashik")
        self.assertIn(CFG["page_mr"]["none_today"], page)
        self.assertIn("खाली २४ नोव्हें चे भाव", page)
        self.assertIn("₹४,१००", page)
        self.assertNotIn('class="empty"', run.page("akola"))

    def test_morning_before_prices_says_not_yet(self):
        y = TODAY - dt.timedelta(days=1)
        run = Run(self)
        run([rec(day=y, modal=4100)], at="07:00")
        page = run.page("nashik")
        self.assertIn(CFG["page_mr"]["none_today_yet"], page)
        self.assertNotIn(CFG["page_mr"]["none_today"], page)


class GlossaryTests(unittest.TestCase):
    def test_grades_in_plain_words_and_definitions_at_the_bottom(self):
        run = Run(self)
        run(base_records())
        page = run.page("akola")
        self.assertIn("पिवळा · चांगली प्रत", page)
        self.assertIn(CFG["page_mr"]["modal_label"], page)
        how = page.index('<details class="how">')
        self.assertGreater(how, page.rindex('class="mp"'), "definitions come after every price")
        self.assertLess(how, page.index("<footer"))
        for term in CFG["page_mr"]["how_to_read"]:
            self.assertIn(term, page)

    def test_no_tooltips_popovers_or_instruction_box(self):
        run = Run(self)
        run(base_records())
        page = run.page("akola")
        for gone in ("popover", "<abbr", "<button", 'class="key"', "underline dotted", "टॅप करा"):
            self.assertNotIn(gone, page)
        self.assertNotIn("underline dotted", (run.dir / "site" / "style.css").read_text(encoding="utf-8"))

    def test_post_uses_short_mandi_names_and_no_official_terms(self):
        post_text = Run(self)(base_records()).post
        self.assertIn("लासलगाव (लाल) ₹४,२५०", post_text)
        self.assertNotIn("कृषी उत्पन्न बाजार समिती", post_text)
        self.assertNotIn("FAQ", post_text)


class LayoutTests(unittest.TestCase):
    def test_nothing_but_the_heading_comes_before_the_prices(self):
        run = Run(self)
        run(base_records())
        page = run.page("nashik")
        first_price = page.index('class="mp"')
        source = CFG["page_mr"]["source"]
        self.assertEqual(page.count(source), 1)
        self.assertGreater(page.index(source), first_price)
        self.assertGreater(page.index(source), page.index("<footer"))
        self.assertNotIn("घाऊक", page[:first_price])

    def test_header_footer_and_breadcrumb(self):
        run = Run(self)
        run(base_records())
        page = run.page("nashik")
        header = page[page.index('<header class="top">'):page.index("</header>")]
        self.assertIn("शेतकरी शाळा", header)
        self.assertIn('href="https://havaman.shetkarishala.com/"', header)
        self.assertIn('href="https://www.youtube.com/@shetkarishalaMH"', header)
        self.assertIn('<a href="../">सर्व जिल्हे</a>', page)
        self.assertIn("<h1>नाशिक जिल्हा</h1>", page)
        footer = page[page.index("<footer"):]
        self.assertIn('href="https://www.shetkarishala.com/"', footer)

    def test_every_page_invites_to_whatsapp_once_and_below_the_first_prices(self):
        run = Run(self)
        run(base_records())
        for path in (run.dir / "site").rglob("*.html"):
            page = path.read_text(encoding="utf-8")
            self.assertEqual(page.count('class="join"'), 1, path)
            if 'class="mp"' in page:
                self.assertGreater(page.index('class="join"'), page.index('class="mp"'), path)

    def test_titles_and_marathi_descriptions(self):
        run = Run(self)
        run(base_records())
        page = run.page("nashik")
        self.assertIn("<title>नाशिक जिल्हा: बाजारभाव</title>", page)
        self.assertRegex(page, r'<meta name="description" content="नाशिक जिल्ह्यातील [^"]*कांदा')
        home = (run.dir / "site" / "index.html").read_text(encoding="utf-8")
        self.assertIn("<title>महाराष्ट्र बाजारभाव</title>", home)
        self.assertIn('<meta name="description" content="महाराष्ट्रातील', home)

    def test_every_number_on_screen_carries_its_unit(self):
        run = Run(self)
        run(base_records(), at="13:00")
        page = run.page("nashik")
        self.assertEqual(page.count('class="mp"'), page.count("/क्विंटल</small>"))
        prices = page[page.index("<main"):page.index('<details class="how">')]
        for amount in re.findall(r">([^<>]*[०-९][^<>]*)<", prices):
            if re.search(r"[०-९]{3}", amount) and "नोव्हें" not in amount and ":" not in amount:
                self.assertIn("₹", amount, amount)


class GroupingTests(unittest.TestCase):
    """Every row names its crop, so no cell is ever blank."""

    def records(self):
        return [rec(market="APMC Akola", district="Akola", commodity="Red gram/Arhar/Tur(whole)",
                    variety="Other", grade="FAQ", modal=9850),
                rec(market="APMC Akola", district="Akola", commodity="Red gram/Arhar/Tur(whole)",
                    variety="Other", grade="Non-FAQ", modal=7400),
                rec(market="APMC Akola", district="Akola", commodity="Wheat",
                    variety="Sharbati", grade="FAQ", modal=3950)]

    def test_crop_name_on_every_row_with_a_variety_label(self):
        run = Run(self)
        run(self.records())
        page = run.page("akola")
        self.assertEqual(page.count("</span> तूर</h3>"), 2)
        self.assertIn('<span class="v">सर्व प्रकार · चांगली प्रत</span>', page)
        self.assertIn('<span class="v">सर्व प्रकार · हलकी प्रत</span>', page)
        self.assertIn('<span class="v">शरबती · चांगली प्रत</span>', page)

    def test_other_variety_is_hidden_but_real_varieties_show(self):
        run = Run(self)
        result = run(self.records())
        page = run.page("akola")
        self.assertNotIn("इतर", page)
        self.assertIn("शरबती", page)
        self.assertIn("*तूर:* अकोला (चांगली प्रत) ₹९,८५० · अकोला (हलकी प्रत) ₹७,४००", result.post)
        self.assertIn("*गहू:* अकोला ₹३,९५०\n", result.post)      # one price: no variety needed
        self.assertNotIn("इतर", result.post)


class PostTests(unittest.TestCase):
    def test_links_only_when_base_url_set(self):
        cfg = copy.deepcopy(CFG)
        cfg["site"]["base_url"] = ""
        cfg["text_mr"]["post_channel"] = ""
        self.assertNotIn("http", Run(self)(base_records(), cfg=cfg).post)
        cfg["site"]["base_url"] = "https://example.github.io/mandi-prices"
        post_text = Run(self)(base_records(), cfg=cfg).post
        self.assertIn("https://example.github.io/mandi-prices/", post_text)
        self.assertNotIn("mandi-prices//", post_text)

    def test_post_ends_with_link_then_channel_line(self):
        lines = Run(self)(base_records()).post.splitlines()
        link = CFG["text_mr"]["post_links"].format(url=CFG["site"]["base_url"])
        self.assertIn(link, lines)
        self.assertEqual(lines[-1], CFG["text_mr"]["post_channel"])

    def test_whole_message(self):
        """Dearest first, a variety only where a market has two, crops without prices left out."""
        y = TODAY - dt.timedelta(days=1)
        records = base_records() + [
            rec(market="APMC Akola", district="Akola", modal=4300),
            rec(market="APMC Pune", district="Pune", modal=2000, day=y)]
        self.assertEqual(Run(self)(records).post, "\n".join([
            "*बाजारभाव, २५ नोव्हेंबर* (₹/क्विंटल)",
            "",
            "*सोयाबीन:* अकोला ₹७,९००",
            "*कांदा:* अकोला ₹४,३०० · लासलगाव (लाल) ₹४,२५० ▲₹१५० · लासलगाव (उन्हाळी) ₹४,००० "
            "· पुणे ₹२,००० (२४ नोव्हें)",
            "*तूर:* लातूर ₹१०,०००",
            "",
            "सर्व भाव: https://bajarbhav.shetkarishala.com/",
            "विक्रीपूर्वी बाजार समितीत खात्री करा.",
            CFG["text_mr"]["post_channel"], ""]))

    def test_same_variety_in_two_grades_shows_both_words(self):
        akola = dict(market="APMC Akola", district="Akola", commodity="Soyabean")
        post_text = Run(self)([rec(**akola, variety="Yellow", grade="FAQ", modal=7000),
                               rec(**akola, variety="Yellow", grade="Non-FAQ", modal=6000),
                               rec(**akola, variety="Black", grade="FAQ", modal=5000)]).post
        labels = re.findall(r"अकोला \(([^)]*)\)", post_text)
        self.assertEqual(len(set(labels)), 3, labels)
        self.assertTrue(labels[0].endswith(", चांगली प्रत"), labels)
        self.assertNotIn(",", labels[2])

    def test_no_headline_prices_says_so(self):
        post_text = Run(self)([rec(market="Pune(Moshi)", district="Pune", commodity="Tomato")]).post
        self.assertIn(CFG["text_mr"]["post_none"], post_text)
        self.assertIn("२५ नोव्हेंबर", post_text)


class ConfigTests(unittest.TestCase):
    def broken(self, change):
        cfg = copy.deepcopy(CFG)
        change(cfg)
        with self.assertRaises(ConfigError):
            validate_config(cfg)

    def test_rejects_bad_settings(self):
        self.broken(lambda c: c["schedule"].update(give_up_ist="05:00"))
        self.broken(lambda c: c["schedule"].update(retry_minutes=0))
        self.broken(lambda c: c["schedule"].update(first_run_ist="7am"))
        self.broken(lambda c: c["site"].update(base_url="http://insecure.example"))
        self.broken(lambda c: c["site"].update(base_url="https://x.io/\"><script>"))
        self.broken(lambda c: c["districts"].append({"name": "X", "slug": "../etc", "mr": "x"}))
        self.broken(lambda c: c["districts"].append({"name": "Pune", "slug": "pune2", "mr": "x"}))
        self.broken(lambda c: c["headline_crops"].append("saffron"))
        self.broken(lambda c: c["text_mr"].pop("post_header"))


class NotifyTests(unittest.TestCase):
    ENV = {"SMTP_HOST": "smtp.example.com", "SMTP_USER": "bot@example.com",
           "SMTP_PASSWORD": "pw-secret-123456", "MAIL_FROM": "bot@example.com",
           "MAIL_TO": "admin@example.com", "DATA_GOV_IN_API_KEY": "key-secret-abcdef"}

    def report(self, **kw):
        return notify.Report(status="WARN", when="25 Nov 7:00 am", posts={"prices": "पोस्ट\n"}, **kw)

    def test_secrets_are_scrubbed_from_email(self):
        r = self.report(warnings=["error mentioning key-secret-abcdef and pw-secret-123456"])
        text = bytes(notify.message(r, self.ENV)).decode("utf-8", "replace")
        self.assertNotIn("key-secret-abcdef", text)
        self.assertNotIn("pw-secret-123456", text)

    def test_body_holds_post_between_markers(self):
        body = notify.body(self.report())
        self.assertIn(notify.post_start("prices") + "\nपोस्ट\n" + notify.POST_END, body)

    def test_whole_email(self):
        r = notify.Report(status="OK", when="22 Dec 6:26 am", posts={"weather": "W\n", "prices": "P\n"},
                          summary=["1,056 new prices, 34 districts."], to_fix=["Plum", "Paddy"],
                          info=["Pages built: 35"], log_url="https://example.com/1")
        self.assertEqual(notify.subject(r), "✅ Prices and weather ready to post, 22 Dec 6:26 am")
        self.assertEqual(notify.body(r), "\n".join([
            "1,056 new prices, 34 districts.", "",
            "--- PRICES: copy below ---", "P", "--- end ---", "",
            "--- WEATHER: copy below ---", "W", "--- end ---", "",
            "To fix: 2 names still in English (Plum, Paddy)",
            "Log: https://example.com/1", ""]))

    def test_quiet_email_is_two_lines(self):
        r = notify.Report(status="OK", when="21 Dec 9:27 pm", summary=["Nothing new. Nothing to post."],
                          to_fix=["Plum"], info=["Pages built: 35"], log_url="https://example.com/1")
        self.assertEqual(notify.subject(r), "✅ Nothing to post, 21 Dec 9:27 pm")
        self.assertEqual(notify.body(r), "Nothing new. Nothing to post.\n\nLog: https://example.com/1\n")

    def test_problems_come_before_the_messages(self):
        r = self.report(summary=["S"], warnings=[f"w{i}" for i in range(50)], info=["Pages built: 35"])
        self.assertEqual(notify.subject(r), "⚠️ Prices ready to post, please check, 25 Nov 7:00 am")
        body = notify.body(r)
        self.assertLess(body.index("- w0"), body.index(notify.post_start("prices")))
        self.assertIn("...and 10 more in the run log", body)
        self.assertNotIn("Pages built", body)
        log = notify.body(r, full=True)          # the log keeps what the email leaves out
        self.assertIn("- w49", log)
        self.assertIn("Pages built: 35", log)
        self.assertIn("Status: WARN", log)
        failed = notify.Report(status="FAIL", when="21 Dec 3:20 am")
        self.assertEqual(notify.subject(failed), "❌ Price run failed, 21 Dec 3:20 am")
        failed.posts = {"weather": "W"}
        self.assertEqual(notify.subject(failed), "❌ Price run failed, weather ready to post, 21 Dec 3:20 am")

    def test_time_stamp(self):
        for hour, words in ((0, "12:05 am"), (6, "6:05 am"), (12, "12:05 pm"), (18, "6:05 pm")):
            self.assertEqual(notify.stamp(dt.datetime(2026, 12, 2, hour, 5)), f"2 Dec {words}")

    def test_send_uses_tls_and_logs_in(self):
        calls = []

        class FakeSMTP:
            def __init__(self, host, port, **kw):
                calls.append(("connect", host, port, "context" in kw))
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False
            def starttls(self, context):
                calls.append(("starttls",))
            def login(self, user, pw):
                calls.append(("login", user))
            def send_message(self, msg):
                calls.append(("send", msg["To"]))

        notify.send(self.report(), self.ENV, smtp_ssl=FakeSMTP, smtp=FakeSMTP)
        self.assertEqual(calls[0], ("connect", "smtp.example.com", 465, True))
        notify.send(self.report(), {**self.ENV, "SMTP_PORT": "587"}, smtp_ssl=FakeSMTP, smtp=FakeSMTP)
        self.assertIn(("starttls",), calls)
        self.assertEqual(calls.count(("send", "admin@example.com")), 2)

    def test_send_failure_names_the_stage_but_no_setting(self):
        class Refuses:
            def __init__(self, *a, **kw): pass
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def login(self, user, pw): raise OSError("auth refused")
        with self.assertRaises(notify.MailError) as caught:
            notify.send(self.report(), self.ENV, smtp_ssl=Refuses, smtp=Refuses)
        text = str(caught.exception)
        self.assertIn("logging in (SSL)", text)
        for value in self.ENV.values():
            self.assertNotIn(value, text)
        with self.assertRaises(notify.MailError):
            notify.send(self.report(), {**self.ENV, "SMTP_PORT": "SSL"})

    def test_missing_settings_raise_not_configured(self):
        with self.assertRaises(notify.NotConfigured):
            notify.send(self.report(), {})


class CliTests(unittest.TestCase):
    def test_dry_run_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            data = tmp / "rows.json"
            data.write_text(json.dumps({"records": [
                {k.title(): v for k, v in r.items()} for r in base_records()]}))
            code = fetch_mandi_prices.main(
                ["--dry-run", "--from-file", str(data), "--at", "2026-11-25T07:00",
                 "--out", str(tmp / "out")], environ={})
            self.assertEqual(code, 0)
            self.assertTrue((tmp / "out" / "dry-run" / "site" / "nashik" / "index.html").exists())
            emails = list((tmp / "out").glob("email-*.eml"))
            self.assertEqual(len(emails), 1)
            self.assertTrue(list((tmp / "out").glob("post-*.txt")))

    def test_crash_still_saves_a_fail_email(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            code = fetch_mandi_prices.main(
                ["--dry-run", "--from-file", str(tmp / "missing.csv"), "--at", "2026-11-25T07:00",
                 "--out", str(tmp / "out")], environ={})
            self.assertEqual(code, 1)
            msg = email.message_from_bytes(next((tmp / "out").glob("email-*.eml")).read_bytes(),
                                           policy=email.policy.default)
            self.assertTrue(msg["Subject"].startswith("❌ Price run failed"))

    def test_every_run_adds_a_line_to_the_run_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            data = tmp / "rows.json"
            data.write_text(json.dumps({"records": [
                {k.title(): v for k, v in r.items()} for r in base_records()]}))
            for at in ("2026-11-25T07:00", "2026-11-25T13:00"):
                fetch_mandi_prices.main(["--dry-run", "--from-file", str(data), "--at", at,
                                         "--out", str(tmp / "out")], environ={})
            lines = (tmp / "out" / "dry-run" / "runs.tsv").read_text().splitlines()
            self.assertEqual(lines[0].split("\t"), list(fetch_mandi_prices.LOG_COLUMNS))
            self.assertEqual(len(lines), 3)
            row = dict(zip(fetch_mandi_prices.LOG_COLUMNS, lines[2].split("\t")))
            self.assertEqual((row["run_ist"], row["today"], row["yesterday"], row["email"]),
                             ("2026-11-25 13:00", "5", "1", "saved"))
            self.assertFalse((tmp / "out" / "runs.tsv").exists())  # dry runs keep their own log

    def test_shadow_run_is_marked_do_not_post(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            data = tmp / "rows.json"
            data.write_text(json.dumps({"records": [
                {k.title(): v for k, v in r.items()} for r in base_records()]}))
            fetch_mandi_prices.main(["--dry-run", "--shadow", "--from-file", str(data),
                                     "--at", "2026-11-25T07:00", "--out", str(tmp / "out")], environ={})
            msg = email.message_from_bytes(next((tmp / "out").glob("email-*.eml")).read_bytes(),
                                           policy=email.policy.default)
            self.assertTrue(msg["Subject"].startswith("[SHADOW] "))
            self.assertIn("do not post it to the channel", msg.get_content())

    def test_test_email_needs_mail_settings_and_hides_secrets(self):
        env = {"DATA_GOV_IN_API_KEY": "key-secret-abcdef"}
        with unittest.mock.patch.object(fetch_mandi_prices, "read_dotenv", return_value={}), \
                unittest.mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            self.assertEqual(fetch_mandi_prices.main(["--test-email"], environ=env), 1)
        self.assertIn("mail settings missing", err.getvalue())
        self.assertNotIn("key-secret-abcdef", err.getvalue())

    def test_dry_run_requires_saved_data(self):
        with self.assertRaises(SystemExit):
            fetch_mandi_prices.parse_args(["--dry-run"])


class FetchedDataTests(unittest.TestCase):
    """Prices fetched on the Mac, pushed to the data branch, processed on GitHub."""
    NOW = dt.datetime(2026, 11, 25, 12, 0, tzinfo=IST)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.file = self.dir / "prices.json.gz"

    def cli(self, *extra, at="2026-11-25T12:00"):
        out = self.dir / "out"
        with unittest.mock.patch("sys.stdout", new_callable=io.StringIO) as log, \
                unittest.mock.patch("sys.stderr", new_callable=io.StringIO):
            code = fetch_mandi_prices.main(
                ["--from-fetched", str(self.file), "--no-email", "--no-weather", "--at", at, "--out", str(out),
                 "--site", str(self.dir / "site"), "--state", str(self.dir / "state.json"), *extra],
                environ={})
        self.log = log.getvalue()
        if not list(out.glob("email-*.eml")):
            return code, None, None
        msg = email.message_from_bytes(sorted(out.glob("email-*.eml"))[-1].read_bytes(),
                                       policy=email.policy.default)
        return code, msg["Subject"], msg.get_content()

    def test_round_trip_keeps_records_and_time(self):
        fetched.write(self.file, self.NOW, base_records())
        back = fetched.read(self.file)
        self.assertEqual((back.fetched_at, len(back.records), back.error), (self.NOW, 6, None))

    def test_fresh_data_runs_normally(self):
        fetched.write(self.file, self.NOW - dt.timedelta(minutes=15), base_records())
        code, subject, body = self.cli()
        self.assertEqual(code, 0)
        self.assertIn("Prices accepted: 6", self.log)
        self.assertNotIn("Prices accepted", body)
        self.assertNotIn("missed its last run", body)

    def test_data_from_a_missed_run_warns(self):
        fetched.write(self.file, self.NOW - dt.timedelta(hours=6, minutes=15), base_records())
        self.cli(at="2026-11-25T06:00")                      # baseline first
        code, subject, body = self.cli()
        self.assertIn("⚠️", subject)
        self.assertIn("missed its last run", body)

    def test_very_old_data_fails_without_posting(self):
        fetched.write(self.file, self.NOW - dt.timedelta(hours=13), base_records())
        code, subject, body = self.cli()
        self.assertEqual(code, 1)
        self.assertIn("❌ Price run failed", subject)
        self.assertIn("NO FRESH DATA", body)
        self.assertIn("The website keeps the last prices.", body)
        self.assertNotIn("copy below", body)

    def test_missing_file_says_nothing_was_fetched(self):
        code, subject, body = self.cli()
        self.assertEqual(code, 1)
        self.assertIn("NO DATA: nothing has been fetched", body)

    def test_fetch_error_on_the_mac_reaches_the_email(self):
        fetched.write(self.file, self.NOW, error=ApiError('HTTP 403: {"error": "Key not authorised"}', 403))
        code, subject, body = self.cli()
        self.assertEqual(code, 1)
        self.assertIn("REJECTED THE API KEY", body)
        self.assertIn("reported by the fetching machine", body)

    def scheduled(self, at, records):
        fetched.write(self.file, dt.datetime.fromisoformat(at).replace(tzinfo=IST), records)
        shutil.rmtree(self.dir / "out", ignore_errors=True)
        return self.cli("--scheduled", at=at)

    def test_scheduled_runs_post_once_a_day(self):
        self.assertIn("ready to post", self.scheduled("2026-11-25T06:00", base_records())[1])
        self.assertEqual(self.scheduled("2026-11-25T09:47", base_records()), (0, None, None))
        self.assertIn("already made", self.log)
        self.assertIsNotNone(self.cli(at="2026-11-25T09:50")[1])                  # by hand: always runs
        self.assertIn("ready to post", self.scheduled("2026-11-26T06:00", base_records())[1])

    def test_a_failed_morning_is_tried_again(self):
        self.assertIn("❌", self.scheduled("2026-11-25T09:00", [])[1])
        self.assertIn("ready to post", self.scheduled("2026-11-25T09:47", base_records())[1])

    def test_an_unsent_email_is_tried_again(self):
        fetched.write(self.file, self.NOW, base_records())
        args = ["--from-fetched", str(self.file), "--no-weather", "--scheduled", "--out", str(self.dir / "out"),
                "--site", str(self.dir / "site"), "--state", str(self.dir / "state.json"), "--at"]
        with unittest.mock.patch("sys.stdout", new_callable=io.StringIO), \
                unittest.mock.patch("sys.stderr", new_callable=io.StringIO), \
                unittest.mock.patch.object(notify, "send", side_effect=[notify.MailError("down"), None]) as send:
            self.assertEqual(fetch_mandi_prices.main(args + ["2026-11-25T12:00"], environ={}), 1)
            self.assertEqual(len(state.load(self.dir / "state.json").prices), 6)   # prices are kept
            self.assertEqual(fetch_mandi_prices.main(args + ["2026-11-25T12:30"], environ={}), 0)
            self.assertEqual(send.call_count, 2)
            self.assertTrue(send.call_args.args[0].posts["prices"])

    def fetch_until(self, answers, start, scheduled=True):
        """Run --fetch-only against a pretend clock; returns (exit code, minutes slept)."""
        clock, slept = [start], []

        def source(today):
            answer = answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

        def sleep(seconds):
            slept.append(seconds / 60)
            clock[0] += dt.timedelta(seconds=seconds)
        with unittest.mock.patch.object(fetch_mandi_prices, "build_source", return_value=source), \
                unittest.mock.patch.object(fetch_mandi_prices, "run_time", lambda args: clock[0]), \
                unittest.mock.patch.object(fetch_mandi_prices.time, "sleep", sleep), \
                unittest.mock.patch("sys.stdout", new_callable=io.StringIO), \
                unittest.mock.patch("sys.stderr", new_callable=io.StringIO):
            code = fetch_mandi_prices.main(["--fetch-only", str(self.file)] + ["--scheduled"] * scheduled, environ={})
        return code, slept

    def test_scheduled_fetch_waits_for_late_prices(self):
        six = dt.datetime(2026, 11, 25, 6, 0, tzinfo=IST)
        self.assertEqual(self.fetch_until([[], ApiError("down", 503), base_records()], six), (0, [10, 10]))
        back = fetched.read(self.file)
        self.assertEqual((len(back.records), back.fetched_at), (6, six + dt.timedelta(minutes=20)))
        self.assertEqual(self.fetch_until([base_records()], six), (0, []))
        # It gives up at 09:00, and at once when the key is refused or a person started the run.
        self.assertEqual(self.fetch_until([[]] * 30, six), (0, [10] * 18))
        self.assertEqual(self.fetch_until([[]], six + dt.timedelta(hours=5)), (0, []))
        self.assertEqual(self.fetch_until([ApiError("no", 403)], six), (1, []))
        self.assertEqual(self.fetch_until([[]], six, scheduled=False), (0, []))

    def test_fetch_only_saves_the_error_and_never_the_key(self):
        def failing(client, cfg):
            def load(today):
                raise ApiError("HTTP 403: Key not authorised [api-key=REDACTED]", 403)
            return load
        with unittest.mock.patch.object(pipeline, "api_source", failing), \
                unittest.mock.patch.object(fetch_mandi_prices, "read_dotenv", return_value={}), \
                unittest.mock.patch("sys.stderr", new_callable=io.StringIO):
            code = fetch_mandi_prices.main(["--fetch-only", str(self.file), "--source", "datagovin"],
                                           environ={"DATA_GOV_IN_API_KEY": "key-secret-abcdef"})
        self.assertEqual(code, 1)
        back = fetched.read(self.file)
        self.assertEqual(back.status, 403)
        import gzip
        self.assertNotIn(b"key-secret-abcdef", gzip.decompress(self.file.read_bytes()))

    def test_tampered_files_are_refused(self):
        import gzip
        for payload in (b"[]", json.dumps({"version": 9}).encode(),
                        json.dumps({"version": 1, "fetched_at": "2026-11-25T12:00:00"}).encode(),
                        json.dumps({"version": 1, "fetched_at": "2026-11-25T12:00:00+05:30",
                                    "records": "x"}).encode()):
            self.file.write_bytes(gzip.compress(payload))
            with self.subTest(payload=payload[:40]), self.assertRaises(ValueError):
                fetched.read(self.file)

    def test_rows_from_the_file_are_checked_like_api_rows(self):
        bad = rec(modal=-5)
        fetched.write(self.file, self.NOW, base_records() + [bad, "not a record"])
        code, subject, body = self.cli()
        self.assertIn("Prices accepted: 6", self.log)
        self.assertIn("Rejected:", body)


class WorkflowTests(unittest.TestCase):
    """The GitHub workflows: schedule matches config.yaml, and the security rules hold."""

    @staticmethod
    def load(name):
        import yaml
        return yaml.safe_load((REPO / ".github" / "workflows" / name).read_text(encoding="utf-8"))

    @staticmethod
    def triggers(flow):
        return flow.get("on", flow.get(True))  # YAML 1.1 reads a bare `on` as true

    @staticmethod
    def cron_times(expr):
        minute, hour = expr.split()[:2]
        if "/" in hour:
            span, step = hour.split("/")
            lo, hi = (int(x) for x in span.split("-"))
            hours = range(lo, hi + 1, int(step))
        else:
            hours = [int(h) for h in hour.split(",")]
        return {(h, int(minute)) for h in hours}

    def test_schedule_fits_config(self):
        """Attempts before the post time wait for it; the rest are for bad days."""
        flow = self.load("prices.yml")
        crons = [c["cron"] for c in self.triggers(flow)["schedule"]]
        starts = sorted((dt.datetime(2026, 1, 1, h, m, tzinfo=dt.timezone.utc).astimezone(IST)).time()
                        for c in crons for h, m in self.cron_times(c))
        post, give_up = (dt.time.fromisoformat(CFG["schedule"][k]) for k in ("first_run_ist", "give_up_ist"))
        morning = flow["jobs"]["morning"]
        self.assertEqual(morning["steps"][0]["env"]["POST_AT"], CFG["schedule"]["first_run_ist"])
        self.assertGreaterEqual(sum(t < post for t in starts), 2, "GitHub starts runs hours late")
        self.assertTrue(any(t > give_up for t in starts), "one attempt after the last retry")
        minutes = lambda t: t.hour * 60 + t.minute
        self.assertGreater(morning["timeout-minutes"], minutes(post) - minutes(starts[0]))
        self.assertGreater(flow["jobs"]["run"]["timeout-minutes"], minutes(give_up) - minutes(post) + 20)

    def test_weather_and_prices_run_together(self):
        flow, weather = self.load("prices.yml"), self.load("weather.yml")
        self.assertEqual(flow["jobs"]["weather"]["uses"], "./.github/workflows/weather.yml")
        self.assertIn("weather", flow["jobs"]["run"]["needs"])
        self.assertIn("!cancelled()", flow["jobs"]["run"]["if"])         # prices go out if the weather fails
        self.assertNotIn("needs.weather", flow["jobs"]["run"]["if"])
        self.assertEqual(set(self.triggers(weather)["workflow_call"]["secrets"]),
                         set(flow["jobs"]["weather"]["secrets"]))
        for job in weather["jobs"].values():       # a skipped waiting job must not skip these
            self.assertIn("!cancelled()", job["if"])
        # Both save their pages in the same run, so the names must differ.
        names = [{step["with"]["name"] for job in f["jobs"].values() for step in job.get("steps", [])
                  if "-artifact@" in step.get("uses", "")} for f in (flow, weather)]
        self.assertEqual([len(n) for n in names], [1, 1])
        self.assertNotEqual(*names)

    def test_waiting_never_blocks_a_run_by_hand(self):
        flow = self.load("prices.yml")
        self.assertNotIn("concurrency", flow)
        groups = [job["concurrency"]["group"] for job in flow["jobs"].values() if "uses" not in job]
        self.assertEqual(len(set(groups)), len(groups))
        self.assertNotIn("secrets.", json.dumps(flow["jobs"]["morning"]))
        self.assertIn("workflow_dispatch", flow["jobs"]["run"]["if"])

    def test_workflows_follow_the_security_rules(self):
        for path in sorted((REPO / ".github" / "workflows").glob("*.yml")):
            flow = self.load(path.name)
            with self.subTest(path.name):
                self.assertNotIn("pull_request_target", self.triggers(flow))
                self.assertIn("permissions", flow, "set token permissions explicitly")
                for job in flow["jobs"].values():
                    if "uses" in job:                     # a call to another workflow
                        self.assertTrue(job["uses"].startswith("./.github/workflows/"), "only our own")
                        self.assertNotEqual(job.get("secrets"), "inherit", "pass secrets by name")
                    for step in job.get("steps", []):
                        if "uses" in step:
                            self.assertRegex(step["uses"], r"^[\w.-]+/[\w.-]+@[0-9a-f]{40}$",
                                             "pin every action to a full commit SHA")
                        if step.get("uses", "").startswith("actions/checkout@"):
                            self.assertIs(step.get("with", {}).get("persist-credentials"), False)
                        # ${{ }} inside a shell script is an injection risk; use env instead
                        self.assertNotRegex(step.get("run", ""), r"\$\{\{")

    def test_secrets_never_reach_pull_requests(self):
        for path in sorted((REPO / ".github" / "workflows").glob("*.yml")):
            if "secrets." in path.read_text(encoding="utf-8"):
                with self.subTest(path.name):
                    self.assertLessEqual(set(self.triggers(self.load(path.name))),
                                         {"schedule", "workflow_dispatch", "workflow_call"},
                                         "a workflow that uses secrets may not run on pull requests or pushes")
        self.assertEqual(self.load("tests.yml")["permissions"], {"contents": "read"})

    def test_requirements_are_hash_pinned(self):
        text = (ROOT / "requirements.txt").read_text(encoding="utf-8")
        self.assertRegex(text, r"(?m)^PyYAML==[\d.]+ ")
        self.assertRegex(text, r"--hash=sha256:[0-9a-f]{64}")


if __name__ == "__main__":
    unittest.main()
