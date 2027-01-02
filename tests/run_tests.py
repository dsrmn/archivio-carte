#!/usr/bin/env python3
"""Esegue tutti i test del DSR Archive (index.html) in Chromium senza rete.
Ogni file stampa 'FAILS N' alla fine: il comando fallisce se un test fallisce o va in errore."""
import os, re, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
SUITES = ['test_avvio.py', 'test_app.py', 'test_sales.py', 'test_lots.py', 'test_edge.py', 'test_sync.py', 'test_import_old.py', 'test_files.py', 'test_vetrina.py', 'test_stats.py', 'test_group.py', 'test_flags.py', 'test_mobile.py', 'test_history.py', 'test_merge.py', 'test_slots.py', 'test_album.py', 'test_pocket.py', 'test_drag.py', 'test_lotpage.py', 'test_hand.py', 'test_gather.py', 'test_edition.py', 'test_unplace.py', 'test_carddetail.py', 'test_lotbal.py', 'test_account.py', 'test_japan.py', 'test_lotproj.py', 'test_coerenza.py', 'test_multi.py', 'test_unione.py', 'test_novita.py', 'test_jpimg.py', 'test_selezione.py', 'test_sposta.py', 'test_valore.py', 'test_scatola.py', 'test_dafare.py', 'test_cardmarket.py', 'test_revisione.py', 'test_cm_script.py', 'test_plurali.py', 'test_irl.py', 'test_facile.py', 'test_spesa.py', 'test_acquisti.py', 'test_ordini.py', 'test_sw.py', 'test_verifica.py', 'test_sosta.py']
bad = []
# logica delle funzioni Supabase (TypeScript, con tsx)
import shutil
for ts in ['ct_archivio_logic_test.ts', 'email_vendite_test.ts'] if shutil.which('npx') else []:
    t = subprocess.run(['npx', '--yes', 'tsx', os.path.join(HERE, ts)], capture_output=True, text=True, timeout=600)
    ok = t.returncode == 0 and 'FAILS 0' in t.stdout
    print(f"{'OK  ' if ok else 'KO  '} {ts}")
    if not ok: bad.append(ts); print(t.stdout[-3000:] + t.stderr[-2000:])
if shutil.which('npx'):
    # funzione Supabase vetrina-richiesta (Deno, con Telegram e supabase-js finti)
    t = subprocess.run(['npx', '--yes', 'deno', 'run', '--allow-env', '--allow-read', '--import-map', os.path.join(HERE, 'deno', 'import_map.json'), os.path.join(HERE, 'vetrina_richiesta_test.ts')], capture_output=True, text=True, timeout=600)
    ok = t.returncode == 0 and ' 0 falliti' in t.stdout
    print(f"{'OK  ' if ok else 'KO  '} vetrina_richiesta_test.ts")
    if not ok: bad.append('vetrina_richiesta_test.ts'); print(t.stdout[-3000:] + t.stderr[-2000:])
    # funzione Supabase ct-archivio, parte di rete (CardTrader e supabase-js finti)
    t = subprocess.run(['npx', '--yes', 'deno', 'run', '--allow-env', '--allow-read', '--import-map', os.path.join(HERE, 'deno', 'import_map.json'), os.path.join(HERE, 'ct_archivio_index_test.ts')], capture_output=True, text=True, timeout=600)
    ok = t.returncode == 0 and ' 0 falliti' in t.stdout
    print(f"{'OK  ' if ok else 'KO  '} ct_archivio_index_test.ts")
    if not ok: bad.append('ct_archivio_index_test.ts'); print(t.stdout[-3000:] + t.stderr[-2000:])
    # conti della funzione Supabase ct-spese (Acquisti CardTrader)
    t = subprocess.run(['npx', '--yes', 'tsx', os.path.join(HERE, 'ct_spese_test.ts')], capture_output=True, text=True, timeout=600)
    ok = t.returncode == 0 and 'FAILS 0' in t.stdout
    print(f"{'OK  ' if ok else 'KO  '} ct_spese_test.ts")
    if not ok: bad.append('ct_spese_test.ts'); print(t.stdout[-3000:] + t.stderr[-2000:])
    # funzione Supabase ct-immagini (CardTrader e supabase-js finti)
    t = subprocess.run(['npx', '--yes', 'deno', 'run', '--allow-env', '--allow-read', '--import-map', os.path.join(HERE, 'deno', 'import_map.json'), os.path.join(HERE, 'ct_immagini_test.ts')], capture_output=True, text=True, timeout=600)
    ok = t.returncode == 0 and ' 0 falliti' in t.stdout
    print(f"{'OK  ' if ok else 'KO  '} ct_immagini_test.ts")
    if not ok: bad.append('ct_immagini_test.ts'); print(t.stdout[-3000:] + t.stderr[-2000:])
    # funzione Supabase ct-analisi (vecchio.html): un errore di CardTrader o PokémonTCG non cancella le proposte già trovate
    t = subprocess.run(['npx', '--yes', 'deno', 'run', '--allow-env', '--allow-read', '--import-map', os.path.join(HERE, 'deno', 'import_map.json'), os.path.join(HERE, 'ct_analisi_test.ts')], capture_output=True, text=True, timeout=600)
    ok = t.returncode == 0 and ' 0 falliti' in t.stdout
    print(f"{'OK  ' if ok else 'KO  '} ct_analisi_test.ts")
    if not ok: bad.append('ct_analisi_test.ts'); print(t.stdout[-3000:] + t.stderr[-2000:])
for s in SUITES:
    t0 = time.time()
    r = subprocess.run([sys.executable, os.path.join(HERE, s)], capture_output=True, text=True, timeout=900)
    out = r.stdout + r.stderr
    fails = [l for l in out.splitlines() if l.startswith('FAIL')]
    m = re.findall(r"FAILS:? (\d+)", out)
    errors = re.findall(r"^errors? \[(.+)\]$", out, re.M) + re.findall(r"^ERRORS:\n(.+)", out, re.M)
    ok = r.returncode == 0 and m and m[-1] == '0' and not [e for e in errors if e.strip()]
    print(f"{'OK  ' if ok else 'KO  '} {s}  ({time.time()-t0:.0f}s, {out.count(chr(10)+'ok  :')+out.startswith('ok  :')} controlli)")
    if not ok:
        bad.append(s); print('\n'.join(fails[:30]) or out[-3000:])
sys.exit(1 if bad else 0)
