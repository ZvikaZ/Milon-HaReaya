// Our changes to the Xcode project that `cap add ios --packagemanager SPM` generates (docs/plan-ios-app.md 4).
//   node configure.mjs <the folder holding App.xcodeproj>
// Every change finds its place in Capacitor's template or stops the build (a new Capacitor may move things), and
// running it twice gives the same project. Tested on Windows on the template itself: configure.test.mjs.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, '..');
export const BUNDLE_ID = 'com.haramaty.zvika.milon';
export const NAME = 'מילון הראיה';
// the site's paper colour, #FAFBFC (site/index.html theme-color): the launch screen shows it before the page
const PAPER = 'red="0.98" green="0.984" blue="0.988"';

// replace `re` (which must match) by `to`
function sub(s, re, to, what) {
  if (!re.test(s)) throw new Error('configure.mjs: ' + what + ' not found (did Capacitor\'s template change?)');
  return s.replace(re, to);
}

// set a plist key at the top level: replace its value, or add it before the closing </dict>
function plistKey(s, key, value) {
  const re = new RegExp('<key>' + key + '</key>\\s*(<string>[^<]*</string>|<array>[\\s\\S]*?</array>|<true/>|<false/>)');
  if (re.test(s)) return s.replace(re, '<key>' + key + '</key>\n\t' + value);
  return sub(s, /<\/dict>\s*<\/plist>\s*$/, '\t<key>' + key + '</key>\n\t' + value + '\n</dict>\n</plist>\n', 'the plist\'s end');
}

function infoPlist(file) {
  let s = fs.readFileSync(file, 'utf8');
  s = sub(s, /<key>UIRequiredDeviceCapabilities<\/key>\s*<array>[\s\S]*?<\/array>/,
    '<key>UIRequiredDeviceCapabilities</key>\n\t<array>\n\t\t<string>arm64</string>\n\t</array>', 'UIRequiredDeviceCapabilities');
  s = sub(s, /<key>CFBundleDisplayName<\/key>\s*<string>[^<]*<\/string>/,
    '<key>CFBundleDisplayName</key>\n\t<string>' + NAME + '</string>', 'CFBundleDisplayName');
  s = sub(s, /<key>CFBundleDevelopmentRegion<\/key>\s*<string>[^<]*<\/string>/,
    '<key>CFBundleDevelopmentRegion</key>\n\t<string>he</string>', 'CFBundleDevelopmentRegion');
  // the system's own words (the share sheet, the copy menu) in Hebrew
  s = plistKey(s, 'CFBundleLocalizations', '<array>\n\t\t<string>he</string>\n\t</array>');
  // only https of the system's own: no export-compliance question at each upload
  s = plistKey(s, 'ITSAppUsesNonExemptEncryption', '<false/>');
  fs.writeFileSync(file, s);
}

// The privacy manifest as a resource at the bundle's root: a file reference, a build file, a child of the App
// group, a line in the Resources phase. Ids of our own, 24 hex digits as Xcode's.
const REF = 'A11CE0000000000000000001';
const BUILD = 'A11CE0000000000000000002';
function project(file) {
  let s = fs.readFileSync(file, 'utf8');
  s = sub(s, /developmentRegion = \w+;/, 'developmentRegion = he;', 'developmentRegion');
  s = sub(s, /knownRegions = \([^)]*\);/, 'knownRegions = (\n\t\t\t\the,\n\t\t\t\tBase,\n\t\t\t);', 'knownRegions');
  s = sub(s, /PRODUCT_BUNDLE_IDENTIFIER = [^;]+;/g, 'PRODUCT_BUNDLE_IDENTIFIER = ' + BUNDLE_ID + ';', 'PRODUCT_BUNDLE_IDENTIFIER');
  if (!s.includes(REF)) {
    s = sub(s, /\/\* Begin PBXBuildFile section \*\/\n/, (m) => m
      + '\t\t' + BUILD + ' /* PrivacyInfo.xcprivacy in Resources */ = {isa = PBXBuildFile; fileRef = ' + REF + ' /* PrivacyInfo.xcprivacy */; };\n',
    'the PBXBuildFile section');
    s = sub(s, /\/\* Begin PBXFileReference section \*\/\n/, (m) => m
      + '\t\t' + REF + ' /* PrivacyInfo.xcprivacy */ = {isa = PBXFileReference; lastKnownFileType = text.xml; path = PrivacyInfo.xcprivacy; sourceTree = "<group>"; };\n',
    'the PBXFileReference section');
    // the App group's children: next to Info.plist (the only "/* Info.plist */," line is the group's child)
    s = sub(s, /(\n(\s*)[0-9A-F]{24} \/\* Info\.plist \*\/,\n)/, (m, line, ind) => line + ind + REF + ' /* PrivacyInfo.xcprivacy */,\n',
      'Info.plist in the App group');
    s = sub(s, /(\n(\s*)[0-9A-F]{24} \/\* LaunchScreen\.storyboard in Resources \*\/,\n)/,
      (m, line, ind) => line + ind + BUILD + ' /* PrivacyInfo.xcprivacy in Resources */,\n', 'the Resources phase');
  }
  fs.writeFileSync(file, s);
}

function launchScreen(file) {
  let s = fs.readFileSync(file, 'utf8');
  s = s.replace(/ image="Splash"/, '');
  s = sub(s, /<color key="backgroundColor" (systemColor="systemBackgroundColor"|red="[^"]*" green="[^"]*" blue="[^"]*"[^/]*)\/>/,
    '<color key="backgroundColor" ' + PAPER + ' alpha="1" colorSpace="custom" customColorSpace="sRGB"/>', 'the launch screen\'s colour');
  fs.writeFileSync(file, s);
}

export function configure(dir) {
  const app = path.join(dir, 'App');
  const need = (f) => { if (!fs.existsSync(f)) throw new Error('configure.mjs: ' + f + ' not found'); return f; };
  fs.copyFileSync(path.join(HERE, 'SceneDelegate.swift'), need(path.join(app, 'SceneDelegate.swift')));
  fs.copyFileSync(path.join(HERE, 'PrivacyInfo.xcprivacy'), path.join(app, 'PrivacyInfo.xcprivacy'));
  // the agreed icon at 1024, drawn without transparency (parser/lab/scripts/make_icons.py)
  fs.copyFileSync(path.join(ROOT, 'design/icons/icon-1024.png'), need(path.join(app, 'Assets.xcassets/AppIcon.appiconset/AppIcon-512@2x.png')));
  infoPlist(need(path.join(app, 'Info.plist')));
  project(need(path.join(dir, 'App.xcodeproj/project.pbxproj')));
  launchScreen(need(path.join(app, 'Base.lproj/LaunchScreen.storyboard')));
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  if (process.argv.length < 3) { console.error('usage: node configure.mjs <folder holding App.xcodeproj>'); process.exit(2); }
  configure(path.resolve(process.argv[2]));
  console.log('configured', process.argv[2]);
}
