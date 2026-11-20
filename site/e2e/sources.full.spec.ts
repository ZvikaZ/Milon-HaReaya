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

// the user, 21/11/2026: "why the source shows so big? ... compare to the PDF": a source is smaller than the text of
// its line, also in a רצי"ה entry (src sm), a 7pt one (xs) and a Miriam one (t)
// Every kind the book has, from its data: each class combination of a source or a headword in any chunk (a size class
// on the same span overrode the role's size: sources as large as the text, רצי"ה headwords smaller than headwords)
test('in the whole book: a source of any kind smaller than its text, a headword of any kind larger', async ({ page }) => {
  const fs = await import('node:fs');
  const path = await import('node:path');
  const { fileURLToPath } = await import('node:url');
  const dir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../parser/webdata/chunks');
  const kinds = new Set<string>();
  for (const f of fs.readdirSync(dir)) {
    for (const m of fs.readFileSync(path.join(dir, f), 'utf8').matchAll(/class="((?:src|hw)(?: [^"]*)?)"/g)) kinds.add(m[1]);
  }
  expect(kinds.size, 'the book\'s kinds were read').toBeGreaterThan(5);
  await page.goto('/#/c/30');
  await expect(page.locator('.reader p').first()).toBeAttached({ timeout: 20_000 });
  const wrong = await page.evaluate((list) => {
    const p = document.createElement('p');
    document.querySelector('.reader')!.appendChild(p);
    const base = parseFloat(getComputedStyle(p).fontSize);
    const out: string[] = [];
    for (const k of list) {
      const s = document.createElement(k.startsWith('hw') ? 'b' : 'span');
      s.className = k;
      s.textContent = 'אבג';
      p.appendChild(s);
      const r = parseFloat(getComputedStyle(s).fontSize) / base;
      if (k.startsWith('src') ? r > 0.8 : r < 1.05) out.push(`${k}: ${r.toFixed(2)}`);
    }
    p.remove();
    return out;
  }, [...kinds]);
  expect(wrong).toEqual([]);
});

test('every source is smaller than its paragraph\'s text', async ({ page }) => {
  await page.goto('/#/c/30');
  await expect(page.locator('.reader .src.sm').first()).toBeAttached({ timeout: 20_000 });
  const big = await page.locator('.reader .src').evaluateAll((els) => els
    .filter((e) => parseFloat(getComputedStyle(e).fontSize) > 0.8 * parseFloat(getComputedStyle(e.closest('p')!).fontSize))
    .map((e) => e.className + ' ' + (e.textContent || '').slice(0, 12)));
  expect(big).toEqual([]);
});
