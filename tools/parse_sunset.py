"""Parse Sunset Distributing Nov-Dec 2026 price book (pdftotext -raw output) into
supplier-catalog rows matching data.json's schema.

usage: python3 -I parse_sunset.py RAW_TXT OUT_JSON
"""
import json, re, sys

raw_path, out_path = sys.argv[1], sys.argv[2]
lines = [l.strip() for l in open(raw_path, encoding="utf-8").read().replace("\f", "\n").split("\n")]
lines = [l for l in lines if l]
# re-join pack lines whose prices wrapped onto the next line
_j = []
for l in lines:
    if re.fullmatch(r"\d+\.\d{2}\*?(\s+\d+\.\d{2})?", l) and _j and re.search(r"(ML|OZ|LTR)", _j[-1]) and not re.search(r"\d+\.\d{2}$", _j[-1]):
        _j[-1] = _j[-1] + " " + l
    else:
        _j.append(l)
lines = _j

SECTIONS = {
    "BEER": ("Beer", ""),
    "IMPORTED BEER": ("Beer", "Import"),
    "NON-ALCOHOLIC BEER": ("Non-Alcoholic", ""),
    "HARD CIDER": ("Cider", ""),
    "NON-ALCOHOLIC CIDER & KOMBUCHA": ("Non-Alcoholic", ""),
    "HARD KOMBUCHA": ("Kombucha", ""),
    "HARD SELTZER / TEA / LEMONADE / SODA": ("RTD / Seltzer", ""),
    "READY-TO-DRINK COCKTAILS": ("RTD / Seltzer", ""),
    "NON-ALCOHOLIC MOCKTAILS": ("Non-Alcoholic", ""),
    "SPIRITS": ("Spirits", ""),
    "WINE": ("Wine", ""),
    "CBD BEVERAGES": ("Non-Alcoholic", ""),
    "NON-ALCOHOLIC BEVERAGES": ("Non-Alcoholic", ""),
}
NA_SUB = {"WATER", "SPARKLING WATER", "FLAVORED WATER", "TEA", "COFFEE", "ENERGY DRINKS",
          "LEMONADE", "SODA", "JUICE", "MILK", "HYDRATION DRINKS"}

PRICE_RE = re.compile(r"^(?P<pack>.+?)\s+(?P<price>\d+\.\d{2})(?P<qd>\*)?(?:\s+(?P<shelf>\d+\.\d{2}))?$")
PACK_KW = re.compile(r"(OZ|ML|LTR|\d\s*L\b|\dL\b|BBL|KEG|GAL|CAN|BOTTLE|PET|PETAINER|BIB|JUG|TETRA|CUPS|BARREL)")
NOTE_START = re.compile(r"^(NOT AVAILABLE|ONLY AVAILABLE|AVAILABLE |NO SANTA|INQUIRE WITH|PLEASE ASK|QUANTITY PROMOTION|\*QD PRICING|\*SEASONAL|BUY |\*\*CASES)")
IGNORE = re.compile(r"^(DETAILS AND PRICES|PACKAGE PRICE SUGG|\d{1,2}$|RIVER, OR$|EST\. 1882$|@SUNSET|HANDFAMILY|Keg Deposits|• |NEW USER|SET UP AN|ACCOUNT TO|GET STARTED|EXISTING USER|LOG IN HERE|TO ORDER|& PAY|LOOKING TO PLACE|HYDRATION DRINKS, CONT\.)")


def is_supplier(i):
    return i + 1 < len(lines) and lines[i + 1].startswith("PACKAGE PRICE")


def pack_match(l):
    m = PRICE_RE.match(l)
    if m and PACK_KW.search(m.group("pack")):
        return m
    return None


SMALL = {"and", "or", "of", "the", "w/", "with", "&", "a", "in", "to"}
KEEP_UP = {"IPA", "DIPA", "TIPA", "WCIPA", "WC", "NA", "POG", "P.O.G.", "BA", "LBH", "MT", "OG", "II", "III",
           "SD", "IE", "OC", "RTD", "RTD'S", "BBQ", "USA", "UK", "CBD", "S.I.P.A.", "OMG", "HLA", "XL",
           "B", "BIB", "PET", "FMB", "SDC", "QD", "IPA's", "AF", "1868", "LTR", "6YR", "10YR", "6.66", "8"}


def tc(s):
    words = s.split()
    out = []
    for i, w in enumerate(words):
        core = re.sub(r"[^A-Za-z0-9'.!&/]", "", w)
        if core.upper() in KEEP_UP or re.fullmatch(r"\d+(\.\d+)?(OZ|ML|L|LTR|YR)?", core.upper() or "x"):
            out.append(w.replace("OZ", "oz").replace("ML", "ml") if re.search(r"\d", w) else w)
            continue
        lw = w.lower()
        if i and lw in SMALL:
            out.append(lw)
            continue
        # capitalize after (, ", -, /
        t = re.sub(r"(^|[\(\"\-/])([a-z])", lambda m: m.group(1) + m.group(2).upper(), lw)
        t = re.sub(r"'S\b", "'s", t)
        out.append(t)
    r = " ".join(out)
    r = r.replace("Mc Cormick", "McCormick").replace("Mccormick", "McCormick")
    return r


BRAND_FIX = {
    "BJ'S BREWHOUSE": "BJ's Brewhouse", "21ST AMENDMENT": "21st Amendment Brewery",
    "R & D BITTERS": "R & D Bitters", "HOP WTR": "Hop WTR", "GT'S CLASSIC KOMBUCHA": "GT's Classic Kombucha",
    "L.A. LIBATIONS WATER": "LA Libations", "DE LA CALLE! TEPACHE": "De La Calle! Tepache",
    "CRABBIES - EDINBURGH, SCOTLANDS": "Crabbies", "LOVERBOY RTD'S": "Loverboy",
    "CLUB KOKOMO RTD'S": "Club Kokomo", "NEMO'S NUTCRACKER FMB": "Nemo's Nutcracker",
    "BIG SIPZ \"COCKTAILS\"": "Big Sipz", "DONNA'S PICKLE BEER": "Donna's Pickle Beer",
    "DRAKE'S BREWING": "Drake's Brewing", "BLAKE'S HARD CIDER": "Blake's Hard Cider",
    "MARTINELLI'S HARD CIDER": "Martinelli's Hard Cider", "HUSSONG'S TEQUILA": "Hussong's Tequila",
    "WELCH'S": "Welch's", "ZENTOPIA - CBD": "Zentopia",
}
ORIGIN_FIX = {"SCOTLANDS": "Scotland"}


LEFT_ONLY = {"NOVA EASY KOMBUCHA - NON ALC", "PORCH POUNDER - CANNED WINE", "PRIVATE LABEL - KEGGED WINE",
             "KEG KRAFT - WINE BASED KEGGED COCKTAILS", "RANCHO LA GLORIA - WINE BASED COCKTAILS",
             "RECESS - MOOD", "YOJU - YOGURT SOJU"}
BRAND_FIX.update({"BRASSERIE D'ACHOUFFE - BELGIUM": "Brasserie d'Achouffe", "MOOD BY BOOCHCRAFT": "Mood by Boochcraft",
                  "RREY - MONTERREY, MEXICO": "RREY", "BREW DR KOMBUCHA": "Brew Dr. Kombucha"})


def split_brand(h):
    h = re.sub(r",\s*CO(NT)?\.?$", "", h).strip()
    if h == "PRIVATE LABEL - KEGGED WINE":
        return h, "Private Label Kegged Wine", ""
    if h in LEFT_ONLY:
        return h, tc(h.split(" - ")[0]), ""
    if h == "BRASSERIE D'ACHOUFFE - BELGIUM":
        return h, BRAND_FIX[h], "Belgium"
    if h == "RREY - MONTERREY, MEXICO":
        return h, "RREY", "Mexico"
    if h in BRAND_FIX:
        b = BRAND_FIX[h]
        origin = "Scotland" if "SCOTLAND" in h else ""
        return h, b, origin
    origin = ""
    if " - " in h:
        left, right = h.split(" - ", 1)
        right_clean = re.sub(r"\s*\(.*?\)", "", right).strip()
        # Country / city suffix on imported brands
        if any(k in right_clean for k in ["MEXICO", "BELGIUM", "DENMARK", "GUATEMALA", "HONDURAS", "FRANCE",
                                          "CANADA", "CUBA", "PHILIPPINES", "UK", "GERMANY", "NICARAGUA", "SCOTLAND"]):
            origin = tc(right_clean.split(",")[-1].strip())
            return h, tc(left), origin
    return h, tc(h), origin


def pack_fmt(p):
    p = re.sub(r"\s+", " ", p.strip())
    p = p.replace("1/2BBL KEG2", "1/2 BBL KEG").replace("1/6BBL KEG2", "1/6 BBL KEG").replace("KEG2", "KEG")
    s = p.lower()
    s = re.sub(r"\bbbl\b", "BBL", s)
    s = re.sub(r"(\d)pk\b", r"\1pk", s)
    s = s.replace("ltr", "L").replace("pet", "PET").replace("bib", "BIB")
    return s


ML_BUCKETS = [(100, "Mini (≤100ml)"), (200, "101–200ml"), (375, "201–375ml"), (500, "376–500ml"),
              (750, "501–750ml"), (1000, "751ml–1L"), (10 ** 9, "Large (>1L)")]


def bucket(pack):
    P = pack.upper()
    if re.search(r"KEG|BBL|PETAINER|\bBIB\b", P) or (re.search(r"\bGAL\b", P) and "PET" not in P):
        return "Keg / Draft"
    if re.search(r"\dPK|OZ|\d+ / [\d.]+ CAN", P):
        return "Multipack"
    m = re.search(r"(\d+(?:\.\d+)?)\s*(ML|LTR|L)\b", P)
    if m:
        v = float(m.group(1)) * (1 if m.group(2) == "ML" else 1000)
        for lim, name in ML_BUCKETS:
            if v <= lim:
                return name
    if re.search(r"GAL PET", P):
        return "Large (>1L)"
    return "Other"


def beer_type(name, brand):
    n = (name + " ").upper()
    if re.search(r"\bSOUR|GOSE|BERLINER|LAMBIC", n): return "Sour"
    if re.search(r"STOUT|PORTER", n): return "Stout/Porter"
    if re.search(r"IPA|IMPERIAL|DOUBLE IPA", n): return "IPA"
    if re.search(r"HEFE|WEISS|WHEAT|WIT\b|WITBIER|WHITE ALE|BLANC", n): return "Wheat/Hefe"
    if re.search(r"LAGER|PILS|PILSNER|PILSENER|HELLES|KOLSCH|KÖLSCH|BOCK|DUNKEL|CERVEZA|MEXICAN|MICHELADA|CHELADA", n): return "Lager"
    if re.search(r"\bALE\b|BLONDE|AMBER|RED|BROWN|SAISON|TRIPEL|QUAD|PALE|DUBBEL|BRUNE|TRIPLE", n): return "Ale"
    return "Other Beer"


def spirit_type(name, brand):
    n = (brand + " " + name).upper()
    if "BITTERS" in n: return "Other Spirit"
    if re.search(r"TEQUILA|MEZCAL", n) and "TEQUILA ROSE" not in n: return "Tequila / Mezcal"
    if re.search(r"WHISKEY|WHISKY|BOURBON|\bRYE\b|OLD FASHIONED|DEMON SEED", n): return "Whiskey / Bourbon"
    if re.search(r"VODKA", n): return "Vodka"
    if re.search(r"\bGIN\b", n): return "Gin"
    if re.search(r"\bRUM\b", n): return "Rum"
    if re.search(r"CREAM|LIQUEUR|TRIPLE SEC|TEQUILA ROSE|ESPRESSO|MAPLE", n): return "Liqueur / Cordial"
    if re.search(r"RON RIO", n): return "Rum"
    return "Other Spirit"


def wine_type(name):
    n = name.upper()
    for k, t in [("SAUVIGNON", "Sauvignon Blanc"), ("CHARDONNAY", "Chardonnay"), ("PINOT NOIR", "Pinot Noir"),
                 ("PINOT GRIGIO", "Pinot Grigio/Gris"), ("ROSE", "Rosé"), ("BUBBLY", "Sparkling/Champagne"),
                 ("SPARKLING", "Sparkling/Champagne"), ("SANGRIA", "Sangria"), ("MALBEC", "Other Wine"),
                 ("RED", "Red Blend")]:
        if k in n: return t
    return "Other Wine"


rows = []
cat, origin_default = "Beer", ""
na_sub = ""
brand_h, brand, origin = "", "", ""
name_buf = []
cur_name = ""
note_mode = False
block_rows = []   # rows of current supplier block, for attaching notes
notes = []

def flush_notes():
    global notes, block_rows
    if notes:
        for txt in notes:
            txt = re.sub(r"\s+", " ", txt).strip()
            for r in block_rows:
                r["_notes"].append(txt)
    notes = []

for i, l in enumerate(lines):
    if l in SECTIONS and i + 1 < len(lines) and (is_supplier(i + 1) or lines[i + 1] in SECTIONS
            or re.sub(r",\s*CO(NT)?\.?$", "", lines[i + 1]) in NA_SUB):
        flush_notes(); note_mode = False
        cat, origin_default = SECTIONS[l]; na_sub = ""; name_buf = []
        continue
    base = re.sub(r",\s*CO(NT)?\.?$", "", l)
    if cat == "Non-Alcoholic" and base in NA_SUB and not is_supplier(i):
        na_sub = base.title(); continue
    if IGNORE.match(l):
        continue
    if is_supplier(i):
        flush_notes(); note_mode = False
        bh, b, o = split_brand(l)
        if bh != brand_h:
            block_rows = []
        brand_h, brand, origin = bh, b, o
        name_buf = []
        continue
    m = pack_match(l)
    if m:
        if name_buf:
            cur_name = " ".join(name_buf); name_buf = []
        note_mode = False
        pack = pack_fmt(m.group("pack"))
        r = {"_brand_h": brand_h, "brand": brand, "_cat": cat, "_sub": na_sub,
             "_origin": origin or origin_default, "_rawname": cur_name, "pack": pack,
             "price": float(m.group("price")), "_qd": bool(m.group("qd")),
             "_shelf": float(m.group("shelf")) if m.group("shelf") else None, "_notes": []}
        rows.append(r); block_rows.append(r)
        continue
    if NOTE_START.match(l):
        note_mode = True; notes.append(l); continue
    if note_mode:
        # a line followed by a pack line is a product name, not a note continuation
        if i + 1 < len(lines) and pack_match(lines[i + 1]):
            note_mode = False
        else:
            notes[-1] = notes[-1] + " " + l; continue
    # product name line (may wrap)
    if name_buf and pack_match(lines[i - 1]) is None:
        name_buf.append(l)
    else:
        name_buf = [l]
flush_notes()

# ---- manual fixups for PDF column-order scrambles ----
# Faygo: RED POP / FIREWORK / CREME SODA each one 24/23oz PET row
fay = [r for r in rows if r["_brand_h"] == "FAYGO SODA"]
for r in fay:
    if r["_rawname"] in ("FIREWORK CREME SODA",):
        r["_rawname"] = "CREME SODA"
reds = [r for r in fay if r["_rawname"] == "RED POP"]
if len(reds) == 2:
    reds[1]["_rawname"] = "FIREWORK"
# Tropical Ice (16.9oz bottles @ $20) is a Recover 180 flavor printed out of column order
for r in rows:
    if r["_brand_h"] == "ROAR ORGANICS" and r["_rawname"] == "TROPICAL ICE":
        r["_brand_h"] = "RECOVER 180 SPORTS DRINK"; r["brand"] = "Recover 180 Sports Drink"
        r["_notes"] = []
rec_notes = [n for r in rows if r["_brand_h"] == "ROAR ORGANICS" for n in r["_notes"] if "LOS ANGELES" in n]
for r in rows:
    if r["_brand_h"] == "ROAR ORGANICS":
        r["_notes"] = [n for n in r["_notes"] if "LOS ANGELES" not in n]
    if r["_brand_h"] == "RECOVER 180 SPORTS DRINK" and rec_notes:
        r["_notes"] = sorted(set(r["_notes"] + rec_notes[:1]))

out = []
for r in rows:
    name = tc(r["_rawname"]) if r["_rawname"] else r["brand"]
    c = r["_cat"]
    if c == "Beer":
        typ = beer_type(r["_rawname"], r["brand"])
    elif c == "Spirits":
        typ = spirit_type(r["_rawname"], r["brand"])
    elif c == "Wine":
        typ = wine_type(r["_rawname"])
    else:
        typ = ""
    desc = []
    if r["_shelf"] is not None and bucket(r["pack"]) != "Keg / Draft":
        desc.append(f"Sugg. shelf ${r['_shelf']:.2f}")
    if r["_qd"]:
        desc.append("Quantity-discount price, not front-line")
    if r["_sub"]:
        desc.append(r["_sub"])
    for n in r["_notes"]:
        if n.startswith("*QD PRICING"):
            continue
        n2 = n[0] + n[1:].lower()
        n2 = re.sub(r"\b(sd|la|oc|ie|slo|sdc)\b", lambda m: m.group(1).upper(), n2)
        for place in ["ventura", "santa barbara", "orange", "kern", "los angeles", "san diego", "san luis obispo",
                      "paso robles", "san gabriel valley", "palmdale", "lancaster", "counties", "county"]:
            n2 = re.sub(r"\b" + place + r"\b", place.title() if place not in ("counties", "county") else place, n2)
        desc.append(n2)
    out.append({
        "supplier": "Sunset Distributing", "cat": c, "brand": r["brand"], "name": name,
        "pack": r["pack"], "size": r["pack"], "price": r["price"], "case_price": None,
        "abv": "", "origin": r["_origin"], "desc": " · ".join(desc), "img": "", "url": "", "sku": "",
        "size_bucket": bucket(r["pack"]), "type": typ,
    })

json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print(len(out), "rows")
