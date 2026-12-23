"""Answer Apple's reviewers: ios/store/review-reply.md (after its "---") becomes the reviewer's Notes, and FILE is attached
beside them (App Review Information). Apple keeps one attachment, so it replaces the one there; several files go in a ZIP.
Nothing is submitted.

    uv run --no-project --with pyjwt --with cryptography --with pillow python -X utf8 ios/asc_review.py FILE
"""
import hashlib
import pathlib
import sys
import time
import urllib.request

from asc_listing import LIMITS, call, save
from asc_stats import HERE, app_id, get


def attach(detail, f):
    raw = f.read_bytes()
    a = save('appStoreReviewAttachments', {'fileName': f.name, 'fileSize': len(raw)},
             {'appStoreReviewDetail': ('appStoreReviewDetails', detail)})
    for op in a['attributes']['uploadOperations']:
        req = urllib.request.Request(op['url'], data=raw[op['offset']:op['offset'] + op['length']], method=op['method'],
                                     headers={h['name']: h['value'] for h in op['requestHeaders']})
        urllib.request.urlopen(req, timeout=120).close()
    save('appStoreReviewAttachments', {'uploaded': True, 'sourceFileChecksum': hashlib.md5(raw).hexdigest()}, id_=a['id'])


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    file = pathlib.Path(sys.argv[1])
    notes = (HERE / 'store' / 'review-reply.md').read_text(encoding='utf-8').split('\n---\n', 1)[1].strip()
    if len(notes.encode()) > LIMITS['Note to the reviewer']:
        raise SystemExit(f'the notes are too long: {len(notes.encode())}')
    version = next(v['id'] for v in get(f'/v1/apps/{app_id()}/appStoreVersions')
                   if v['attributes']['appVersionState'] in ('PREPARE_FOR_SUBMISSION', 'REJECTED', 'METADATA_REJECTED'))
    detail = get(f'/v1/appStoreVersions/{version}/appStoreReviewDetail')[0]['id']
    path = f'/v1/appStoreReviewDetails/{detail}/appStoreReviewAttachments'
    save('appStoreReviewDetails', {'notes': notes}, id_=detail)
    for old in get(path):
        call('DELETE', f'/v1/appStoreReviewAttachments/{old["id"]}')
    attach(detail, file)
    for _ in range(12):
        got = [x['attributes'] for x in get(path)]
        if all(a['assetDeliveryState']['state'] in ('COMPLETE', 'FAILED') for a in got):
            break
        time.sleep(4)
    for a in got:
        print(a['fileName'], a['fileSize'], a['assetDeliveryState'])
    print('notes as written:', get(f'/v1/appStoreVersions/{version}/appStoreReviewDetail')[0]['attributes']['notes'] == notes, len(notes))
