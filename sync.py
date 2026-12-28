#!/usr/bin/env python3
"""Haalt bestaande koopwoningen binnen 50 km van Almelo op en schrijft ze naar bestaand.js.

  python3 sync.py          eenmalig bijwerken
  python3 sync.py server   site op http://localhost:4350 met een knop om bij te werken

Aanbod: zah.nl (koopaanbod van Pararius) en de sites van makelaars rond Almelo (makelaars.py). Alleen pagina's die hun robots.txt toestaat, één per seconde.
Bouwjaar, oppervlakte en plek op de kaart: BAG van het Kadaster, via PDOK.
"""
import html, json, math, os, re, subprocess, sys, threading, time, unicodedata
import urllib.error, urllib.parse, urllib.request, urllib.robotparser
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import makelaars

MAP = os.path.dirname(os.path.abspath(__file__))
UIT = os.path.join(MAP, 'bestaand.js')
CACHE = os.path.join(MAP, '.cache', 'bag.json')
TUSSEN = os.path.join(MAP, '.cache', 'tussenstand.json')
MIDDEN, STRAAL, POORT = (52.3567, 6.6625), 50, int(os.environ.get('POORT', 4350))
ZAH, AGENT = 'https://www.zah.nl', 'nieuwbouwkaart-sync/1.0 (prive, niet-commercieel)'
PAUZE, MAX_PER_PLAATS, TUSSEN_UREN = 1.0, 60, 12
stand = {'bezig': False, 'tekst': '', 'deel': 0, 'fout': None}


class Geweigerd(Exception):
    pass


def meld(tekst, deel):
    stand.update(tekst=tekst, deel=round(deel, 3))
    if sys.stdout.isatty() or int(deel * 100) % 10 == 0:
        print(f'{deel:4.0%}  {tekst}', flush=True)


def haal(url, pogingen=3):
    for i in range(pogingen):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': AGENT}), timeout=25) as r:
                return r.read().decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if url.startswith(ZAH) and e.code in (401, 403, 429):
                raise Geweigerd(f'zah.nl weigert het verzoek (code {e.code}). Probeer het later nog eens.')
            fout = f'code {e.code}'
        except OSError as e:
            fout = str(e)
        if i == pogingen - 1:
            naam = urllib.parse.urlparse(url).hostname
            raise OSError(f'{naam} is nu niet bereikbaar ({fout}). Probeer het later nog eens, de sync gaat dan verder waar hij stopte.')
        time.sleep((5, 20, 60)[min(i, 2)] if url.startswith(ZAH) else 2 * (i + 1))


def zah(pad):
    time.sleep(PAUZE)
    return haal(ZAH + pad, 4)


def afstand(lat, lon):
    r = math.radians
    a = math.sin(r(lat - MIDDEN[0]) / 2) ** 2 + math.cos(r(lat)) * math.cos(r(MIDDEN[0])) * math.sin(r(lon - MIDDEN[1]) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(a))


def slug(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s.replace("'", '')).strip('-')


def pdok_zoek(**p):
    return json.loads(haal('https://api.pdok.nl/bzk/locatieserver/search/v3_1/free?' + urllib.parse.urlencode(p)))['response']['docs']


def punt(d):
    lon, lat = map(float, d['centroide_ll'][6:-1].split())
    return lat, lon


def plaatsen():
    """Plaatsnamen in de buurt, gekoppeld aan de pagina's uit de sitemap van zah.nl."""
    robots = urllib.robotparser.RobotFileParser()
    robots.parse((haal(ZAH + '/robots.txt') or '').splitlines())
    if not robots.can_fetch(AGENT, ZAH + '/te-koop-almelo/'):
        raise Geweigerd('zah.nl staat automatisch lezen niet meer toe.')
    paden = {}
    for kaart in re.findall(r'<loc>([^<]+)', zah('/sitemap.xml')):
        for s, rest in re.findall(r'zah\.nl/te-koop-([a-z0-9-]+)/([^<]*)</loc>', zah(urllib.parse.urlparse(kaart).path) or ''):
            paden.setdefault(s, []).append(rest)
    gevonden = {}
    for start in range(0, 600, 100):
        for d in pdok_zoek(q='*:*', fq='type:woonplaats', lat=MIDDEN[0], lon=MIDDEN[1], rows=100, start=start,
                           fl='woonplaatsnaam,centroide_ll,gemeentenaam'):
            # iets ruimer dan de straal: een plaats kan half binnen de cirkel liggen
            if afstand(*punt(d)) > STRAAL + 4:
                continue
            for k in (slug(d['woonplaatsnaam']), slug(d['woonplaatsnaam'] + ' ' + d['gemeentenaam'])):
                if k in paden:
                    gevonden.setdefault(k, paden[k])
                    break
    return gevonden


def getal(s):
    return int(re.sub(r'\D', '', s)) if s and re.search(r'\d', s) else None


def lees_pagina(h):
    uit = []
    for a in re.findall(r'(?s)<article class="listing-card">(.*?)</article>', h):
        titel = re.search(r'(?s)class="listing-title">\s*<a href="([^"]+)"[^>]*>(.*?)</a>', a)
        adres = re.search(r'class="listing-address">\s*(\d{4}\s?[A-Z]{2})?\s*([^<(]+?)\s*(?:\(([^<]*)\))?\s*</div>', a)
        if not titel or not adres:
            continue
        soort, _, straat = html.unescape(titel[2]).strip().partition(' ')
        url = html.unescape(titel[1]).split('?')[0]
        if not url.startswith('https://www.pararius.nl/'):
            continue
        spec = [re.sub(r'<[^>]+>', '', s).strip() for s in re.findall(r'(?s)<span>(.*?)</span>\s*', a.split('listing-specs')[-1])]
        zoek = lambda p: next((getal(s) for s in spec if re.fullmatch(p, s)), None)
        prijs = getal((re.search(r'class="listing-price">([^<]*)', a) or [None, ''])[1])
        uit.append({
            'url': url, 'soort': 'app' if soort == 'Appartement' else 'huis', 'straat': straat,
            'pc': (adres[1] or '').replace(' ', ''), 'plaats': html.unescape(adres[2]), 'wijk': html.unescape(adres[3] or '') or None,
            # bedragen als € 1.000 zijn een plaatsvervanger, geen vraagprijs
            'prijs': prijs if prijs and prijs >= 25000 else None,
            'm2': zoek(r'[\d.]+ m²'), 'kamers': zoek(r'\d+ kamers?'), 'perceel': zoek(r'[\d.]+ m² perceel'), 'jaar': zoek(r'(1[0-9]|20)\d\d'),
            'badge': ' '.join(re.sub(r'<[^>]+>', '', b) for b in re.findall(r'hw-badge[^>]*>([^<]*)', a)),
        })
    return uit


def volgorde(pad):
    soort = 0 if pad.startswith('wijk-') else 1 if pad.startswith('tot-') else 2 if 'slaapkamers' in pad else 3 if not pad.startswith('kijk-') else 4
    return pad.count('/'), soort


def lees_json(pad):
    try:
        with open(pad, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def schrijf(pad, inhoud):
    os.makedirs(os.path.dirname(pad), exist_ok=True)
    with open(pad + '.tmp', 'w', encoding='utf-8') as f:
        f.write(inhoud)
    os.replace(pad + '.tmp', pad)


def verzamel(lijst):
    huizen, verwacht, gemist = {}, 0, {}
    if not lijst:
        raise RuntimeError('Geen plaatsen gevonden. Is de sitemap van zah.nl veranderd?')
    # afgebroken sync van kort geleden: verdergaan met de plaatsen die nog niet gelezen zijn
    t = lees_json(TUSSEN)
    if time.time() - t.get('start', 0) > TUSSEN_UREN * 3600:
        t = {'start': time.time(), 'plaatsen': {}}
    for i, (s, sub) in enumerate(lijst.items()):
        if s in t['plaatsen']:
            continue
        meld(f'Aanbod ophalen: {s.replace("-", " ")} ({i + 1} van {len(lijst)} plaatsen)', .7 * i / len(lijst))
        h = zah(f'/te-koop-{s}/')
        totaal = re.search(r'Woning\s+[\d.]+\s*–\s*[\d.]+\s+van\s+([\d.]+)', h or '')
        hier = {x['url']: x for x in lees_pagina(h or '')}
        n = getal(totaal[1]) if totaal else len(hier)
        for pad in sorted((p for p in sub if p), key=volgorde)[:MAX_PER_PLAATS]:
            if len(hier) >= n:
                break
            for x in lees_pagina(zah(f'/te-koop-{s}/{pad}') or ''):
                hier.setdefault(x['url'], x)
        t['plaatsen'][s] = {'n': n, 'huizen': list(hier.values())}
        schrijf(TUSSEN, json.dumps(t))
    for s, p in t['plaatsen'].items():
        verwacht += p['n']
        if len(p['huizen']) < p['n']:
            gemist[s] = p['n'] - len(p['huizen'])
        huizen.update({x['url']: x for x in p['huizen']})
    return list(huizen.values()), verwacht, gemist


def bag(x, cache):
    """Zoekt het adres op in de BAG: [lat, lon, bouwjaar, oppervlakte, recreatie] of alleen een plek bij benadering."""
    m = re.match(r'(.*?)\s+(\d+)\s*(.*)$', x['straat'])
    sleutel = f"{x['pc']}|{x['straat']}|{x['plaats']}".lower()
    if len(cache.get(sleutel, [])) == 5:
        return cache[sleutel]
    uit = None
    if m and x['pc']:
        f = ('<Filter xmlns="http://www.opengis.net/fes/2.0"><And>' + ''.join(
            f'<PropertyIsEqualTo><ValueReference>{k}</ValueReference><Literal>{v}</Literal></PropertyIsEqualTo>'
            for k, v in (('postcode', x['pc']), ('huisnummer', m[2]))) + '</And></Filter>')
        d = json.loads(haal('https://service.pdok.nl/lv/bag/wfs/v2_0?' + urllib.parse.urlencode({
            'service': 'WFS', 'version': '2.0.0', 'request': 'GetFeature', 'typeNames': 'bag:verblijfsobject',
            'outputFormat': 'application/json', 'srsName': 'EPSG:4326', 'count': 200, 'filter': f})))['features']
        norm = lambda s: re.sub(r'[^a-z0-9]', '', (s or '').lower())
        naam = lambda e: norm((e['properties']['huisletter'] or '') + (e['properties']['toevoeging'] or ''))
        gelijk = [e for e in d if naam(e) == norm(m[3])]
        if gelijk or d:
            e = (gelijk or d)[0]
            p, (lon, lat) = e['properties'], e['geometry']['coordinates']
            jaren = {q['properties']['bouwjaar'] for q in d}
            # zonder exact adres alleen het bouwjaar gebruiken als het hele nummer hetzelfde jaar heeft
            zeker = bool(gelijk) or len(jaren) == 1
            uit = [round(lat, 6), round(lon, 6), p['bouwjaar'] if zeker else None, p['oppervlakte'] if gelijk else None,
                   not any('woon' in (q['properties']['gebruiksdoel'] or '') for q in (gelijk or d)) and any('logies' in (q['properties']['gebruiksdoel'] or '') for q in (gelijk or d))]
    if not uit:
        for q in (x['pc'], f"{x['straat']} {x['plaats']}", x['plaats']):
            docs = pdok_zoek(q=q, rows=1, fl='centroide_ll,woonplaatsnaam') if q else []
            if docs and docs[0].get('woonplaatsnaam', '').lower() == x['plaats'].lower():
                uit = [*punt(docs[0]), None, None, False]
                break
    if uit and uit[2]:
        cache[sleutel] = uit
    return uit


def vermoed_recreatie(huizen):
    """Chalets zonder eigen BAG-adres: 'misschien' bij hetzelfde parkadres of een onwaarschijnlijk lage prijs."""
    nummer = lambda x: (re.sub(r'(\s\d+).*', r'\1', x['naam']), x['plaats'])
    parken = {nummer(x) for x in huizen if x['recr'] is True}
    for x in huizen:
        goedkoop = x['prijs'] and x['prijs'] < 200000 and (x['jaar'] or 0) >= 1990
        if x['recr'] is not True:
            x['recr'] = 'misschien' if x['soort'] == 'huis' and (goedkoop or nummer(x) in parken) else False


def adres_sleutel(straat, plaats):
    # "10 c", "10-C" en "10c" zijn hetzelfde nummer
    return re.sub(r'(?<=\d)-(?=[a-z])', '', slug(straat)), slug(re.sub(r'\(.*?\)', '', plaats))


def kies_jaar(h):
    """Oud gebouw dat later tot woning is verbouwd: het jaar uit de advertentie telt, het Kadaster kent alleen het gebouw."""
    if h['jaarAdv'] and h['jaar'] + 5 < h['jaarAdv'] <= datetime.now().year + 2:
        h.update(jaar=h['jaarAdv'], jaarAdv=None, jaarPand=h['jaar'])


def voeg_samen(pararius, van_makelaars):
    """Eén keer per adres. De makelaar zelf weet het beste of een huis onder bod is."""
    per_adres = {}
    for x in pararius + van_makelaars:
        k = adres_sleutel(x['straat'], x['plaats'])
        if k not in per_adres:
            per_adres[k] = x
        else:
            e = per_adres[k]
            for v in ('prijs', 'm2', 'kamers', 'perceel', 'jaar', 'wijk'):
                e[v] = e[v] or x[v]
            e['badge'] = e['badge'] or x['badge']
    return list(per_adres.values())


def sync():
    lijst = plaatsen()
    # de makelaars lezen tegelijk met zah.nl: het zijn andere sites
    with ThreadPoolExecutor(1) as t:
        extra = t.submit(makelaars.verzamel, set(lijst))
        huizen, verwacht, gemist = verzamel(lijst)
        if not extra.done():
            meld('Laatste makelaars lezen', .7)
        van_makelaars, verslag = extra.result()
    huizen = voeg_samen(huizen, van_makelaars)
    cache = lees_json(CACHE)
    klaar, tel, slot = [], [0], threading.Lock()

    def vul(x):
        try:
            b = bag(x, cache)
        except (OSError, ValueError, KeyError):
            b = None
        with slot:
            tel[0] += 1
            if tel[0] % 25 == 0:
                meld(f'Bouwjaar opzoeken bij het Kadaster ({tel[0]} van {len(huizen)})', .7 + .29 * tel[0] / len(huizen))
        if not b:
            return
        km = afstand(b[0], b[1])
        if km > STRAAL:
            return
        jaar = b[2] or x['jaar']
        klaar.append({
            'naam': x['straat'], 'plaats': x['plaats'], 'wijk': x['wijk'], 'lat': b[0], 'lon': b[1], 'km': round(km, 1),
            'prijs': x['prijs'], 'soort': x['soort'], 'm2': x['m2'] or b[3], 'perceel': x['perceel'], 'kamers': x['kamers'],
            'jaar': jaar, 'bag': bool(b[2]), 'jaarAdv': x['jaar'] if b[2] and x['jaar'] and x['jaar'] != b[2] else None,
            'recr': b[4], 'bod': bool(re.search(r'onder bod|voorbehoud', x['badge'], re.I)), 'url': x['url'],
            **({'mk': x['bron']} if x.get('bron') else {})})

    with ThreadPoolExecutor(6) as t:
        list(t.map(vul, [x for x in huizen if not re.match(r'verkocht$', x['badge'], re.I)]))
    for x in klaar:
        kies_jaar(x)
    vermoed_recreatie(klaar)
    # hetzelfde huis via twee makelaars: één keer tonen
    klaar = list({(x['naam'], x['plaats'], x['prijs'], x['m2']): x for x in klaar}.values())
    klaar.sort(key=lambda x: (x['km'], x['url']))
    oud = 0
    if os.path.exists(UIT):
        oud = open(UIT, encoding='utf-8').read().count('"url":')
    if len(klaar) < 20 or len(klaar) < oud / 2:
        raise RuntimeError(f'Maar {len(klaar)} huizen gevonden (vorige keer {oud}). De oude gegevens blijven staan.')
    schrijf(CACHE, json.dumps(cache))
    schrijf(UIT, 'window.BESTAAND=' + json.dumps({'bijgewerkt': datetime.now().strftime('%Y-%m-%dT%H:%M'), 'huizen': klaar},
                                                 ensure_ascii=False).replace('{"naam"', '\n{"naam"').replace('</', '<\\/') + ';\n')
    os.remove(TUSSEN)
    print(f'{verwacht} advertenties op zah.nl, {len(van_makelaars)} bij makelaars, {len(klaar)} verschillende huizen binnen {STRAAL} km.')
    for k, v in verslag.items():
        print(f'  {k}: {v}')
    if gemist:
        print('Niet volledig: ' + ', '.join(f'{k} ({v} gemist)' for k, v in sorted(gemist.items(), key=lambda z: -z[1])))
    meld(f'Klaar: {len(klaar)} huizen', 1)


def sync_veilig():
    try:
        sync()
        meld('Online zetten', 1)
        publiceer()
    except Exception as e:
        stand['fout'] = str(e) or type(e).__name__
        print('Mislukt:', stand['fout'], file=sys.stderr)
    finally:
        stand['bezig'] = False


def publiceer():
    """Zet de nieuwe huizenlijst op GitHub Pages."""
    omgeving = {**os.environ, 'PATH': os.environ.get('PATH', '') + ':/opt/homebrew/bin:/usr/local/bin', 'GIT_TERMINAL_PROMPT': '0'}

    def git(*a):
        r = subprocess.run(['git', *a], cwd=MAP, env=omgeving, capture_output=True, text=True, timeout=90)
        if r.returncode:
            raise RuntimeError('De lijst is hier bijgewerkt, maar online zetten lukte niet. ' + (r.stderr or r.stdout).strip()[-300:])
        return r.stdout

    naam = os.path.basename(UIT)
    if git('status', '--porcelain', '--', naam):
        git('add', '--', naam)
        git('commit', '-q', '-m', 'Bestaande huizen bijgewerkt', '--', naam)
    git('-c', 'credential.helper=', '-c', 'credential.helper=!gh auth git-credential', 'push', '-q', 'origin', 'HEAD:main')


class Server(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=MAP, **k)

    def end_headers(self):
        self.send_header('Cache-Control', 'no-cache')
        super().end_headers()

    def log_message(self, *a):
        pass

    def antwoord(self, code=200):
        b = json.dumps(stand).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        return self.antwoord() if self.path == '/api/sync' else super().do_GET()

    def do_POST(self):
        # de eigen header voorkomt dat een andere website de sync kan starten
        if self.path != '/api/sync' or self.headers.get('X-Sync') != '1' \
                or self.headers.get('Host') not in (f'localhost:{POORT}', f'127.0.0.1:{POORT}'):
            return self.send_error(403)
        if not stand['bezig']:
            stand.update(bezig=True, fout=None, tekst='Starten', deel=0)
            threading.Thread(target=sync_veilig, daemon=True).start()
        self.antwoord(202)


if __name__ == '__main__':
    if 'server' in sys.argv[1:]:
        print(f'Site: http://localhost:{POORT}  (stoppen met ctrl+c)', flush=True)
        try:
            ThreadingHTTPServer(('127.0.0.1', POORT), Server).serve_forever()
        except KeyboardInterrupt:
            pass
    else:
        sync_veilig()
        sys.exit(1 if stand['fout'] else 0)
