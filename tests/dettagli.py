"""Apre in partenza i riquadri "Altri dettagli": i test che compilano campi meno usati li trovano già visibili.
Basta importarlo. Il comportamento di partenza (riquadri chiusi) è provato in test_facile.py."""
from playwright.sync_api import Browser
# senza toccare la memoria del browser: scriverci prima che la pagina sia pronta, in Chromium, a volte la fa sembrare vuota
APRI = """document.addEventListener('DOMContentLoaded', () => { if(typeof PREF === 'undefined') return;
  Object.assign(PREF.more, {sell:1, form:1, mc:1, todo:1, tables:1}); document.querySelectorAll('details.dmore').forEach(d => { if(PREF.more[d.dataset.more]) d.open = true; }); });"""
_ctx, _page = Browser.new_context, Browser.new_page
def _new_context(self, *a, **k):
    c = _ctx(self, *a, **k); c.add_init_script(APRI); return c
def _new_page(self, *a, **k):
    p = _page(self, *a, **k); p.add_init_script(APRI); return p
Browser.new_context, Browser.new_page = _new_context, _new_page
