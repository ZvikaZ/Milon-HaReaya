import { expect, test } from '@playwright/test';

// the phone apps at the start page's foot (the user, 14/12/2026; the App Store since 25/12/2026), within the screen
test('the phone apps: Google Play and the App Store', async ({ page }, info) => {
  await page.goto('/#/');
  const apps = page.locator('.apps');
  await expect(apps.locator('a', { hasText: 'אנדרואיד' })).toHaveAttribute('href', /play\.google\.com.*com\.haramaty\.zvika\.milon/);
  const iphone = apps.locator('a', { hasText: 'אייפון ואייפד' });
  await expect(iphone).toHaveAttribute('href', 'https://apps.apple.com/il/app/id6846712872?l=he');
  await expect(iphone).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await iphone.scrollIntoViewIfNeeded();
  await page.screenshot({ path: info.outputPath('apps.png') });
});
