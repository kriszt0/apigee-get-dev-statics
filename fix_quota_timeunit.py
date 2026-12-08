#!/usr/bin/env python2.7
# -*- coding: utf-8 -*-
from __future__ import print_function
import argparse, csv, sys, os, re, unicodedata, json, ssl, base64, getpass
from urllib import quote
from urllib2 import Request, build_opener, HTTPSHandler, HTTPRedirectHandler, HTTPError
from urlparse import urlsplit

# APIGEE KONFIGURACIO
url = 'https://apigwms.example.hu:8443'
org = 'prod-external'
dev = 'developer@example.hu'
user = 'admin@example.hu'
OLD = 'quote_timeunit'
NEW = 'quota_timeunit'

def stop(msg):
    print('[HIBA]', msg, file=sys.stderr)
    sys.exit(1)

def enc(s):
    return quote(s, safe='')

def app_name(name, code, env):
    stem = unicodedata.normalize('NFKD', name.decode('utf-8')).encode('ascii', 'ignore')
    stem = re.sub(r'[^A-Za-z0-9]+', '_', stem).strip('_').upper()
    if not stem or not re.match(r'^[0-9]+$', code):
        raise ValueError('Hibas nev vagy vevokod')
    return '{}_{}_{}'.format(stem, code, env)

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def renamed(attrs):
    names = [a['name'] for a in attrs]
    if len(set(names)) != len(names):
        raise ValueError('Duplikalt attributum')
    values = dict((a['name'], a['value']) for a in attrs)
    if OLD not in values:
        return None, 'MAR JAVITVA' if NEW in values else 'NINCS ATTRIBUTUM'
    if NEW in values and values[NEW] != values[OLD]:
        raise ValueError('Mindket attributum letezik, eltero ertekkel')
    result = []
    for a in attrs:
        if a['name'] == OLD:
            if NEW not in values:
                result.append({'name': NEW, 'value': a['value']})
        else:
            result.append({'name': a['name'], 'value': a['value']})
    return result, 'JAVITANDO'

def main():
    parser = argparse.ArgumentParser(description='Apigee quota attributum javitasa')
    parser.add_argument('csv_file', nargs='?', default='ugyfelek.csv')
    parser.add_argument('--env-only', choices=['sandbox', 'prod'])
    parser.add_argument('--email', default=dev)
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    envs = (args.env_only,) if args.env_only else ('sandbox', 'prod')
    targets = []
    seen = set()
    try:
        with open(args.csv_file, 'rb') as f:
            if f.read(3) != '\xef\xbb\xbf': f.seek(0)
            reader = csv.DictReader(f, delimiter=';')
            if not reader.fieldnames or not set(['név', 'x-accounting-code']).issubset(reader.fieldnames):
                stop('Hianyzo CSV fejlec')
            for row in reader:
                name = (row.get('név') or '').strip()
                code = (row.get('x-accounting-code') or '').strip()
                if not name and not code: continue
                if code in seen: stop('Duplikalt vevokod: ' + code)
                seen.add(code)
                for env in envs:
                    targets.append((app_name(name, code, env), code, env))
    except (IOError, ValueError, csv.Error) as e:
        stop(str(e))
    if not targets: stop('Ures CSV')
    parts = urlsplit(url)
    if parts.scheme != 'https' or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment or parts.path not in ('', '/'):
        stop('Hibas HTTPS Management URL')
    if not hasattr(ssl, 'create_default_context'): stop('Python 2.7.9+ szukseges')
    if not args.email or not user or ':' in user: stop('Hibas email vagy user')
    if not sys.stdin.isatty(): stop('Interaktiv terminal szukseges')
    print('Management URL:', url)
    print('Organization:', org)
    print('Developer:', args.email)
    print('User:', user)
    print('Environment:', ', '.join(envs))
    password = getpass.getpass('Apigee password: ')
    if not password: stop('Ures jelszo')
    auth = 'Basic ' + base64.b64encode('{}:{}'.format(user, password))
    del password
    opener = build_opener(HTTPSHandler(context=ssl.create_default_context()), NoRedirect())
    base = url.rstrip('/') + '/v1/organizations/' + enc(org) + '/developers/' + enc(args.email)
    def api(method, endpoint, body=None):
        req = Request(endpoint, data=None if body is None else json.dumps(body), headers={'Authorization': auth, 'Content-Type': 'application/json', 'Accept': 'application/json'})
        req.get_method = lambda: method
        try:
            response = opener.open(req, timeout=60)
            try:
                raw = response.read()
                return response.getcode(), json.loads(raw) if raw else {}
            finally: response.close()
        except HTTPError as e:
            code = e.code
            e.close()
            return code, {}
    def read_attrs(endpoint, code, env):
        status, data = api('GET', endpoint)
        if status != 200: return status, None
        attrs = data.get('attribute')
        if not isinstance(attrs, list): raise ValueError('Ismeretlen attributum valaszformatum')
        values = dict((a['name'], a['value']) for a in attrs)
        if values.get('CompanySapCode') != code or values.get('environment') != env:
            raise ValueError('CompanySapCode vagy environment nem egyezik')
        return status, attrs
    try:
        status, _ = api('GET', base)
        if status != 200: stop('Developer ellenorzes: HTTP {}'.format(status))
    except (IOError, ValueError) as e: stop(str(e))
    plan = []
    skipped = errors = ok = 0
    for name, code, env in targets:
        endpoint = base + '/apps/' + enc(name) + '/attributes'
        try:
            status, attrs = read_attrs(endpoint, code, env)
            if status != 200: raise ValueError('HTTP {}'.format(status))
            new, reason = renamed(attrs)
            print('[{}] {}'.format(reason, name))
            if new is not None: plan.append((name, code, env, endpoint, attrs))
            elif reason == 'NINCS ATTRIBUTUM': errors += 1
            else: skipped += 1
        except (IOError, ValueError, KeyError, TypeError) as e:
            print('[HIBA]', name, str(e)); errors += 1
    print('Javitando:', len(plan), 'Kihagyva:', skipped, 'Hibas:', errors)
    if args.dry_run or not plan:
        print('Nem tortent modositas.')
        return 1 if errors else 0
    if raw_input('A teljes lista javitasa? Ird be: IGEN: ').strip() != 'IGEN':
        print('Megszakitva.'); return 0
    for name, code, env, endpoint, original in plan:
        try:
            status, attrs = read_attrs(endpoint, code, env)
            if status != 200: raise ValueError('HTTP {}'.format(status))
            new, reason = renamed(attrs)
            if new is None and reason == 'MAR JAVITVA':
                print('[MAR JAVITVA]', name); skipped += 1; continue
            if attrs != original or new is None: raise ValueError('Az attributumok megvaltoztak; kihagyva')
            status, _ = api('POST', endpoint, {'attribute': new})
            if status not in (200, 201, 204): raise ValueError('Modositas HTTP {}'.format(status))
            status, actual = read_attrs(endpoint, code, env)
            if status != 200 or dict((a['name'], a['value']) for a in actual) != dict((a['name'], a['value']) for a in new):
                raise ValueError('Modositas utani ellenorzes sikertelen')
            print('[OK]', name, OLD + ' -> ' + NEW); ok += 1
        except (IOError, ValueError, KeyError, TypeError) as e:
            print('[HIBA]', name, str(e), '- ellenorizd az aktualis allapotot'); errors += 1
    print('Sikeres:', ok, 'Kihagyva:', skipped, 'Hibas:', errors)
    return 1 if errors else 0

if __name__ == '__main__':
    sys.exit(main())
