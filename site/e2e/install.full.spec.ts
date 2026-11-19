import { expect, test } from '@playwright/test';

// docs/plan-iphone-install.md: on an iPhone the start page says how to add the app to the home screen; ✕ closes it
// for good. Chrome with an iPhone's user agent (real WebKit tests are their own item in docs/status.md).
test.use({
  userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1',
});

test('the iPhone hint: under the continue card, no sideways scroll, closed for good', async ({ page }, info) => {
  test.skip(info.project.name !== 'phone-full', 'a phone screen');
  await page.goto('/#/');
  expect(await page.evaluate(() => navigator.userAgent)).toContain('iPhone');
  const hint = page.locator('.ioshint');
  await expect(hint).toBeVisible();
  await expect(hint).toContainText('למסך הבית');
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  // the card fits: its text at most 3 lines on a 390-px phone (title + 2)
  const h = (await hint.boundingBox())!.height;
  expect(h).toBeLessThan(110);
  // the share icon inside the line of text, not on a line of its own (the icons' style is a block, which made it
  // 4 lines): the text is at most 3 lines of 21 px
  expect((await hint.locator('p').boundingBox())!.height).toBeLessThan(3 * 21 + 4);
  await page.screenshot({ path: info.outputPath('hint.png') });
  await hint.locator('.close').click();
  await expect(hint).toHaveCount(0);
  await page.reload();
  await expect(page.locator('.continue')).toBeVisible();
  await expect(page.locator('.ioshint')).toHaveCount(0);
});
