import { defineConfig, devices } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));   // the package is an ES module

// Layer 4 of docs/site-tests.md: the site in a real browser (layout, scrolling, the mouse, fonts). It drives the
// Chrome installed on the machine (channel 'chrome'), so Playwright downloads no browser. A production build is
// served by `vite preview`: the spec book's (dist-spec, port 4183), and the full book's when parser/webdata exists
// (dist-full, port 4184; the tests named *.full.spec.ts).
//   npm --prefix site run e2e
// A deployed site instead (the full book's tests only, nothing built or served here): the preview channel or the
// site itself, each by its own config (playwright.preview.config.ts, playwright.live.config.ts), so the command
// sets no variable (a shell that sets one asks for permission). Any other address: MILON_URL=<url>.
//   npm --prefix site run e2e:preview [-- e2e/<file> -g "<name>"]
//   npm --prefix site run e2e:live
// not vite's usual 4173/4174, which other projects on the machine use
const SPEC = 4183, BOOK = 4184;
export const PREVIEW_URL = 'https://milonhareaya--preview-uzu4bvad.web.app';
export const LIVE_URL = 'https://milonhareaya.web.app';

const vite = path.resolve(__dirname, 'node_modules/vite/bin/vite.js');
// each server builds its book first (Playwright starts the servers before anything else), then serves the build
const node = `"${process.execPath}" "${vite}"`;
const serve = (dir: string, port: number, data?: string) => ({
  command: `${node} build --outDir ${dir} --emptyOutDir --logLevel warn && ${node} preview --outDir ${dir} --port ${port} --strictPort`,
  env: data ? { MILON_DATA: data } : {},
  cwd: __dirname, port, reuseExistingServer: false, timeout: 180_000,
});
const phone = { channel: 'chrome', viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, deviceScaleFactor: 2 };
const wide = { channel: 'chrome', viewport: { width: 1366, height: 860 } };

// remote: a deployed site's address, or none (the builds served here)
export function config(remote = process.env.MILON_URL) {
  const full = !!remote || fs.existsSync(path.resolve(__dirname, '../parser/webdata/toc.json'));
  const bookURL = remote || 'http://localhost:' + BOOK;
  return defineConfig({
    testDir: 'e2e',
    timeout: 30_000,
    // a deployed site: one test at a time. Four at once each load the full book's search over the network, and on a
    // slow link (18/11/2026, ~700 KB/s) most timed out, on the unchanged main site too
    workers: remote ? 1 : 4,
    reporter: [['list']],
    use: { locale: 'he-IL', trace: 'retain-on-failure' },
    webServer: remote ? [] : [serve('dist-spec', SPEC, 'test/fixtures/spec-webdata'), ...(full ? [serve('dist-full', BOOK)] : [])],
    projects: [
      ...(remote ? [] : [
        { name: 'phone', testIgnore: /\.full\.spec\.ts$/, use: { ...phone, baseURL: 'http://localhost:' + SPEC } },
        { name: 'wide', testIgnore: /\.full\.spec\.ts$/, use: { ...wide, baseURL: 'http://localhost:' + SPEC } },
      ]),
      ...(full ? [
        { name: 'phone-full', testMatch: /\.full\.spec\.ts$/, use: { ...phone, baseURL: bookURL } },
        { name: 'wide-full', testMatch: /\.full\.spec\.ts$/, use: { ...wide, baseURL: bookURL } },
        // an iPhone: Playwright's WebKit (Safari's engine; `npx playwright install webkit`, ~60 MB) with an iPhone's
        // screen, touch and user agent. Not Safari itself: no home screen, no iOS storage rules.
        { name: 'iphone-full', testMatch: /\.full\.spec\.ts$/, use: { ...devices['iPhone 13'], baseURL: bookURL } },
      ] : []),
    ],
  });
}

export default config();
