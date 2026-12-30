"""Parse the JVS Imports price book PDF (SevenFifty/Provi export) into catalog rows.

usage:
  pdftotext -raw -f 1 -l 2 PriceBook.pdf toc.txt      # table of contents (country/region names)
  pdftotext -layout -f 3 -l LAST_PRODUCT_PAGE PriceBook.pdf body.txt   # stop before the Index pages
  python3 -I tools/parse_jvs.py toc.txt body.txt jvs.json

Price = Frontline (per bottle/unit), case_price = "One case". Volume discounts go in desc.
"""
import json, re, sys

toc_path, body_path, out_path = sys.argv[1:4]

# Country / region headers come from the TOC (pdftotext -raw): each country is followed by its regions.
COUNTRIES = {"Argentina", "Armenia", "Austria", "Bosnia-Herzegovina", "Brazil", "Bulgaria", "Croatia",
             "Czech Republic", "England", "France", "Georgia", "Germany", "Guyana", "Hungary", "India", "Israel",
             "Italy", "Jamaica", "Japan", "Jordan", "Lebanon", "Lithuania", "Macedonia", "Mexico", "Moldova",
             "Montenegro", "Multiple", "Nepal", "Netherlands", "New Zealand", "Panama", "Poland", "Portugal",
             "Romania", "Russia", "Scotland", "Serbia", "Spain", "Turkey", "Ukraine", "United States",
             "Uzbekistan", "Vietnam"}
toc = open(toc_path, encoding="utf-8").read()
places, region_of = set(), {}
cur_c = ""
for name in re.findall(r"^([^.\n]+?) \.{5,}", toc, re.M):
    name = re.sub(r"^\w+ ?: ", "", name.strip())   # index-style "Wine: X" just in case
    places.add(name)
    if name in COUNTRIES: cur_c = name
    elif cur_c: region_of.setdefault(name, cur_c)

SECTIONS = {"Spirits", "Wine", "Beer", "Mead", "Combo", "Sake", "Cider"}
SEC_CAT = {"Spirits": "Spirits", "Wine": "Wine", "Beer": "Beer", "Mead": "Other",
           "Combo": "Other", "Sake": "Wine", "Cider": "Cider"}

PRICE = re.compile(r"^(?P<lead>.*?)\s+(?P<front>\$[\d,]+\.\d\d)\s+(?P<case>\$[\d,]+\.\d\d|-)(?:\s{2,}(?P<disc>\S.*))?$")
FOOTER = re.compile(r"^\d{4}-\d\d-\d\d\s+Browse our portfolio")

ML_BUCKETS = [(100, "Mini (≤100ml)"), (200, "101–200ml"), (375, "201–375ml"), (500, "376–500ml"),
              (750, "501–750ml"), (1000, "751ml–1L"), (10 ** 9, "Large (>1L)")]


def money(s):
    return float(s.replace("$", "").replace(",", ""))


def bucket(size):
    S = size.upper()
    if re.search(r"KEG|BBL|\bGAL", S): return "Keg / Draft"
    m = re.search(r"([\d.]+)\s*(ML|L|OZ)\b", S)
    if not m: return "Other"
    v = float(m.group(1)) * {"ML": 1, "L": 1000, "OZ": 29.5735}[m.group(2)]
    for lim, name in ML_BUCKETS:
        if v <= lim + 0.5: return name
    return "Other"


def beer_type(n):
    n = n.upper() + " "
    if re.search(r"\bSOUR|GOSE|LAMBIC", n): return "Sour"
    if re.search(r"STOUT|PORTER", n): return "Stout/Porter"
    if "IPA" in n: return "IPA"
    if re.search(r"HEFE|WEISS|WHEAT|\bWIT\b|WITBIER|WHITE ALE", n): return "Wheat/Hefe"
    if re.search(r"LAGER|PILS|HELLES|KOLSCH|BOCK|DUNKEL|SVITLE|PREMIUM|EXPORT|LIGHT", n): return "Lager"
    if re.search(r"\bALE\b|BLONDE|AMBER|\bRED\b|BROWN|SAISON|TRIPEL|PALE|DARK", n): return "Ale"
    return "Other Beer"


def spirit_type(n):
    n = n.upper()
    if re.search(r"TEQUILA|MEZCAL|RAICILLA|SOTOL|BACANORA|CHARANDA", n): return "Tequila / Mezcal"
    if re.search(r"WHISKEY|WHISKY|BOURBON|\bRYE\b|SCOTCH", n): return "Whiskey / Bourbon"
    if "VODKA" in n: return "Vodka"
    if re.search(r"\bGIN\b", n): return "Gin"
    if re.search(r"\bRUM\b|CACHA", n): return "Rum"
    if re.search(r"BRANDY|COGNAC|ARMAGNAC|RAKIA|SLIVOVITZ|CHACHA|GRAPPA|PISCO|OBSTLER", n): return "Cognac / Brandy"
    if re.search(r"LIQUEUR|LIMONCELLO|CREAM|CORDIAL|BITTER|AMARO|KRUŠKOVAC", n): return "Liqueur / Cordial"
    return "Other Spirit"


def wine_type(n):
    n = n.upper()
    for k, t in [("SPARKLING", "Sparkling/Champagne"), ("BRUT", "Sparkling/Champagne"), ("CHAMPAGNE", "Sparkling/Champagne"),
                 ("ROSÉ", "Rosé"), ("ROSE ", "Rosé"), ("SAUVIGNON BLANC", "Sauvignon Blanc"), ("CABERNET", "Cabernet"),
                 ("CHARDONNAY", "Chardonnay"), ("PINOT NOIR", "Pinot Noir"), ("PINOT GRIGIO", "Pinot Grigio/Gris"),
                 ("PINOT GRIS", "Pinot Grigio/Gris"), ("MERLOT", "Merlot"), ("SYRAH", "Syrah/Shiraz"), ("SHIRAZ", "Syrah/Shiraz"),
                 ("ZINFANDEL", "Zinfandel"), ("RIESLING", "Moscato/Riesling"), ("MUSCAT", "Moscato/Riesling"),
                 ("MOSCATO", "Moscato/Riesling"), ("RED BLEND", "Red Blend")]:
        if k in n: return t
    return "Other Wine"


def typ(section, name):
    if section == "Beer": return beer_type(name)
    if section == "Spirits": return spirit_type(name)
    if section in ("Wine", "Sake"): return "Other Wine" if section == "Sake" else wine_type(name)
    return ""


rows, section, country, region, brand = [], "", "", "", ""
gap = False
pagebreak = False   # a row can wrap across a page break; keep it open until real content shows up
SHORTCODE = re.compile(r"\d+/|\b\d+(?:\.\d+)?\s*(?:L|ml)\b|\d+(?:\.\d+)?\s*%|\d+\s*pr\b|^\d+(?:\s|$)", re.I)
cur = None          # row being built (continuation lines attach here)
lines = open(body_path, encoding="utf-8").read().split("\n")


def finish():
    global cur
    if not cur: return
    full = re.sub(r"\s+", " ", " ".join(cur["_name"])).strip()
    size, pack, extras = "", "", []
    segs = [x.strip() for x in full.split(" · ")]
    for i in range(len(segs) - 1, 0, -1):
        m = re.search(r"([\d.]+\s*(?:mL|L|oz)[^×]*?)\s*×\s*(\d+)", segs[i])
        if m:
            size, pack = m.group(1).strip(), f"{m.group(2)} per Case"
            extras = [x for x in segs[i + 1:] if x]
            full = " · ".join(segs[:i])
            break
    full = full.rstrip("· ").strip()
    left = " ".join(cur["_left"])
    abv = ""
    m = re.search(r"(\d+(?:\.\d+)?)\s*%", left)
    if m: abv = m.group(1) + "%"
    else:
        m = re.search(r"\b(\d+)\s*pr\b", left, re.I)
        if m: abv = f"{int(m.group(1)) / 2:g}%"
    desc = []
    if cur["_disc"]: desc.append("Volume discount: " + cur["_disc"])
    for e in extras:
        m = re.match(r"(WE|WS|JS|RP|WA|D)\s*(\d{2,3})\b", e)
        if m: desc.append(f"{m.group(1)} {m.group(2)} pts")
    if "On-Premise Only" in full: desc.append("On-premise only")
    rows.append({
        "supplier": "JVS Imports", "cat": SEC_CAT.get(cur["_sec"], "Other"), "brand": cur["_brand"],
        "name": full, "size": size, "pack": pack, "sku": cur["_sku"],
        "price": cur["_front"], "case_price": cur["_case"], "abv": abv,
        "origin": cur["_origin"], "desc": " · ".join(desc), "img": "", "url": "",
        "size_bucket": bucket(size), "type": typ(cur["_sec"], cur["_brand"] + " " + full),
    })
    cur = None


def next_text(i):
    for x in lines[i + 1:]:
        if x.strip(): return x
    return ""


for idx, raw in enumerate(lines):
    line = raw.rstrip()
    s = line.strip()
    if not s:
        gap = True
        continue
    if FOOTER.match(s):
        pagebreak = True; continue
    if gap and not pagebreak:
        finish()
    gap = False
    if pagebreak and s in SECTIONS and not raw.startswith(" "):
        continue                       # running page header
    if pagebreak and s.startswith("SKU ") and "Frontline" in s:
        continue                       # column header repeated at the top of a continued brand
    if pagebreak:
        pagebreak = False
        if cur and not PRICE.match(line) and not (s.startswith("SKU ") and "Frontline" in s) and s not in places \
                and s not in SECTIONS and (" · " not in " ".join(cur["_name"]) or SHORTCODE.search(s)
                     or (SHORTCODE.search(next_text(idx).strip()) and not PRICE.match(next_text(idx)))):
            pass                       # fall through: treated as a continuation of the open row
        else:
            finish()
    if s in SECTIONS:
        finish()
        if raw.startswith(" "):      # indented = a new section starts here (unindented = running page header)
            section, country, region = s, "", ""
        continue
    if s.startswith("SKU ") and "Frontline" in s:
        finish(); continue
    m = PRICE.match(line)
    if m:
        finish()
        lead = m.group("lead")
        parts = re.split(r"\s{2,}", lead.strip(), maxsplit=1)
        if lead.startswith(" ") or len(parts) == 1:
            sku, name = "", lead.strip()
            name_col = len(lead) - len(lead.lstrip())
        else:
            sku, name = parts
            name_col = lead.index(name, len(sku))
        cur = {"_sku": sku, "_name": [name], "_left": [], "_front": money(m.group("front")),
               "_case": None if m.group("case") == "-" else money(m.group("case")), "_disc": (m.group("disc") or "").strip(),
               "_sec": section, "_brand": brand, "_col": name_col,
               "_origin": ", ".join(x for x in (region, country) if x)}
        continue
    if cur:   # continuation line: left column = short code / ABV, right column = name wrap
        col = cur["_col"]
        leftp, rightp = line[:max(col - 1, 0)].strip(), line[max(col - 1, 0):].strip()
        if leftp: cur["_left"].append(leftp)
        if rightp:
            if re.match(r"^\$[\d,]+\.\d\d", rightp):
                continue
            cur["_name"].append(rightp)
        continue
    # standalone header line
    if s in places:
        if s in COUNTRIES:
            country, region = s, ""
        else:
            region = s
            country = region_of.get(s, country)
        continue
    brand = s
    continue

finish()
json.dump(rows, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print(len(rows), "rows")
