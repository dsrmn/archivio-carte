import os, json
from playwright.sync_api import sync_playwright
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
# Selezionare carte non sposta la pagina; ricerca giapponese dal modulo
fails=[]; errs=[]; down=[False]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
def handle(r):
    u=r.request.url
    if u.startswith('file:'): return r.continue_()
    if 'yugipedia.com/api' in u and not down[0]:
        b={'query':{'search':[{'title':'Bora'}]}} if 'srsearch' in u else {'query':{'pages':{'1':{'title':'Bora','revisions':[{'slots':{'main':{'*':'{{CardTable2\n| jp_sets = \nDP11-JP002; Crow; Rare\n| kr_sets = \n}}'}}}]}}}}
        return r.fulfill(status=200,content_type='application/json',headers={'Access-Control-Allow-Origin':'*'},body=json.dumps(b))
    r.abort()
with sync_playwright() as p:
    b=p.chromium.launch()
    for tag,vp in (('pc',{'width':1280,'height':850}),('tel',{'width':390,'height':844})):
        c=b.new_context(viewport=vp,is_mobile=tag=='tel',has_touch=tag=='tel'); c.route('**/*',handle); g=c.new_page(); g.set_default_timeout(8000); g.on('pageerror',lambda e:errs.append(str(e))); g.goto(APP); ev=g.evaluate
        ev("(()=>{db.cards=[];for(let i=0;i<500;i++)db.cards.push(normCard({id:'k'+i,game:'ygo',name:'Carta '+(i>>1)+(i%3?'':' con un nome lungo che va a capo'),set:'Set',rarity:'Rare',lang:i%2?'IT':'EN',qty:1,sell:i%4?null:2,added:i+1}));save();go('arch')})()")
        for grp in ('true','false'):
            for mode in ('grid','mini','list','table'):
                ev(f"ui.group={grp};ui.mode='{mode}';ui.limit=60;ui.selMode=true;ui.sel.clear();rerenderArch();scrollTo(0,0)")
                for _ in range(4): ev("scrollBy(0,900)"); g.wait_for_timeout(90)
                g.wait_for_timeout(200)
                js="(()=>{const e=[...document.querySelectorAll('#results .rbox>[data-act]')].find(x=>{const r=x.getBoundingClientRect();return r.top>150&&r.bottom<innerHeight-190})||[...document.querySelectorAll('#results .rbox>[data-act]')].find(x=>x.getBoundingClientRect().top>150);window.E=e;return [scrollY,e.getBoundingClientRect().top]})()"
                y0=ev(js); ev("E.click()"); g.wait_for_timeout(200); y1=ev("[scrollY,E.isConnected?E.getBoundingClientRect().top:null]"); n=ev("ui.sel.size")
                check(y0[0]>300 and y0==y1 and n>0 and ev("E.classList.contains('sel')") and f'{n} selezionate' in g.inner_text('.selbar') and ev("!$('.selbar [data-act=bpOpen]').disabled"), f'{tag} {mode} gruppi={grp}: la pagina resta ferma {y0} {y1}')
                ev("E.click()"); check(ev("ui.sel.size")==0 and ev("!E.classList.contains('sel')&&$('.selbar [data-act=bpOpen]').disabled"), f'{tag} {mode}: deselezione')
        y=ev("scrollY"); ev("$('[data-act=selAll]').click()"); g.wait_for_timeout(150); check(ev("ui.sel.size")==500 and ev("scrollY")==y and ev("[...document.querySelectorAll('.rbox>[data-act]')].every(e=>e.classList.contains('sel'))"), f'{tag}: seleziona tutte')
        ev("ui.selMode=false;ui.sel.clear();go('home');sbSession={access_token:'x'};searchCatalog=async()=>rankResults([{name:'Bora',set:'Crimson',setCode:'',code:'1',rarity:'Rare EN',extra:'',img:'',thumb:'',src:'CardTrader'}],'bora');formCard(null,{game:'ygo'})")
        g.fill('#f_name','bora'); g.click('#f_sbtn'); g.wait_for_selector('.res'); check('DP11' not in g.inner_text('#f_results') and g.is_visible('[data-act=fJp]'), f'{tag}: pulsante stampe giapponesi')
        g.select_option('#f_lang','JP'); g.wait_for_selector('.res:has-text("DP11-JP002")'); check(True, f'{tag}: passando a JP la ricerca riparte')
        g.select_option('#f_lang','EN'); g.click('#f_sbtn'); g.wait_for_selector('[data-act=fJp]'); g.click('[data-act=fJp]'); g.wait_for_selector('.res:has-text("DP11-JP002")'); check(g.input_value('#f_lang')=='JP', f'{tag}: pulsante imposta JP')
        down[0]=True; ev("JP_CACHE.clear()"); g.click('#f_sbtn'); g.wait_for_selector('#f_results [data-act=fSearch]'); check('non hanno risposto' in g.inner_text('#f_results'), f'{tag}: avviso se non risponde'); down[0]=False
        g.click('#f_results [data-act=fSearch]'); g.wait_for_selector('.res:has-text("DP11-JP002")'); check(True, f'{tag}: riprova'); c.close()
    b.close()
print('errors',errs); print('FAILS',len(fails),fails)
