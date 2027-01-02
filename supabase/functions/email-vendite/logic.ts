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
/** i formati si aggiungono da email vere: un sito senza lettore non mette niente in sosta */
export const LETTORI: Record<string, Lettore> = {};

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
