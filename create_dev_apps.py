#!/usr/bin/env python2.7
# -*- coding: utf-8 -*-
from __future__ import print_function
import csv, sys, os, re, unicodedata, json, ssl, base64, getpass, datetime, argparse
from urllib2 import Request, urlopen
from urllib2 import HTTPError, URLError
from urllib import quote
from urlparse import urlsplit

# ==========================================
# APIGEE KONFIGURACIO
# ==========================================
url = 'https://apigwms.example.hu:8443'
org = 'prod-external'
dev = 'developer@example.hu'
user = 'admin@example.hu'

FIELDS = ['név','x-accounting-code','euv-kód','Bankszámlaszám','agreement','nemzetközi','Extrás','Core API-key:','Core API-secret','Sandbox API key','Sandbox API-secret','Kiosztott Ügyfél','Kiosztás Dátuma']
# A Productok pontos belso neve (kis- es nagybetuerzekeny).
PRODUCTS = ['mplapi','Nyomkovetes']

def stop(message):
    print('[HIBA]', message, file=sys.stderr); sys.exit(1)

def ask(prompt):
    tty_out.write(prompt); tty_out.flush()
    return tty.readline().strip()

def enc(s): return quote(s, safe='')

def app_name(name, code, env):
    ascii_name = unicodedata.normalize('NFKD', name.decode('utf-8')).encode('ascii','ignore')
    stem = re.sub(r'[^A-Za-z0-9]+','_',ascii_name).strip('_').upper()
    if not stem: raise ValueError('Üres normalizált cégnév')
    return '{}_{}_{}'.format(stem,code,env)

os.umask(0o077)
if not hasattr(ssl, 'create_default_context'):
    stop('Python 2.7.9 vagy ujabb szukseges a TLS ellenorzeshez.')
parser = argparse.ArgumentParser(description='Apigee Developer Apps letrehozasa')
parser.add_argument('csv_file', help='Bemeneti CSV fajl')
parser.add_argument('--env-only', choices=['sandbox', 'prod'], help='Csak a megadott environment; alapertelmezes: mindketto')
parser.add_argument('--email', '--developer-email', dest='developer_email', default=dev, help='Developer tulajdonos e-mail; alapertelmezes: konfiguralt dev')
args = parser.parse_args()
dev = args.developer_email.strip()
if not re.match(r'^[^@\s]+@[^@\s]+$', dev): stop('Hibas Developer e-mail')
envs = (args.env_only,) if args.env_only else ('sandbox', 'prod')
selected_fields = [k for env in envs for k in (FIELDS[7:9] if env == 'prod' else FIELDS[9:11])]
try:
    with open(args.csv_file, 'rb') as f:
        if f.read(3) != '\xef\xbb\xbf': f.seek(0)
        reader = csv.DictReader(f, delimiter=';')
        if not reader.fieldnames or reader.fieldnames[:7] != FIELDS[:7]: stop('Hibás CSV fejléc; az első hét oszlop neve és sorrendje kötött.')
        if len(set(reader.fieldnames)) != len(reader.fieldnames): stop('Duplikált fejléc')
        rows = []
        seen = set()
        for row in reader:
            if None in row or any(row.get(k) is None for k in FIELDS[:7]): stop('Hibás CSV sor: {}'.format(reader.line_num))
            name, code = row[FIELDS[0]].strip(), row[FIELDS[1]].strip()
            if not name or not re.match(r'^[0-9]+$', code): stop('Hibás név vagy vevőkód: {}'.format(reader.line_num))
            if code in seen: stop('Duplikált vevőkód: {}'.format(code))
            seen.add(code)
            if any(row.get(k) for k in selected_fields): stop('Már kitöltött kulcsmező: {}; nem írjuk felül.'.format(reader.line_num))
            rows.append({k: row.get(k) or '' for k in FIELDS})
except (IOError, OSError, UnicodeError, csv.Error) as e: stop(str(e))
if not rows: stop('Üres CSV')
try: tty = open('/dev/tty','r'); tty_out = open('/dev/tty','w')
except (IOError, OSError): stop('Interaktív terminál szükséges.')
url = url.rstrip('/')
parts = urlsplit(url)
if parts.scheme != 'https' or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment or parts.path: stop('Érvénytelen HTTPS Management URL')
if not all((org,dev,user)) or ':' in user: stop('Hiányzó vagy hibás beállítás')
print('Management URL:', url)
print('Organization:', org)
print('Developer:', dev)
print('User:', user)
print('Environment:', ', '.join(envs))
password = getpass.getpass('Apigee password: ')
if not password: stop('Üres jelszó')
auth = 'Basic '+base64.b64encode('{}:{}'.format(user,password)); del password
from urllib2 import build_opener, HTTPSHandler, HTTPRedirectHandler
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
opener = build_opener(HTTPSHandler(context=ssl.create_default_context()), NoRedirect())
base = url+'/v1/organizations/'+enc(org)
apps = base+'/developers/'+enc(dev)+'/apps'

def api(method, endpoint, body=None):
    req = Request(endpoint, data=None if body is None else json.dumps(body).encode(), headers={'Authorization':auth,'Content-Type':'application/json','Accept':'application/json'})
    req.get_method = lambda: method
    try:
        response = opener.open(req, timeout=60)
        try:
            raw=response.read(); return response.getcode(), json.loads(raw) if raw else {}
        finally: response.close()
    except HTTPError as e: return e.code, {}
    except (IOError, OSError, ValueError, URLError) as e: raise RuntimeError('Kapcsolati vagy válaszhiba; POST esetén a létrehozás állapota bizonytalan.')

try:
    status,_=api('GET',base+'/developers/'+enc(dev))
    if status != 200: stop('Developer ellenőrzés: HTTP {}'.format(status))
    for p in PRODUCTS:
        status, data = api('GET',base+'/apiproducts/'+enc(p))
        if status != 200: stop('Product {}: HTTP {}'.format(p,status))
        print('[PRODUCT] {}: environments={}; approvalType={}'.format(p,data.get('environments', []),data.get('approvalType', '?')))
    plan=[]
    for row in rows:
        for env in envs:
            name=app_name(row['név'],row['x-accounting-code'],env)
            status,_=api('GET',apps+'/'+enc(name))
            if status not in (200,404): stop('{}: HTTP {}'.format(name,status))
            plan.append((row,env,name,status))
            print('[{}] {}'.format('LÉTEZIK' if status == 200 else 'ÚJ',name))
except RuntimeError as e: stop(str(e))
print('Ügyfelek: {}; új appok: {}'.format(len(rows),sum((p[3] == 404 for p in plan))))
if ask('A teljes lista letrehozasa ({})? Ird be: IGEN: '.format(', '.join(envs))) != 'IGEN':
    print('[MEGSZAKITVA]')
    sys.exit(0)
output='ugyfelek-eredmeny-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.csv'
try:
    out=os.fdopen(os.open(output, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600),'wb')
    out.write('\xef\xbb\xbf')
except (IOError, OSError) as e: stop(str(e))
counts={'ok':0,'skip':0,'error':0}
with out:
    writer=csv.DictWriter(out,fieldnames=FIELDS,delimiter=';'); writer.writeheader(); out.flush(); os.fsync(out.fileno())
    for i,(row,env,name,previous) in enumerate(plan):
        try:
            status,_=api('GET',apps+'/'+enc(name))
            if status==200:
                print('[KIHAGYVA]',name); counts['skip']+=1
            elif status!=404 or previous==200:
                print('[HIBA] Megváltozott állapot vagy HTTP',status,name); counts['error']+=1
            else:
                attrs = [
                    ('DisplayName', "{} ({}) '{}' environment".format(row['név'].strip(), row['x-accounting-code'].strip(), env)),
                    ('CompanySapCode', row['x-accounting-code'].strip()),
                    ('environment', env),
                    ('quota_enabled', 'true'),
                    ('quota_timeunit', 'day'),
                    ('quota_interval', '1'),
                    ('quota_limit', '500'),
                ]
                payload = {'name': name, 'apiProducts': PRODUCTS, 'keyExpiresIn': -1,
                           'attributes': [{'name': k, 'value': v} for k, v in attrs]}
                status,data=api('POST',apps,payload)
                if status not in (200,201): raise RuntimeError('Létrehozás HTTP {}'.format(status))
                credentials=data.get('credentials',[])
                if len(credentials)!=1 or not credentials[0].get('consumerKey') or not credentials[0].get('consumerSecret'):
                    status,data=api('GET',apps+'/'+enc(name)); credentials=data.get('credentials',[]) if status==200 else []
                if len(credentials)!=1: raise RuntimeError('Nem pontosan egy credential; ellenőrizd az appot.')
                c=credentials[0]
                if not c.get('consumerKey') or not c.get('consumerSecret'): raise RuntimeError('Hiányos credential; ellenőrizd az appot.')
                k,s=FIELDS[7:9] if env=='prod' else FIELDS[9:11]
                row[k],row[s]=c['consumerKey'].encode('utf-8'),c['consumerSecret'].encode('utf-8')
                # Az Apigee credential issuedAt erteke epoch milliszekundum.
                # Ha hianyzik, a sikeres letrehozas helyi datumat hasznaljuk.
                try:
                    issued = datetime.datetime.fromtimestamp(float(c['issuedAt']) / 1000.0)
                    if float(c['issuedAt']) <= 0: raise ValueError('invalid issuedAt')
                except (KeyError, TypeError, ValueError, OverflowError, OSError):
                    issued = datetime.datetime.now()
                    print('[FIGYELEM] issuedAt hianyzik vagy ervenytelen; helyi datum:', name)
                row[FIELDS[12]] = issued.strftime('%Y.%m.%d.')
                approved={p.get('apiproduct') for p in c.get('apiProducts',[]) if p.get('status')=='approved'}
                if c.get('status')!='approved' or not set(PRODUCTS)<=approved or data.get('status')!='approved':
                    raise RuntimeError('App létrejött, kulcs mentve, de a teljes jóváhagyás nem igazolt.')
                print('[OK]',name); counts['ok']+=1
        except RuntimeError as e:
            print('[HIBA]',name,str(e)); counts['error']+=1
        finally:
            if env == envs[-1]:
                writer.writerow(row); out.flush(); os.fsync(out.fileno())
print('Sikeres:',counts['ok'],'Kihagyva:',counts['skip'],'Hibás:',counts['error'])
print('Bizalmas eredményfájl (0600):',output)
sys.exit(1 if counts['error'] else 0)