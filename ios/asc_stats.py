"""TestFlight's numbers and feedback, and the App Store page's state, from the App Store Connect API. Read-only.

    uv run --no-project --with pyjwt --with cryptography python -X utf8 ios/asc_stats.py

After ma-roim's tools/asc_stats.py. Counts only: no tester names or e-mails are asked for (the `fields` filters).
The key is the one the upload uses. Where it is: ios/store/asc.json (gitignored), {"key_id", "issuer", "key_file"}.
"""
import collections
import concurrent.futures
import json
import pathlib
import time
import urllib.error
import urllib.parse
import urllib.request

import jwt

HERE = pathlib.Path(__file__).parent
API = 'https://api.appstoreconnect.apple.com'
BUNDLE = json.loads((HERE / 'capacitor.config.json').read_text(encoding='utf-8'))['appId']


def token():
    conf = json.loads((HERE / 'store' / 'asc.json').read_text(encoding='utf-8'))
    now = int(time.time())
    return jwt.encode({'iss': conf['issuer'], 'iat': now, 'exp': now + 1100, 'aud': 'appstoreconnect-v1'},
                      pathlib.Path(conf['key_file']).read_text(), algorithm='ES256', headers={'kid': conf['key_id']})


def get(path, params=None):
    """All the pages of one path, as a list."""
    url = API + path + ('?' + urllib.parse.urlencode(params) if params else '')
    items = []
    while url:
        req = urllib.request.Request(url, headers={'Authorization': 'Bearer ' + token()})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                body = json.load(r)
        except urllib.error.HTTPError as e:
            raise RuntimeError(f'{e.code} {e.read().decode("utf-8", "replace")[:300]}')
        data = body.get('data') or []
        items += data if isinstance(data, list) else [data]
        url = body.get('links', {}).get('next')
    return items


def app_id():
    apps = [a for a in get('/v1/apps', {'filter[bundleId]': BUNDLE}) if a['attributes']['bundleId'] == BUNDLE]
    if len(apps) != 1:
        raise SystemExit(f'{len(apps)} apps with the bundle id {BUNDLE}')
    return apps[0]['id']


def totals(items):
    c = collections.Counter()
    for it in items:
        for p in it.get('dataPoints', []):
            c.update({k: v for k, v in (p.get('values') or {}).items() if isinstance(v, (int, float))})
    return dict(c)


def group(g):
    gid = g['id']
    testers = get(f'/v1/betaGroups/{gid}/betaTesters', {'limit': 200, 'fields[betaTesters]': 'inviteType,state'})
    out = {'name': g['attributes']['name'], 'testers': len(testers),
           'state': collections.Counter(t['attributes'].get('state') for t in testers)}
    for name, path, params in (
            ('public link', 'publicLinkUsages', None),
            ('usage, 30 days', 'betaTesterUsages', {'groupBy': 'betaTesters', 'period': 'P30D'})):
        try:
            items = get(f'/v1/betaGroups/{gid}/metrics/{path}', params)
            out[name] = totals(items)
            if params:
                out['sessions of each tester'] = sorted((totals([i]).get('sessionCount', 0) for i in items), reverse=True)
        except RuntimeError as e:
            out[name] = str(e)
    return out


def builds(app):
    rows = []
    for b in get('/v1/builds', {'filter[app]': app, 'limit': 10, 'sort': '-uploadedDate',
                                'fields[builds]': 'version,uploadedDate,expirationDate,expired,processingState'})[:5]:
        rows.append({**b['attributes'], 'usage': totals(get(f'/v1/builds/{b["id"]}/metrics/betaBuildUsages'))})
    return rows


def feedback(app, kind):
    keys = 'createdDate,comment,deviceModel,osVersion,locale'
    return [i['attributes'] for i in get(f'/v1/apps/{app}/{kind}', {'limit': 200, f'fields[{kind}]': keys})]


def store(app):
    out = []
    for v in get(f'/v1/apps/{app}/appStoreVersions'):
        a = v['attributes']
        row = {k: a.get(k) for k in ('versionString', 'appVersionState', 'releaseType', 'copyright')}
        for loc in get(f'/v1/appStoreVersions/{v["id"]}/appStoreVersionLocalizations'):
            la = loc['attributes']
            row[la['locale']] = {k: bool(la.get(k)) for k in ('description', 'keywords', 'promotionalText', 'supportUrl')}
            row[la['locale']]['pictures'] = {
                s['attributes']['screenshotDisplayType']: len(get(f'/v1/appScreenshotSets/{s["id"]}/appScreenshots'))
                for s in get(f'/v1/appStoreVersionLocalizations/{loc["id"]}/appScreenshotSets')}
        row['build'] = [b['attributes']['version'] for b in get(f'/v1/appStoreVersions/{v["id"]}/build')]
        out.append(row)
    for i in get(f'/v1/apps/{app}/appInfos'):
        out.append({'app info': i['attributes'].get('state'), 'age rating': i['attributes'].get('appStoreAgeRating'),
                    'locales': [{k: x['attributes'].get(k) for k in ('locale', 'name', 'subtitle', 'privacyPolicyUrl')}
                                for x in get(f'/v1/appInfos/{i["id"]}/appInfoLocalizations')]})
    a = get(f'/v1/apps/{app}')[0]['attributes']
    out.append({k: a.get(k) for k in ('primaryLocale', 'contentRightsDeclaration')})
    return out


def main():
    app = app_id()
    jobs = {'store page': lambda: store(app), 'builds': lambda: builds(app),
            'written feedback': lambda: feedback(app, 'betaFeedbackScreenshotSubmissions'),
            'crashes sent': lambda: feedback(app, 'betaFeedbackCrashSubmissions')}
    for g in get(f'/v1/apps/{app}/betaGroups', {'limit': 50}):
        jobs[f'group {g["attributes"]["name"]}'] = lambda g=g: group(g)
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        futures = {name: pool.submit(f) for name, f in jobs.items()}
        for name, f in futures.items():
            try:
                res = f.result()
            except RuntimeError as e:  # each part stands alone
                res = f'ERROR {e}'
            print(f'\n== {name}\n{json.dumps(res, ensure_ascii=False, indent=1)}')


if __name__ == '__main__':
    main()
