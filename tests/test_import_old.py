import os, sys, json, random, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
from playwright.sync_api import sync_playwright
# Vecchio archivio INVENTATO (stessa struttura delle tabelle Supabase cards/copies/orders/lots), per non mettere dati veri nel repository.
random.seed(7)
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
cards=[{'id':f'k{i}','game':['Yu-Gi-Oh!','Pokémon','One Piece'][i%3],'expansion':f'Set {i%9}','name':f'Carta {i}','rarity':['Common','Rare','Ultra Rare'][i%3],'image_url':f'https://example.org/{i}.jpg','cm_id':1000+i} for i in range(120)]
lots=[{'id':'L1','description':'Lotto prova','buy_date':'2026-11-02','total_price':'80.00'},{'id':'L2','description':'Lotto vuoto','buy_date':'2026-11-05','total_price':'6.00'}]
orders=[{'id':f'o{i}','sell_date':f'2026-11-{10+i:02d}','platform':['Cardmarket','IRL','Vinted'][i%3],'buyer':None,'shipping_charged':'1.20' if i%3==0 else '0.00','shipping_cost':'1.10' if i%3==0 else '0.00','fee':'0.30' if i%3==0 else '0.00','notes':None} for i in range(10)]
orders.append({'id':'oEmpty','sell_date':'2026-11-30','platform':'Cardmarket','buyer':None,'shipping_charged':'0','shipping_cost':'0','fee':'0.50','notes':None})
copies=[]; n=0
for i in range(300):
    k=random.choice(cards); q=random.choice([1,1,1,2,3,4]); lot='L1' if i%10==0 else None
    st='venduto' if i%4==0 else 'disponibile'; o=orders[i%10]['id'] if st=='venduto' and i%8==0 else None
    copies.append({'id':f'c{i}','card_id':k['id'],'lot_id':lot,'qty':q,'condition':random.choice(['NM','EX','GD']),'edition':random.choice([None,'1st Edition','Unlimited']),
      'language':random.choice(['EN','EN-US','IT','JP','XX']),'buy_date':'2026-11-01','buy_price':None if lot else f'{random.randint(10,900)/100:.2f}','status':st,
      'sell_date':'2026-11-20' if st=='venduto' else None,'sell_price':f'{q*random.randint(50,2000)/100:.2f}' if st=='venduto' else None,'platform':'IRL' if st=='venduto' and not o else None,
      'notes':None,'order_id':o,'ask_price':'3.50' if i%37==0 else None,'location':'Album A' if i%53==0 else None,'listed_on':'cardtrader' if i%41==0 and st=='disponibile' else None,'created_at':'2026-11-01T10:00:00Z'})
copies.append({**copies[1],'id':'orph','card_id':'nope'})
raw={'format':'dsr-archive-old-raw','tables':{'cards':cards,'copies':copies,'lots':lots,'orders':orders,'expenses':[{'id':'e1','date':'2026-11-03','amount':'12.00','category':'Album e raccoglitori','description':None}],'card_proposals':[],'wants':[]}}
f=tempfile.NamedTemporaryFile('w',suffix='.json',delete=False); json.dump(raw,f); f.close()
known=[c for c in copies if c['card_id']!='nope']
exp_avail=sum(c['qty'] for c in known if c['status']=='disponibile'); exp_sold=sum(c['qty'] for c in known if c['status']=='venduto')
exp_rev=round(sum(float(c['sell_price']) for c in known if c['status']=='venduto'),2)
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(); pg.set_default_timeout(15000)
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.route('**/*', lambda r: r.continue_() if r.request.url.startswith('file:') else r.abort())
    pg.goto(APP); pg.click('#tabs button[data-v=data]')
    with pg.expect_file_chooser() as fc: pg.click('[data-act=imp][data-m=replace]')
    fc.value.set_files(f.name)
    pg.wait_for_selector('[data-act=oldApply]')
    check('tutto torna' in pg.inner_text('.mwrap'), 'reconciliation ok')
    check('1 riga di copie' in pg.inner_text('.mwrap'), 'orphan reported')
    pg.click('[data-act=oldApply][data-m=replace]'); pg.wait_for_timeout(300)
    ev=pg.evaluate
    check(ev("db.cards.filter(placeable).reduce((t,c)=>t+c.qty,0)")==exp_avail, f'available {exp_avail}')
    check(ev("db.sales.reduce((t,x)=>t+x.qty,0)")==exp_sold, f'sold {exp_sold}')
    check(abs(ev("db.sales.reduce((t,x)=>t+x.unit*x.qty,0)")-exp_rev)<0.05, f'revenue {exp_rev}')
    check(ev("db.lots.length")==2 and ev("db.cards.some(c=>c.lot==='L1')"), 'lots linked')
    used={c['order_id'] for c in known if c['status']=='venduto' and c['order_id']}
    exp_n=1+sum(1 for o in orders if o['id'] not in used and (float(o['fee']) or float(o['shipping_charged']) or float(o['shipping_cost'])))
    check(ev("db.expenses.length")==exp_n, f'expense + orders without cards as expenses ({exp_n})')
    check(ev("db.cards.some(c=>c.lang==='EN-US')") and ev("db.cards.some(c=>/Lingua originale: XX/.test(c.notes))"), 'languages mapped')
    check(ev("db.cards.some(c=>c.status==='sale' && c.plat==='CardTrader')"), 'listed copies kept as for sale')
    check(ev("db.sales.some(x=>x.platform==='Di persona')"), 'IRL -> Di persona')
    check(ev("aggregate('','').missing")==0, 'no missing cost except lots')
    used_o={c['order_id'] for c in known if c['status']=='venduto' and c['order_id']}
    check(ev("db.orders.length")==len(used_o) and ev("db.sales.filter(x=>x.order).length")==sum(1 for c in known if c['status']=='venduto' and c['order_id']), 'orders imported and linked to sales')
    print('errors', errs); print('FAILS', len(fails), fails)
    b.close()
os.unlink(f.name)
