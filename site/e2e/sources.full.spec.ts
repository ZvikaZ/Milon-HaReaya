import { expect, test } from '@playwright/test';

// S1 (docs/plan-source-abbreviations.md): in the reader, a source that names a book is marked; a tap opens its card
// with the book's line from the abbreviation lists; "כל הקיצורים" opens the list.
test('a source opens its card with the book\'s full name; the list opens from it', async ({ page }) => {
  await page.goto('/#/c/30');
  const src = page.locator('.reader .src.bk').filter({ hasText: 'א"ק' }).first();
  await expect(src).toBeVisible({ timeout: 20_000 });
  await src.scrollIntoViewIfNeeded();
  await src.click();
  const card = page.locator('.sheet-src');
  await expect(card).toBeVisible();
  await expect(card.locator('.srcs li').first()).toContainText('אורות הקודש');
  await expect(card.locator('.srcs .grp').first()).toHaveText('הראי"ה');
  await expect(card.locator('.sh-sec')).toHaveText(/^מקור מכתבי הראי"ה/);
  await page.screenshot({ path: test.info().outputPath('card.png') });
  await card.getByRole('button', { name: /כל הקיצורים/ }).click();
  await expect(page).toHaveURL(/#\/e\//);
  await expect(page.locator('article.e', { hasText: 'אורות הקודש, כרך א' }).first()).toBeVisible({ timeout: 15_000 });
});

// the user, 21/11/2026: "show it also on hover"; "שם XX means the same book referenced in previous citation"
test('wide: the mouse resting on a source opens its card; "[שם …]" after a book names that book', async ({ page }, info) => {
  test.skip(info.project.name !== 'wide-full', 'hover: a wide screen with a mouse');
  await page.goto('/#/c/30');
  const src = page.locator('.reader .src.bk').filter({ hasText: 'א"ק' }).first();
  await expect(src).toBeVisible({ timeout: 20_000 });
  await src.scrollIntoViewIfNeeded();
  await src.hover();
  const card = page.locator('.sheet-src');
  await expect(card).toBeVisible();
  await expect(card.locator('.srcs li').first()).toContainText('אורות הקודש');
  await page.mouse.move(5, 5);
  await expect(card).toHaveCount(0, { timeout: 5_000 });

  // a "שם" source marked: its card says it is the book before
  const same = page.locator('.reader .src.bk').filter({ hasText: /\[(עפ"י )?שם / }).first();
  await expect(same).toBeAttached();
  await same.scrollIntoViewIfNeeded();
  await same.click();
  await expect(page.locator('.sheet-src .srcs li .ab').first()).toHaveText('שם');
  await expect(page.locator('.sheet-src .srcs li .bt').first()).toContainText('המקור הקודם');
});
