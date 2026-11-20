import { expect, test } from '@playwright/test';

// S1 (docs/plan-source-abbreviations.md): in the reader, a source that names a book is marked; a tap opens its card
// with the book's line from the abbreviation lists; "כל הקיצורים" opens the list; "[שם …]" is not marked.
test('a source opens its card with the book\'s full name; the list opens from it', async ({ page }) => {
  await page.goto('/#/c/30');
  const src = page.locator('.reader .src.bk').filter({ hasText: 'א"ק' }).first();
  await expect(src).toBeVisible({ timeout: 20_000 });
  expect(await page.locator('.reader .src').filter({ hasText: /^\s*\[שם / }).evaluateAll((els) => els.filter((e) => e.classList.contains('bk')).length)).toBe(0);
  await src.scrollIntoViewIfNeeded();
  await src.click();
  const card = page.locator('.sheet-src');
  await expect(card).toBeVisible();
  await expect(card.locator('.srcs li').first()).toContainText('אורות הקודש');
  await expect(card.locator('.srcs .grp').first()).toHaveText('כתבי הראי"ה');
  await page.screenshot({ path: test.info().outputPath('card.png') });
  await card.getByRole('button', { name: /כל הקיצורים/ }).click();
  await expect(page).toHaveURL(/#\/e\//);
  await expect(page.locator('article.e', { hasText: 'אורות הקודש, כרך א' }).first()).toBeVisible({ timeout: 15_000 });
});
