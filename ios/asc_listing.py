"""Fill the App Store page (a draft: nothing is sent to Apple's review) from ios/store/listing.md and ios/store/screenshots/.

    uv run --no-project --with pyjwt --with cryptography --with pillow python -X utf8 ios/asc_listing.py             # checks only
    uv run --no-project --with pyjwt --with cryptography --with pillow python -X utf8 ios/asc_listing.py texts pictures

After ma-roim's tools/asc_listing.py. texts: name, subtitle, description, keywords, links, categories, copyright, the
version's number, release by hand, the note to the reviewer. pictures: replaces the screenshots.
Left for the owner, on Apple's site: age rating, privacy, content rights, price, trader status, the reviewers' contact,
and sending it to the review.
"""
import concurrent.futures
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.request

from PIL import Image

from asc_stats import API, HERE, app_id, get, token

LOCALE = 'he'
VERSION = '1.0.0'  # as ios-upload.yml's
CATEGORIES = ('REFERENCE', 'BOOKS')
LIMITS = {'Name': 30, 'Subtitle': 30, 'Promotional text': 170, 'Description': 4000, 'Keywords': 100,
          'Copyright': 200, 'Support URL': 255, 'Privacy Policy URL': 255, 'Note to the reviewer': 4000}
SCREENS = {'iphone': ('APP_IPHONE_67', (1320, 2868)), 'ipad': ('APP_IPAD_PRO_3GEN_129', (2064, 2752))}


def listing():
    text = (HERE / 'store' / 'listing.md').read_text(encoding='utf-8')
    found = {}
    for head, body in re.findall(r'^## (.+?)\n(.*?)(?=^## |\Z)', text, re.M | re.S):
        found[re.sub(r' \(.*\)$', '', head).strip()] = body.strip()
    bad = 0
    for k, most in LIMITS.items():
        n = len(found.get(k, ''))
        bad += not 0 < n <= most
        print(f'{k}: {n} of {most}{"" if 0 < n <= most else "  BAD"}')
    if bad:
        raise SystemExit('listing.md: a text is missing or too long')
    return found


def shots():
    out = {}
    for name, (kind, size) in SCREENS.items():
        files = sorted((HERE / 'store' / 'screenshots').glob(f'{name}-*.jpg'))
        for f in files:
            with Image.open(f) as im:
                if im.size != size or im.mode != 'RGB':
                    raise SystemExit(f'{f.name}: {im.size} {im.mode}, not {size} RGB')
        if not 1 <= len(files) <= 10:
            raise SystemExit(f'{name}: {len(files)} pictures')
        print(name, [f.name for f in files])
        out[kind] = files
    return out


def call(method, path, body=None):
    req = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body else None,
                                 headers={'Authorization': 'Bearer ' + token(), 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
            return json.loads(raw)['data'] if raw else None
    except urllib.error.HTTPError as e:
        raise SystemExit(f'{method} {path}: {e.code} {e.read().decode("utf-8", "replace")[:900]}')


def save(kind, attrs, rel=None, id_=None):
    """Create (no id_) or change one thing."""
    data = {'type': kind, 'attributes': attrs}
    if rel:
        data['relationships'] = {k: {'data': {'type': t, 'id': i}} for k, (t, i) in rel.items()}
    if id_:
        data['id'] = id_
    return call('PATCH' if id_ else 'POST', f'/v1/{kind}' + (f'/{id_}' if id_ else ''), {'data': data})


def editable(path):
    for x in get(path):
        if x['attributes'].get('state', x['attributes'].get('appVersionState')) == 'PREPARE_FOR_SUBMISSION':
            return x['id']
    raise SystemExit(f'{path}: no version in preparation; nothing was changed')


def put_locale(kind, parent, name, parent_id, attrs):
    have = {x['attributes']['locale']: x['id'] for x in get(f'/v1/{parent}/{parent_id}/{kind}')}
    if LOCALE in have:
        save(kind, attrs, id_=have[LOCALE])
    else:
        save(kind, {**attrs, 'locale': LOCALE}, {name: (parent, parent_id)})
    print('ok', kind)


def texts(L, info, version):
    put_locale('appInfoLocalizations', 'appInfos', 'appInfo', info,
               {'name': L['Name'], 'subtitle': L['Subtitle'], 'privacyPolicyUrl': L['Privacy Policy URL']})
    save('appStoreVersions', {'versionString': VERSION, 'copyright': L['Copyright'], 'releaseType': 'MANUAL'}, id_=version)
    print('ok version, copyright, release by hand')
    put_locale('appStoreVersionLocalizations', 'appStoreVersions', 'appStoreVersion', version,
               {'description': L['Description'], 'keywords': L['Keywords'], 'promotionalText': L['Promotional text'],
                'supportUrl': L['Support URL']})
    save('appInfos', {}, {'primaryCategory': ('appCategories', CATEGORIES[0]),
                          'secondaryCategory': ('appCategories', CATEGORIES[1])}, id_=info)
    print('ok categories')
    notes = {'notes': L['Note to the reviewer'], 'demoAccountRequired': False}
    review = get(f'/v1/appStoreVersions/{version}/appStoreReviewDetail')
    if review:
        save('appStoreReviewDetails', notes, id_=review[0]['id'])
    else:
        save('appStoreReviewDetails', notes, {'appStoreVersion': ('appStoreVersions', version)})
    print('ok the note to the reviewer')


def send(f, s):
    """One picture's bytes, then "uploaded"."""
    raw = f.read_bytes()
    for op in s['attributes']['uploadOperations']:
        for attempt in range(4):  # the same part may be sent again
            req = urllib.request.Request(op['url'], data=raw[op['offset']:op['offset'] + op['length']], method=op['method'],
                                         headers={h['name']: h['value'] for h in op['requestHeaders']})
            try:
                urllib.request.urlopen(req, timeout=60).close()
                break
            except OSError:  # (URLError and the timeouts too)
                if attempt == 3:
                    raise
    save('appScreenshots', {'uploaded': True, 'sourceFileChecksum': hashlib.md5(raw).hexdigest()}, id_=s['id'])


def pictures(files, version):
    loc = next(x['id'] for x in get(f'/v1/appStoreVersions/{version}/appStoreVersionLocalizations')
               if x['attributes']['locale'] == LOCALE)
    sets = {s['attributes']['screenshotDisplayType']: s['id'] for s in get(f'/v1/appStoreVersionLocalizations/{loc}/appScreenshotSets')}
    jobs = []
    for kind, fs in files.items():
        box = sets.get(kind) or save('appScreenshotSets', {'screenshotDisplayType': kind},
                                     {'appStoreVersionLocalization': ('appStoreVersionLocalizations', loc)})['id']
        sets[kind] = box
        for old in get(f'/v1/appScreenshotSets/{box}/appScreenshots'):
            call('DELETE', f'/v1/appScreenshots/{old["id"]}')
        for f in fs:  # made one by one: this is their order in the store
            jobs.append((f, save('appScreenshots', {'fileName': f.name, 'fileSize': f.stat().st_size},
                                 {'appScreenshotSet': ('appScreenshotSets', box)})))
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda j: send(*j), jobs))
    for _ in range(12):  # Apple checks each picture after the upload
        got = [x['attributes'] for kind in files for x in get(f'/v1/appScreenshotSets/{sets[kind]}/appScreenshots')]
        if all(a['assetDeliveryState']['state'] in ('COMPLETE', 'FAILED') for a in got):
            break
        time.sleep(4)
    for a in got:
        print(a['fileName'], a['assetDeliveryState']['state'], a['assetDeliveryState'].get('errors') or '')
    if len(got) != len(jobs) or any(a['assetDeliveryState']['state'] != 'COMPLETE' for a in got):
        raise SystemExit('not every picture is ready')


if __name__ == '__main__':
    what = sys.argv[1:]
    if set(what) - {'texts', 'pictures'}:
        raise SystemExit(__doc__)
    L, files = listing(), shots()
    if what:
        app = app_id()
        ver = editable(f'/v1/apps/{app}/appStoreVersions')
        if 'texts' in what:
            texts(L, editable(f'/v1/apps/{app}/appInfos'), ver)
        if 'pictures' in what:
            pictures(files, ver)
