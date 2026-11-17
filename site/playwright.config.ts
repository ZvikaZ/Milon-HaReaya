import { defineConfig } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));   // the package is an ES module

// Layer 4 of docs/site-tests.md: the site in a real browser (layout, scrolling, the mouse, fonts). It drives the
// Chrome installed on the machine (channel 'chrome'), so Playwright downloads no browser. A production build is
// served by `vite preview`: the spec book's (dist-spec, port 4183), and the full book's when parser/webdata exists
// (dist-full, port 4184; the tests named *.full.spec.ts).
//   npm --prefix site run e2e
// A deployed site instead (the full book's tests only, nothing built or served here):
//   MILON_URL=https://milonhareaya--preview-uzu4bvad.web.app npm --prefix site run e2e
// not vite's usual 4173/4174, which other projects on the machine use
const SPEC = 4183, BOOK = 4184;
const REMOTE = process.env.MILON_URL;
const FULL = !!REMOTE || fs.existsSync(path.resolve(__dirname, '../parser/webdata/toc.json'));
const bookURL = REMOTE || 'http://localhost:' + BOOK;
const vite = path.resolve(__dirname, 'node_modules/vite/bin/vite.js');
// each server builds its book first (Playwright starts the servers before anything else), then serves the build
const node = `"${process.execPath}" "${vite}"`;
const serve = (dir: string, port: number, data?: string) => ({
  command: `${node} build --outDir ${dir} --emptyOutDir --logLevel warn && ${node} preview --outDir ${dir} --port ${port} --strictPort`,
  env: data ? { MILON_DATA: data } : {},
  cwd: __dirname, port, reuseExistingServer: false, timeout: 180_000,
});
const phone = { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, deviceScaleFactor: 2 };
const wide = { viewport: { width: 1366, height: 860 } };

export default defineConfig({
  testDir: 'e2e',
  timeout: 30_000,
  workers: 4,
  reporter: [['list']],
  use: { channel: 'chrome', locale: 'he-IL', trace: 'retain-on-failure' },
  webServer: REMOTE ? [] : [serve('dist-spec', SPEC, 'test/fixtures/spec-webdata'), ...(FULL ? [serve('dist-full', BOOK)] : [])],
  projects: [
    ...(REMOTE ? [] : [
      { name: 'phone', testIgnore: /\.full\.spec\.ts$/, use: { ...phone, baseURL: 'http://localhost:' + SPEC } },
      { name: 'wide', testIgnore: /\.full\.spec\.ts$/, use: { ...wide, baseURL: 'http://localhost:' + SPEC } },
    ]),
    ...(FULL ? [
      { name: 'phone-full', testMatch: /\.full\.spec\.ts$/, use: { ...phone, baseURL: bookURL } },
      { name: 'wide-full', testMatch: /\.full\.spec\.ts$/, use: { ...wide, baseURL: bookURL } },
    ] : []),
  ],
});
