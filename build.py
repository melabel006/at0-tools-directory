#!/usr/bin/env python3
"""Build the static site for tools.algotraderzero.com from data/tools.json (standard library only).

  python build.py [--out dist] [--site-url https://tools.algotraderzero.com]

Writes dist/: index.html, one page per category, /free-tools/, /methodology/, /list-your-tool/, 404.html, style.css, robots.txt,
sitemap.xml, llms.txt, _headers. No cookies, no affiliate links, and exactly one script: cookie-free GoatCounter page counts from our own stats.algotraderzero.com (self-hosted, added 2026-12-20 so the directory stops being a black box).
"""
import argparse
import datetime
import html
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SITE_URL = "https://tools.algotraderzero.com"
MAIN_SITE = "https://algotraderzero.com"
REPO_URL = "https://github.com/melabel006/at0-tools-directory"
ISSUE_URL = REPO_URL + "/issues/new?template=list-your-tool.yml"
CALC = MAIN_SITE + "/overfitting-score/?utm_source=tools&utm_medium=directory&utm_campaign=overfitting-score&utm_content={}"
FREE_LABEL = {"oss": "Free, open source", "free-tier": "Free plan", "free-account": "Free paper or demo account",
              "paid": "Paid", "unconfirmed": "Free access not confirmed"}
FREE_CLASS = {"oss": "ok", "free-tier": "ok", "free-account": "ok", "paid": "paid", "unconfirmed": "warn"}
FREE_SET = ("oss", "free-tier", "free-account")
ESC = html.escape
APP_CAT = {"backtesting": "FinanceApplication", "data": "FinanceApplication", "brokers-apis": "FinanceApplication",
           "bots": "FinanceApplication", "journals": "FinanceApplication", "ai-agents": "DeveloperApplication"}

STATS = "https://stats.algotraderzero.com"
ANALYTICS_NOTE = "Page counts come from GoatCounter on our own server: no cookies, no third-party trackers, nothing that identifies you."

def goat_tag(path):
    # /tools prefix keeps this site apart from algotraderzero.com in the one GoatCounter database.
    import json as _j
    settings = ESC(_j.dumps({"path": "/tools" + path}), quote=True)
    return (f'<script data-goatcounter="{STATS}/count" data-goatcounter-settings="{settings}" '
            f'async src="{STATS}/count.js"></script>')


DISCLOSURE = ("No affiliate links: every link on this site goes straight to the tool's own page, and no tool paid to be listed. "
              "If that ever changes, the listing will say so and the ranking will not change. Two disclosures: we run our "
              "research desk on Hermes Agent, and OKX candles are the data behind several of our videos; both are listed with that note.")
NOT_ADVICE = "Education only, not financial advice. Trading and automated trading can lose money."


def load(path=None):
    return json.load(open(path or os.path.join(HERE, "data", "tools.json"), encoding="utf-8"))


def stars(n):
    return f"{n / 1000:.1f}k" if n >= 1000 else str(n)


def jsonld(obj):
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + "</script>"


def page(title, desc, path, body, site_url, ld=(), crumbs=()):
    canon = site_url + path
    crumb = [{"@type": "ListItem", "position": i + 1, "name": n, "item": site_url + p} for i, (n, p) in enumerate(crumbs)]
    ldx = list(ld) + ([{"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": crumb}] if crumb else [])
    nav = " ".join(f'<a href="{p}">{ESC(n)}</a>' for n, p in (("Backtesting", "/backtesting/"), ("Data", "/data/"),
                                                              ("Brokers and APIs", "/brokers-apis/"), ("Bots", "/bots/"),
                                                              ("Journals", "/journals/"), ("AI agents", "/ai-agents/"),
                                                              ("Free tools", "/free-tools/")))
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{ESC(title)}</title>
<meta name="description" content="{ESC(desc)}">
<link rel="canonical" href="{canon}">
<meta property="og:type" content="website"><meta property="og:title" content="{ESC(title)}"><meta property="og:description" content="{ESC(desc)}"><meta property="og:url" content="{canon}">
<meta name="twitter:card" content="summary">
<link rel="stylesheet" href="/style.css">
{"".join(jsonld(x) for x in ldx)}
{goat_tag(path)}
</head><body>
<header class="top"><div class="wrap"><a class="brand" href="/">Algo-trading tools, ranked by use case</a>
<nav aria-label="Categories">{nav}</nav></div></header>
<main class="wrap">
{body}
</main>
<footer><div class="wrap"><p>{ESC(DISCLOSURE)}</p><p>{ESC(ANALYTICS_NOTE)}</p><p>{ESC(NOT_ADVICE)}</p>
<p>Built by <a href="{MAIN_SITE}/?utm_source=tools&amp;utm_medium=directory&amp;utm_campaign=home">ALGO TRADER ZERO</a> ·
<a href="/methodology/">How we rank</a> · <a href="/list-your-tool/">List your tool</a> · <a href="{REPO_URL}">Data on GitHub</a></p></div></footer>
</body></html>
"""


def badge(t):
    return f'<span class="badge {FREE_CLASS[t["free"]]}">{ESC(FREE_LABEL[t["free"]])}</span>'


def app_ld(t, position=None):
    a = {"@type": "SoftwareApplication", "name": t["name"], "url": t["url"], "description": t["what"],
         "applicationCategory": APP_CAT[t["category"]], "operatingSystem": "Any"}
    if t["free"] in ("oss", "free-tier"):
        a["offers"] = {"@type": "Offer", "price": "0", "priceCurrency": "USD",
                       "description": "Open source, free to use" if t["free"] == "oss" else "A free plan exists; limits apply"}
        a["isAccessibleForFree"] = True
    if t.get("repo"):
        a["codeRepository"] = f"https://github.com/{t['repo']}"
    if position is None:
        return a
    return {"@type": "ListItem", "position": position, "item": a}


def tool_card(t, cat_name):
    facts = [f"Licence: {ESC(t['license'])}"]
    if t.get("stars") is not None:
        facts.append(f"{stars(t['stars'])} GitHub stars")
        facts.append(f"last commit {t['last_commit']}")
    pros = "".join(f"<li>{ESC(x)}</li>" for x in t["pros"])
    cons = "".join(f"<li>{ESC(x)}</li>" for x in t["cons"])
    ev = " · ".join(f'<a href="{ESC(u)}" rel="noopener">{ESC(u.split("//", 1)[-1].split("/", 1)[0])}</a>' for u in t["evidence"])
    return f"""<article class="tool" id="{ESC(t['id'])}">
<div class="rank" aria-label="Rank {t['rank']} in {ESC(cat_name)}">#{t['rank']}</div>
<div class="tool-main">
<h3><a href="{ESC(t['url'])}" rel="noopener">{ESC(t['name'])}</a></h3>
<p class="badges">{badge(t)} <span class="meta">{' · '.join(facts)}</span></p>
<p>{ESC(t['what'])}</p>
<p class="free-note"><strong>Free access:</strong> {ESC(t['free_note'])}</p>
<div class="pc"><div><h4>Good</h4><ul class="pros">{pros}</ul></div><div><h4>Watch out</h4><ul class="cons">{cons}</ul></div></div>
<p><strong>Best for:</strong> {ESC(t['best_for'])}</p>
<p class="why"><strong>Why #{t['rank']}:</strong> {ESC(t['why_ranked'])}</p>
<p class="src">Checked {t['checked']}. Sources: {ev}</p>
</div></article>"""


def calc_card(placement):
    return f"""<aside class="featured"><h2>Before you trust any backtest: check it for overfitting</h2>
<p>Whatever tool you pick, a great-looking result can still be luck, especially after many tries. Our free <strong>Overfitting Score</strong>
runs in your browser (nothing is sent anywhere): enter your Sharpe, how many variants you tried and how long the test was, and it
estimates how likely the result is to be an artefact.</p>
<p><a class="btn" href="{ESC(CALC.format(placement))}">Run the free Overfitting Score</a>
<a class="btn ghost" href="https://github.com/melabel006/at0-backtests" rel="noopener">See famous claims re-tested in the open (code on GitHub)</a></p>
<p class="small">Ours, so judge it as you would any listing: it is free, it is not affiliated with any tool below, and it does not tell you a strategy works.</p></aside>"""


def build(data, out, site_url=SITE_URL, base="", noindex=False):
    cats = {c["id"]: c for c in data["categories"]}
    by = {c: sorted([t for t in data["tools"] if t["category"] == c], key=lambda t: t["rank"]) for c in cats}
    n_free = sum(1 for t in data["tools"] if t["free"] in FREE_SET)
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)
    shutil.copy(os.path.join(HERE, "static", "style.css"), os.path.join(out, "style.css"))

    def write(path, content):
        full = os.path.join(out, path.lstrip("/"))
        if base and full.endswith(".html"):   # preview under a sub-path (GitHub Pages): prefix root-relative links
            content = re.sub(r'(href|src)="/(?!/)', lambda m: f'{m.group(1)}="{base}/', content)
        if noindex and full.endswith(".html"):
            content = content.replace("<head>", '<head><meta name="robots" content="noindex,nofollow">', 1)
        os.makedirs(os.path.dirname(full) or out, exist_ok=True)
        open(full, "w", encoding="utf-8", newline="\n").write(content)

    pages = ["/"]
    org = {"@type": "Organization", "name": "ALGO TRADER ZERO", "url": MAIN_SITE}
    # ---- index
    cards = ""
    for cid, c in cats.items():
        top = "".join(f'<li><a href="/{cid}/#{t["id"]}">#{t["rank"]} {ESC(t["name"])}</a> {badge(t)}</li>' for t in by[cid][:3])
        cards += (f'<section class="cat"><h2><a href="/{cid}/">{ESC(c["name"])}</a> <span class="count">{len(by[cid])} tools</span></h2>'
                  f'<p>{ESC(c["blurb"])}</p><ol>{top}</ol><p><a href="/{cid}/">See all {len(by[cid])} ranked →</a></p></section>')
    faq = [("What is the best free backtesting tool?",
            f"There is no single best. For a free end-to-end path with its own data, QuantConnect LEAN ranks first on our list; for fast "
            f"research sweeps, vectorbt; for the gentlest start, backtesting.py. Whatever you choose, count every variant you try, because "
            f"the more you test the likelier your best result is luck."),
           ("Are the rankings paid for?", "No. No tool paid to be listed and there are no affiliate links. The method is on the How we rank page."),
           ("How current is the data?", f"GitHub stars and last-commit dates were read on {data['checked']}; free-tier details come from each vendor's own public page on that date. Things change: check the vendor before you rely on a limit."),
           ("Can you recommend a strategy or a broker for me?", "No. This is a directory of tools, for education only. It is not financial advice.")]
    ld = [{"@context": "https://schema.org", "@type": "WebSite", "name": "Algo-trading tools, ranked by use case", "url": site_url + "/",
           "publisher": org},
          {"@context": "https://schema.org", "@type": "CollectionPage", "name": "Algo-trading tools, ranked by use case",
           "url": site_url + "/", "dateModified": data["checked"], "publisher": org,
           "mainEntity": {"@type": "ItemList", "numberOfItems": len(cats),
                          "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": c["name"], "url": f"{site_url}/{cid}/"}
                                              for i, (cid, c) in enumerate(cats.items())]}},
          {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}]
    body = (f'<section class="hero"><h1>Algo-trading tools, ranked by use case</h1>'
            f'<p class="lead">{len(data["tools"])} tools for backtesting, market data, brokers and exchange APIs, bots, journals and AI research: '
            f'{n_free} with a free way to start. Honest pros and cons, free tiers marked, checked {data["checked"]}.</p>'
            f'<p class="small">{ESC(DISCLOSURE)}</p></section>' + calc_card("home") + '<div class="grid">' + cards + "</div>"
            f'<section class="faq"><h2>Questions</h2>' + "".join(f"<h3>{ESC(q)}</h3><p>{ESC(a)}</p>" for q, a in faq) + "</section>")
    write("index.html", page("Algo-trading tools ranked by use case, with honest pros and cons",
                             f"{len(data['tools'])} algo-trading tools ranked by use case with honest pros and cons and free tiers marked. No affiliate links.",
                             "/", body, site_url, ld))
    # ---- category pages
    for cid, c in cats.items():
        items = by[cid]
        ld = [{"@context": "https://schema.org", "@type": "CollectionPage", "name": f"{c['name']}: algo-trading tools ranked",
               "url": f"{site_url}/{cid}/", "dateModified": data["checked"], "publisher": org,
               "mainEntity": {"@type": "ItemList", "itemListOrder": "https://schema.org/ItemListOrderAscending",
                              "numberOfItems": len(items), "itemListElement": [app_ld(t, t["rank"]) for t in items]}}]
        body = (f'<nav class="crumbs" aria-label="Breadcrumb"><a href="/">All categories</a> / {ESC(c["name"])}</nav>'
                f'<h1>{ESC(c["name"])}: {len(items)} tools, ranked</h1><p class="lead">{ESC(c["blurb"])}</p>'
                f'<p class="method"><strong>How this list is ranked:</strong> {ESC(c["method"])} <a href="/methodology/">Full method</a>.</p>'
                + (calc_card("backtesting") if cid == "backtesting" else "")
                + "".join(tool_card(t, c["name"]) for t in items))
        write(f"{cid}/index.html", page(f"{c['name']}: {len(items)} algo-trading tools ranked",
                                        f"{c['blurb']} {len(items)} tools ranked with honest pros, cons and free tiers marked.",
                                        f"/{cid}/", body, site_url, ld, [("Home", "/"), (c["name"], f"/{cid}/")]))
        pages.append(f"/{cid}/")
    # ---- free tools
    free = [t for t in data["tools"] if t["free"] in FREE_SET]
    rows = "".join(f'<tr><td><a href="/{t["category"]}/#{t["id"]}">{ESC(t["name"])}</a></td><td>{ESC(cats[t["category"]]["name"])}</td>'
                   f'<td>{badge(t)}</td><td>{ESC(t["free_note"])}</td></tr>' for t in free)
    ld = [{"@context": "https://schema.org", "@type": "CollectionPage", "name": "Free algo-trading tools", "url": site_url + "/free-tools/",
           "dateModified": data["checked"], "publisher": org,
           "mainEntity": {"@type": "ItemList", "numberOfItems": len(free),
                          "itemListElement": [app_ld(t, i + 1) for i, t in enumerate(free)]}}]
    body = (f'<nav class="crumbs"><a href="/">All categories</a> / Free tools</nav><h1>Free algo-trading tools ({len(free)})</h1>'
            f'<p class="lead">Every tool here has a free way to start: open source, a free plan, or a free paper or demo account. '
            f'"Free" has limits, so read the note on each.</p><div class="tablewrap"><table><thead><tr><th>Tool</th><th>Category</th><th>Free access</th><th>What is free</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div>')
    write("free-tools/index.html", page(f"{len(free)} free algo-trading tools (open source, free plans, paper accounts)",
                                        "Algo-trading tools with a free way to start: open source, free plans, free paper or demo accounts. Limits noted.",
                                        "/free-tools/", body, site_url, ld, [("Home", "/"), ("Free tools", "/free-tools/")]))
    pages.append("/free-tools/")
    # ---- methodology
    body = f"""<nav class="crumbs"><a href="/">All categories</a> / How we rank</nav><h1>How we rank</h1>
<p class="lead">Rankings are editorial judgement made with a written checklist, not a performance contest. Nobody can tell you which tool will make money.</p>
<h2>The checklist</h2><ol>
<li><strong>A free way to run it end to end.</strong> Open source, a free plan, or a free paper or demo account. We say exactly what is free and where the limits are.</li>
<li><strong>Maintained.</strong> For open-source projects we read the repository's last commit date and star count. A project with no commits for over a year is marked as maintenance mode and ranked lower.</li>
<li><strong>Clear licence and terms.</strong> We name the licence (read from the repository's LICENSE file or the vendor's page). Copyleft and "source available" licences are flagged because they change what you may do with the code.</li>
<li><strong>Fit for an independent trader.</strong> Setup effort, documentation, and how easy it is to fool yourself with the tool (for example, fast parameter sweeps make overfitting easy).</li>
<li><strong>Known gotchas.</strong> Country restrictions, rate limits, risk of leverage, unofficial APIs.</li></ol>
<h2>Where the facts come from</h2><p>GitHub stars, licence and last-commit dates are read from the GitHub API; free-tier details from each vendor's own public page. Both were read on {ESC(data['checked'])}. Every listing shows its sources and the date checked. When we could not confirm a free tier, the listing says "Free access not confirmed" instead of guessing.</p>
<h2>Money and conflicts</h2><p>{ESC(DISCLOSURE)} Paid placements, if we ever offer them, will be labelled "sponsored" and will never change a rank.</p>
<h2>What this is not</h2><p>{ESC(NOT_ADVICE)} A tool being popular, free or well maintained says nothing about whether a strategy built with it works. Test honestly: count every variant you try, hold back data, include costs. Our free <a href="{ESC(CALC.format('methodology'))}">Overfitting Score</a> is one way to check.</p>
<h2>Corrections</h2><p>Found a mistake or a stale fact? <a href="{ISSUE_URL}">Open an issue</a>; the data is a single file in the <a href="{REPO_URL}">GitHub repository</a>.</p>"""
    write("methodology/index.html", page("How we rank algo-trading tools: the checklist and the sources",
                                          "How the directory ranks tools: free path, maintenance, licence, fit and gotchas. Sources and dates are shown on every listing.",
                                          "/methodology/", body, site_url, [], [("Home", "/"), ("How we rank", "/methodology/")]))
    pages.append("/methodology/")
    # ---- list your tool
    body = f"""<nav class="crumbs"><a href="/">All categories</a> / List your tool</nav><h1>List your tool</h1>
<p class="lead">Listing is free, and so is being ranked: nobody pays for a place. We list tools algo traders can actually use, with a free way to start, and we write the pros and cons ourselves from public information.</p>
<p><a class="btn" href="{ESC(ISSUE_URL)}">Submit your tool on GitHub (a short form)</a></p>
<h2>What we need</h2><ul><li>The tool's name, link and one line on what it does.</li><li>Its category: backtesting, data, brokers and APIs, bots, journals, or AI agents.</li>
<li>The free way to start (open-source licence, free plan, or free paper/demo account) and its limits, with the link where it is stated.</li>
<li>Anything a user should know before relying on it (country limits, rate limits, risks).</li></ul>
<h2>What we do with it</h2><p>We check your claims against your public pages, write the entry, and rank it with the <a href="/methodology/">same checklist</a> as every other tool. We may decline tools that sell signals, promise returns, or have no free way to try them. We do not accept payment for placement and there are no affiliate links.</p>
<p class="small">No GitHub account? A free one takes two minutes. Or reach us through <a href="{MAIN_SITE}/?utm_source=tools&amp;utm_medium=directory&amp;utm_campaign=list-your-tool">algotraderzero.com</a>.</p>"""
    write("list-your-tool/index.html", page("List your algo-trading tool", "Submit a tool for the algo-trading directory: free to list, ranked by the same public checklist, no paid placement.",
                                             "/list-your-tool/", body, site_url, [], [("Home", "/"), ("List your tool", "/list-your-tool/")]))
    pages.append("/list-your-tool/")
    # ---- 404, robots, sitemap, llms, headers
    write("404.html", page("Page not found", "This page does not exist.", "/404.html", '<h1>Page not found</h1><p><a href="/">Back to the directory</a></p>', site_url))
    write("robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {site_url}/sitemap.xml\n")
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          + "".join(f"<url><loc>{site_url}{p}</loc><lastmod>{data['checked']}</lastmod></url>\n" for p in pages) + "</urlset>\n")
    lines = [f"# Algo-trading tools, ranked by use case", "", f"> {len(data['tools'])} tools for backtesting, market data, brokers and APIs, bots, journals and AI research, ranked with honest pros and cons; free tiers marked; checked {data['checked']}. {DISCLOSURE} {NOT_ADVICE}", "",
             f"Site: {site_url}/", f"Method: {site_url}/methodology/", f"Data (JSON): {REPO_URL}/blob/main/data/tools.json", ""]
    for cid, c in cats.items():
        lines += [f"## {c['name']}", ""]
        lines += [f"- [{t['name']}]({t['url']}): {t['what']} ({FREE_LABEL[t['free']]}; {t['license']})" for t in by[cid]]
        lines.append("")
    write("llms.txt", "\n".join(lines))
    write("_headers", "/*\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: strict-origin-when-cross-origin\n  "
          "Content-Security-Policy: default-src 'self'; style-src 'self'; script-src https://stats.algotraderzero.com; connect-src https://stats.algotraderzero.com; img-src 'self' data: https://stats.algotraderzero.com; base-uri 'none'; form-action 'none'; frame-ancestors 'none'\n"
          "\n/style.css\n  Cache-Control: public, max-age=3600\n")
    return pages


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=os.path.join(HERE, "dist"))
    ap.add_argument("--site-url", default=SITE_URL)
    ap.add_argument("--data")
    ap.add_argument("--base", default="", help="sub-path for a preview host, e.g. /at0-tools-directory")
    ap.add_argument("--noindex", action="store_true", help="add robots noindex (preview builds)")
    a = ap.parse_args(argv)
    pages = build(load(a.data), a.out, a.site_url.rstrip("/"), a.base.rstrip("/"), a.noindex)
    print(f"built {len(pages)} pages + 404/robots/sitemap/llms/_headers -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
