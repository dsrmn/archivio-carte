// Logica pura di email-vendite (senza rete né database): dalle email di vendita alle vendite in sosta.
type Any = Record<string, any>;
export type Email = { id: string; da: string; oggetto: string; data: string; testo: string };
export type Sosta = { sito: string; ext: string; data: string; dati: Any };
export type Lettore = (e: Email) => Omit<Sosta, "sito"> | null;

/** sito che ha mandato l'email, dal dominio esatto del mittente: “vinted.it.truffa.com” o un nome finto non passano */
export function sitoDi(da: string): string {
  const s = String(da ?? "").trim(), m = s.match(/<([^<>]+)>\s*$/), dom = (m ? m[1] : s).trim().toLowerCase().match(/^[^\s@<>"]+@([a-z0-9.-]+)$/)?.[1] ?? "";
  const is = (d: string) => dom === d || dom.endsWith("." + d);
  return ["vinted.it", "vinted.com", "vinted.fr"].some(is) ? "Vinted" : is("cardmarket.com") ? "Cardmarket" : "";
}
const romeDate = (iso: string) => { const d = new Date(iso); return (isNaN(d.getTime()) ? new Date() : d).toLocaleDateString("sv-SE", { timeZone: "Europe/Rome" }); };
/** “2.00 €”, “€2,00”, “1.234,50 €”: il numero; null se la riga non è un prezzo */
export function prezzo(r: string): number | null {
  const m = r.replace(/\u00a0/g, " ").trim().match(/^(?:€\s*)?(\d[\d.,]*)(?:\s*(?:€|EUR))?$/); if (!m || !/€|EUR/.test(r)) return null;
  const n = Number(m[1].replace(/[.,](?=\d{3}(?:\D|$))/g, "").replace(",", ".")); return isFinite(n) ? n : null;
}
/** numero della conversazione Vinted, nascosto nel collegamento dell'email */
function conversazione(testo: string): string {
  for (const m of testo.matchAll(/links\.vinted\.[a-z]+\/[a-z]+\/([\w-]+)/g)) {
    try { const u = atob(m[1].slice(0, m[1].length - m[1].length % 4).replace(/-/g, "+").replace(/_/g, "/")).match(/\/inbox\/([\w-]{6,60})/); if (u) return u[1]; } catch { /* non è questo */ }
  }
  return testo.match(/vinted\.[a-z.]+\/inbox\/([\w-]{6,60})/)?.[1] ?? "";
}
/** Vinted, oggetto “Hai venduto un articolo su Vinted”: “<utente> ha comprato / titolo (a volte ripetuto) / prezzo”.
 *  L'email non dice quante copie sono: il prezzo è il totale e il titolo ripetuto non conta. Carta e copie si controllano nell'app */
const vinted: Lettore = (e) => {
  if (!/^\s*((fwd?|i|r|re)\s*:\s*)*hai venduto\b/i.test(e.oggetto)) return null;
  const righe = e.testo.replace(/\u00a0/g, " ").split(/\r?\n/).map((r) => r.replace(/^[>*\s]+|[*\s]+$/g, "")).filter((r) => r && !/^\[image:.*\]$/i.test(r));
  const i = righe.findIndex((r) => /^\S{1,60} ha comprato:?$/i.test(r)); if (i < 0) return null;
  const resto = righe.slice(i + 1, i + 40), j = resto.findIndex((r) => prezzo(r) !== null); if (j < 1) return null;   // senza titolo o prezzo: formato diverso, non indovino
  const titoli = [...new Set(resto.slice(0, j))], data = romeDate(e.data), conv = conversazione(e.testo);
  return { ext: conv ? `vt:${conv}:${data}` : `vt:m:${e.id}`, data, dati: { codice: "", acquirente: righe[i].replace(/ ha comprato:?$/i, ""), stato: "da_spedire", tracking: "", spedito: "", spedizione: 0, commissione: 0,
    voci: [{ nome: titoli.join(" + ").slice(0, 300), titolo: true, qta: 1, prezzo: prezzo(resto[j])! }] } };
};
/** i formati si aggiungono da email vere: un sito senza lettore non mette niente in sosta */
export const LETTORI: Record<string, Lettore> = { Vinted: vinted };

/** null = non è una vendita riconosciuta: si ignora e non si conserva niente */
export function leggi(e: Email, lettori = LETTORI): Sosta | null {
  const sito = sitoDi(e.da), r = sito && lettori[sito] ? lettori[sito](e) : null;
  return r && r.ext && /^\d{4}-\d{2}-\d{2}$/.test(r.data) ? { sito, ...r } : null;
}

/** richiesta del programma Gmail: al massimo 50 email per volta, testi accorciati; null se non ha la forma giusta */
export function pulisci(body: Any): Email[] | null {
  if (!Array.isArray(body?.email) || body.email.length > 50) return null;
  const t = (v: unknown, n: number) => String(v ?? "").slice(0, n);
  return body.email.map((x: Any) => ({ id: t(x?.id, 80), da: t(x?.da, 300), oggetto: t(x?.oggetto, 500), data: t(x?.data, 40), testo: t(x?.testo, 60000) }));
}

/** programma da incollare in Google Apps Script: legge solo le email dei due siti arrivate dopo l'installazione */
export function programma(url: string, chiave: string): string {
  return `// DSR Archive: manda all'archivio le email di vendita di Vinted e Cardmarket.
// Non condividere questo testo: contiene la chiave del tuo archivio.
const URL_ARCHIVIO = ${JSON.stringify(url)};
const CHIAVE = ${JSON.stringify(chiave)};

// Da avviare una volta sola: da qui in poi il controllo parte ogni 10 minuti.
function installa() {
  ScriptApp.getProjectTriggers().forEach(t => ScriptApp.deleteTrigger(t));
  const p = PropertiesService.getScriptProperties();
  if (!p.getProperty('dal')) p.setProperty('dal', String(Math.floor(Date.now() / 1000)));
  ScriptApp.newTrigger('controlla').timeBased().everyMinutes(10).create();
  controlla();
}

function controlla() {
  const p = PropertiesService.getScriptProperties(), dal = Number(p.getProperty('dal'));
  const fatte = JSON.parse(p.getProperty('fatte') || '[]'), viste = new Set(fatte);
  const inizio = Math.max(dal, Math.floor(Date.now() / 1000) - 7 * 86400);
  const email = [];
  GmailApp.search('from:(vinted.it OR vinted.com OR vinted.fr OR cardmarket.com) after:' + inizio, 0, 100).forEach(c => c.getMessages().forEach(m => {
    if (email.length < 50 && m.getDate().getTime() / 1000 >= inizio && !viste.has(m.getId()))
      email.push({ id: m.getId(), da: m.getFrom(), oggetto: m.getSubject(), data: m.getDate().toISOString(), testo: m.getPlainBody().slice(0, 60000) });
  }));
  if (!email.length) return;
  const r = UrlFetchApp.fetch(URL_ARCHIVIO, { method: 'post', contentType: 'application/json', headers: { 'x-mail-key': CHIAVE }, payload: JSON.stringify({ email }), muteHttpExceptions: true });
  if (r.getResponseCode() !== 200) throw new Error('Archivio: ' + r.getResponseCode() + ' ' + r.getContentText().slice(0, 200));
  p.setProperty('fatte', JSON.stringify(fatte.concat(email.map(e => e.id)).slice(-400)));
}
`;
}
