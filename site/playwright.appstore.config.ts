// The App Store listing's pictures (docs/plan-ios-app.md 7), at Apple's sizes: iPhone 6.9" 1320×2868 and iPad 13"
// 2064×2752, from the iPhone app's own pages (ios/build/www, ios/build.sh step 2) in WebKit. Not a test.
//   npm --prefix site run appstore-shots     -> ios/store/screenshots/ (gitignored)
import { defineConfig } from '@playwright/test';
import ios from './playwright.ios.config';

const phone = { isMobile: true, hasTouch: true, userAgent: ios.use!.userAgent };
export default defineConfig({
  ...ios,
  testMatch: /appstore\.shots\.ts$/,
  timeout: 120_000,
  projects: [
    { name: 'iphone', use: { ...phone, viewport: { width: 440, height: 956 }, deviceScaleFactor: 3 } },
    { name: 'ipad', use: { ...phone, viewport: { width: 1032, height: 1376 }, deviceScaleFactor: 2 } },
  ],
});
