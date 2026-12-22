import os, json
from urllib.parse import urlparse, parse_qs, unquote
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
from playwright.sync_api import sync_playwright
fails=[]; errs=[]; hits=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
WIKI = "{{CardTable2\n| ja_name = x\n| en_sets =\nRGBT-EN012; Raging Battle; Common\n| jp_sets =\nRGBT-JP012; Raging Battle; Rare\nSPTR-JP038; Booster SP: Tribe Force; Common, Normal Parallel Rare\n| kr_sets =\nRGBT-KR012; Raging Battle; Rare\n}}"
def handle(r):
    u = r.request.url; J = lambda d, s=200: r.fulfill(status=s, content_type='application/json', headers={'Access-Control-Allow-Origin': '*'}, body=json.dumps(d))
    if u.startswith('file:'): return r.continue_()
    hits.append(u)
    if 'yugipedia.com' in u:
        q = parse_qs(urlparse(u).query)
        if q.get('list') == ['search']: return J({'query': {'search': [{'title': 'Blackwing - Kalut the Moon Shadow (anime)'}, {'title': 'Blackwing - Kalut the Moon Shadow'}, {'title': 'Kalut'}]}})
        return J({'query': {'pages': {'1': {'title': 'Kalut', 'revisions': [{'slots': {'main': {'*': '{{Archetype}}'}}}]}, '2': {'title': 'Blackwing - Kalut the Moon Shadow', 'revisions': [{'slots': {'main': {'*': WIKI}}}]}}}})
    if 'pokeapi.co' in u:
        if u.endswith('/charizard'): return J({'id': 6, 'names': [{'language': {'name': 'ja'}, 'name': 'リザードン'}, {'language': {'name': 'en'}, 'name': 'Charizard'}]})
        return J({}, 404)
    if 'api.tcgdex.net/v2/ja/sets' in u: return J([{'id': 'SV2a', 'name': 'ポケモンカード151', 'cardCount': {'official': 165}}])
    if 'api.tcgdex.net/v2/ja/cards/SV2a-006' in u: return J({'id': 'SV2a-006', 'rarity': 'Double rare'})
    if 'api.tcgdex.net/v2/ja/cards' in u:
        return J([{'id': 'SV2a-006', 'localId': '006', 'name': 'リザードンex', 'image': 'https://assets.tcgdex.net/ja/SV/SV2a/006'}, {'id': 'SV2a-185', 'localId': '185', 'name': 'リザードン'}, {'id': 'SV2a-201', 'localId': '201', 'name': 'マチスのリザードン'}])
    return r.abort()
with sync_playwright() as p:
    b=p.chromium.launch()
    for tag, vp in [('desktop', {'width':1280,'height':900}), ('phone', {'width':390,'height':844})]:
        ctx=b.new_context(viewport=vp); pg=ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.route('**/*', handle); pg.goto(APP); pg.wait_for_timeout(400); ev=pg.evaluate
        # Yu-Gi-Oh!, not logged in, Japanese
        ev("formCard()"); pg.wait_for_timeout(150)
        pg.click('#f_games [data-val=ygo]'); pg.fill('#f_name', 'Kalut'); pg.select_option('#f_lang', 'JP')
        pg.click('#f_sbtn'); pg.wait_for_selector('#f_results .res', timeout=5000)
        res = pg.query_selector_all('#f_results .res'); t = pg.inner_text('#f_results')
        check(len(res) == 3, f'{tag}: 3 Japanese prints found ({len(res)})')
        check('Booster SP: Tribe Force' in t and 'Normal Parallel Rare' in t and 'Yugipedia' in t, f'{tag}: set and rarity shown')
        check('RGBT-EN012' not in t and 'KR012' not in t, f'{tag}: only Japanese prints')
        pg.click('#f_results .res >> nth=2'); pg.wait_for_timeout(150)
        check(pg.input_value('#f_set') == 'Booster SP: Tribe Force' and pg.input_value('#f_code') == 'SPTR-JP038' and pg.input_value('#f_rarity') == 'Normal Parallel Rare' and pg.input_value('#f_name') == 'Blackwing - Kalut the Moon Shadow', f'{tag}: fields filled from pick')
        check(pg.input_value('#f_lang') == 'JP', f'{tag}: language stays JP')
        # not Japanese: no Yugipedia, hint shown
        pg.select_option('#f_lang', 'EN'); n0 = len(hits); pg.click('#f_sbtn'); pg.wait_for_timeout(400)
        check(not any('yugipedia' in h for h in hits[n0:]), f'{tag}: other languages do not ask Yugipedia')
        check('accedere' in pg.inner_text('#f_results'), f'{tag}: CardTrader still needs login for other languages')
        ev("while(modals.length) closeModal()")
        # Pokémon in Japanese
        ev("formCard()"); pg.wait_for_timeout(150)
        pg.click('#f_games [data-val=pkm]'); pg.fill('#f_name', 'Charizard'); pg.select_option('#f_lang', 'JP')
        pg.click('#f_sbtn'); pg.wait_for_selector('#f_results .res', timeout=5000)
        t = pg.inner_text('#f_results')
        check('Charizard ex' in t and 'ポケモンカード151 (SV2a)' in t and '006/165' in t, f'{tag}: Pokémon JP print with English name and set')
        check('マチスのリザードン' in t, f'{tag}: special names kept in Japanese')
        pg.click('#f_results .res >> nth=0'); pg.wait_for_timeout(400)
        check(pg.input_value('#f_name') == 'Charizard ex' and pg.input_value('#f_code') == '006/165', f'{tag}: Pokémon fields filled')
        check(pg.input_value('#f_rarity') == 'Double rare', f'{tag}: rarity fetched after pick')
        check(pg.input_value('#f_img').endswith('/SV2a/006/high.webp'), f'{tag}: image from TCGdex')
        pg.fill('#f_name', 'Charizard ex'); pg.click('#f_sbtn'); pg.wait_for_selector('#f_results .res', timeout=5000)
        check(len(pg.query_selector_all('#f_results .res')) == 1, f'{tag}: "ex" narrows the results')
        ev("while(modals.length) closeModal()")
        ctx.close()
    b.close()
print('errors', errs); print('FAILS', len(fails), fails)
