# BroBasket Supplier Catalog — Internal Sourcing Tool

A searchable database of 34,229 products across all 7 distributors (beer, wine, spirits, RTDs, non-alc).

## Files
- `index.html` — the app
- `data.json` — the product data (must sit in the SAME folder as index.html)

## Use it locally
Because it loads `data.json` via fetch, double-clicking `index.html` may be blocked by browser security on some setups. Easiest local view:
```
cd brobasket-supplier-catalog
python3 -m http.server 8000
# open http://localhost:8000
```
Or just deploy it (below) — no server config needed.

## Deploy to Netlify via GitHub
1. Drop both files into your repo (e.g. a `/supplier-catalog/` folder).
2. Push. Netlify serves it as a static site — no build step.
3. It's plain HTML/JS, so it works as-is. (If you want it gated, put it behind Netlify password protection or a subdomain.)

## Updating the data later
Re-scrape into the same Excel format and send it back — I'll regenerate `data.json`. Schema per supplier tab is preserved in the build script.

## Suppliers & coverage
- SGproof / Southern Glazer's — 12,419
- BreakThru Beverage — 10,008
- SipMarket (Allied) — 4,847
- Skurnik (Wine) — 2,655
- Sunset Distributing — 2,609 (2,268 from the Nov–Dec 2026 price book PDF + 341 older-list rows for 48 brands not in that book, flagged in the card note)
- JVS Imports — 859 (Dec 2026 price book; imported spirits, wine, beer — Georgia, Mexico, Poland, Scotland, Eastern Europe and more)
- Pacific Beverage — 832

## Notes
- ~93% of products have a price; missing prices show "Call for price."
- Categories were inferred from product names for BreakThru (no category column in source). ~11% remain "Uncategorized" — genuinely ambiguous names.
- Sunset Distributing was refreshed 2026-12-09 from the Nov–Dec 2026 price book. Price = the book's PACKAGE PRICE (case/keg); suggested shelf price, county availability limits and quantity-discount (*) flags are in the card note (`desc`). Keg deposits ($30) and CRV are not included in prices.
- Prices are distributor wholesale and change often — always confirm on the supplier site.

## Refreshing Sunset Distributing from a new price book PDF
```
pdftotext -raw -f 4 -l 36 PriceBook.pdf raw.txt   # skip cover, TOC and supplier index pages
python3 -I tools/parse_sunset.py raw.txt sunset.json
python3 -I tools/merge_sunset.py data.json sunset.json
```
The parser has a few hand fixes for PDF column-order scrambles (Faygo, Recover 180 Tropical Ice, Neft wrapped price). Check its row count against the number of price lines in `raw.txt`.

## Refreshing JVS Imports from a new price book PDF
The book is a SevenFifty/Provi export (rep: Gerrit Carls). Product pages run from page 3 up to the page before "Index".
```
pdftotext -raw -f 1 -l 2 portfolio.pdf toc.txt          # table of contents -> country/region names
pdftotext -layout -f 3 -l 73 portfolio.pdf body.txt     # set -l to the last product page (before Index)
python3 -I tools/parse_jvs.py toc.txt body.txt jvs.json
python3 -I tools/merge_jvs.py data.json jvs.json
```
Price = Frontline (per bottle/can); case price = "One case". Volume discounts (e.g. "$142.00/4") and critic scores are in the card note. Rows marked "-" for one case are sold only at the discount tier shown in the note. Check the parser's row count against `grep -cE '(\$[0-9,]+\.[0-9]{2}|\s-)\s+(\$[0-9,]+\.[0-9]{2}|-)' body.txt`. ABV comes from the short-code column and is blank for ~40% of rows (mostly wine) where the book doesn't print it.
