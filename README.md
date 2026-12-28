# Nieuwbouw rond Almelo

Interactieve kaart met nieuwbouw-koopprojecten binnen 50 km van Almelo. Peildatum 28 december 2026.

Openen: dubbelklik op `index.html`. Er is geen build of installatie nodig, wel internet voor de kaart en foto's.

- `data.js`: alle projecten, één per regel. Aanpassen of toevoegen kan direct in dit bestand. Onderaan staan de afgevallen projecten met reden.
- `app.js`, `style.css`, `index.html`: de app.
- `vendor/`: Leaflet 1.9.4 en Leaflet.markercluster 1.5.3.

Velden: `prijs` is [van, tot]; `exact: true` betekent dat dit de prijs is van wat nu nog vrij is. `mix` is gevuld als een project deels uit bestaande bouw bestaat. `bron` noemt waar het project is gevonden. `approx` betekent dat de plek op de kaart bij benadering is.

Foto's worden rechtstreeks vanaf nieuwbouw.nl geladen en staan niet in deze map.

Projecten zonder eigen foto krijgen een sfeerbeeld van Unsplash dat past bij het woningtype. Dat staat er ook bij. De lijst staat bovenaan `app.js` (`SFEER`).

Online: https://edwintenbrinke.github.io/nieuwbouw-almelo/ (GitHub Pages, branch `main`). Een push naar `main` werkt de site bij. De pagina vraagt zoekmachines om hem niet te tonen.
