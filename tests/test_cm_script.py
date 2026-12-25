"""scripts/cardmarket_prezzi.py senza internet: se un gioco non si scarica si tiene il file del giro
precedente (invece di cancellarlo dal ramo cm-data) e il codice di uscita lo segnala."""
import os, sys, json, tempfile, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__))
fails = []; errs = []
def check(c, m): print(('ok  : ' if c else 'FAIL: ') + m); c or fails.append(m)

def load(out):
    spec = importlib.util.spec_from_file_location('cmp', os.path.join(HERE, '..', 'scripts', 'cardmarket_prezzi.py'))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); m.OUT = out
    m.ygo_sets = lambda: {}; m.pkm_sets = lambda: {}
    return m

def fake_get(broken):
    def get(url):
        gid = int(url.rsplit('_', 1)[1].split('.')[0])
        if gid in broken: raise OSError('timeout finto')
        if 'singles' in url: return {'products': [{'idProduct': gid * 10, 'name': 'Carta %d' % gid, 'idExpansion': 1}]}
        if 'priceGuide' in url: return {'createdAt': '2026-12-26', 'priceGuides': [{'idProduct': gid * 10, 'trend': 1.5}]}
        return {'products': [{'idProduct': 1, 'name': 'Prova Booster Box', 'idExpansion': 1}]}
    return get

def run(out, broken):
    m = load(out); m.get = fake_get(broken)
    try: m.main(); return 0
    except SystemExit as e: return e.code if isinstance(e.code, int) else 1

# 1) tutto scaricato
d = tempfile.mkdtemp()
check(run(d, set()) == 0, 'tutti i giochi scaricati: uscita 0')
check(all(os.path.exists(os.path.join(d, f'cm_{g}.json')) for g in (3, 6, 18)), 'tre file scritti')
old6 = open(os.path.join(d, 'cm_6.json')).read()
# 2) Pokémon non si scarica: il file di ieri resta, gli altri si aggiornano
os.remove(os.path.join(d, 'cm_3.json'))
code = run(d, {6})
check(code == 3, f'un gioco non scaricato: uscita 3 (era {code})')
check(open(os.path.join(d, 'cm_6.json')).read() == old6, 'file Pokémon del giro precedente tenuto')
check(os.path.exists(os.path.join(d, 'cm_3.json')), 'Yu-Gi-Oh! riscritto')
s = json.load(open(os.path.join(d, 'index.json')))['summary']
check(s.get('Pokémon', {}).get('tenuto_file_precedente') is True and s['Pokémon'].get('prodotti') == 1, 'riepilogo: Pokémon segnato come file precedente, numeri di ieri')
check('tenuto_file_precedente' not in s.get('Yu-Gi-Oh!', {}), 'riepilogo: Yu-Gi-Oh! nuovo')
# 3) nessun gioco scaricato: uscita diversa da 0 e 3, index.json non toccato
before = open(os.path.join(d, 'index.json')).read()
code = run(d, {3, 6, 18})
check(code not in (0, 3), f'nessun gioco scaricato: niente da pubblicare (uscita {code})')
check(open(os.path.join(d, 'index.json')).read() == before, 'index.json non toccato')
# 4) primo giro senza file precedenti e un gioco rotto: nessun riepilogo inventato
d2 = tempfile.mkdtemp()
check(run(d2, {18}) == 3 and 'One Piece' not in json.load(open(os.path.join(d2, 'index.json')))['summary'], 'senza file precedente: One Piece assente, uscita 3')
print('errors', errs); print('FAILS', len(fails) + len(errs), fails)
