// configure.mjs on Capacitor's own iPhone template (@capacitor/cli 8.6.0), here on Windows: what the Mac build will
// get (docs/plan-ios-app.md 4, 6).   npm --prefix ios test
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import * as tar from 'tar';
import { configure } from './configure.mjs';
import { pruneWww, WEB_ONLY } from './prepare_www.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const TEMPLATE = path.join(HERE, 'node_modules/@capacitor/cli/assets/ios-spm-template.tar.gz');

async function template() {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'milon-ios-'));
  await tar.x({ file: TEMPLATE, cwd: d });
  return path.join(d, 'App');
}
const read = (f) => fs.readFileSync(f, 'utf8');

test('the Info.plist: name, Hebrew, arm64, no encryption question', async () => {
  const dir = await template();
  configure(dir);
  const p = read(path.join(dir, 'App/Info.plist'));
  assert.match(p, /<key>CFBundleDisplayName<\/key>\s*<string>מילון הראיה<\/string>/);
  assert.match(p, /<key>CFBundleDevelopmentRegion<\/key>\s*<string>he<\/string>/);
  assert.match(p, /<key>CFBundleLocalizations<\/key>\s*<array>\s*<string>he<\/string>\s*<\/array>/);
  assert.match(p, /<key>UIRequiredDeviceCapabilities<\/key>\s*<array>\s*<string>arm64<\/string>\s*<\/array>/);
  assert.match(p, /<key>ITSAppUsesNonExemptEncryption<\/key>\s*<false\/>/);
  assert.doesNotMatch(p, /armv7/);
  assert.match(p, /<\/dict>\s*<\/plist>\s*$/);
});

test('the project: Hebrew regions, the bundle id, the privacy manifest in four places', async () => {
  const dir = await template();
  configure(dir);
  const x = read(path.join(dir, 'App.xcodeproj/project.pbxproj'));
  assert.match(x, /developmentRegion = he;/);
  assert.match(x, /knownRegions = \(\s*he,\s*Base,\s*\);/);
  assert.doesNotMatch(x, /com\.getcapacitor\.App/);
  assert.equal((x.match(/PRODUCT_BUNDLE_IDENTIFIER = com\.haramaty\.zvika\.milon;/g) || []).length, 2);
  const lines = x.split('\n').filter((l) => l.includes('PrivacyInfo.xcprivacy'));
  assert.equal(lines.length, 4, lines.join('\n'));
  assert.ok(lines.some((l) => /isa = PBXFileReference;.*path = PrivacyInfo\.xcprivacy;/.test(l)), 'file reference');
  assert.ok(lines.some((l) => /isa = PBXBuildFile;/.test(l)), 'build file');
  assert.ok(lines.some((l) => /\/\* PrivacyInfo\.xcprivacy in Resources \*\/,\s*$/.test(l)), 'resources phase');
  assert.ok(lines.some((l) => /\/\* PrivacyInfo\.xcprivacy \*\/,\s*$/.test(l)), 'App group');
  // the group's child sits in the App group, the build file in the Resources phase
  const group = x.slice(x.indexOf('/* App */ = {'), x.indexOf('/* End PBXGroup section */'));
  assert.match(group, /PrivacyInfo\.xcprivacy \*\/,/);
  const res = x.slice(x.indexOf('/* Begin PBXResourcesBuildPhase section */'), x.indexOf('/* End PBXResourcesBuildPhase section */'));
  assert.match(res, /PrivacyInfo\.xcprivacy in Resources/);
  assert.equal(read(path.join(dir, 'App/PrivacyInfo.xcprivacy')), read(path.join(HERE, 'PrivacyInfo.xcprivacy')));
});

test('our scene delegate, the debug-only launch argument, the icon, the launch screen', async () => {
  const dir = await template();
  configure(dir);
  const swift = read(path.join(dir, 'App/SceneDelegate.swift'));
  assert.equal(swift, read(path.join(HERE, 'SceneDelegate.swift')));
  assert.match(swift, /SceneDelegateProxy\.shared\.scene\(scene, willConnectTo/);
  assert.match(swift, /SceneDelegateProxy\.shared\.scene\(scene, continue/);
  assert.match(swift, /SceneDelegateProxy\.shared\.scene\(scene, openURLContexts/);
  // -milonOpen only between #if DEBUG and its #endif: never in the store's build
  const at = swift.indexOf('"-milonOpen"');
  assert.ok(at > 0);
  const before = swift.slice(0, at);
  assert.ok(before.lastIndexOf('#if DEBUG') > before.lastIndexOf('#endif'), 'inside #if DEBUG');
  assert.equal((swift.match(/-milonOpen"/g) || []).length, 1);

  const png = fs.readFileSync(path.join(dir, 'App/Assets.xcassets/AppIcon.appiconset/AppIcon-512@2x.png'));
  assert.equal(png.readUInt32BE(16), 1024);
  assert.equal(png.readUInt32BE(20), 1024);
  assert.equal(png[25], 2, 'colour type 2: RGB, no alpha (the App Store refuses a transparent icon)');

  const launch = read(path.join(dir, 'App/Base.lproj/LaunchScreen.storyboard'));
  assert.doesNotMatch(launch, / image="Splash"/);
  assert.match(launch, /red="0\.98" green="0\.984" blue="0\.988"/);
});

test('a template that changed stops the build', async () => {
  const dir = await template();
  const f = path.join(dir, 'App/Info.plist');
  fs.writeFileSync(f, read(f).replace('UIRequiredDeviceCapabilities', 'Something'));
  assert.throws(() => configure(dir), /UIRequiredDeviceCapabilities/);
});

test('configured twice: the same project (build.sh may run on a project made before)', async () => {
  const dir = await template();
  configure(dir);
  const once = read(path.join(dir, 'App.xcodeproj/project.pbxproj')) + read(path.join(dir, 'App/Info.plist'));
  configure(dir);
  assert.equal(read(path.join(dir, 'App.xcodeproj/project.pbxproj')) + read(path.join(dir, 'App/Info.plist')), once);
});

test('the app\'s www: the web-only files are gone, the book stays', () => {
  const www = fs.mkdtempSync(path.join(os.tmpdir(), 'milon-www-'));
  const put = (rel) => { fs.mkdirSync(path.dirname(path.join(www, rel)), { recursive: true }); fs.writeFileSync(path.join(www, rel), 'x'); };
  for (const f of [...WEB_ONLY, '.well-known/assetlinks.json', 'index.html', 'assets/index-a1.js', 'data/toc.json', 'data/chunks/001.html']) put(f);
  assert.ok(WEB_ONLY.includes('privacy.html') && WEB_ONLY.includes('support.html'));
  pruneWww(www);
  const left = [];
  const walk = (d, rel) => { for (const e of fs.readdirSync(d, { withFileTypes: true })) e.isDirectory() ? walk(path.join(d, e.name), rel + e.name + '/') : left.push(rel + e.name); };
  walk(www, '');
  assert.deepEqual(left.sort(), ['assets/index-a1.js', 'data/chunks/001.html', 'data/toc.json', 'index.html']);
});
