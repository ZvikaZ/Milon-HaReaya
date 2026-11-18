import { expect, test, type Page } from '@playwright/test';

// Search as you type on the full book, in a real browser: letter by letter, as a person types (the user, 17/11:
// "something in search while typing doesn't work well"). Run on the deployed site too (MILON_URL, playwright.config):
// there, until 17/11 evening, the first letters found nothing for a second, with no sign of loading.
const WORD = 'אמונה';

// the box a person types in: on phones the search screen's, on wide screens the header's
async function box(page: Page, wide: boolean) {
  if (wide) return page.locator('.searchpill input');
  await page.goto('/#/search');
  return page.locator('.sbox input');
}

// what the screen shows right now (no waiting)
const screen = (page: Page) => page.evaluate(() => {
  const rows = Array.from(document.querySelectorAll('.sugg .t')).map((e) => e.textContent!.replace(/["'״׳]/g, ''));
  const hits = document.querySelector('.results section.hits');
  return {
    rows, loading: !!document.querySelector('.results .loading'),
    stale: hits ? hits.classList.contains('stale') : null, h2: hits ? hits.querySelector('h2')!.textContent : '',
  };
});

// after the last letter: the word's headwords, its hits, nothing loading; Backspace back to the start screen
async function theEnd(page: Page, input: ReturnType<Page['locator']>, errors: string[]) {
  await expect(page).toHaveURL(new RegExp('#/search\\?q=' + encodeURIComponent(WORD) + '$'));
  const first = page.locator('.sugg li').first();
  await expect(first).toBeVisible();
  await expect(first.locator('.t')).toHaveText(new RegExp('^' + WORD));
  // many entries are named אמונה: still the headwords that go on from it have their rows (until 17/11 one row)
  expect(await page.locator('.sugg li').count()).toBeGreaterThan(1);
  await expect(page.locator('.spin')).toHaveCount(0);
  await expect(page.locator('.results .loading')).toHaveCount(0);
  await expect(page.locator('.results section.hits')).not.toHaveClass(/stale/);
  const marks = await page.locator('.hit mark').allTextContents();
  expect(marks.length).toBeGreaterThan(0);
  for (const m of marks) expect(m).toContain(WORD.slice(0, 3));
  for (let i = 0; i < WORD.length; i++) await page.keyboard.press('Backspace');
  await expect(input).toHaveValue('');
  await expect(page.locator('.sugg')).toHaveCount(0);
  expect(errors).toEqual([]);
}

function watch(page: Page) {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  return errors;
}

for (const delay of [150, 30]) {
  test(`typing letter by letter (${delay} ms a letter), the search loaded: every letter's results at once`, async ({ page }, info) => {
    const errors = watch(page);
    const wide = info.project.name.startsWith('wide');
    await page.goto('/#/search');
    await expect(page.locator('.results')).toHaveAttribute('aria-busy', 'false', { timeout: 15_000 });
    const input = wide ? page.locator('.searchpill input') : page.locator('.sbox input');
    await input.click();
    for (let i = 0; i < WORD.length; i++) {
      const typed = WORD.slice(0, i + 1);
      await page.keyboard.type(WORD[i]);
      // at once (no waiting for a pause): the headwords are this query's; the text's hits are this query's or
      // marked as the previous letters' (until 17/11 the screen showed the previous letters' results for a moment)
      const now = await screen(page);
      if (i > 0) expect(now.rows.length, 'the headwords for ' + typed).toBeGreaterThan(0);
      for (const r of now.rows) expect(r.replace(/[֑-ׇ]/g, '').startsWith(typed.slice(0, 1))).toBe(true);
      if (now.stale) expect(now.h2).toBe('בכל הטקסט');      // no count for hits that are not this query's
      await page.waitForTimeout(delay);
      await expect(input).toBeFocused();
      await expect(input).toHaveValue(typed);
    }
    await theEnd(page, input, errors);
  });
}

test('typing at once on a first visit: "loading" until the search arrives, then the results of all that was typed', async ({ page }, info) => {
  const errors = watch(page);
  const wide = info.project.name.startsWith('wide');
  await page.goto('/#/');
  const input = await box(page, wide);
  await input.click();
  for (let i = 0; i < WORD.length; i++) {
    const typed = WORD.slice(0, i + 1);
    await page.keyboard.type(WORD[i]);
    const now = await screen(page);
    // never a blank screen: the headwords of this query, or the notice that the search is loading
    if (i > 0) expect(now.loading || now.rows.length > 0, 'something shown for ' + typed).toBe(true);
    for (const r of now.rows) expect(r.replace(/[֑-ׇ]/g, '').startsWith(typed.slice(0, 1))).toBe(true);
    await page.waitForTimeout(30);
  }
  await expect(input).toHaveValue(WORD);
  await theEnd(page, input, errors);
});

// The user's example (17/11): "לשם רמחל" finds exactly those two words, רמח"ל too, the closest first. Typed as a
// person types it, the gershayim of רמח"ל included; then the switch takes the quotes away, and the inexact search
// finds at least as much.
test('exact search: "לשם רמח"ל" typed in quotes, then the switch', async ({ page }, info) => {
  const errors = watch(page);
  const wide = info.project.name.startsWith('wide');
  await page.goto('/#/search');
  await expect(page.locator('.results')).toHaveAttribute('aria-busy', 'false', { timeout: 15_000 });
  const input = wide ? page.locator('.searchpill input') : page.locator('.sbox input');
  await input.click();
  const positions = page.waitForRequest(/\/data\/pos\/[0-9a-f]+\.json/, { timeout: 10_000 });
  await page.keyboard.type('"לשם רמח"ל"', { delay: 40 });
  await positions;
  const sw = page.locator('.smode .exact');
  await expect(sw).toHaveAttribute('aria-pressed', 'true');
  const hits = page.locator('.results section.hits');
  await expect(hits).not.toHaveClass(/stale/);
  await expect(page.locator('.spin')).toHaveCount(0);
  const count = async () => Number(/\((?:\d+ הראשונים מתוך )?(\d+)\)/.exec((await hits.locator('h2').textContent()) || '')![1]);
  const exact = await count();
  expect(exact).toBeGreaterThan(0);
  // the marked words are the two words as written, maybe behind a prefix letter: never שם alone, never לשמה
  const marks = (await page.locator('.hit mark').allTextContents()).map((m) => m.replace(/["'״׳]/g, '').replace(/[^א-ת]/g, ''));
  for (const m of marks) expect(/^[והבלמשכ]{0,2}(לשם|רמחל)$/.test(m), m).toBe(true);
  await page.screenshot({ path: info.outputPath('exact.png') });
  const hrefs = () => page.locator('a.hit').evaluateAll((as) => as.map((a) => a.getAttribute('href')));
  const exactHits = await hrefs();
  // the switch off = the query as the user types it, without quotes (18/11): the exact hits first, then a line,
  // then the looser ones
  await sw.click();
  await expect(page).toHaveURL(new RegExp('#/search\\?q=' + encodeURIComponent('לשם רמח"ל') + '$'));
  await expect(sw).toHaveAttribute('aria-pressed', 'false');
  await expect(hits).not.toHaveClass(/stale/);
  await expect(page.locator('.spin')).toHaveCount(0);
  expect(await count()).toBeGreaterThan(exact);
  expect((await hrefs()).slice(0, exactHits.length).sort()).toEqual(exactHits.slice().sort());
  await expect(page.locator('.hits h3.tier')).toHaveText('גם בצורות אחרות');
  await page.screenshot({ path: info.outputPath('loose.png') });
  expect(errors).toEqual([]);
});

// #9 (docs/plan-typos.md): "אחבה" (ח for ה) shows אהבה among the headwords one typo away; "גאולע" finds nothing in
// the text, and "האם התכוונת" offers גאולה, whose click searches it
test('one typo: the headword under "בכתיב קרוב"; "האם התכוונת" when the text finds nothing', async ({ page }, info) => {
  const errors = watch(page);
  const wide = info.project.name.startsWith('wide');
  await page.goto('/#/search');
  await expect(page.locator('.results')).toHaveAttribute('aria-busy', 'false', { timeout: 15_000 });
  const input = wide ? page.locator('.searchpill input') : page.locator('.sbox input');
  await input.click();
  await page.keyboard.type('אחבה', { delay: 60 });
  await expect(page.locator('.results section h3.tier').first()).toHaveText('בכתיב קרוב');
  const rows = page.locator('ul.sugg.near li .t');
  await expect(rows.first()).toBeVisible();
  expect(await rows.count()).toBeLessThanOrEqual(3);
  expect((await rows.allTextContents()).map((t) => t.replace(/["'״׳]/g, ''))).toContain('אהבה');
  await expect(page.locator('.spin')).toHaveCount(0);
  await page.screenshot({ path: info.outputPath('near.png') });
  await input.fill('');
  await input.click();
  await page.keyboard.type('גאולע', { delay: 60 });
  const dym = page.locator('.dym');
  await expect(dym).toContainText('האם התכוונת');
  const fix = dym.getByRole('button', { name: 'גאולה', exact: true });
  await expect(fix).toBeVisible();
  await expect(page.locator('.spin')).toHaveCount(0);
  await page.screenshot({ path: info.outputPath('dym.png') });
  await fix.click();
  await expect(page).toHaveURL(new RegExp('#/search\\?q=' + encodeURIComponent('גאולה') + '$'));
  await expect(page.locator('a.hit').first()).toBeVisible();
  await expect(dym).toHaveCount(0);
  expect(errors).toEqual([]);
});

test('the search\'s files load by themselves once the app is idle', async ({ page }) => {
  const got = page.waitForRequest(/\/data\/search\/heads\.json/, { timeout: 10_000 });
  await page.goto('/#/');
  await got;
});
