// The Android app (android/, a Trusted Web Activity, docs/plan-android-twa.md) shows the site without a URL bar only
// while /.well-known/assetlinks.json names its package and the certificate its installs are signed with. A deploy
// without the file, or with a wrong one, does not break the app: every phone shows it with a URL bar. So the deploy
// build checks the file it ships (dist/.well-known/assetlinks.json, copied by Vite from public/).
import fs from 'node:fs';
import path from 'node:path';

export const APP_PACKAGE = 'com.haramaty.zvika.milon';
// The SHA-256 of the certificates the app's installs carry: the release key (android/key/zvika.keystore, alias
// Zvika: `gradlew signingReport`). Play does not re-sign the app (Play Console, Protected with Play, Play Store
// protection: "Releases not signed by Play", 19/11/2026), so installs from Play carry this key. If Play app signing
// is ever turned on, its app-signing key's SHA-256 joins this list and assetlinks.json.
export const APP_CERTS = [
  'FE:34:8F:75:DE:80:FD:34:2C:78:88:FD:84:52:04:11:06:28:27:3C:3A:B7:CD:A5:D3:F7:38:06:49:F3:F7:69',
];
const RELATION = 'delegate_permission/common.handle_all_urls';
const FINGERPRINT = /^([0-9A-F]{2}:){31}[0-9A-F]{2}$/;

/** What is wrong with the asset links under `root` (public/ or dist/), or null. */
export function assetLinksProblem(root: string): string | null {
  const file = path.join(root, '.well-known', 'assetlinks.json');
  let links: unknown;
  try {
    links = JSON.parse(fs.readFileSync(file, 'utf8'));
  } catch (e) {
    return file + ': cannot be read (' + String(e) + '): the Android app would show a URL bar';
  }
  if (!Array.isArray(links)) return file + ': not a list of statements';
  const app = links.find((s) => s && s.target && s.target.namespace === 'android_app'
    && s.target.package_name === APP_PACKAGE && Array.isArray(s.relation) && s.relation.includes(RELATION));
  if (!app) return file + ': no ' + RELATION + ' statement for ' + APP_PACKAGE;
  const certs: unknown = app.target.sha256_cert_fingerprints;
  if (!Array.isArray(certs) || !certs.every((c) => typeof c === 'string' && FINGERPRINT.test(c))) {
    return file + ': sha256_cert_fingerprints must be upper-case SHA-256 fingerprints (AA:BB:...)';
  }
  const missing = APP_CERTS.filter((c) => !certs.includes(c));
  if (missing.length) return file + ': missing the app\'s certificate ' + missing.join(', ');
  return null;
}

/** Dotfiles in `dir` other than .well-known/assetlinks.json: firebase.json no longer ignores dotfiles. */
export function strayDotfiles(dir: string): string[] {
  const out: string[] = [];
  const walk = (d: string, rel: string) => {
    for (const e of fs.readdirSync(d, { withFileTypes: true })) {
      const r = rel ? rel + '/' + e.name : e.name;
      if (e.isDirectory()) {
        if (e.name.startsWith('.') && r !== '.well-known') out.push(r);
        else walk(path.join(d, e.name), r);
      } else if (e.name.startsWith('.') || (r.startsWith('.well-known/') && r !== '.well-known/assetlinks.json')) {
        out.push(r);
      }
    }
  };
  walk(dir, '');
  return out;
}
