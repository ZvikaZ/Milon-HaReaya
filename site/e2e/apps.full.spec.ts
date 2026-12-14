import { expect, test } from '@playwright/test';

// the phone apps at the start page's foot (the user, 14/12/2026): the iPhone row opens to its steps, within the screen
test('the phone apps: Google Play, and the iPhone steps on a tap', async ({ page }, info) => {
  await page.goto('/#/');
  const apps = page.locator('.apps');
  await expect(apps.locator('a', { hasText: 'אנדרואיד' })).toHaveAttribute('href', /play\.google\.com.*com\.haramaty\.zvika\.milon/);
  const join = apps.locator('a[href="https://testflight.apple.com/join/EyKbUhKe"]');
  await expect(join).toBeHidden();
  await apps.locator('summary').click();
  await expect(join).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await join.scrollIntoViewIfNeeded();
  await page.screenshot({ path: info.outputPath('apps.png') });
});
