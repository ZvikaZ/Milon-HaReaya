#!/usr/bin/env bash
# The iPhone app (docs/plan-ios-app.md 5): the site with the whole book, wrapped by Capacitor, built by Xcode.
# Needs macOS with Xcode 26+ and Node 22+: it runs on GitHub (.github/workflows/ios-check.yml, ios-upload.yml).
#
#   bash ios/build.sh
#
# MILON_DATA   a folder with the book's data (parser/webdata); none: downloaded from the live site (fetch_book.mjs)
# Without a key: a build for the simulator -> ios/build/App.app (Debug).
# With a key: a signed app, uploaded to App Store Connect (TestFlight). Nothing is sent to Apple's review.
#   ASC_KEY_FILE   the AuthKey_XXXX.p8 of an App Store Connect API key
#   ASC_KEY_ID, ASC_ISSUER_ID, APPLE_TEAM_ID
# VERSION_NAME (1.0.0) and BUILD_NUMBER (the number of commits: it must grow with every upload).
# EXTRA_JS: a script added to the page, for the simulator test only.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
BUILD_NUMBER="${BUILD_NUMBER:-$(git -C "$ROOT" rev-list --count HEAD)}"
VERSION_NAME="${VERSION_NAME:-1.0.0}"
echo "version $VERSION_NAME build $BUILD_NUMBER"
if [ -n "${ASC_KEY_FILE:-}" ] && [ -n "${EXTRA_JS:-}" ]; then echo "EXTRA_JS is only for tests" >&2; exit 1; fi

W="$HERE/build"
rm -rf "$W/www" "$W/native" "$W/dd" "$W/spm" "$W/App.app" "$W/App.xcarchive" "$W/export"
mkdir -p "$W"

# 1. the book
if [ -n "${MILON_DATA:-}" ]; then
  BOOK="$(cd "$MILON_DATA" && pwd)"
else
  BOOK="$W/book"
  node "$HERE/fetch_book.mjs" "$BOOK"
fi

# 2. the site's build with it, held to the ids guard (MILON_APP), less the website's own files
npm ci --prefix "$ROOT/site" --no-audit --no-fund
(cd "$ROOT/site" && MILON_APP=1 MILON_DATA="$BOOK" npx vite build --outDir "$W/www" --emptyOutDir --logLevel warn)
node "$HERE/prepare_www.mjs" "$W/www" "$W/live-assets-list.json"
if [ -n "${EXTRA_JS:-}" ]; then
  cp "$EXTRA_JS" "$W/www/extra.js"
  sed -i '' 's#</body>#<script type="module" src="/extra.js"></script></body>#' "$W/www/index.html"
fi

# 3. Capacitor's iPhone project (capacitor.config.json: into build/native), and our changes to it
npm ci --prefix "$HERE" --no-audit --no-fund
cd "$HERE"
npx cap add ios --packagemanager SPM
npx cap sync ios
node "$HERE/configure.mjs" "$W/native/App"

# 4. Xcode
cd "$W/native/App"
VERSIONS=(MARKETING_VERSION="$VERSION_NAME" CURRENT_PROJECT_VERSION="$BUILD_NUMBER")
# Swift packages in a folder of our own, resolved first with retries: GitHub's runners' shared SwiftPM cache failed
# twice in ma-roim ("cannot change to .../org.swift.swiftpm/repositories/...")
PKGS=(-disablePackageRepositoryCache -clonedSourcePackagesDirPath "$W/spm")
for try in 1 2 3; do
  xcodebuild -project App.xcodeproj -scheme App "${PKGS[@]}" -resolvePackageDependencies && break
  [ "$try" = 3 ] && exit 1
  rm -rf "$W/spm"; sleep 20
done
if [ -z "${ASC_KEY_FILE:-}" ]; then
  xcodebuild -project App.xcodeproj -scheme App -configuration Debug -sdk iphonesimulator \
    -destination 'generic/platform=iOS Simulator' -derivedDataPath "$W/dd" "${PKGS[@]}" CODE_SIGNING_ALLOWED=NO "${VERSIONS[@]}" build
  cp -R "$W/dd/Build/Products/Debug-iphonesimulator/App.app" "$W/"
  echo "built $W/App.app"
  exit 0
fi

# The archive unsigned: automatic signing there wants a Development profile, which needs a registered device ("Your
# team has no devices", ma-roim run 49094459607). The export signs it for the App Store, making the distribution
# certificate and profile itself (ma-roim run 49100655761, to TestFlight).
AUTH=(-allowProvisioningUpdates -authenticationKeyPath "$ASC_KEY_FILE" -authenticationKeyID "$ASC_KEY_ID" -authenticationKeyIssuerID "$ASC_ISSUER_ID")
xcodebuild -project App.xcodeproj -scheme App -configuration Release -destination 'generic/platform=iOS' "${PKGS[@]}" \
  -archivePath "$W/App.xcarchive" DEVELOPMENT_TEAM="$APPLE_TEAM_ID" CODE_SIGNING_ALLOWED=NO "${VERSIONS[@]}" archive
cat > "$W/export.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>method</key><string>app-store-connect</string>
  <key>destination</key><string>upload</string>
  <key>teamID</key><string>$APPLE_TEAM_ID</string>
  <key>manageAppVersionAndBuildNumber</key><false/>
</dict></plist>
PLIST
xcodebuild -exportArchive -archivePath "$W/App.xcarchive" -exportOptionsPlist "$W/export.plist" -exportPath "$W/export" "${AUTH[@]}"
echo "uploaded build $BUILD_NUMBER to App Store Connect"
