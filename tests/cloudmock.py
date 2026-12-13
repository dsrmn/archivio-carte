import json
from urllib.parse import urlparse, parse_qs
# finto Supabase: auth + tabella archivio con controllo di versione (condiviso tra "dispositivi")
def b64(d):
    import base64; return base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip('=')
TOKEN = 'h.' + b64({'sub': 'user-1', 'email': 'x@y.it'}) + '.s'
class Cloud:
    def __init__(self): self.row = None; self.patches = 0; self.fail = False
    def handle(self, r):
        u = r.request.url; m = r.request.method
        if '/auth/v1/token' in u:
            body = r.request.post_data or ''
            if 'wrong' in body: return r.fulfill(status=400, content_type='application/json', body='{"error":"invalid_grant","error_description":"Invalid login credentials"}')
            return r.fulfill(status=200, content_type='application/json', body=json.dumps({"access_token": TOKEN, "refresh_token": "RT", "expires_in": 3600, "user": {"email": "x@y.it"}}))
        if '/rest/v1/archivio' not in u: return None
        if self.fail: return r.fulfill(status=503, content_type='application/json', body='{"message":"down"}')
        assert r.request.headers.get('authorization') == 'Bearer ' + TOKEN
        q = parse_qs(urlparse(u).query); sel = q.get('select', ['*'])[0]
        def out(row): return {k: row[k] for k in sel.split(',')} if sel != '*' else row
        if m == 'GET':
            return r.fulfill(status=200, content_type='application/json', body=json.dumps([out(self.row)] if self.row else []))
        if m == 'POST':
            if self.row: return r.fulfill(status=409, content_type='application/json', body='{"message":"duplicate"}')
            self.row = json.loads(r.request.post_data); return r.fulfill(status=201, content_type='application/json', body=json.dumps([out(self.row)]))
        if m == 'PATCH':
            v = int(q['version'][0][3:])
            if not self.row or self.row['version'] != v: return r.fulfill(status=200, content_type='application/json', body='[]')
            self.row.update(json.loads(r.request.post_data)); self.patches += 1
            return r.fulfill(status=200, content_type='application/json', body=json.dumps([out(self.row)]))
        return r.fulfill(status=405, body='')
