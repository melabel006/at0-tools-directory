"""Tests for the tools directory: data rules, build output, schema.org markup, links, disclosure, no trackers/affiliates.
Run: python -m pytest tests -q   (or: python tests/test_site.py)"""
import json
import os
import re
import sys
import tempfile
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import build  # noqa: E402

DATA = build.load()
FREE = {"oss", "free-tier", "free-account", "paid", "unconfirmed"}
CATS = {c["id"] for c in DATA["categories"]}
OUT = tempfile.mkdtemp(prefix="at0-dir-")
PAGES = build.build(DATA, OUT, build.SITE_URL)


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs, self.srcs, self.scripts, self.ld, self._ld = [], [], [], [], False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and a.get("href"):
            self.hrefs.append(a["href"])
        if tag in ("img", "iframe", "link", "script") and (a.get("src") or a.get("href")):
            self.srcs.append((tag, a.get("src") or a.get("href")))
        if tag == "script":
            self.scripts.append(a)
            self._ld = a.get("type") == "application/ld+json"
        if tag == "form":
            self.srcs.append(("form", a.get("action", "")))

    def handle_data(self, data):
        if self._ld:
            self.ld.append(data)

    def handle_endtag(self, tag):
        if tag == "script":
            self._ld = False


def parse(path):
    p = Links()
    p.feed(open(os.path.join(OUT, path.strip("/"), "index.html") if path != "/404.html" else os.path.join(OUT, "404.html"), encoding="utf-8").read())
    return p


def test_between_30_and_50_real_tools_with_unique_ids():
    tools = DATA["tools"]
    assert 30 <= len(tools) <= 50
    assert len({t["id"] for t in tools}) == len(tools)
    assert len({t["name"] for t in tools}) == len(tools)


def test_every_tool_has_the_required_honest_fields():
    for t in DATA["tools"]:
        assert t["category"] in CATS and t["free"] in FREE, t["id"]
        assert t["url"].startswith("https://") and t["evidence"] and all(u.startswith("https://") for u in t["evidence"]), t["id"]
        assert t["pros"] and t["cons"], f"{t['id']}: pros AND cons are required (honest listings)"
        assert t["checked"] == DATA["checked"] and t["free_note"] and t["license"] and t["why_ranked"] and t["best_for"]
        assert not any(w in " ".join(t["pros"] + [t["what"]]).lower() for w in ("guaranteed", "risk-free", "profitable", "beats the market")), t["id"]


def test_ranks_are_contiguous_per_category_and_oss_facts_come_from_github():
    for c in CATS:
        ranks = sorted(t["rank"] for t in DATA["tools"] if t["category"] == c)
        assert ranks == list(range(1, len(ranks) + 1)), c
    for t in DATA["tools"]:
        if t["free"] == "oss" and t.get("repo"):
            assert isinstance(t["stars"], int) and re.match(r"\d{4}-\d\d-\d\d$", t["last_commit"]), t["id"]


def test_unconfirmed_free_tiers_are_marked_not_guessed():
    for t in DATA["tools"]:
        if t["free"] == "unconfirmed":
            assert "not confirmed" in t["free_note"].lower() or "was not confirmed" in t["free_note"].lower(), t["id"]
        if t["free"] == "paid":
            assert "no free plan" in t["free_note"].lower() or "no permanent free" in t["free_note"].lower(), t["id"]


def test_the_calculator_is_featured_with_utm_and_labelled_as_ours():
    home = open(os.path.join(OUT, "index.html"), encoding="utf-8").read()
    assert "overfitting-score/?utm_source=tools&amp;utm_medium=directory&amp;utm_campaign=overfitting-score" in home
    assert "Ours, so judge it as you would any listing" in home
    bt = open(os.path.join(OUT, "backtesting", "index.html"), encoding="utf-8").read()
    assert "utm_content=backtesting" in bt


def test_schema_org_json_ld_parses_and_lists_every_tool_in_rank_order():
    for cid in CATS:
        p = parse(f"/{cid}/")
        blobs = [json.loads(x) for x in p.ld]
        coll = next(b for b in blobs if b["@type"] == "CollectionPage")
        items = coll["mainEntity"]["itemListElement"]
        n = len([t for t in DATA["tools"] if t["category"] == cid])
        assert len(items) == n and [i["position"] for i in items] == list(range(1, n + 1))
        assert all(i["item"]["@type"] == "SoftwareApplication" and i["item"]["name"] and i["item"]["url"].startswith("https://") for i in items)
        assert any(b["@type"] == "BreadcrumbList" for b in blobs)
    home = [json.loads(x) for x in parse("/").ld]
    assert {b["@type"] for b in home} == {"WebSite", "CollectionPage", "FAQPage"}
    free = [json.loads(x) for x in parse("/free-tools/").ld][0]["mainEntity"]
    assert free["numberOfItems"] == len([t for t in DATA["tools"] if t["free"] in build.FREE_SET])


def test_offers_are_only_claimed_where_free_access_is_confirmed():
    for cid in CATS:
        for blob in (json.loads(x) for x in parse(f"/{cid}/").ld):
            for it in blob.get("mainEntity", {}).get("itemListElement", []) if blob["@type"] == "CollectionPage" else []:
                tool = next(t for t in DATA["tools"] if t["name"] == it["item"]["name"])
                has = "offers" in it["item"]
                assert has == (tool["free"] in ("oss", "free-tier")), tool["id"]
                assert "aggregateRating" not in it["item"] and "review" not in it["item"], "no invented ratings"


def test_only_own_goatcounter_script_no_third_party_no_forms_no_affiliate_links():
    for p in PAGES + ["/404.html"]:
        pr = parse(p)
        js = [s for s in pr.scripts if s.get("type") != "application/ld+json"]
        assert len(js) == 1 and js[0].get("src") == "https://stats.algotraderzero.com/count.js", (p, js)
        assert js[0].get("data-goatcounter") == "https://stats.algotraderzero.com/count", p
        assert "/tools" in (js[0].get("data-goatcounter-settings") or ""), (p, js[0])
        for tag, src in pr.srcs:
            assert (tag == "link" and src == "/style.css") or (tag == "link" and src.startswith(build.SITE_URL)) or (tag == "script" and src == "https://stats.algotraderzero.com/count.js"), (p, tag, src)
        for h in pr.hrefs:
            assert not re.search(r"(?i)(aff|ref|partner|tag|ref_?id|click)=", h.split("?", 1)[-1] if "?" in h and "utm_" not in h else ""), (p, h)
            assert "affiliate" not in h.lower(), h


def test_internal_links_and_anchors_resolve():
    ids = {}
    for p in PAGES:
        html_ = open(os.path.join(OUT, p.strip("/"), "index.html") if p != "/" else os.path.join(OUT, "index.html"), encoding="utf-8").read()
        ids[p] = set(re.findall(r'id="([^"]+)"', html_))
    for p in PAGES:
        for h in parse(p).hrefs:
            if h.startswith("/") and not h.startswith("//"):
                path, _, frag = h.partition("#")
                path = path.split("?")[0] or p
                assert path in PAGES or path == "/404.html" or path.endswith((".txt", ".xml")), (p, h)
                if frag:
                    assert frag in ids[path], (p, h)


def test_disclosure_and_not_advice_on_every_page():
    for p in PAGES + ["/404.html"]:
        t = open(os.path.join(OUT, p.strip("/"), "index.html") if p not in ("/404.html",) else os.path.join(OUT, "404.html"), encoding="utf-8").read() if p != "/" else open(os.path.join(OUT, "index.html"), encoding="utf-8").read()
        assert "No affiliate links" in t and "not financial advice" in t.lower() and "GoatCounter on our own server" in t, p


def test_sitemap_robots_llms_headers_and_canonicals():
    sm = open(os.path.join(OUT, "sitemap.xml"), encoding="utf-8").read()
    for p in PAGES:
        assert f"<loc>{build.SITE_URL}{p}</loc>" in sm
    assert "Sitemap: https://tools.algotraderzero.com/sitemap.xml" in open(os.path.join(OUT, "robots.txt")).read()
    llms = open(os.path.join(OUT, "llms.txt"), encoding="utf-8").read()
    assert all(t["name"] in llms for t in DATA["tools"])
    hdr = open(os.path.join(OUT, "_headers")).read()
    assert "script-src https://stats.algotraderzero.com" in hdr and "connect-src https://stats.algotraderzero.com" in hdr and "default-src 'self'" in hdr, hdr
    for p in PAGES:
        t = open(os.path.join(OUT, p.strip("/"), "index.html") if p != "/" else os.path.join(OUT, "index.html"), encoding="utf-8").read()
        assert f'<link rel="canonical" href="{build.SITE_URL}{p}">' in t and "<title>" in t and 'name="description"' in t


def test_list_your_tool_is_free_and_points_to_the_issue_form():
    t = open(os.path.join(OUT, "list-your-tool", "index.html"), encoding="utf-8").read()
    assert build.ISSUE_URL in t and "nobody pays for a place" in t
    assert os.path.isfile(os.path.join(ROOT, ".github", "ISSUE_TEMPLATE", "list-your-tool.yml"))


if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("ok  ", name)
            except Exception as ex:  # noqa: BLE001
                fails += 1
                print("FAIL", name, repr(ex)[:300])
    sys.exit(1 if fails else 0)
