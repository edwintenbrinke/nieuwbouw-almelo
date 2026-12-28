{
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const BESTAAND = window.BESTAAND || null, NU = new Date().getFullYear();
// Losse huizen (uit sync.py) krijgen dezelfde vorm als projecten. Kamers min de woonkamer is een schatting van de slaapkamers.
const huis = h => ({...h, best: true, id: h.url, status: 'te koop', gem: '', t: [h.soort], prijs: h.prijs ? [h.prijs, h.prijs] : null, m2: h.m2 ? [h.m2, h.m2] : null,
  slk: h.kamers ? [Math.max(1, h.kamers - 1), Math.max(1, h.kamers - 1)] : null});
const P = [...window.PROJECTEN.map(p => ({...p, id: p.naam + '|' + p.plaats})), ...(BESTAAND?.huizen ?? []).map(huis)].map((p, i) => ({...p, i}));
const ALMELO = [52.3567, 6.6625];
const TYPES = {rij:'Rij- of hoekwoning', '2kap':'Twee-onder-een-kap', vrij:'Vrijstaand', gelijk:'Gelijkvloers of bungalow', app:'Appartement', huis:'Huis', kavel:'Bouwkavel', ovg:'Nog niet bekend'};
const LEEFTIJDEN = [5, 10, 15, 20, 30, 50];
const AFSTANDEN = [5, 10, 15, 25, 35, 50];
// Sfeerbeelden (Unsplash) voor projecten zonder eigen foto: [foto-id, fotograaf]
const SFEER = {
  app: [['1784853879843-f3c5aacf2569', 'SM Rodriguez'], ['1551361415-69c87624334f', 'Pierre Châtel-Innocenti'], ['1460317442991-0ec209397118', 'Brandon Griggs'],
    ['1543071293-d91175a68672', 'Wiktor Karkocha'], ['1579632652768-6cb9dcf85912', 'Seyi Ariyo'], ['1545324418-cc1a3fa10c00', 'Marlene Céline Nordvik'],
    ['1515263487990-61b07816b324', 'Luke van Zyl'], ['1624204386084-dd8c05e32226', 'Tobias Wilden']],
  rij: [['1791459165411-3f51e1b3cd32', 'Shrey Agarwal'], ['1626127587640-88cc66a25c67', 'E Mens'], ['1767948693674-e96ae5a755c9', 'Andreas Kruszakin-Liboska'], ['1786544976629-f8e9ca34246b', 'C']],
  vrij: [['1564703048291-bcf7f001d83d', 'Peter Jan Rijpkema'], ['1696237461860-630be53f179c', 'Bohdan Stocek'], ['1633355096187-d3ce60d10234', 'Bobby']],
  gelijk: [['1628744448839-a475cc0e90c3', 'Zac Gudakov']],
  kavel: [['1773215023063-e662ea91a69c', 'Iain'], ['1773215023052-e69af2090d99', 'Iain']],
};
const sfeerSoort = p => p.kavel ? 'kavel' : p.t[0] === 'app' ? 'app' : p.t.includes('vrij') ? 'vrij' : p.t[0] === 'gelijk' ? 'gelijk' : 'rij';
const teller = {};
for (const p of P) {
  if (p.best) continue;
  const k = sfeerSoort(p);
  if (!p.img) teller[k] = (teller[k] ?? -1) + 1;
  p.sfeer = SFEER[k][(teller[k] ?? 0) % SFEER[k].length];
}
const sfeerUrl = p => `https://images.unsplash.com/photo-${p.sfeer[0]}?auto=format&fit=crop&w=900&h=600&q=70`;
const HART = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 20.5 4.2 12.8a4.9 4.9 0 0 1 7-6.9l.8.8.8-.8a4.9 4.9 0 0 1 7 6.9z"/></svg>';
const BRON = {'nieuwbouw.nl':'nieuwbouw.nl, landelijke portal met alleen nieuwbouw', gemeentesite:'NieuwbouwOffice, gemeentelijke nieuwbouwsites', projectsite:'Eigen website van het project', makelaar:'Verkopend makelaar'};

const euro = n => '€\u00a0' + n.toLocaleString('nl-NL');
const kort = n => n >= 1e6 ? '€ ' + (n / 1e6).toLocaleString('nl-NL', {maximumFractionDigits: 1}) + ' mln' : '€ ' + Math.round(n / 1000) + 'k';
const reeks = (r, eenheid = '') => r[0] === r[1] ? r[0] + eenheid : r[0] + ' – ' + r[1] + eenheid;
const prijs = p => !p.prijs ? 'Prijs nog niet bekend' : p.prijs[1] == null ? 'Vanaf ' + euro(p.prijs[0]) : p.prijs[0] === p.prijs[1] ? euro(p.prijs[0]) : euro(p.prijs[0]) + ' – ' + euro(p.prijs[1]);
const status = p => p.best ? (p.bod ? 'Onder bod' : 'Te koop') : p.status === 'binnenkort' ? 'Binnenkort of in plan' : p.vrij ? (p.tot ? `${p.vrij} van ${p.tot} vrij` : `${p.vrij} vrij`) : 'Te koop';
const leeftijd = p => !p.jaar ? 'Bouwjaar onbekend' : p.jaar >= NU ? `Bouwjaar ${p.jaar}, nieuw` : `Bouwjaar ${p.jaar}, ${NU - p.jaar} jaar oud`;
const lees = (k, d) => { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } };
const bewaar = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} };

const STD = {aanbod: 'nieuw', oud: 0, km: 25, types: [], pmin: 0, pmax: 0, ponb: false, slk: 0, m2: 0, koop: true, binnenkort: true, mix: false, kavels: false, recr: false, sorteer: 'km'};
let f = {...STD, ...lees('filters', {})};
let fav = new Set(lees('favorieten', [])), alleenFav = false, gekozen = null;

// filters opbouwen
$('oud').innerHTML += LEEFTIJDEN.map(n => `<option value="${n}">Tot ${n} jaar oud</option>`).join('');
$('afstand').innerHTML = AFSTANDEN.map(k => `<button type="button" data-km="${k}">${k} km</button>`).join('');
$('types').innerHTML = ['rij','2kap','vrij','gelijk','app'].map(t => `<button type="button" data-t="${t}">${TYPES[t]}</button>`).join('');
const bedragen = [200,250,300,350,400,450,500,550,600,700,800,1000].map(n => n * 1000);
$('pmin').innerHTML = '<option value="0">Geen minimum</option>' + bedragen.map(b => `<option value="${b}">${euro(b)}</option>`).join('');
$('pmax').innerHTML = '<option value="0">Geen maximum</option>' + bedragen.map(b => `<option value="${b}">${euro(b)}</option>`).join('');

function toonFilters() {
  document.querySelectorAll('[data-km]').forEach(b => b.setAttribute('aria-pressed', +b.dataset.km === f.km));
  document.querySelectorAll('[data-t]').forEach(b => b.setAttribute('aria-pressed', f.types.includes(b.dataset.t)));
  for (const k of ['oud','pmin','pmax','slk','m2','sorteer']) $(k).value = f[k];
  for (const k of ['koop','binnenkort','mix','kavels','recr']) $(k).checked = f[k];
  document.querySelectorAll('[data-aanbod]').forEach(b => b.setAttribute('aria-pressed', b.dataset.aanbod === f.aanbod));
  $('oudvak').hidden = f.aanbod === 'nieuw'; $('tonen').hidden = f.aanbod === 'bestaand';
}

function past(p) {
  const q = $('zoek').value.trim().toLowerCase();
  if (q && !`${p.naam} ${p.plaats} ${p.gem} ${p.wijk ?? ''}`.toLowerCase().includes(q)) return false;
  if (alleenFav) return fav.has(p.id);
  if (p.km > f.km) return false;
  if (f.aanbod !== 'alles' && (f.aanbod === 'bestaand') !== !!p.best) return false;
  if (!p.best && (p.status === 'te koop' ? !f.koop : !f.binnenkort)) return false;
  if (p.recr && !f.recr) return false;
  if (p.mix && !f.mix) return false;
  if (p.kavel && !f.kavels) return false;
  // null = gegevens ontbreken, dus niet te zeggen of het past
  let onbekend = false;
  if (f.oud && p.best) { if (!p.jaar) onbekend = true; else if (NU - p.jaar > f.oud) return false; }
  if (f.types.length && !p.kavel) { if (p.t[0] === 'ovg' || (p.t[0] === 'huis' && f.types.some(t => t !== 'app'))) onbekend = true; else if (!p.t.some(t => f.types.includes(t))) return false; }
  if (f.pmin || f.pmax) {
    if (!p.prijs) onbekend = true;
    else if ((f.pmax && p.prijs[0] > f.pmax) || (f.pmin && (p.prijs[1] ?? Infinity) < f.pmin)) return false;
  }
  if (f.slk && !p.kavel) { if (!p.slk) onbekend = true; else if (p.slk[1] < f.slk) return false; }
  if (f.m2 && !p.kavel) { if (!p.m2) onbekend = true; else if (p.m2[1] < f.m2) return false; }
  if (onbekend) return f.ponb ? true : null;
  return true;
}
const SORT = {
  km: (a, b) => a.km - b.km,
  laag: (a, b) => (a.prijs?.[0] ?? 1e12) - (b.prijs?.[0] ?? 1e12),
  hoog: (a, b) => (b.prijs ? b.prijs[1] ?? b.prijs[0] : -1) - (a.prijs ? a.prijs[1] ?? a.prijs[0] : -1),
  nieuwst: (a, b) => (b.best ? b.jaar ?? 0 : 9999) - (a.best ? a.jaar ?? 0 : 9999) || a.km - b.km,
  vrij: (a, b) => (b.vrij ?? 0) - (a.vrij ?? 0)
};

// kaart
const mob = matchMedia('(max-width: 860px)');
const map = L.map('kaart', {zoomControl: false, minZoom: 8, zoomSnap: mob.matches ? .1 : .5}).setView(ALMELO, 10);
L.control.zoom({position: 'bottomleft', zoomInTitle: 'Inzoomen', zoomOutTitle: 'Uitzoomen'}).addTo(map);
L.tileLayer('https://service.pdok.nl/brt/achtergrondkaart/wmts/v2_0/standaard/EPSG:3857/{z}/{x}/{y}.png', {maxZoom: 19, attribution: 'Kaart: <a href="https://www.pdok.nl">PDOK</a> / Kadaster'}).addTo(map);
const cirkel = L.circle(ALMELO, {radius: f.km * 1000, color: '#1d2624', weight: 2, dashArray: '6 6', fillColor: '#b23a1e', fillOpacity: .04, interactive: false}).addTo(map);
L.marker(ALMELO, {icon: L.divIcon({className: 'midden', iconSize: [16, 16]}), interactive: false, keyboard: false, zIndexOffset: -1000}).addTo(map);
const legenda = L.control({position: 'topleft'});
legenda.onAdd = () => { const d = L.DomUtil.create('div', 'legenda'); d.innerHTML = '<span><i style="background:var(--steen)"></i>Nu te koop</span><span><i style="background:var(--plan)"></i>Binnenkort of in plan</span>' + (BESTAAND ? '<span><i style="background:var(--best)"></i>Bestaand huis</span>' : ''); return d; };
legenda.addTo(map);
const groep = L.markerClusterGroup({maxClusterRadius: 34, showCoverageOnHover: false, spiderfyDistanceMultiplier: 2.2,
  iconCreateFunction: c => { const n = c.getChildCount(), g = n < 10 ? 34 : 42; return L.divIcon({html: n, className: 'groep', iconSize: [g, g]}); }}).addTo(map);
const icoon = p => { const t = p.prijs ? kort(p.prijs[0]) : p.status === 'binnenkort' ? 'Plan' : 'Te koop'; return L.divIcon({html: t, className: `pin ${p.best ? 'best' : p.status === 'binnenkort' ? 'binnenkort' : ''} ${gekozen === p ? 'aan' : ''}`, iconSize: mob.matches ? [t.length * 8 + 18, 32] : [t.length * 7.4 + 14, 26]}); };
for (const p of P) {
  p.m = L.marker([p.lat, p.lon], {icon: icoon(p), title: p.naam, alt: p.naam}).on('click', () => mob.matches ? toonMini(p) : open(p, false));
  if (matchMedia('(hover: hover)').matches) p.m.bindTooltip(`<b>${esc(p.naam)}</b><br>${esc(p.plaats)} · ${esc(prijs(p))}`, {direction: 'top', offset: [0, -12]});
}
function inbeeld() { if ($('kaart').offsetWidth) map.fitBounds(L.latLng(ALMELO).toBounds(f.km * 2000), {padding: [10, 10]}); }

const foto = (p, extra = '') => p.best ? (extra ? '' : `<div class="foto jaar"><b>${p.jaar ?? '?'}</b><span>${p.jaar ? 'bouwjaar' : 'bouwjaar onbekend'}</span></div>`) : `<div class="foto ${extra}${p.img ? '' : ' sfeer'}"><img src="${esc(p.img || sfeerUrl(p))}" alt="" loading="lazy" data-foto="${p.i}"><small>Sfeerbeeld<span>, niet van dit project. Foto: ${esc(p.sfeer[1])} / Unsplash</span></small></div>`;
// Laadt de projectfoto niet, val dan terug op een sfeerbeeld
document.addEventListener('error', e => {
  const im = e.target, vak = im.closest?.('.foto');
  if (im.tagName !== 'IMG' || !vak || vak.classList.contains('sfeer')) return;
  vak.classList.add('sfeer'); im.src = sfeerUrl(P[im.dataset.foto]);
}, true);
const hart = p => `<button type="button" class="hart" data-fav="${p.i}" aria-pressed="${fav.has(p.id)}" aria-label="${esc(p.naam)} bewaren">${HART}</button>`;

const kaartje = p => `<article class="pr ${gekozen === p ? 'aan' : ''}" data-i="${p.i}">${foto(p)}<div>
    <h2><button type="button">${esc(p.naam)}</button></h2><p>${esc(p.plaats)}, ${p.km.toLocaleString('nl-NL')} km</p>
    <p class="prijs">${prijs(p)}</p><p>${[p.t.filter(t => t !== 'ovg').map(t => TYPES[t]).join(', '), p.m2 && reeks(p.m2, ' m²'), p.best && p.kamers && `${p.kamers} kamers`].filter(Boolean).join(' · ')}</p>
    ${p.best ? `<p>${leeftijd(p)}</p>${p.recr ? `<p class="let">${p.recr === true ? 'Vakantiewoning' : 'Waarschijnlijk vakantiewoning'}</p>` : ''}` : ''}    <p class="st ${p.status}">${status(p)}</p>${p.mix ? '<p class="let">Deels bestaand gebouw</p>' : ''}</div>${hart(p)}</article>`;

let lijst = [], toon = 100;
function teken(houd) {
  if (houd !== true) toon = 100;
  lijst = P.filter(p => past(p)).sort(SORT[f.sorteer]);
  const nietZeker = P.filter(p => past(p) === null).length;
  const filterAan = f.oud || f.types.length || f.pmin || f.pmax || f.slk || f.m2;
  $('onb').hidden = alleenFav || !(nietZeker || (f.ponb && filterAan));
  $('onb').innerHTML = f.ponb ? 'Woningen zonder prijs, type, maat of bouwjaar staan er ook tussen. <button type="button">Verberg ze</button>'
    : `${nietZeker} ${nietZeker === 1 ? 'resultaat past' : 'resultaten passen'} misschien ook, maar de prijs, het type, de maat of het bouwjaar is onbekend. <button type="button">Toon ze</button>`;
  const nb = lijst.filter(p => p.best).length, np = lijst.length - nb, nk = lijst.filter(p => !p.best && p.status === 'te koop').length;
  $('aantal').textContent = [np || (!nb && f.aanbod !== 'bestaand') ? (np === 1 ? '1 project' : `${np} projecten`) + (nb || np === 1 ? '' : `, ${nk} te koop`) : '', nb || f.aanbod === 'bestaand' ? (nb === 1 ? '1 bestaand huis' : `${nb} bestaande huizen`) : ''].filter(Boolean).join(' en ');
  $('meer').hidden = lijst.length <= toon; $('meer').textContent = `Toon meer (nog ${lijst.length - toon})`;
  toonSync();
  const nf = (f.types.length ? 1 : 0) + ['oud','pmin','pmax','slk','m2'].filter(k => f[k] && (k !== 'oud' || f.aanbod !== 'nieuw')).length;
  $('filterknop').textContent = nf ? `Filters (${nf})` : 'Filters';
  $('filterklaar').textContent = lijst.length === 1 ? 'Toon 1 resultaat' : `Toon ${lijst.length} resultaten`;
  $('kaarten').innerHTML = lijst.slice(0, toon).map(kaartje).join('')
    || `<div class="leeg"><p>${alleenFav ? 'Je hebt nog geen projecten bewaard. Klik op het hartje bij een project.' : !BESTAAND && f.aanbod === 'bestaand' ? 'Hier komen de bestaande huizen te staan.' : 'Niets gevonden met deze filters. Kies een grotere afstand of een ruimere prijs.'}</p><button type="button" id="wis">Filters wissen</button></div>`;
  groep.clearLayers(); groep.addLayers(lijst.map(p => p.m));
  cirkel.setRadius(f.km * 1000);
  $('favn').textContent = fav.size; $('favknop').setAttribute('aria-pressed', alleenFav);
}

// Telefoon: tik op een pin toont eerst een kaartje onderaan, daarna pas alle informatie
function kies(p) { const oud = gekozen; gekozen = p; oud?.m.setIcon(icoon(oud)); p?.m.setIcon(icoon(p)); }
function toonMini(p) { kies(p); $('mini').innerHTML = kaartje(p); $('mini').hidden = false; map.panInside([p.lat, p.lon], {paddingTopLeft: [50, 60], paddingBottomRight: [50, $('mini').offsetHeight + 110]}); }
function sluitMini() { if ($('mini').hidden) return; $('mini').hidden = true; if ($('detail').hidden) kies(null); }
map.on('click', sluitMini);
// De terugknop van de telefoon sluit eerst het open venster
const laag = () => mob.matches && !history.state?.laag && history.pushState({laag: 1}, '');
const terug = dicht => history.state?.laag ? history.back() : dicht();
addEventListener('popstate', () => { if ($('filters').classList.contains('open')) filtersDicht(); else if (!$('detail').hidden) sluit(); });
if (history.state?.laag) history.replaceState(null, '');
function filtersDicht() { $('filters').classList.remove('open'); $('filterknop').setAttribute('aria-expanded', false); $('filterknop').focus({preventScroll: true}); }

function open(p, zoom) {
  laag(); const oud = gekozen; gekozen = p; oud?.m.setIcon(icoon(oud)); p.m.setIcon(icoon(p));
  document.querySelectorAll('.pr').forEach(e => e.classList.toggle('aan', +e.dataset.i === p.i));
  if (!zoom) document.querySelector(`.pr[data-i="${p.i}"]`)?.scrollIntoView({block: 'nearest'});
  if ($('kaart').offsetWidth) {
    const z = zoom ? Math.max(map.getZoom(), 13) : map.getZoom(), paneel = $('kaart').offsetWidth > 700 ? 220 : 0;
    map.setView(map.unproject(map.project([p.lat, p.lon], z).add([paneel, 0]), z), z);
  }
  if (p.best) return toonDetail(`<div class="foto jaar groot"><b>${p.jaar ?? '?'}</b><span>${p.jaar ? 'bouwjaar' : 'bouwjaar onbekend'}</span></div><button type="button" class="sluit" aria-label="Sluiten">×</button><div class="in">
    <span class="st best">Bestaand huis, ${status(p).toLowerCase()}</span><h2 tabindex="-1">${esc(p.naam)}</h2><div>${esc([p.wijk, p.plaats].filter(Boolean).join(', '))}</div><p class="bedrag">${prijs(p)}</p>${p.recr ? `<p class="waarschuw">${p.recr === true ? '<b>Vakantiewoning.</b> Volgens het Kadaster heeft dit adres een logiesfunctie. Permanent wonen mag er meestal niet.' : '<b>Waarschijnlijk een vakantiewoning.</b> Dat blijkt uit de lage prijs of het adres. Vraag na of je er permanent mag wonen.'}</p>` : ''}
    <dl>${[['Leeftijd', leeftijd(p)], ['Bouwjaar volgens advertentie', p.jaarAdv], ['Soort', TYPES[p.soort]], ['Woonoppervlakte', p.m2 && reeks(p.m2, ' m²')], ['Perceel', p.perceel && p.perceel + ' m²'], ['Kamers', p.kamers], ['Afstand', p.km.toLocaleString('nl-NL') + ' km van Almelo']].filter(x => x[1]).map(([a, b]) => `<dt>${a}</dt><dd>${esc(b)}</dd>`).join('')}</dl>
    <a class="knop" href="${esc(p.url)}" target="_blank" rel="noopener">Bekijk foto's en advertentie</a>
    <a class="knop licht" href="https://www.google.com/maps/dir/?api=1&origin=Almelo&destination=${p.lat},${p.lon}" target="_blank" rel="noopener">Route vanaf Almelo</a>
    <p class="klein">Aanbod van Pararius, via zah.nl. ${p.bag ? 'Bouwjaar uit het Kadaster (BAG).' : 'Bouwjaar uit de advertentie, niet bevestigd door het Kadaster.'} Bijgewerkt op ${syncDatum()}.</p></div>`);
  const r = [
    ['Beschikbaar', p.vrij ? status(p) : p.status === 'binnenkort' ? 'Nog niet in verkoop' : 'Vraag na bij de verkoper'], ['Woningen in project', p.vrij ? null : p.tot],
    ['Soort', p.t.map(t => TYPES[t]).join(', ')], ['Woonoppervlakte', p.m2 && reeks(p.m2, ' m²')], ['Perceel', p.perceel && p.perceel[1] > 1 && reeks(p.perceel, ' m²')],
    ['Slaapkamers', p.slk && reeks(p.slk)], ['Start verkoop', p.verkoop], ['Start bouw', p.bouw], ['Oplevering', p.oplev], ['Afstand', p.km.toLocaleString('nl-NL') + ' km van Almelo'], ['Gemeente', p.gem], ['Ontwikkelaar', p.van]
  ].filter(x => x[1]);
  toonDetail(`${foto(p, 'groot')}<button type="button" class="sluit" aria-label="Sluiten">×</button><div class="in">
    <span class="st ${p.status}">${p.status === 'te koop' ? 'Nu te koop' : 'Binnenkort of in plan'}</span><h2 tabindex="-1">${esc(p.naam)}</h2><div>${esc([p.wijk, p.plaats].filter(Boolean).join(', '))}</div>
    <p class="bedrag">${prijs(p)}</p>${p.prijs ? `<p class="klein">${p.exact ? 'Prijs van wat nu nog vrij is.' : p.status === 'binnenkort' ? 'Verwachte prijs.' : 'Prijs van het hele project. Wat nog vrij is, kan hiervan afwijken.'}</p>` : ''}
    ${p.mix ? `<p class="waarschuw"><b>Niet alles is nieuwbouw.</b> ${esc(p.mix)}</p>` : ''}${p.note ? `<p>${esc(p.note)}</p>` : ''}
    <dl>${r.map(([a, b]) => `<dt>${a}</dt><dd>${esc(b)}</dd>`).join('')}</dl>
    <a class="knop" href="${esc(p.web || p.url)}" target="_blank" rel="noopener">${p.web ? 'Naar de projectwebsite' : 'Bekijk het aanbod'}</a>
    ${p.web && p.web !== p.url ? `<a class="knop licht" href="${esc(p.url)}" target="_blank" rel="noopener">Bekijk de advertentie</a>` : ''}
    <a class="knop licht" href="https://www.google.com/maps/dir/?api=1&origin=Almelo&destination=${p.lat},${p.lon}" target="_blank" rel="noopener">Route vanaf Almelo</a>
    <h3>Gevonden bij</h3><ul>${p.bron.map(b => `<li>${esc(BRON[b] ?? b)}</li>`).join('')}</ul>
    <p class="klein">Peildatum ${window.PEILDATUM}.${p.approx ? ' De plek op de kaart is bij benadering.' : ''}</p></div>`);
}
function toonDetail(h) {
  $('detail').innerHTML = h;
  $('detail').hidden = false; $('detail').scrollTop = 0; $('detail').querySelector('h2').focus({preventScroll: true});
}
function sluit() { const p = gekozen; gekozen = null; $('mini').hidden = true; $('detail').hidden = true; if (p) { p.m.setIcon(icoon(p)); const e = document.querySelector(`.pr[data-i="${p.i}"]`); e?.classList.remove('aan'); e?.querySelector('h2 button').focus({preventScroll: true}); } }
function wijzig(k, v) { f[k] = v; alleenFav = false; bewaar('filters', f); toonFilters(); teken(); if (k === 'km') inbeeld(); }

$('afstand').onclick = e => e.target.dataset.km && wijzig('km', +e.target.dataset.km);
$('aanbod').onclick = e => e.target.dataset.aanbod && wijzig('aanbod', e.target.dataset.aanbod);
$('meer').onclick = () => { toon += 100; teken(true); };
$('types').onclick = e => { const t = e.target.dataset.t; if (t) wijzig('types', f.types.includes(t) ? f.types.filter(x => x !== t) : [...f.types, t]); };
for (const k of ['oud','pmin','pmax','slk','m2']) $(k).onchange = e => wijzig(k, +e.target.value);
$('sorteer').onchange = e => { f.sorteer = e.target.value; bewaar('filters', f); teken(); };
for (const k of ['koop','binnenkort','mix','kavels','recr']) $(k).onchange = e => wijzig(k, e.target.checked);
$('onb').onclick = e => e.target.tagName === 'BUTTON' && wijzig('ponb', !f.ponb);
$('zoek').oninput = () => teken(); $('filters').onsubmit = e => e.preventDefault();
$('favknop').onclick = () => { alleenFav = !alleenFav; teken(); if (alleenFav && lijst.length && $('kaart').offsetWidth) map.fitBounds(L.latLngBounds(lijst.map(p => [p.lat, p.lon])).pad(.2), {maxZoom: 13}); };
$('filterknop').onclick = () => { laag(); $('filters').classList.add('open'); $('filterknop').setAttribute('aria-expanded', true); $('filterdicht').focus(); };
$('filterdicht').onclick = $('filterklaar').onclick = () => terug(filtersDicht);
$('filterwis').onclick = wisFilters;
$('mini').onclick = e => { if (e.target.closest('[data-fav]')) hartKlik(e); else if (gekozen) open(gekozen, false); };
// Op de telefoon staat de keuze nieuwbouw/bestaand altijd in beeld, los van de andere filters
const zetAanbod = () => mob.matches ? document.querySelector('header').append($('aanbodvak')) : $('filters').prepend($('aanbodvak'));
mob.addEventListener('change', () => { zetAanbod(); for (const p of P) p.m.setIcon(icoon(p)); map.invalidateSize(); });
zetAanbod();
$('wissel').onclick = () => { const k = document.body.classList.toggle('kaart'); sluitMini(); $('wissel').textContent = k ? 'Lijst' : 'Kaart'; if (k) { map.invalidateSize({pan: false}); if (kaartKm !== f.km) { inbeeld(); kaartKm = f.km; } } };
let kaartKm;
function wisFilters() { const {km, aanbod} = f; f = {...STD, types: [], km, aanbod}; alleenFav = false; $('zoek').value = ''; bewaar('filters', f); toonFilters(); teken(); }
function hartKlik(e) {
  const h = e.target.closest('[data-fav]');
  if (h) { const p = P[h.dataset.fav]; fav.has(p.id) ? fav.delete(p.id) : fav.add(p.id); bewaar('favorieten', [...fav]); h.setAttribute('aria-pressed', fav.has(p.id)); $('favn').textContent = fav.size; if (alleenFav) teken(true); return true; }
}
$('kaarten').onclick = e => {
  if (hartKlik(e)) return;
  if (e.target.id === 'wis') return wisFilters();
  const a = e.target.closest('.pr'); if (a) open(P[a.dataset.i], true);
};
$('detail').onclick = e => e.target.closest('.sluit') && terug(sluit);
addEventListener('keydown', e => { if (e.key !== 'Escape') return; if ($('filters').classList.contains('open')) terug(filtersDicht); else if (!$('detail').hidden) terug(sluit); });

$('nweg').textContent = window.AFGEVALLEN.length;
$('weg').innerHTML = window.AFGEVALLEN.map(a => `<li>${a.url ? `<a href="${esc(a.url)}" target="_blank" rel="noopener">${esc(a.naam)}</a>` : esc(a.naam)}, ${esc(a.plaats)}: ${esc(a.reden)}.</li>`).join('');
$('bronnen').textContent = `Peildatum ${window.PEILDATUM}. Afstanden zijn hemelsbreed vanaf het centrum van Almelo. Prijzen en beschikbaarheid veranderen snel, dus controleer ze bij de verkoper.`;

// Bijwerken kan alleen als de site draait via sync.py (start.command); online is er geen server die dit kan doen
let sync = null, wasBezig = false;
function syncDatum() { return new Date(BESTAAND.bijgewerkt).toLocaleString('nl-NL', {day: 'numeric', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit'}); }
let slotOpen = false;
function toonSync() {
  const opSlot = !BESTAAND && !!KLUIS.pakket;
  $('sync').hidden = f.aanbod === 'nieuw' && !sync?.bezig;
  $('synctekst').textContent = sync?.bezig ? sync.tekst : sync?.fout ? sync.fout
    : BESTAAND ? `Bestaande huizen bijgewerkt op ${syncDatum()}.` : opSlot ? 'De bestaande huizen staan achter een wachtwoord.'
    : sync ? 'Nog geen bestaande huizen opgehaald.' : 'De bestaande huizen staan nog niet online. Open start.command op je Mac en kies "Zet op telefoon".';
  $('syncbalk').hidden = !sync?.bezig; $('syncbalk').value = sync?.deel ?? 0; $('syncknop').hidden = !sync || sync.bezig;
  $('telknop').hidden = !sync || sync.bezig || !BESTAAND;
  $('telknop').textContent = !sync?.telefoon ? 'Zet op telefoon' : sync.telefoon === BESTAAND?.bijgewerkt ? 'Ander wachtwoord' : 'Telefoon bijwerken';
  $('slot').hidden = !(opSlot && !sync) && !slotOpen;
  $('slot').querySelector('label').textContent = slotOpen ? 'Kies een wachtwoord van minstens 12 tekens. Je vult het één keer in op je telefoon.' : 'Wachtwoord';
  $('slot').querySelector('[type=submit]').textContent = slotOpen ? 'Zet online' : 'Open';
  $('ww').autocomplete = slotOpen ? 'new-password' : 'current-password';
}
async function naarTelefoon(wachtwoord) {
  const knop = $('telknop'); knop.disabled = true; $('synctekst').textContent = 'Versleutelen en online zetten';
  try {
    const {k, pakket} = await KLUIS.versleutel(window.BESTAAND, wachtwoord);
    const r = await fetch('api/telefoon', {method: 'POST', headers: {'X-Sync': '1', 'Content-Type': 'application/json'}, body: JSON.stringify(pakket)});
    const uit = await r.json();
    if (!r.ok) throw Error(uit.fout);
    KLUIS.bewaar(k); sync = uit; slotOpen = false; $('ww').value = ''; toonSync();
    $('synctekst').textContent = 'Klaar. Binnen een paar minuten staat de lijst op je telefoon.';
  } catch (e) { toonSync(); $('synctekst').textContent = 'Online zetten mislukt. ' + e.message; }
  knop.disabled = false;
}
$('telknop').onclick = () => { if (KLUIS.heeftSleutel() && sync.telefoon && sync.telefoon !== BESTAAND.bijgewerkt) return naarTelefoon(); slotOpen = !slotOpen; toonSync(); if (slotOpen) $('ww').focus(); };
$('slot').onsubmit = async e => {
  e.preventDefault(); $('slotfout').textContent = '';
  const ww = $('ww').value, knop = $('slot').querySelector('[type=submit]');
  if (slotOpen && ww.length < 12) return void ($('slotfout').textContent = 'Gebruik minstens 12 tekens.');
  knop.disabled = true;
  if (slotOpen) await naarTelefoon(ww);
  else if (await KLUIS.ontgrendel(ww)) return location.reload();
  else $('slotfout').textContent = 'Dat wachtwoord klopt niet.';
  knop.disabled = false;
};
async function volgSync(start) {
  try {
    const r = await fetch('api/sync', start ? {method: 'POST', headers: {'X-Sync': '1'}} : {cache: 'no-store'});
    if (!r.ok || !r.headers.get('content-type')?.includes('json')) return;
    sync = await r.json();
  } catch { if (!wasBezig) return; sync = {bezig: false, fout: 'De server op je computer is gestopt. Open start.command opnieuw.'}; }
  if (wasBezig && !sync.bezig && !sync.fout) return location.reload();
  wasBezig = sync.bezig; toonSync();
  if (sync.bezig) setTimeout(volgSync, 1500);
}
$('syncknop').onclick = () => volgSync(true);

toonFilters(); teken(); inbeeld();
if (LOKAAL && location.protocol !== 'file:') volgSync();
}
