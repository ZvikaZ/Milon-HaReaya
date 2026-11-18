# TODO missing:
#  letters links,
#  search
#    w/wo title
#    w/ NLP tools
#  static pages,
#  verify and clean dict_check.docx,
#  clean TEMP and redundant files here,
#  backup backend,
# DOCX!!!   pip install python-docx
# pip install flair==0.13.0 scikit-learn==1.3.2 pandas==2.1.2 xgboost==2.0.3 joblib==1.3.2 scipy==1.12 rftokenizer


# TODO check TODOs in OLD-main.py
# TODO fix_links
# TODO htmler.add_footnote_to_output(id, footnote.paragraphs)
# TODO search_index
# TODO get_heading_type
# TODO update to modern Python
# TODO replace prints with logger
# TODO bold_definition_light, bold_definition_normal - make sure they're supported in HTML

# TODO Dark Meyuan - make sure it's OK

import argparse
import os
import pickle
import json

from helpers import create_dirs
from parse import parse
from webber import build as build_web
from texer import create_pdf
import webids

DEFAULT_DOCX = "מילון הראיה.docx"
IDS_PATH = "web_ids.json"     # the entry id registry (F7): gitignored, it holds headwords and text


def main():
    parser = argparse.ArgumentParser(
        description="Transpiles the Milon HaReaya word file to a Web site or to a PDF."
    )
    parser.add_argument("--web", action="store_true", help="Update the Milon web site")
    parser.add_argument("--pdf", action="store_true", help="Create a PDF")
    parser.add_argument(
        "--percent",
        type=int,
        default=100,
        help="Percentage of .docx file to parse (default: all)",
    )
    parser.add_argument(
        "--file",
        type=str,
        # default = 'dict_check.docx',
        default=DEFAULT_DOCX,
        help="Path to the DOCX file (default: %(default)s)",
    )
    parser.add_argument(
        "--load",
        type=str,
        help="Path to the .pkl file to load parsed data instead of parsing DOCX",
    )
    parser.add_argument(
        "--legacy-styles",
        action="store_true",
        help="Classify runs with the old styles.csv + heuristics instead of formats.csv",
    )
    parser.add_argument(
        "--front",
        type=str,
        default="פתיחה.docx",
        help="The front matter DOCX in input_dict/ (default: %(default)s), put before the book in the --web output; "
             "skipped when the file isn't there; 'none' = no front matter. Make it from the .doc with qa/doc2docx.py",
    )
    parser.add_argument(
        "--seed-ids",
        type=str,
        metavar="LIVE_ENTRIES_JSON",
        help="--web: create the entry id registry web_ids.json (F7, docs/plan-stable-ids.md) from this build, "
             "only if its ids equal those of the live site's index/entries.json given here; once only",
    )
    args = parser.parse_args()

    if not (args.web or args.pdf):
        parser.error("At least one of --web or --pdf must be specified.")
    ids = None
    if args.web:
        # the entry id registry: decided before the parse, so a run that would harm it stops at once
        try:
            ids_mode = webids.mode(os.path.exists(IDS_PATH), os.path.exists(webids.Registry(IDS_PATH).prev_path()),
                                   bool(args.seed_ids), args.percent, args.file == DEFAULT_DOCX)
        except webids.IdsError as e:
            parser.error(str(e))
        if ids_mode != "none":
            ids = dict(mode=ids_mode, path=IDS_PATH, live=args.seed_ids)

    create_dirs(tex=args.pdf)

    if args.load:
        with open(args.load, "rb") as pickle_file:
            parsed_data = pickle.load(pickle_file)
        print(f"Loaded parsed data from {args.load}")
    else:
        parsed_data = parse(args.file, args.percent, legacy_styles=args.legacy_styles)
        pickle_output_path = f"dict_{args.percent}.pkl"
        with open(pickle_output_path, "wb") as pickle_file:
            pickle.dump(parsed_data, pickle_file)
        print(f"Saved parsed data to {pickle_output_path}")

    json.dump(
        parsed_data,
        open("debug.json", "w", encoding="utf-8"),
        ensure_ascii=False,
        indent=4,
    )

    if args.web:
        front = []
        if args.front.lower() != "none" and os.path.exists(os.path.join("input_dict", args.front)):
            from front import parse_front
            front, skipped = parse_front(args.front)
            # (for qa/web_check.py: what the front matter was built from, and what it left out)
            json.dump({"docx": args.front, "pages": front, "skipped": skipped}, open("debug_front.json", "w", encoding="utf-8"),
                      ensure_ascii=False, indent=4)
            print(f"Front matter {args.front}: {len(front)} sections, {len(skipped)} paragraphs left out")
        elif args.front.lower() != "none":
            print(f"No front matter: input_dict/{args.front} not found")
        # (db_updater.adapt_and_upload, the old upload to the DB API, is no longer called)
        build_web(front + parsed_data, ids=ids)
    if args.pdf:
        create_pdf(parsed_data)


if __name__ == "__main__":
    main()
