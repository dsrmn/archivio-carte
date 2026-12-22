#!/usr/bin/env python3
"""
Backup dell'archivio DSR Archive: legge tutte le tabelle da Supabase e le salva
in un file JSON con lo stesso formato del "Backup JSON" della web-app.
Usa la chiave service_role (secret SUPABASE_SERVICE_KEY), che legge i dati
anche con le regole di sicurezza attive. Il file viene poi cifrato dal workflow.
"""
import json, os, re, sys, urllib.request, urllib.error, datetime

url = os.environ.get("SUPABASE_URL", "").strip().strip('"\'')
key = os.environ.get("SUPABASE_SERVICE_KEY", "").strip().strip('"\'')
out = sys.argv[1] if len(sys.argv) > 1 else "backup.json"
if not url or not key:
    sys.exit("Mancano SUPABASE_URL o SUPABASE_SERVICE_KEY")
m = re.match(r"(https?://[^/]+)", url if "://" in url else "https://" + url)
base = m.group(1)


# le chiavi nuove (sb_secret_...) vanno solo in "apikey"; la vecchia service_role anche in "Authorization"
AUTH = {"apikey": key} if key.startswith("sb_") else {"apikey": key, "Authorization": f"Bearer {key}"}


def fetch(table, order):
    rows, start = [], 0
    while True:
        req = urllib.request.Request(f"{base}/rest/v1/{table}?select=*&order={order}",
                                     headers={**AUTH, "Range-Unit": "items", "Range": f"{start}-{start + 999}"})
        with urllib.request.urlopen(req, timeout=60) as r:
            chunk = json.load(r)
        rows += chunk
        if len(chunk) < 1000:
            return rows
        start += 1000


data = {"app": "DSR Archive", "version": 1, "exported_at": datetime.datetime.utcnow().isoformat() + "Z"}
# ordine created_at + id: tante righe importate insieme hanno lo stesso created_at,
# senza l'id i blocchi da 1000 possono saltare o ripetere righe
for t in ("cards", "lots", "orders", "copies", "expenses", "wants"):
    try:
        data[t] = fetch(t, "created_at,id")
    except urllib.error.HTTPError as e:
        if e.code in (400, 404):   # tabella del vecchio archivio che non c'è (più)
            data[t] = []
        else:
            raise
# nuovo DSR Archive: tutto l'archivio di ogni utente sta in un'unica riga della tabella "archivio"
# (se non si legge il backup deve fallire: senza questa riga resterebbero solo i dati del vecchio archivio)
data["archivio"] = fetch("archivio", "user_id")
try:
    s = fetch("settings", "user_id")
    data["settings"] = s[0]["data"] if s else None
except Exception:
    data["settings"] = None

with open(out, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False)
nuovo = sum(len(((r.get("data") or {}).get("cards") or [])) for r in data["archivio"])
print(f"Nuovo archivio: {nuovo} voci")
print(f"Backup: {len(data['cards'])} carte, {len(data['copies'])} righe di copie, {len(data['lots'])} lotti, {len(data['orders'])} vendite")
if not nuovo:
    sys.exit("Il nuovo archivio risulta vuoto: controlla che SUPABASE_SERVICE_KEY sia la chiave service_role")
