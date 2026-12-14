import { expect, test, type Page } from '@playwright/test';
import path from 'node:path';

// playwright.appstore.config.ts: the App Store's pictures, the app's pages with a fake Capacitor bridge.
const settle = (page: Page, ms = 1200) => page.waitForLoadState('networkidle').then(() => page.waitForTimeout(ms));

test('App Store pictures', async ({ page }, info) => {
  const shot = (name: string) => page.screenshot({
    path: path.resolve(process.cwd(), '../ios/store/screenshots', info.project.name + '-' + name + '.jpg'),
    type: 'jpeg', quality: 95 });   // JPEG: App Store Connect may refuse a PNG with an alpha channel
  await page.addInitScript(() => {
    const ok = () => Promise.resolve({ value: null });
    (window as unknown as Record<string, unknown>).Capacitor = {
      isNativePlatform: () => true,
      Plugins: { Share: { share: ok }, SystemBars: { setStyle: ok }, Preferences: { get: ok, set: ok }, Milon: { addListener: ok } },
    };
  });

  await page.goto('/#/');
  await expect(page.locator('.home .contents h2')).toBeVisible();
  await settle(page);
  await shot('1-contents');

  await page.goto('/#/search?q=' + encodeURIComponent('אמונה'));
  await expect(page.locator('.results')).toHaveAttribute('aria-busy', 'false', { timeout: 20_000 });
  await settle(page);
  await shot('2-search');

  // the first of אמונה's entries, and a reference in it opened in its card
  await page.locator('.sugg button.grp').first().click();
  await page.locator('.sugg .members a').first().click();
  await expect(page.locator('article.e .hw').first()).toBeVisible({ timeout: 20_000 });
  await settle(page);
  await shot('3-reading');

  const at = await page.locator('.reader a.x[data-to]').evaluateAll((as) => as.findIndex((a) => {
    const r = a.getBoundingClientRect();
    return r.top > 80 && r.bottom < innerHeight * 0.45;
  }));
  expect(at).toBeGreaterThanOrEqual(0);
  await page.locator('.reader a.x[data-to]').nth(at).click();
  await expect(page.locator('.sheet-ref')).toBeVisible();
  await settle(page);
  await shot('4-reference');
});
