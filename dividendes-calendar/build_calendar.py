#!/usr/bin/env python3
"""Génère docs/dividendes.ics (détachements + paiements de dividendes, CAC 40 / SBF 120)
à partir de Boursorama. Les événements s'accumulent dans data/events.json (historique conservé)."""
import csv, hashlib, json, re, sys, time, datetime as dt
from pathlib import Path

ROOT = Path(__file__).parent
EVENTS = ROOT / "data" / "events.json"
UNIVERS = ROOT / "data" / "univers.json"
MANUEL = ROOT / "data" / "manuel.csv"
OUT = ROOT / "docs" / "dividendes.ics"
BASE = "https://www.boursorama.com"
INDICES = {"CAC 40": "1rPCAC", "SBF 120": "1rPPX4"}
MOIS = {m: i + 1 for i, m in enumerate(
    "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split())}
MOIS["fevrier"], MOIS["aout"], MOIS["decembre"] = 2, 8, 12
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; calendrier-dividendes/1.0; usage personnel)",
           "Accept-Language": "fr-FR,fr;q=0.9"}
TODAY = dt.date.today()


def get(url):
    import requests
    time.sleep(1.5)  # politesse envers le site
    r = requests.get(url, headers=HEADERS, timeout=30)
    r.raise_for_status()
    return r.text


def parse_date(txt):
    """'lun 05 octobre' -> date (année la plus proche d'aujourd'hui)."""
    m = re.search(r"(\d{1,2})\s+([a-zéûô]+)", txt.lower())
    if not m or m.group(2) not in MOIS:
        return None
    best = None
    for y in (TODAY.year - 1, TODAY.year, TODAY.year + 1):
        try:
            d = dt.date(y, MOIS[m.group(2)], int(m.group(1)))
        except ValueError:
            continue
        if best is None or abs((d - TODAY).days) < abs((best - TODAY).days):
            best = d
    return best


def kind(evt):
    e = evt.lower()
    if e.startswith("détachement") or e.startswith("detachement"):
        return "Détachement"
    if e.startswith("paiement"):
        return "Paiement"
    return None


def code_of(a):
    m = re.search(r"/cours/(1r[A-Z]\w+)/", a.get("href", "")) if a else None
    return m.group(1) if m else None


def parse_dividend_page(html):
    """Page /calendriers/dividendes : date | société | évènement | montant | rendement."""
    from bs4 import BeautifulSoup
    out = []
    for tr in BeautifulSoup(html, "html.parser").select("tr"):
        td = [c.get_text(" ", strip=True) for c in tr.find_all("td")]
        if len(td) < 4:
            continue
        d, k = parse_date(td[0]), kind(td[2])
        code = code_of(tr.find("a"))
        if d and k and code:
            out.append(dict(code=code, nom=td[1], type=k, date=d.isoformat(),
                            detail=td[2], montant=td[3]))
    return out


def parse_agenda_page(html):
    """Page /calendriers/societes-cotees : onglets par jour, lignes heure | société | évènement."""
    from bs4 import BeautifulSoup
    soup, out = BeautifulSoup(html, "html.parser"), []
    for tab in soup.select('a[href^="#tab"]'):
        d = parse_date(tab.get_text(" ", strip=True))
        panel = soup.find(id=tab["href"][1:])
        if not d or not panel:
            continue
        for tr in panel.select("tr"):
            td = [c.get_text(" ", strip=True) for c in tr.find_all("td")]
            if len(td) < 3 or not kind(td[2]):
                continue
            code = code_of(tr.find("a"))
            if code:
                out.append(dict(code=code, nom=td[1], type=kind(td[2]), date=d.isoformat(),
                                detail=td[2], montant=""))
    return out


def follow_links(html, pattern):
    from bs4 import BeautifulSoup
    seen = []
    for a in BeautifulSoup(html, "html.parser").find_all("a", href=True):
        if re.search(pattern, a.get_text(" ", strip=True), re.I) and not a["href"].startswith(("#", "javascript")):
            u = a["href"] if a["href"].startswith("http") else BASE + a["href"]
            if u not in seen:
                seen.append(u)
    return seen


def load_univers():
    """Constituants CAC 40 + SBF 120 (codes Boursorama). Garde la dernière liste valide si échec."""
    codes = set()
    try:
        import re as _re
        for nom, idx in INDICES.items():
            found = set()
            for page in range(1, 6):
                url = f"{BASE}/bourse/actions/cotations/?quotation_az_filter%5Bmarket%5D={idx}&page={page}"
                html = get(url)
                new = set(_re.findall(r"/cours/(1rP[A-Z0-9]+)/", html)) - found
                if not new:
                    break
                found |= new
            print(f"{nom}: {len(found)} valeurs trouvées")
            if len(found) >= (30 if idx == "1rPCAC" else 90):
                codes |= found
    except Exception as e:
        print("Univers: échec de récupération ->", e)
    if len(codes) >= 90:
        UNIVERS.write_text(json.dumps(sorted(codes)))
    elif UNIVERS.exists():
        print("Univers: j'utilise la dernière liste valide enregistrée")
        codes = set(json.loads(UNIVERS.read_text()))
    else:
        print("ATTENTION: liste CAC 40/SBF 120 introuvable -> aucun filtre appliqué")
    return codes


def collect():
    events = []
    for path, parser, links in (
        ("/bourse/actualites/calendriers/dividendes", parse_dividend_page, r"(janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre)\s+20\d\d"),
        ("/bourse/actualites/calendriers/societes-cotees", parse_agenda_page, r"^Du \d\d/\d\d/\d{4} au"),
    ):
        try:
            html = get(BASE + path)
            pages = [html] + [get(u) for u in follow_links(html, links)[:60]]
            n = sum(len(e := parser(p)) and events.extend(e) or len(e) for p in pages)
            print(f"{path}: {n} événements sur {len(pages)} page(s)")
        except Exception as e:
            print(f"{path}: ERREUR {e}")
    if MANUEL.exists():
        for r in csv.DictReader(MANUEL.open(encoding="utf-8")):
            events.append(dict(code=r["code"], nom=r["societe"], type=r["type"], date=r["date"],
                               detail="Ajout manuel", montant=r.get("montant", "")))
    return events


def merge(new, univers):
    db = json.loads(EVENTS.read_text()) if EVENTS.exists() else {}
    for e in new:
        if univers and e["code"] not in univers:
            continue
        uid = hashlib.sha1(f'{e["code"]}|{e["type"]}|{e["date"]}'.encode()).hexdigest()[:16]
        db[uid] = e
    EVENTS.write_text(json.dumps(db, ensure_ascii=False, indent=1, sort_keys=True))
    return db


def esc(s):
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def fold(line):
    b, out = line.encode(), []
    while len(b) > 74:
        cut = 74
        while (b[cut] & 0xC0) == 0x80:
            cut -= 1
        out.append(b[:cut].decode()); b = b[cut:]
        b = b" " + b
    out.append(b.decode())
    return "\r\n".join(out)


def write_ics(db, path=OUT):
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    L = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//calendrier-dividendes//FR", "CALSCALE:GREGORIAN",
         "METHOD:PUBLISH", "X-WR-CALNAME:Dividendes CAC 40 / SBF 120", "X-WR-TIMEZONE:Europe/Paris",
         "REFRESH-INTERVAL;VALUE=DURATION:PT12H", "X-PUBLISHED-TTL:PT12H"]
    for uid, e in sorted(db.items(), key=lambda kv: kv[1]["date"]):
        d = dt.date.fromisoformat(e["date"])
        icon = "✂️" if e["type"] == "Détachement" else "💶"
        m = e.get("montant", "")
        title = f'{icon} {e["type"]} {e["nom"]}' + (f' ({m} €)' if re.match(r"^[\d,\.]+$", m or "") else "")
        desc = f'{e["detail"]} — {e["nom"]}\nSource : Boursorama (non contractuel, à vérifier auprès de la société).'
        L += ["BEGIN:VEVENT", f"UID:{uid}@dividendes-calendar", f"DTSTAMP:{now}",
              f"DTSTART;VALUE=DATE:{d:%Y%m%d}", f"DTEND;VALUE=DATE:{d + dt.timedelta(days=1):%Y%m%d}",
              f"SUMMARY:{esc(title)}", f"DESCRIPTION:{esc(desc)}", "TRANSP:TRANSPARENT",
              "BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{esc(title)}", "TRIGGER:-P1D", "END:VALARM",
              "END:VEVENT"]
    L.append("END:VCALENDAR")
    path.parent.mkdir(exist_ok=True)
    path.write_text("\r\n".join(fold(x) for x in L) + "\r\n", encoding="utf-8")
    print(f"{len(db)} événements écrits dans {path}")


def selftest():
    div = """<table><tr><td>mar 13 octobre</td><td>VINCI</td><td>Détachement (acompte)</td><td>1,10</td><td>-</td>
    <td><a href="/cours/1rPDG/">x</a></td></tr></table>"""
    div = div.replace("<td><a", "<td><a").replace("</td></tr>", "</tr>")  # lien dans la ligne
    ag = """<a href="#tab1">lun 26 octobre</a><div id="tab1"><table>
    <tr><td>00:00</td><td><a href="/cours/1rPPM/">PMI</a></td><td>Paiement acompte dividendes</td></tr>
    <tr><td>00:00</td><td><a href="/cours/1rPORA/">Orange</a></td><td>Chiffre d'affaires</td></tr></table></div>"""
    a, b = parse_dividend_page(div), parse_agenda_page(ag)
    assert len(a) == 1 and a[0]["type"] == "Détachement", a
    assert len(b) == 1 and b[0]["type"] == "Paiement", b
    db = {"t1": a[0], "t2": b[0]}
    write_ics(db, Path("/tmp/selftest.ics"))
    print("selftest OK")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest(); sys.exit()
    write_ics(merge(collect(), load_univers()))
