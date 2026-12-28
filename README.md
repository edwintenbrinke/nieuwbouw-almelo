# Nieuwbouw rond Almelo

Interactieve kaart met nieuwbouw-koopprojecten binnen 50 km van Almelo. Peildatum 28 december 2026.

Openen: dubbelklik op `index.html`. Er is geen build of installatie nodig, wel internet voor de kaart en foto's.

## Bestaande huizen

Dubbelklik op `start.command` en kies in de site **Bestaand** of **Alles**. Met **Bijwerken** haal je het aanbod opnieuw op. Dat kan ook met `python3 sync.py`.

- Aanbod: zah.nl, met het koopaanbod van Pararius. Het script leest alleen pagina's die hun robots.txt toestaat, één per seconde.
- Makelaars rond Almelo: `makelaars.py` leest ook hun eigen sites, want niet elk kantoor zet zijn huizen op Pararius. Een kantoor toevoegen is één regel in `KANTOREN`. Lukt een kantoor niet, dan gaat de rest gewoon door; het verslag staat in het venster van `start.command`.
- Funda blokkeert automatisch lezen en wordt niet gebruikt. Kamphuis Makelaars zet zijn aanbod alleen daar en op move.nl, dus die huizen ontbreken als ze niet op Pararius staan.
- Bouwjaar en plek op de kaart: BAG van het Kadaster, via PDOK. Staat een adres daar niet in, dan geldt het bouwjaar uit de advertentie. Dat geldt ook als de advertentie meer dan vijf jaar nieuwer is: dan is een oud gebouw verbouwd tot nieuwe woningen.
- Het resultaat staat in `bestaand.js`. Na het bijwerken zet het script dat bestand zelf op GitHub, zodat de online site ook bij is.
- Slaapkamers staan niet in de bron. Het filter rekent met het aantal kamers min één.

## Bestanden

- `data.js`: alle projecten, één per regel. Aanpassen of toevoegen kan direct in dit bestand. Onderaan staan de afgevallen projecten met reden.
- `app.js`, `style.css`, `index.html`: de app.
- `vendor/`: Leaflet 1.9.4 en Leaflet.markercluster 1.5.3.

Velden: `prijs` is [van, tot]; `exact: true` betekent dat dit de prijs is van wat nu nog vrij is. `mix` is gevuld als een project deels uit bestaande bouw bestaat. `bron` noemt waar het project is gevonden. `approx` betekent dat de plek op de kaart bij benadering is.

Foto's worden rechtstreeks vanaf nieuwbouw.nl geladen en staan niet in deze map.

Projecten zonder eigen foto krijgen een sfeerbeeld van Unsplash dat past bij het woningtype. Dat staat er ook bij. De lijst staat bovenaan `app.js` (`SFEER`).

Online: https://edwintenbrinke.github.io/nieuwbouw-almelo/ (GitHub Pages, branch `main`). Een push naar `main` werkt de site bij. Hoog bij een wijziging in `app.js`, `style.css` of `data.js` het nummer `?v=` in `index.html` op, anders houden browsers tot tien minuten de oude versie vast. De pagina vraagt zoekmachines om hem niet te tonen.
