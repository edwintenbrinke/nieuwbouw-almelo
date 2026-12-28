"""Leest het koopaanbod op de sites van makelaars rond Almelo. Wordt gebruikt door sync.py.

Per kantoor staat hieronder waar de huizenpagina's te vinden zijn. Eén algemene lezer haalt daarna prijs, status,
oppervlakte en bouwjaar uit elke pagina. Alleen pagina's die robots.txt toestaat, één per seconde per kantoor.
"""
import hashlib, html, json, os, re, threading, time, unicodedata
import urllib.error, urllib.parse, urllib.request, urllib.robotparser
from concurrent.futures import ThreadPoolExecutor

AGENT = 'nieuwbouwkaart-sync/1.0 (prive, niet-commercieel)'
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.cache', 'makelaars.json')
HTML = os.environ.get('MAKELAAR_HTML')  # map om pagina's in te bewaren tijdens het ontwikkelen
VERS, VERKOCHT_DAGEN, MAX_PAGINAS = 12 * 3600, 30, 40

# naam, site, lijst ({n} = paginanummer, anders sitemap of één pagina), patroon van een huizenpagina
KANTOREN = [
    ('Marijke makelaardij', 'https://marijkemakelaardij.nl', '/aanbod?page={n}', r'/objecten/[a-z0-9-]+'),
    ('Weusthuis Makelaardij', 'https://www.weusthuismakelaardij.nl', '/aanbod?view=map', r'/aanbod/[^"?#<\s/]+-\d[^"?#<\s/]*'),
    ('Makelaarsland', 'https://www.makelaarsland.nl', '/property-sitemap.xml', r'/huis-kopen/[a-z0-9-]+-\d[a-z0-9-]*'),
    ('ten Hag', 'https://www.tenhag.nl', '/huis-sitemap.xml', r'/huis/[a-z0-9-]+'),
    ('Snelder Zijlstra', 'https://snelderzijlstra.nl', '/sitemap/properties.xml', r'/wonen/aanbod/[a-z0-9-]+'),
    ('Euverman & Nuyts', 'https://euvermannuyts.nl', '/aanbod/page/{n}/', r'/aanbod/[a-z0-9-]+-\d[a-z0-9-]*'),
    ('Thoma Post', 'https://thomapost.nl', '/realworks_wonen-sitemap.xml', r'/woning/[a-z0-9-]+'),
    ('iQ Makelaars', 'https://www.iqmakelaars.nl', '/sitemap.xml', r'/koopwoning/[a-z0-9-]+'),
    ('Nieuwenhuis', 'https://nieuw-en-huis.nl', '/woning-sitemap.xml', r'/woning/[a-z0-9-]*\d[a-z0-9-]*'),
    ('Plaggemars Makelaars', 'https://plaggemarsmakelaars.nl', '/woningaanbod/alle?page={n}', r'/woningaanbod/koop/[a-z-]+/[a-z0-9-]+'),
    ('Weghorst Makelaardij', 'https://www.weghorstmakelaardij.nl', '/woningaanbod/bestaand/page/{n}/', r'/woning/[a-z0-9-]+'),
    ('Baltes Makelaars', 'https://baltesmakelaars.nl', '/woningen/page/{n}/', r'/woning/[a-z0-9-]+'),
    ('Oosterhave Makelaars', 'https://www.oosterhavemakelaars.nl', '/sitemap_listings_res_sale.xml', r'/woningaanbod/koop/[^<"\s]+'),
    ('HOME makelaars', 'https://www.homemakelaars.nl', '/aanbod?page={n}', r'/aanbod/[a-z0-9-]+-\d[a-z0-9-]*'),
    ('Des Huizes Makelaars', 'https://deshuizes.nl', '/woningen', r'/woningen/[a-z0-9-]+'),
    ('Elst & Co', 'https://elstenco.nl', '/woningen-sitemap.xml', r'/woningen/[a-z0-9-]+'),
    ('Homi Makelaars', 'https://www.homi-makelaars.nl', '/realworks_wonen-sitemap.xml', r'/woning/[a-z0-9-]+'),
    ('Team Sanders', 'https://teamsanders.nl', '/woningaanbod/', None),
]


def slug(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s.replace("'", '')).strip('-')


def getal(s):
    s = re.sub(r'\D', '', s or '')
    return int(s) if s else None


class Site:
    """Eén makelaarssite: houdt zich aan robots.txt en wacht een seconde tussen verzoeken."""

    def __init__(self, basis):
        self.basis, self.laatst = basis, 0
        self.robots = urllib.robotparser.RobotFileParser()
        try:
            r = self._open(basis + '/robots.txt')
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise
            r = ''
        self.robots.parse(r.splitlines() if '<html' not in r else [])

    def _open(self, url):
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': AGENT}), timeout=20) as r:
            return r.read(6_000_000).decode('utf-8', 'replace')

    def haal(self, pad):
        url = urllib.parse.quote(urllib.parse.urljoin(self.basis, pad), safe=':/?&=%')
        if not self.robots.can_fetch(AGENT, url):
            return None
        bestand = HTML and os.path.join(HTML, hashlib.md5(url.encode()).hexdigest())
        if bestand and os.path.exists(bestand):
            return open(bestand, encoding='utf-8').read()
        for poging in range(2):
            time.sleep(max(0, self.laatst + 1 - time.time()))
            self.laatst = time.time()
            try:
                t = self._open(url)
                break
            except urllib.error.HTTPError as e:
                if e.code in (404, 410):
                    return None
                if e.code in (401, 403, 429) or poging:
                    raise
            except OSError:
                if poging:
                    raise
            time.sleep(4)
        if bestand:
            open(bestand, 'w', encoding='utf-8').write(t)
        return t


def tekst(h):
    h = re.sub(r'(?s)<(script|style|svg|noscript|head).*?</\1>', ' ', h)
    h = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '|', h)))
    return re.sub(r'( ?\| ?)+', ' | ', h)


def lees_huis(h):
    t = tekst(h)
    zoek = lambda p: (re.search(p, t, re.I) or [None, None])[1]
    titel = html.unescape((re.search(r'(?s)<title[^>]*>(.*?)</title>', h) or ['', ''])[1])
    veld = lambda namen: zoek(r'\| (?:' + namen + r'):? \| ([^|]{1,60})')
    kk = r'€[ |€]*([\d.]{6,})(?:,(?:-|\d\d|–))?[ |-]{0,5}(?:k\.? ?k|v\.? ?o\.? ?n|kosten koper|vrij op naam)'
    prijs = zoek(r'\| (?:vraagprijs|koopsom|koopprijs|prijs):? [ |€]*([\d.]{6,})') or zoek(kk)
    status = veld('status') or ''
    if not status:
        m = re.search(r'verkocht(?: onder voorbehoud)?|onder bod', titel, re.I) or re.search(r'"availability":\s*"[^"]*?(SoldOut|Discontinued)"', h)
        status = ('verkocht' if m and m[0].startswith('"') else m[0]) if m else ''
        # soms staat het los achter de eigen prijs, bovenaan de pagina
        eerste = re.search(kk, t, re.I)
        los = eerste and re.match(r'\.?[ |]*(verkocht(?: onder voorbehoud)?|onder bod|onder optie)\b', t[eerste.end():], re.I)
        status = status or (los[1] if los else '')
    getal_bij = lambda namen: getal(zoek(r'(?:' + namen + r')[ :|.-]{0,8}(?:circa |ca\.? ?)?([\d.]{1,7})(?:,\d+)? ?m'))
    slk = getal(zoek(r'slaapkamers:? \| (\d{1,2})\b') or zoek(r'(?:waarvan|\|) (\d{1,2})(?: \|)? slaapkamers?\b'))
    kamers = getal(zoek(r'\| (?:aantal )?kamers:? \| (\d{1,2})\b') or zoek(r'\| (\d{1,2})(?: \|)? kamers?\b'))
    if not kamers or (slk and kamers <= slk):
        kamers = slk + 1 if slk else None
    soort = ' '.join(re.findall(r'\| (?:(?:woning ?)?type|soort)(?: (?:woning|object|bouw|huis|woonhuis))?:? \| ([^|]{3,60})', t, re.I)[:6]) + ' ' + titel
    app = re.search(r'appartement|bovenwoning|benedenwoning|penthouse|portiek|galerijflat|maisonnette', soort, re.I) \
        or re.search(r'\| soort appartement:? \| (?!bovenwoning \| benedenwoning)', t, re.I) or re.search(r'"@type":\s*"Apartment"', h)
    if not app and not re.search(r'woonhuis|woning|villa|boerderij|bungalow', soort, re.I):
        # geen soort vermeld: dan telt waar de omschrijving over gaat
        app = len(re.findall('appartement', t, re.I)) > max(2, len(re.findall(r'woonhuis|tussenwoning|hoekwoning|vrijstaande|kapwoning', t, re.I)))
    jaar = getal(zoek(r'bouwjaar[ :|]{1,6}(\d{4})\b'))
    prijs = getal(prijs)
    m2 = getal_bij(r'woonopp\w*|woonoppervlak|gebruiksopp\w* wonen|\| wonen')
    return {
        'titel': titel, 'prijs': prijs if prijs and 25000 <= prijs < 20_000_000 else None, 'status': status.strip().lower(),
        'm2': m2 if m2 and 10 <= m2 <= 1500 else None, 'perceel': getal_bij(r'perceel ?(?:s?opp\w*|grootte)?'),
        'kamers': kamers, 'jaar': jaar if jaar and 1200 < jaar < 2035 else None, 'soort': 'app' if app else 'huis',
        'huur': bool(re.search(r'\| huurprijs|per maand|p/m', t, re.I)) and not prijs,
        'pc': re.sub(r'\s', '', (re.search(r'\b([1-9]\d{3} ?[A-Z]{2})\b(?=[ ,|]+[A-Z\'])', titel + ' | ' + t) or ['', ''])[1]),
    }


def pdok(**p):
    u = 'https://api.pdok.nl/bzk/locatieserver/search/v3_1/free?' + urllib.parse.urlencode(p)
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': AGENT}), timeout=20) as r:
                return json.loads(r.read())['response']['docs']
        except OSError:
            if i == 2:
                raise
            time.sleep(1 + i)


def vind_adres(url, titel, pc):
    """Zoekt het officiële adres bij de titel en het webadres. Straat, nummer en plaats moeten er echt in staan."""
    pad = slug(re.sub(r'^https?://[^/]+/(?:[a-z-]*(?:aanbod|woning|woningen|huis|kopen|koop|objecten)/)*', '', url))
    kop = slug(re.split(r'€| [|•·] ', titel)[0])
    bron = f'-{kop}-|-{pad}-'
    for vraag in dict.fromkeys(filter(None, [(kop.replace('-', ' ') + ' ' + pc).strip(), pad.replace('-', ' ')])):
        beste = None
        for d in pdok(q=re.sub(r'\b(te koop|nu|bij|verkocht|makelaar\w*|makelaardij|marijke|in)\b', ' ', vraag), fq='type:adres', rows=15,
                      fl='straatnaam,huis_nlt,huisnummer,postcode,woonplaatsnaam'):
            straat, plaats = slug(d['straatnaam']), slug(d['woonplaatsnaam'])
            if not (plaats in bron or (pc and d.get('postcode') == pc)):
                continue
            m = re.search(rf'-{re.escape(straat)}-{d["huisnummer"]}(?![0-9])-?([a-z0-9]{{0,4}})(?=-)', bron)
            if not m:
                continue
            extra = slug(d['huis_nlt'][len(str(d['huisnummer'])):]).replace('-', '')
            vast = re.search(rf'-{re.escape(straat)}-{d["huisnummer"]}-?{"-?".join(extra)}(?=-)', bron) if extra else None
            if extra and not vast:
                continue
            punten = len(extra) * 2 + (d.get('postcode') == pc)
            if not beste or punten > beste[0]:
                beste = (punten, d, extra)
        if beste:
            d = beste[1]
            nummer = str(d['huisnummer']) + re.sub(r'^[- ]*(?=.)', ' ', d['huis_nlt'][len(str(d['huisnummer'])):]).replace('-', ' ').lower()
            return {'straat': f"{d['straatnaam']} {nummer}".strip(), 'pc': d.get('postcode', ''), 'plaats': d['woonplaatsnaam']}
    return None


def adressen(site, lijst, patroon):
    """Alle huizenpagina's van een kantoor."""
    gezien, stapel = {}, [lijst]
    if '{n}' in lijst:
        for n in range(1, MAX_PAGINAS):
            h = site.haal(lijst.replace('{n}', str(n)))
            nieuw = [u for u in re.findall(r'href=["\'](?:' + re.escape(site.basis) + r')?(' + patroon + r')/?["\'?#]', h or '') if u not in gezien]
            if not nieuw:
                break
            gezien.update(dict.fromkeys(nieuw))
            # HOME zet de status alleen in de lijst: 'Yes, verkocht' of 'Almost verkocht'
            for u, blok in re.findall(r'(?s)<a href="([^"]+)" class="listing-link-overlay">(.*?)</a>', h):
                m = re.search(r'status-label-prefix">\s*(\w+)\s*</span>\s*Verkocht', blok)
                if m and u in gezien:
                    gezien[u] = 'verkocht onder voorbehoud' if m[1] == 'Almost' else 'verkocht'
        return gezien
    while stapel:
        h = site.haal(stapel.pop(0)) or ''
        gezien.update(dict.fromkeys(re.findall(r'(?:<loc>\s*(?:<!\[CDATA\[)?|href=["\'])(?:' + re.escape(site.basis) + r')?(' + patroon + r')/?(?=[<"\'\]\s?#])', h)))
        if len(gezien) < 1 and '<sitemapindex' in h:
            stapel += re.findall(r'<loc>\s*([^<\s]+)', h)[:15]
    return gezien


def lees_kantoor(kantoor, plaatsen, cache, slot):
    naam, basis, lijst, patroon = kantoor
    site, uit = Site(basis), []
    if not patroon:  # Team Sanders: alles staat als gegevens in de pagina
        h = site.haal(lijst) or ''
        i = h.find('window.tsInitialProperties = ')
        if i < 0:
            raise ValueError('aanbod niet gevonden')
        for x in json.JSONDecoder().raw_decode(h[i + 29:])[0]:
            if x['transactionType'] == 'Kopen' and x['address']['houseNumber']:
                a = x['address']
                uit.append({'url': x['detailUrl'], 'titel': f"{a['city']} {a['street']} {a['houseNumber']}", 'prijs': x['price'] or None,
                            'status': x['status'].lower(), 'm2': x['livingArea'] or None, 'perceel': x['plotArea'] or None, 'huur': False, 'pc': '',
                            'kamers': x['bedrooms'] + 1 if x['bedrooms'] else None, 'jaar': getal(str(x['year'])), 'soort': 'app' if x['objectType'] == 'APPARTEMENT' else 'huis'})
    else:
        paden = adressen(site, lijst, patroon)
        if not paden:
            raise ValueError('geen huizen gevonden')
        for pad, status in paden.items():
            url = basis + pad
            if status == 'verkocht':
                continue
            # lijsten met heel Nederland: alleen adressen met een plaats uit de buurt
            if '{n}' not in lijst and naam not in ('Des Huizes Makelaars',) and not any(f'-{p}-' in f'-{slug(pad)}-' for p in plaatsen):
                continue
            oud = cache.get(url)
            leeftijd = time.time() - oud['t'] if oud else 1e12
            if oud and not HTML and (leeftijd < VERS or (weg(oud['x']) and leeftijd < VERKOCHT_DAGEN * 86400)):
                uit.append({**oud['x'], 'url': url})
                continue
            try:
                h = site.haal(pad)
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 429):
                    raise
                continue
            except OSError:
                continue
            if not h:
                continue
            x = lees_huis(h)
            x['status'] = status or x['status']
            with slot:
                cache[url] = {'t': time.time(), 'x': x}
            uit.append({**x, 'url': url})
    return uit


def weg(x):
    s = x['status']
    return x['huur'] or bool(re.search(r'verkocht|verhuurd|gesloten|ingetrokken|sold', s)) and 'voorbehoud' not in s


def verzamel(plaatsen, meld=lambda *a: None):
    """Geeft (huizen, verslag). Een kantoor dat niet lukt, houdt de rest niet tegen."""
    try:
        cache = json.load(open(CACHE, encoding='utf-8'))
    except (OSError, ValueError):
        cache = {}
    slot, huizen, verslag = threading.Lock(), [], {}

    def een(k):
        try:
            ruw = lees_kantoor(k, plaatsen, cache, slot)
        except Exception as e:
            verslag[k[0]] = f'mislukt ({getattr(e, "code", None) or e})'
            return
        goed, zonder = [], 0
        for x in ruw:
            # zonder kamers en woonoppervlakte is het een kavel, garage of bedrijfsruimte
            if weg(x) or not (x['m2'] or x['kamers']):
                continue
            sleutel = 'adres ' + x['url']
            if sleutel not in cache:
                a = vind_adres(x['url'], x['titel'], x['pc'])
                with slot:
                    cache[sleutel] = a
            a = cache[sleutel]
            if not a:
                zonder += 1
                continue
            goed.append({**{s: x[s] for s in ('url', 'soort', 'prijs', 'm2', 'kamers', 'perceel', 'jaar')}, **a, 'wijk': None, 'bron': k[0],
                         'badge': 'onder bod' if re.search(r'voorbehoud|bod|optie', x['status']) else ''})
        with slot:
            huizen.extend(goed)
            verslag[k[0]] = {'gelezen': len(ruw), 'te koop': len(goed), 'zonder adres': zonder}
        meld(f'Makelaars lezen ({len(verslag)} van {len(KANTOREN)} klaar)', len(verslag) / len(KANTOREN))

    with ThreadPoolExecutor(len(KANTOREN)) as t:
        list(t.map(een, KANTOREN))
    grens = time.time() - 60 * 86400
    cache = {u: v for u, v in cache.items() if u.startswith('adres ') and u[6:] in {h['url'] for h in huizen} or isinstance(v, dict) and v.get('t', 0) > grens}
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    with open(CACHE + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(cache, f)
    os.replace(CACHE + '.tmp', CACHE)
    return huizen, verslag
