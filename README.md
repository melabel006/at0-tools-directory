# Algo-trading tools, ranked by use case

Source for **tools.algotraderzero.com**: 44 algo-trading tools (backtesting, market data, brokers and APIs, bots, journals, AI agents) with honest pros and cons, free tiers marked, and sources and check dates on every entry. Run by [ALGO TRADER ZERO](https://algotraderzero.com).

- **No affiliate links, no paid placement.** Every link goes to the tool's own page. Disclosures are on the site.
- **Education only, not financial advice.**
- Static site, no cookies and no third-party requests. One script: cookie-free GoatCounter page counts from our own stats.algotraderzero.com, added 2026-12-20 with a `/tools` path prefix so it doesn't mix with the main site.

## How it is built

`data/tools.json` is the single source of truth. `build.py` (Python standard library only) writes `dist/`: home, six category pages, a free-tools page, methodology, list-your-tool, 404, `sitemap.xml`, `robots.txt`, `llms.txt`, `_headers`, with schema.org JSON-LD (`WebSite`, `CollectionPage` + `ItemList` of `SoftwareApplication`, `FAQPage`, `BreadcrumbList`).

```
python build.py            # -> dist/
python tests/test_site.py  # data rules, JSON-LD, links, only-our-GoatCounter, disclosure
```

## Fact rules

- GitHub stars, licence and last-commit dates are read from the GitHub API on the date in `checked`.
- Free-tier statements come from the vendor's own public page on that date. If a free tier could not be confirmed, the entry says `unconfirmed`; it is never guessed.
- A tool with no free way to try it is marked `paid`.

## Add or correct a tool

Open an issue with the [List your tool](../../issues/new?template=list-your-tool.yml) form, or a pull request editing `data/tools.json` (give a public source for each claim). Nobody pays for a place in the ranking.

## Deploy

Cloudflare Pages, direct upload: `python build.py && npx wrangler pages deploy dist --project-name at0-tools --branch main`.
