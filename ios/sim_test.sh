#!/usr/bin/env bash
# The simulator build (EXTRA_JS=ios/sim_test.js bash ios/build.sh) on an iPhone simulator, in Hebrew
# (docs/plan-ios-app.md 6): a first start, a wiped web storage and the start after it, a cold start on an entry
# (-milonOpen, Debug only: as a Spotlight result), the book in Spotlight. Logs and screenshots -> ios/build/test/.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="$HERE/build/test" ID=com.haramaty.zvika.milon
rm -rf "$OUT" && mkdir -p "$OUT"
SIM=$(xcrun simctl list devices available -j | python3 -c '
import json, sys
d = json.load(sys.stdin)["devices"]
ph = [(rt, x["name"], x["udid"]) for rt, l in d.items() if "iOS" in rt for x in l if x["name"].startswith("iPhone")]
print(sorted(ph)[-1][2])')
xcrun simctl boot "$SIM" || true
xcrun simctl bootstatus "$SIM" -b
xcrun simctl install "$SIM" "$HERE/build/App.app"
ENTRY=$(python3 -c '
import json, sys
rows = json.load(open(sys.argv[1], encoding="utf-8"))
print(next(r[0] for r in rows if r[1] == "תשובה"))' "$HERE/build/www/data/index/entries.json")

run() {   # run <n> [launch arguments...]
  local n=$1; shift
  xcrun simctl launch --console-pty "$SIM" $ID -AppleLanguages "(he)" -AppleLocale he_IL "$@" > "$OUT/run$n.log" 2>&1 &
  # up to 4 minutes: a slow GitHub machine took over 80 s for the first start (run 51035084240), and then every step
  # was logged one run late
  for _ in $(seq 120); do grep -q "MILON done" "$OUT/run$n.log" && break; sleep 2; done
  xcrun simctl io "$SIM" screenshot "$OUT/run$n.png" || true
}
background() {   # as a person does: to the background first (the page writes its copy then), and later closed
  xcrun simctl launch "$SIM" com.apple.Preferences > /dev/null || true
  sleep 5
}

run 1; background; xcrun simctl terminate "$SIM" $ID || true
run 2; xcrun simctl terminate "$SIM" $ID || true          # no background: the wiped storage is not copied
run 3; background; xcrun simctl terminate "$SIM" $ID || true
run 4 -milonOpen "$ENTRY"; xcrun simctl terminate "$SIM" $ID || true
# the stamp the app keeps after its last batch: in its own settings file, inside its container (simctl's
# `defaults read` does not see an app's container)
PREFS="$(xcrun simctl get_app_container "$SIM" $ID data)/Library/Preferences/$ID.plist"
INDEXED=$(plutil -extract milon.spotlight.built raw "$PREFS" 2>/dev/null || echo none)
echo "MILON spotlight stamp: $INDEXED" | tee "$OUT/spotlight.log"
grep -h "MILON spotlight" "$OUT"/run*.log | tee -a "$OUT/spotlight.log" || true

grep -h "MILON" "$OUT"/run*.log || true
fail=0
check() { if grep -qF -- "$2" "$OUT/$1"; then echo "ok   $3"; else echo "FAIL $3"; fail=1; fi; }
checkre() { if grep -qE -- "$2" "$OUT/$1"; then echo "ok   $3"; else echo "FAIL $3"; fail=1; fi; }
check run1.log '"hint":false' 'no add-to-home-screen hint'
check run1.log '"offline":false' 'no offline row'
check run1.log '"Milon"' 'our plugin is there'
checkre run1.log 'MILON search: [1-9]' 'search finds'
checkre run1.log '"articles":[1-9]' 'an entry opens'
check run2.log '"marked":true' 'the stored values kept from one start to the next'
check run3.log 'MILON restored: true' 'a wiped storage restored'
check run4.log "MILON opened: #/e/$ENTRY" 'a cold start on an entry'
# GitHub's simulator has no Spotlight service: there the app's indexing ends in CoreSpotlight's -1003 (it cannot reach
# the indexer, run 49111903527). Then only that it tried with the whole book; a real iPhone (TestFlight) checks the rest.
if grep -q "CSIndexErrorDomain.*-1003" "$OUT/spotlight.log" && ! grep -q 'MILON spotlight stamp: 20' "$OUT/spotlight.log"; then
  checkre spotlight.log 'MILON spotlight: indexing [0-9]{4,} entries' 'Spotlight: the whole book offered (no indexer in this simulator: check on an iPhone)'
else
  check spotlight.log 'MILON spotlight stamp: 20' 'the book in Spotlight'
fi
for n in 1 2 3 4; do check run$n.log "MILON done: $n" "run $n ended"; done
if grep -h "MILON ERROR\|MILON REJECTED" "$OUT"/run*.log; then fail=1; fi
exit $fail
