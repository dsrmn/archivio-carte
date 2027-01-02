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
# 5) dati di Cardmarket in un formato inatteso per un gioco: quel gioco tiene il file di ieri, gli altri si aggiornano
def weird_get(bad_gid, singles_value):
    base = fake_get(set())
    def get(url):
        gid = int(url.rsplit('_', 1)[1].split('.')[0])
        if gid == bad_gid and 'products_singles' in url: return singles_value
        return base(url)
    return get
def run_with(out, getter):
    m = load(out); m.get = getter
    try: m.main(); return 0
    except SystemExit as e: return e.code if isinstance(e.code, int) else 1
d3 = tempfile.mkdtemp()
check(run(d3, set()) == 0, 'giro normale prima dei dati strani')
old3 = open(os.path.join(d3, 'cm_3.json')).read()
for bad in ([1, 2, 3], {'products': 'rotto'}, {'products': []}):
    code = run_with(d3, weird_get(3, bad))
    check(code == 3, f'catalogo Yu-Gi-Oh! strano ({str(bad)[:30]}): uscita 3 (era {code})')
    check(open(os.path.join(d3, 'cm_3.json')).read() == old3, f'catalogo Yu-Gi-Oh! strano ({str(bad)[:30]}): file di ieri tenuto')
    check(not any(f.endswith('.tmp') for f in os.listdir(d3)), 'nessun file a metà da pubblicare')
s = json.load(open(os.path.join(d3, 'index.json')))['summary']
check(s['Yu-Gi-Oh!'].get('tenuto_file_precedente') is True and 'tenuto_file_precedente' not in s['Pokémon'], 'riepilogo: solo Yu-Gi-Oh! dal giro precedente')
# 6) un singolo prodotto senza numero o nome viene saltato, il resto del gioco si pubblica
code = run_with(d3, weird_get(3, {'products': [None, {'name': 'senza numero'}, {'idProduct': 7}, {'idProduct': 30, 'name': 'Carta buona', 'idExpansion': 1}]}))
doc = json.load(open(os.path.join(d3, 'cm_3.json')))
check(code == 0 and [r[0] for r in doc['p']] == [30], f'prodotti rotti saltati, quello buono pubblicato (uscita {code}, {[r[0] for r in doc["p"]]})')
# 7) YGOPRODeck e database Pokémon in un formato inatteso: niente rarità, ma nessun errore
spec = importlib.util.spec_from_file_location('cmp2', os.path.join(HERE, '..', 'scripts', 'cardmarket_prezzi.py'))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
m.get = lambda url: {'data': [None, {'id': 1}, {'name': 'Dark Magician', 'card_images': [{}], 'card_sets': [None, {'set_name': 'LOB', 'set_rarity': 'Ultra Rare', 'set_code': 'LOB-005'}]}]}
r = m.ygo_sets()
check(list(r) == ['dark magician'] and r['dark magician'] == {'lob': [('Ultra Rare', 'LOB-005')]}, f'YGOPRODeck: voci rotte saltate ({r})')
m.get = lambda url: {'data': 'rotto'}
check(m.ygo_sets() == {}, 'YGOPRODeck con "data" non elenco: nessuna rarità, nessun errore')
m.get = lambda url: ['rotto']
check(m.ygo_sets() == {}, 'YGOPRODeck con risposta non oggetto: nessuna rarità, nessun errore')
import io, zipfile
buf = io.BytesIO()
with zipfile.ZipFile(buf, 'w') as z:
    z.writestr('x/sets/en.json', json.dumps([{'id': 'base1', 'name': 'Base', 'ptcgoCode': 'BS'}, 'rotto']))
    z.writestr('x/cards/en/base1.json', json.dumps([{'name': 'Pikachu', 'number': 58, 'rarity': 'Common'}, {'number': '1'}, None]))
    z.writestr('x/cards/en/rotto.json', json.dumps({'non': 'un elenco'}))
class R:
    def __init__(self, b): self.b = b
    def read(self): return self.b
m.urllib.request.urlopen = lambda req, timeout=0: R(buf.getvalue())
r = m.pkm_sets()
check(r == {('base', 'pikachu'): [('58', 'Common', 'BS 58', 'base1/58')]}, f'database Pokémon con un file non elenco: saltato solo quello ({r})')
buf2 = io.BytesIO()
with zipfile.ZipFile(buf2, 'w') as z:
    z.writestr('x/sets/en.json', json.dumps([{'id': 'base1', 'name': 'Base', 'ptcgoCode': 'BS'}, 'rotto']))
    z.writestr('x/cards/en/base1.json', json.dumps([{'name': 'Pikachu', 'number': 58, 'rarity': 'Common'}, {'number': '1'}, None]))
m.urllib.request.urlopen = lambda req, timeout=0: R(buf2.getvalue())
r = m.pkm_sets()
check(r == {('base', 'pikachu'): [('58', 'Common', 'BS 58', 'base1/58')]}, f'database Pokémon: carte senza nome saltate, numero come testo ({r})')
print('errors', errs); print('FAILS', len(fails) + len(errs), fails)
