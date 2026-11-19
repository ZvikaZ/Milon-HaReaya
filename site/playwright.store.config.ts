// The Play Store listing's pictures (docs/plan-android-twa.md 6): phone screenshots at 1080×1920 and the 1024×500
// feature graphic, taken from the site itself. Not a test.
//   npm --prefix site run store-shots
// The pictures go to site/test-results/store/ (gitignored) for a look; then into the listing
// (android/app/src/main/play/listings/iw-IL/graphics/, gitignored) and `gradlew publishReleaseListing`.
import { defineConfig } from '@playwright/test';
import { LIVE_URL } from './playwright.config';

export default defineConfig({
  testDir: 'e2e',
  testMatch: /store\.shots\.ts$/,
  timeout: 120_000,
  workers: 1,
  reporter: [['list']],
  use: {
    channel: 'chrome', locale: 'he-IL', baseURL: LIVE_URL,
    viewport: { width: 360, height: 640 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true,
  },
});
