import { expect, test, type Page } from '@playwright/test';

// Search as you type on the full book, in a real browser: letter by letter, as a person types (the user, 17/11:
// "something in search while typing doesn't work well").
const WORD = 'אמונה';

async function box(page: Page, wide: boolean) {
  if (wide) return page.locator('.searchpill input');
  await page.goto('/#/search');
  return page.locator('.sbox input');
}

for (const delay of [150, 30]) {
  test(`typing letter by letter (${delay} ms a letter): the box, the address and the results follow`, async ({ page }, info) => {
    const errors: string[] = [];
    page.on('pageerror', (e) => errors.push(e.message));
    page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
    const wide = info.project.name.startsWith('wide');
    await page.goto('/#/');
    const input = await box(page, wide);
    await input.click();
    for (let i = 0; i < WORD.length; i++) {
      const typed = WORD.slice(0, i + 1);
      await page.keyboard.type(WORD[i]);
      // at once (no waiting for a pause): the headwords are this query's; the text's hits are this query's or
      // marked as the previous letters' (until 17/11 the screen showed the previous letters' results for a moment)
      const now = await page.evaluate((w) => {
        const rows = Array.from(document.querySelectorAll('.sugg .t')).map((e) => e.textContent!.replace(/["'״׳]/g, ''));
        const hits = document.querySelector('.results section.hits');
        return { rows, stale: hits ? hits.classList.contains('stale') : null, h2: hits ? hits.querySelector('h2')!.textContent : '' };
      }, typed);
      if (i > 0) expect(now.rows.length, 'the headwords for ' + typed).toBeGreaterThan(0);
      for (const r of now.rows) expect(r.replace(/[֑-ׇ]/g, '').startsWith(typed.slice(0, 1))).toBe(true);
      if (now.stale) expect(now.h2).toBe('בכל הטקסט');      // no count for hits that are not this query's
      await page.waitForTimeout(delay);
      await expect(input).toBeFocused();
      await expect(input).toHaveValue(typed);
    }
    await expect(page).toHaveURL(new RegExp('#/search\\?q=' + encodeURIComponent(WORD) + '$'));
    // the headwords: the first starts with the word; the text's hits are for this word, not an earlier prefix
    const first = page.locator('.sugg li').first();
    await expect(first).toBeVisible();
    await expect(first.locator('.t')).toHaveText(new RegExp('^' + WORD));
    // many entries are named אמונה: still the headwords that go on from it have their rows (until 17/11 one row)
    expect(await page.locator('.sugg li').count()).toBeGreaterThan(1);
    await expect(page.locator('.spin')).toHaveCount(0);
    await expect(page.locator('.results section.hits')).not.toHaveClass(/stale/);
    const marks = await page.locator('.hit mark').allTextContents();
    expect(marks.length).toBeGreaterThan(0);
    for (const m of marks) expect(m).toContain(WORD.slice(0, 3));
    // deleting back to empty shows the start screen again
    for (let i = 0; i < WORD.length; i++) await page.keyboard.press('Backspace');
    await expect(input).toHaveValue('');
    await expect(page.locator('.sugg')).toHaveCount(0);
    expect(errors).toEqual([]);
  });
}
