import { leggi, programma, prezzo, pulisci, sitoDi } from "../supabase/functions/email-vendite/logic.ts";
let fails = 0; const check = (c: boolean, m: string) => { console.log((c ? "ok  : " : "FAIL: ") + m); if (!c) fails++; };
for (const [da, s] of [["Vinted <no-reply@vinted.it>", "Vinted"], ["a@mail.vinted.com", "Vinted"], ["Cardmarket <x@cardmarket.com>", "Cardmarket"], ["Vinted <a@vinted.it.truffa.com>", ""], ["a@finto-vinted.it", ""], ['"no-reply@vinted.it" <x@truffa.com>', ""], ["<a@vinted.it> <x@truffa.com>", ""], ["", ""]]) check(sitoDi(da) === s, `sender ${da || "(empty)"} -> ${s || "ignored"}`);
const e = { id: "1", da: "Vinted <no-reply@vinted.it>", oggetto: "x", data: "2027-01-02T10:00:00Z", testo: "y" };
check(leggi(e, {}) === null, "site without a reader: nothing");
check(leggi(e, { Vinted: () => ({ ext: "vt:1", data: "2027-01-02", dati: {} }) })?.sito === "Vinted", "reader result kept with its site");
check(leggi(e, { Vinted: () => ({ ext: "", data: "2027-01-02", dati: {} }) }) === null, "no order code: nothing");
check(pulisci({}) === null && pulisci({ email: Array(51).fill({}) }) === null && pulisci({ email: [{ testo: "a".repeat(70000) }] })![0].testo.length === 60000, "request limits");
// Vinted (testo di un'email vera, con acquirente e collegamento inventati)
const link = "https://links.vinted.com/t/" + btoa("https://www.vinted.it/inbox/0000aaaa-1111-2222-3333-444455556666?l=email.body|finto|x").replace(/=+$/, "");
const T = "Pyramid Turtle Ultra Rare BLGG 1st Edition", corpo = (mid: string) => `Ciao venditore,\n\nmario.rossi ha comprato\n\n${mid}\nUna volta completato l'ordine, trasferiremo il pagamento dell'acquirente sul tuo Saldo Vinted.\n\nInvia l'ordine entro 5 giorni.\n\nVai alla conversazione <${link}> tra te e l'acquirente`;
const vt = (testo: string, o = {}) => leggi({ ...e, oggetto: "Hai venduto un articolo su Vinted", data: "2027-01-01T23:30:00Z", testo, ...o });
let v = vt(corpo(`${T}\n${T}\n2.00 €`))!;
check(v.sito === "Vinted" && v.data === "2027-01-02" && v.ext === "vt:0000aaaa-1111-2222-3333-444455556666:2027-01-02" && v.dati.acquirente === "mario.rossi", "vinted: site, Rome date, conversation, buyer");
check(v.dati.voci.length === 1 && v.dati.voci[0].nome === T && v.dati.voci[0].prezzo === 2 && v.dati.voci[0].qta === 1, "vinted: repeated title is one item, price");
v = vt(corpo(`[image: ${T}]\r\n*${T}*\r\n12,50 €`).replace(link, "https://altro"))!;
check(v.dati.voci[0].nome === T && v.dati.voci[0].prezzo === 12.5 && v.ext === "vt:m:1", "vinted: image text skipped, no link -> message id");
check(vt(corpo(`Carta A\nCarta B\n5,00 €`))!.dati.voci[0].nome === "Carta A + Carta B", "vinted: several titles kept together");
check(vt("Ciao, il tuo pacco è arrivato") === null && vt(corpo(T)) === null && vt("mario ha comprato\n2.00 €") === null, "vinted: other emails ignored");
check(vt(corpo(`${T}\n2.00 €`), { da: "x@truffa.com" }) === null, "vinted: same text from another sender ignored");
check(prezzo("1.234,50 €") === 1234.5 && prezzo("€3") === 3 && prezzo("2.00") === null && prezzo("Carta 2 €") === null, "price formats");
check(vt(corpo(`${T}\n2.00 €`), { oggetto: "Il tuo ordine" }) === null && vt(corpo(`${T}\n2.00 €`), { oggetto: "Fwd: Hai venduto un articolo su Vinted" }) !== null, "vinted: subject checked");
// programma Gmail, con i servizi Google finti
const now = Date.now(), msg = (id: string, ago: number) => ({ getId: () => id, getDate: () => new Date(now - ago), getFrom: () => "a@vinted.it", getSubject: () => "s", getPlainBody: () => "t" });
const props: Record<string, string> = {}, sent: any[] = []; let code = 200, triggers = 0, msgs = [msg("old", 864e5)];
const P = { getProperty: (k: string) => props[k] ?? null, setProperty: (k: string, v: string) => { props[k] = v; } };
const g = new Function("PropertiesService", "ScriptApp", "GmailApp", "UrlFetchApp", programma("https://x/f", "K\"1") + "\nreturn { installa, controlla };")(
  { getScriptProperties: () => P }, { getProjectTriggers: () => [], deleteTrigger() {}, newTrigger: () => ({ timeBased: () => ({ everyMinutes: () => ({ create: () => { triggers++; } }) }) }) },
  { search: () => [{ getMessages: () => msgs }] }, { fetch: (u: string, o: any) => { sent.push([u, o]); return { getResponseCode: () => code, getContentText: () => "" }; } });
g.installa(); check(triggers === 1 && sent.length === 0, "script: emails from before the setup are not sent");
msgs.push(msg("n1", -5000)); code = 500; let err = false; try { g.controlla(); } catch { err = true; } check(err && !props.fatte, "script: server error, will retry");
code = 200; g.controlla(); g.controlla(); check(sent.length === 2 && sent[1][1].headers["x-mail-key"] === 'K"1' && JSON.parse(sent[1][1].payload).email[0].id === "n1", "script: each email sent once");
console.log(fails ? `FAILS ${fails}` : "FAILS 0");
if (fails) (globalThis as any).process?.exit?.(1);
