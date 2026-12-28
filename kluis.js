// Laadt de bestaande huizen (lokaal als gewoon bestand, online versleuteld) en start daarna de app.
// Versleuteling: gzip, dan AES-256-GCM met een sleutel uit PBKDF2. Het wachtwoord zelf wordt nergens bewaard.
const KLUIS = (() => {
  const RONDES = 600000, PLEK = 'kluis';
  const b64 = u => { let s = ''; for (let i = 0; i < u.length; i += 8192) s += String.fromCharCode(...u.subarray(i, i + 8192)); return btoa(s); };
  const van64 = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
  const door = async (bytes, stroom) => new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(stroom)).arrayBuffer());
  const lees = () => { try { return JSON.parse(localStorage.getItem(PLEK)); } catch { return null; } };
  const aes = ruw => crypto.subtle.importKey('raw', ruw, 'AES-GCM', false, ['encrypt', 'decrypt']);
  async function maakSleutel(wachtwoord, salt, rondes) {
    const basis = await crypto.subtle.importKey('raw', new TextEncoder().encode(wachtwoord.normalize('NFC')), 'PBKDF2', false, ['deriveBits']);
    return new Uint8Array(await crypto.subtle.deriveBits({name: 'PBKDF2', hash: 'SHA-256', salt, iterations: rondes}, basis, 256));
  }
  async function ontsleutel(pakket, ruw) {
    const d = await crypto.subtle.decrypt({name: 'AES-GCM', iv: van64(pakket.iv)}, await aes(ruw), van64(pakket.data));
    return JSON.parse(new TextDecoder().decode(await door(new Uint8Array(d), new DecompressionStream('gzip'))));
  }
  return {
    pakket: null,
    heeftSleutel: () => !!lees(),
    vergeet: () => localStorage.removeItem(PLEK),
    async versleutel(gegevens, wachtwoord) {
      let k = lees();
      if (wachtwoord) {
        const salt = crypto.getRandomValues(new Uint8Array(16));
        k = {salt: b64(salt), rondes: RONDES, sleutel: b64(await maakSleutel(wachtwoord, salt, RONDES))};
      }
      const iv = crypto.getRandomValues(new Uint8Array(12));
      const plat = await door(new TextEncoder().encode(JSON.stringify(gegevens)), new CompressionStream('gzip'));
      const data = await crypto.subtle.encrypt({name: 'AES-GCM', iv}, await aes(van64(k.sleutel)), plat);
      return {k, pakket: {salt: k.salt, rondes: k.rondes, iv: b64(iv), bijgewerkt: gegevens.bijgewerkt, data: b64(new Uint8Array(data))}};
    },
    bewaar: k => localStorage.setItem(PLEK, JSON.stringify(k)),
    // false = verkeerd wachtwoord
    async ontgrendel(wachtwoord) {
      const p = this.pakket, ruw = await maakSleutel(wachtwoord, van64(p.salt), p.rondes);
      try { await ontsleutel(p, ruw); } catch { return false; }
      this.bewaar({salt: p.salt, rondes: p.rondes, sleutel: b64(ruw)});
      return true;
    },
    async laad() {
      try {
        const r = await fetch('bestaand.enc.json', {cache: 'no-cache'});
        if (!r.ok) return;
        this.pakket = await r.json();
        const k = lees();
        if (k && k.salt === this.pakket.salt) window.BESTAAND = await ontsleutel(this.pakket, van64(k.sleutel));
      } catch { /* geen lijst of niet te openen: de nieuwbouw werkt gewoon */ }
    },
  };
})();
const LOKAAL = ['localhost', '127.0.0.1', ''].includes(location.hostname);
const script = src => new Promise(klaar => { const s = document.createElement('script'); s.src = src; s.onload = s.onerror = klaar; document.body.append(s); });
(async () => {
  if (LOKAAL) await script('bestaand.js');
  if (!window.BESTAAND) await KLUIS.laad();
  await script('app.js');
})();
