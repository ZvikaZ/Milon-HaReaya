import { defineConfig, devices } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

// The iPhone app's pages (docs/plan-ios-app.md 6): its build (ios/build/www, the site with the whole book, made by
// ios/build.sh step 2) in WebKit, Safari's engine, with a fake Capacitor bridge (e2e/app.ios.ts). Not the app
// itself: that is the simulator's test on GitHub (ios/sim_test.sh).
//   npm --prefix site run e2e:ios
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const WWW = path.resolve(__dirname, '../ios/build/www');
if (!fs.existsSync(path.join(WWW, 'index.html'))) throw new Error(WWW + ' has no build: ios/build.sh step 2 makes it');
const PORT = 4191;
const vite = path.resolve(__dirname, 'node_modules/vite/bin/vite.js');

export default defineConfig({
  testDir: 'e2e',
  testMatch: /app\.ios\.ts$/,
  timeout: 60_000,
  workers: 1,
  reporter: [['list']],
  use: { ...devices['iPhone 13'], locale: 'he-IL', baseURL: 'http://localhost:' + PORT },
  webServer: {
    command: `"${process.execPath}" "${vite}" preview --outDir "${WWW}" --port ${PORT} --strictPort`,
    cwd: __dirname, port: PORT, reuseExistingServer: false, timeout: 60_000,
  },
});
