import requests

import bidi
from helpers import sectionize_in_pages, prepare_search
from secret import TOKEN_URL, WRITE_API_KEY, API_URL


def get_token():
    url = TOKEN_URL
    write_api_key = WRITE_API_KEY

    response = requests.post(url, json={"key": write_api_key})
    return response.json().get("access_token")


def fetch_data(endpoint, data):
    token = get_token()

    url = f"{API_URL}/{endpoint}"

    try:
        result = requests.post(url, json=data, headers={
            "Accept": "application/json",
            "Authorization": f"Bearer {token}",
        })
        return result.json()
    except Exception as err:
        print("Error fetching data:", err)


def upload(collection, docs):
    print(f"inserting {len(docs)} documents...")
    result = fetch_data("update", {
        "collection": collection,
        "data": docs,
    })
    print(result)


# types the print has (Nov 2026: 8pt bold and 7pt as in Word, the Rav's answers) and the website doesn't know: the
# site gets the type it showed them as before
WEB_TYPE = {"sub-subject_tiny": "sub-subject_small", "fake_sub-subject_tiny": "fake_sub-subject_small",
            "source_tiny": "source_small", "stam_letter": "fake_sub-subject_normal",
            # the 10pt bold sub-heading after a רצי"ה headword prints 9pt bold (the Rav's answer 14, 17/11/2026);
            # the website shows it as in Word, as before
            "lead_sub-subject_small": "sub-subject_normal", "fake_lead_sub-subject_small": "fake_sub-subject_normal"}


def web_types(page):
    # (bidi.py's left-to-right marks are for the print: the site gets the text as before them, Nov 2026)
    page["items"] = [(WEB_TYPE.get(t, t), bidi.strip(x)) for t, x in page["items"]]
    for note in page["footnotes"].values():
        for part in note["content"]:
            part["text"] = bidi.strip(part["text"])
    return page


def adapt_and_upload(pages):
    pages = [sectionize_in_pages(web_types(page)) for page in pages]
    sections = [section for page in pages for section in page['sections']]
    sections = [prepare_search(section) for section in sections]

    upload('pages', pages)
    upload('sections', sections)


    toc = [{'title': p['name'],
            'appear_in_toc': p['appear_in_toc'],
            'key': p['key']
            } for p in pages]
    upload('misc', [{'key': 'toc', 'data': toc}])
