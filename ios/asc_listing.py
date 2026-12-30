"""Fill the App Store page (a draft: nothing is sent to Apple's review) from ios/store/listing.md and ios/store/screenshots/.

    uv run --no-project --with pyjwt --with cryptography --with pillow python -X utf8 ios/asc_listing.py             # checks only
    uv run --no-project --with pyjwt --with cryptography --with pillow python -X utf8 ios/asc_listing.py texts pictures forms
    uv run --no-project --with pyjwt --with cryptography --with pillow python -X utf8 ios/asc_listing.py build=605
    uv run --no-project --with pyjwt --with cryptography --with pillow python -X utf8 ios/asc_listing.py version=1.0.1 whatsnew build=N submit

An update (31/12/2026): version=X.Y.Z opens a new version when none is in preparation (Apple copies the texts and
pictures of the one on sale into it), released on approval; whatsnew writes listing.md's "What's New" into it (an
update must have one); submit sends the version to Apple's review, after the other steps. The version is the one
given to ios-upload.yml.

After ma-roim's tools/asc_listing.py. texts: name, subtitle, description, keywords, links, categories, copyright, the
version's number, release on approval (the user, 22/12/2026), the note to the reviewer. pictures: replaces the screenshots.
forms (the owner's answers, 22/12/2026): age rating (none of it), content rights (yes, with the Rav's permission), free, every
country but China mainland (it asks for an ICP number, and refused ma-roim's "Add for Review").
build=N: waits (up to 25 minutes) until Apple has processed the uploaded build N, and chooses it for the version.
Left for the owner, on Apple's site: privacy, trader status, the Mac switch, the reviewers' contact, and sending it to
the review.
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
VERSION = '1.0.0'  # as ios-upload.yml's; version=X.Y.Z on the command line replaces it
CATEGORIES = ('REFERENCE', 'BOOKS')
LIMITS = {'Name': 30, 'Subtitle': 30, 'Promotional text': 170, 'Description': 4000, 'Keywords': 100,
          'Copyright': 200, 'Support URL': 255, 'Marketing URL': 255, 'Privacy Policy URL': 255, 'Note to the reviewer': 4000}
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
    save('appStoreVersions', {'versionString': VERSION, 'copyright': L['Copyright'], 'releaseType': 'AFTER_APPROVAL'}, id_=version)
    print('ok version, copyright, release on approval')
    put_locale('appStoreVersionLocalizations', 'appStoreVersions', 'appStoreVersion', version,
               {'description': L['Description'], 'keywords': L['Keywords'], 'promotionalText': L['Promotional text'],
                'supportUrl': L['Support URL'], 'marketingUrl': L['Marketing URL']})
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


# Apple's questions: a yes/no one gets False, a "how often" one NONE
AGE_NO = ('advertising', 'gambling', 'healthOrWellnessTopics', 'lootBox', 'messagingAndChat', 'parentalControls',
          'ageAssurance', 'unrestrictedWebAccess', 'userGeneratedContent', 'socialMedia', 'sharedLocation',
          'datingAndRelationships')
AGE_NONE = ('alcoholTobaccoOrDrugUseOrReferences', 'contests', 'gamblingSimulated', 'gunsOrOtherWeapons',
            'medicalOrTreatmentInformation', 'profanityOrCrudeHumor', 'sexualContentGraphicAndNudity',
            'sexualContentOrNudity', 'horrorOrFearThemes', 'matureOrSuggestiveThemes', 'violenceCartoonOrFantasy',
            'violenceRealisticProlongedGraphicOrSadistic', 'violenceRealistic')
NOT_IN = ('CHN',)


def forms(app, info):
    age = get(f'/v1/appInfos/{info}/ageRatingDeclaration')[0]['id']
    save('ageRatingDeclarations', {**dict.fromkeys(AGE_NO, False), **dict.fromkeys(AGE_NONE, 'NONE')}, id_=age)
    print('ok age rating')
    save('apps', {'contentRightsDeclaration': 'USES_THIRD_PARTY_CONTENT'}, id_=app)
    print('ok content rights')
    free = next(p['id'] for p in get(f'/v1/apps/{app}/appPricePoints', {'filter[territory]': 'ISR', 'limit': 200})
                if float(p['attributes']['customerPrice']) == 0)
    call('POST', '/v1/appPriceSchedules', {
        'data': {'type': 'appPriceSchedules', 'relationships': {
            'app': {'data': {'type': 'apps', 'id': app}},
            'baseTerritory': {'data': {'type': 'territories', 'id': 'ISR'}},
            'manualPrices': {'data': [{'type': 'appPrices', 'id': '${price}'}]}}},
        'included': [{'type': 'appPrices', 'id': '${price}', 'attributes': {'startDate': None, 'endDate': None},
                      'relationships': {'appPricePoint': {'data': {'type': 'appPricePoints', 'id': free}}}}]})
    print('ok free')
    try:
        have = get(f'/v1/apps/{app}/appAvailabilityV2')
    except RuntimeError as e:
        if not str(e).startswith('404'):
            raise
        have = []
    if have:
        print('the countries were chosen before: left as they are')
        return
    lands = [t['id'] for t in get('/v1/territories', {'limit': 200})]
    call('POST', '/v2/appAvailabilities', {
        'data': {'type': 'appAvailabilities', 'attributes': {'availableInNewTerritories': True}, 'relationships': {
            'app': {'data': {'type': 'apps', 'id': app}},
            'territoryAvailabilities': {'data': [{'type': 'territoryAvailabilities', 'id': '${%s}' % t} for t in lands]}}},
        'included': [{'type': 'territoryAvailabilities', 'id': '${%s}' % t, 'attributes': {'available': t not in NOT_IN},
                      'relationships': {'territory': {'data': {'type': 'territories', 'id': t}}}} for t in lands]})
    print('ok countries:', len(lands) - len(NOT_IN), 'without', *NOT_IN)


def choose_build(app, version, number):
    for _ in range(75):
        found = get('/v1/builds', {'filter[app]': app, 'filter[version]': number})
        state = found[0]['attributes']['processingState'] if found else 'not there yet'
        if state == 'VALID':
            break
        if state in ('FAILED', 'INVALID'):
            raise SystemExit(f'build {number}: {state}')
        time.sleep(20)
    else:
        raise SystemExit(f'build {number}: {state}, gave up waiting')
    call('PATCH', f'/v1/appStoreVersions/{version}/relationships/build', {'data': {'type': 'builds', 'id': found[0]['id']}})
    print('ok build', [b['attributes']['version'] for b in get(f'/v1/appStoreVersions/{version}/build')])


def open_version(app, number, copyright_):
    """The version in preparation, or a new one numbered `number` (Apple fills it from the version on sale)."""
    for x in get(f'/v1/apps/{app}/appStoreVersions'):
        a = x['attributes']
        if a.get('appVersionState') == 'PREPARE_FOR_SUBMISSION':
            if a['versionString'] != number:
                save('appStoreVersions', {'versionString': number}, id_=x['id'])
            print('ok version in preparation', number)
            return x['id']
    v = save('appStoreVersions', {'platform': 'IOS', 'versionString': number, 'releaseType': 'AFTER_APPROVAL',
                                  'copyright': copyright_}, {'app': ('apps', app)})
    print('ok new version', number)
    return v['id']


def whats_new(L, version):
    text = L.get("What's New", '')
    if not 0 < len(text) <= 4000:
        raise SystemExit("listing.md: no \"## What's New\" (up to 4000 characters)")
    put_locale('appStoreVersionLocalizations', 'appStoreVersions', 'appStoreVersion', version, {'whatsNew': text})


def submit(app, version):
    """Sends the version to Apple's review (as "Add for Review", then "Submit to App Review")."""
    if not get(f'/v1/appStoreVersions/{version}/build'):
        raise SystemExit('no build chosen for the version: nothing was submitted')
    sub = save('reviewSubmissions', {'platform': 'IOS'}, {'app': ('apps', app)})
    save('reviewSubmissionItems', {}, {'reviewSubmission': ('reviewSubmissions', sub['id']),
                                       'appStoreVersion': ('appStoreVersions', version)})
    save('reviewSubmissions', {'submitted': True}, id_=sub['id'])
    print('ok submitted:', get(f'/v1/reviewSubmissions/{sub["id"]}')[0]['attributes'].get('state'))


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
    builds = [w[6:] for w in what if re.fullmatch(r'build=\d+', w)]
    numbers = [w[8:] for w in what if re.fullmatch(r'version=\d+\.\d+\.\d+', w)]
    plain = {w for w in what if not w.startswith(('build=', 'version='))}
    if plain - {'texts', 'pictures', 'forms', 'whatsnew', 'submit'} or len(numbers) > 1 \
            or len(builds) + len(numbers) != sum(w.startswith(('build=', 'version=')) for w in what):
        raise SystemExit(__doc__)
    if numbers:
        VERSION = numbers[0]
    L, files = listing(), shots()
    if what:
        app = app_id()
        if numbers:
            ver = open_version(app, VERSION, L['Copyright'])
        else:
            ver = editable(f'/v1/apps/{app}/appStoreVersions')
        if 'texts' in what:
            texts(L, editable(f'/v1/apps/{app}/appInfos'), ver)
        if 'pictures' in what:
            pictures(files, ver)
        if 'forms' in what:
            forms(app, editable(f'/v1/apps/{app}/appInfos'))
        if 'whatsnew' in what:
            whats_new(L, ver)
        for number in builds:
            choose_build(app, ver, number)
        if 'submit' in what:
            submit(app, ver)
