// The Android app's proof of ownership (assetlinks-guard.ts, docs/plan-android-twa.md): without it, or with a wrong
// certificate, the app shows the site under a URL bar.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { APP_CERTS, APP_PACKAGE, assetLinksProblem, strayDotfiles } from '../assetlinks-guard';

const SITE = path.resolve(__dirname, '..');

function root(files: Record<string, string>): string {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'milon-links-'));
  for (const [rel, text] of Object.entries(files)) {
    fs.mkdirSync(path.dirname(path.join(d, rel)), { recursive: true });
    fs.writeFileSync(path.join(d, rel), text);
  }
  return d;
}
const statement = (pkg: string, certs: string[]) => JSON.stringify([{
  relation: ['delegate_permission/common.handle_all_urls'],
  target: { namespace: 'android_app', package_name: pkg, sha256_cert_fingerprints: certs },
}]);

describe('the asset links', () => {
  it('the site ships them: the app\'s package and certificate', () => {
    expect(assetLinksProblem(path.join(SITE, 'public'))).toBeNull();
  });
  it('the app is the one in android/', () => {
    const gradle = fs.readFileSync(path.join(SITE, '../android/app/build.gradle'), 'utf8');
    expect(gradle).toContain('applicationId "' + APP_PACKAGE + '"');
    const strings = fs.readFileSync(path.join(SITE, '../android/app/src/main/res/values/strings.xml'), 'utf8');
    expect(strings).toContain('https://milonhareaya.web.app');
  });
  it('refuses a missing file, another package, a missing or malformed certificate', () => {
    expect(assetLinksProblem(root({}))).toMatch(/cannot be read/);
    expect(assetLinksProblem(root({ '.well-known/assetlinks.json': statement('com.other', APP_CERTS) })))
      .toMatch(/no .* statement/);
    expect(assetLinksProblem(root({ '.well-known/assetlinks.json': statement(APP_PACKAGE, []) })))
      .toMatch(/missing the app's certificate/);
    expect(assetLinksProblem(root({ '.well-known/assetlinks.json':
      statement(APP_PACKAGE, [...APP_CERTS, APP_CERTS[0].toLowerCase()]) }))).toMatch(/upper-case/);
  });
  it('firebase.json deploys .well-known (it used to ignore every dotfile)', () => {
    const fb = JSON.parse(fs.readFileSync(path.join(SITE, 'firebase.json'), 'utf8'));
    const ignore: string[] = fb.hosting.ignore;
    expect(ignore.some((g) => g.includes('/.') || g.startsWith('.'))).toBe(false);
  });
  it('finds stray dotfiles, but not the asset links', () => {
    const d = root({ '.well-known/assetlinks.json': '[]', 'a/.env': 'x', '.git/HEAD': 'x', '.well-known/x': 'x', 'b/c.js': '' });
    expect(strayDotfiles(d).sort()).toEqual(['.git', '.well-known/x', 'a/.env']);
  });
});
