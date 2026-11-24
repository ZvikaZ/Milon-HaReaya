import fs from 'node:fs';
import path from 'node:path';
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
  // not an error of the site: the browser says a resize was reported a frame late (seen once in 7 runs, 24/11/2026)
  page.on('pageerror', (e) => { if (!/^ResizeObserver loop/.test(e.message)) errors.push(e.message); });
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  // which request, and why: the console says only "Failed to load resource" (19/11: such failures under load)
  page.on('requestfailed', (r) => errors.push('request failed: ' + r.url() + ' ' + (r.failure() || { errorText: '' }).errorText));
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
  // the switch is in the box typed in: the header's on wide screens (the user, 19/11: "why isn't it near the
  // search bar?"), and in view beside the text typed
  const sw = (wide ? page.locator('.searchpill') : page.locator('form.sbox')).locator('.exact');
  await expect(sw).toBeVisible();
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
  // the entries listed (a hit's link carries its query too: F8)
  const hrefs = () => page.locator('a.hit').evaluateAll((as) => as.map((a) => (a.getAttribute('href') || '').replace(/\?.*$/, '')));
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

// ---- F8 + #60 (docs/plan-result-text.md 8): a result shows the words found, and opens with them marked ----

async function searchFor(page: Page, wide: boolean, q: string) {
  await page.goto('/#/search');
  await expect(page.locator('.results')).toHaveAttribute('aria-busy', 'false', { timeout: 15_000 });
  const input = wide ? page.locator('.searchpill input') : page.locator('.sbox input');
  await input.click();
  await page.keyboard.type(q, { delay: 30 });
  await expect(page.locator('a.hit').first()).toBeVisible();
  await expect(page.locator('.results section.hits')).not.toHaveClass(/stale/);
  await expect(page.locator('.spin')).toHaveCount(0);
  return input;
}

// a word the book has in its notes only (its index postings all field 2), from the web data on disk: the data the
// site was built and deployed from (until 19/11 the page fetched the shards one by one, and a slow link failed it)
const WEBDATA = path.resolve(process.cwd(), '../parser/webdata');     // the tests run from site/
function noteOnly(): string {
  const read = (rel: string) => JSON.parse(fs.readFileSync(path.join(WEBDATA, rel), 'utf8'));
  for (const code of read('search/manifest.json') as string[]) {
    for (const [t, ps] of Object.entries(read('search/' + code + '.json') as Record<string, [number, number, number][]>)) {
      if (/^[א-ת]{5,}$/.test(t) && ps.length >= 1 && ps.length <= 3 && ps.every((p) => p[1] === 2)) return t;
    }
  }
  return '';
}

test('a word found in a note: the row shows the note, its number, the word; the click opens the note marked', async ({ page }, info) => {
  const errors = watch(page);
  const wide = info.project.name.startsWith('wide');
  const w = noteOnly();
  expect(w).not.toBe('');
  await searchFor(page, wide, '"' + w + '"');
  const row = page.locator('a.hit').first();
  const note = row.locator('.p-note');
  await expect(note).toBeVisible();
  await expect(note.locator('.n-lab')).toHaveText(/^הערה \S+$/);
  await expect(note.locator('mark').first()).toBeVisible();
  // set apart: smaller than the text, a rule on its start side
  const look = await note.evaluate((el) => {
    const s = getComputedStyle(el);
    const lead = el.parentElement!.querySelector('.p');
    return { size: parseFloat(s.fontSize), lead: lead ? parseFloat(getComputedStyle(lead).fontSize) : null, rule: s.borderInlineStartWidth };
  });
  if (look.lead !== null) expect(look.size).toBeLessThan(look.lead);
  expect(look.rule).toBe('2px');
  await page.screenshot({ path: info.outputPath('note-hit.png') });
  const num = ((await note.locator('.n-lab b').textContent()) || '').trim();
  await row.click();
  // the entry, then its note's card with the word marked; the address back to the entry alone
  const card = page.locator('.sh-text.note');
  await expect(card).toBeVisible({ timeout: 10_000 });
  await expect(card.locator('mark.qm').first()).toBeVisible();
  await expect(page).toHaveURL(/#\/e\/[^?]+$/);
  await page.screenshot({ path: info.outputPath('note-open.png') });
  expect(num).not.toBe('');
  expect(errors).toEqual([]);
});

test('on a phone (360 px): every row of the first ten shows a word found inside its clamp', async ({ page }, info) => {
  const errors = watch(page);
  await page.setViewportSize({ width: 360, height: 740 });
  await searchFor(page, false, 'לשם רמח"ל');     // a phone's screen in every project: the page's own box
  const rows = page.locator('a.hit');
  const n = Math.min(10, await rows.count());
  expect(n).toBeGreaterThan(0);
  for (let k = 0; k < n; k++) {
    const seen = await rows.nth(k).evaluate((a) => {
      // the found words: the passage's marks (after the "…" of the opening, or the note block)
      const boxes = Array.from(a.querySelectorAll('.p, .p-note'));
      let any = false;
      for (const b of boxes) {
        const r = b.getBoundingClientRect();
        for (const m of Array.from(b.querySelectorAll('mark'))) {
          const mr = m.getBoundingClientRect();
          any = any || (mr.top >= r.top - 1 && mr.bottom <= r.bottom + 1);
        }
      }
      return { any, text: a.textContent };
    });
    expect(seen.any, seen.text || '').toBe(true);
    expect(seen.text).not.toMatch(/…\s*…/);        // one "…" between the opening and the words found
  }
  // the words as typed, not their looser forms, where the entry has them (19/11: three ושם over the entry's לשם):
  // in the rows that hold both words as written, the marks of לשם are the word itself
  const tier = await page.locator('.results section.hits').evaluate((sec) => {
    const out: string[][] = [];
    for (const el of Array.from(sec.children)) {
      if (el.matches('h3.tier')) break;
      if (el.matches('a.hit')) out.push(Array.from(el.querySelectorAll('mark')).map((m) => m.textContent || ''));
    }
    return out;
  });
  expect(tier.length).toBeGreaterThan(0);
  for (const ms of tier) expect(ms.some((m) => /^[והבלמשכ]{0,2}(לשם|רמח"ל)/.test(m.replace(/['׳״]/g, (c) => (c === '״' ? '"' : c)))), ms.join(' ')).toBe(true);
  await page.screenshot({ path: info.outputPath('phone-rows.png'), fullPage: false });
  expect(errors).toEqual([]);
});

test('a text hit opens its entry with the words marked, the first mark in view after the neighbours load', async ({ page }, info) => {
  const errors = watch(page);
  const wide = info.project.name.startsWith('wide');
  await searchFor(page, wide, 'לשם רמח"ל');
  // the first row whose words are in the text (no note block): the hits holding both words as written come first
  const row = page.locator('a.hit:not(:has(.p-note))').first();
  const before = await page.locator('.results section.hits > *').evaluateAll((els) => {
    const i = els.findIndex((e) => e.matches('a.hit:not(:has(.p-note))'));
    return els.slice(0, i).some((e) => e.matches('h3.tier'));
  });
  expect(before, 'the row is among the hits holding both words as written').toBe(false);
  await row.click();
  await expect(page.locator('.reader mark.qm').first()).toBeAttached({ timeout: 10_000 });
  await expect(page).toHaveURL(/#\/e\/[^?]+$/);
  await page.waitForLoadState('networkidle');
  await page.waitForTimeout(400);
  const r = await page.locator('.reader mark.qm').first().evaluate((m) => {
    const b = m.getBoundingClientRect();
    return { top: b.top, bottom: b.bottom, h: window.innerHeight };
  });
  expect(r.top).toBeGreaterThanOrEqual(0);
  expect(r.bottom).toBeLessThanOrEqual(r.h);
  // the word itself, not a looser form, where the entry has it (19/11: a bare שם came first); this row's entry has
  // both words as written
  const firstMark = ((await page.locator('.reader mark.qm').first().textContent()) || '').replace(/״/g, '"');
  expect(firstMark).toMatch(/לשם|רמח"ל/);
  await page.screenshot({ path: info.outputPath('opened-marked.png') });
  // the next search's entry: the old marks are gone
  await page.goto('/#/search');
  await searchFor(page, wide, WORD);
  await page.locator('a.hit').first().click();
  await expect(page.locator('.reader mark.qm').first()).toBeAttached({ timeout: 10_000 });
  for (const m of await page.locator('.reader mark.qm').allTextContents()) expect(m).not.toMatch(/לשם|רמח/);
  expect(errors).toEqual([]);
});

test('the search\'s files load by themselves once the app is idle', async ({ page }) => {
  const got = page.waitForRequest(/\/data\/search\/heads\.json/, { timeout: 10_000 });
  await page.goto('/#/');
  await got;
});

// The user, 19/11 ("the second search result isn't highlighted"): "גרא" finds "גוריא דנורא בבית קדש הקדשים" by its
// headword alone (גוריא is גרא with its ו and י), and the row marked nothing. Every row of the first ten marks a word
// found, in its headword or its text.
test('every row marks a word found, in its headword when the text has none ("גרא")', async ({ page }) => {
  const errors = watch(page);
  await page.goto('/#/search?q=' + encodeURIComponent('גרא'));
  const hits = page.locator('.results section.hits');
  await expect(hits).toBeVisible({ timeout: 15_000 });
  await expect(hits).not.toHaveClass(/stale/);
  await expect(page.locator('.spin')).toHaveCount(0);
  const rows = page.locator('a.hit');
  const n = Math.min(10, await rows.count());
  expect(n).toBeGreaterThan(1);
  for (let i = 0; i < n; i++) {
    await expect(rows.nth(i).locator('mark').first(), 'row ' + i + ': ' + await rows.nth(i).locator('.h').textContent()).toBeVisible();
  }
  const guria = rows.filter({ has: page.locator('.h', { hasText: /^גוריא דנורא/ }) }).first();
  await expect(guria.locator('.h mark')).toHaveText('גוריא');
  expect(errors).toEqual([]);
});
