import { expect, test, type Page } from '@playwright/test';

// The reader and the table of contents on the full book, in a real browser (layout, scrolling, the mouse wheel).
// The user's reports of 17/11/2026.

type Sec = { sec: number; title: string; short: string; kind: string; chunks: { file: string; letter: string | null }[] };
const chunkN = (c: { file: string }) => parseInt(c.file.replace(/\D/g, ''), 10);
async function toc(page: Page): Promise<Sec[]> {
  return (await (await page.request.get('/data/toc.json')).json()).sections;
}
// the distance of an element's top from the bottom of the bars (the reader puts a place 8 px below them)
const belowBars = (page: Page, sel: string) => page.evaluate((s) => {
  const el = document.querySelector(s)!;
  const pad = parseFloat(getComputedStyle(document.querySelector('.main')!).paddingTop);
  return el.getBoundingClientRect().top - pad;
}, sel);
// scroll the text by dy, as a person does: the mouse wheel in Chrome; mobile WebKit (the iPhone project) has no
// wheel, so there the scrolling element under the screen's middle is scrolled (its scroll events are the same)
async function scrollBy(page: Page, dy: number) {
  if (page.context().browser()!.browserType().name() === 'chromium') return page.mouse.wheel(0, dy);
  await page.evaluate((d) => {
    let el = document.elementFromPoint(innerWidth / 2, innerHeight / 2) as HTMLElement | null;
    while (el && !(el.scrollHeight > el.clientHeight && /auto|scroll/.test(getComputedStyle(el).overflowY))) el = el.parentElement;
    (el || document.scrollingElement!).scrollBy(0, d);
  }, dy);
}

test('a first visit opens at the dictionary\'s title, also when the text above changes height', async ({ page }) => {
  const secs = await toc(page);
  const start = chunkN(secs.find((s) => s.kind !== 'front')!.chunks[0]);
  await page.goto('/#/read');
  const title = `.chunk[data-n="${start}"]`;
  await expect(page.locator(title)).toBeVisible();
  await page.waitForTimeout(800);
  expect(Math.abs(await belowBars(page, title) - 8)).toBeLessThanOrEqual(3);
  // what a late web font does: the chunk above grows (until 17/11 the end of the book's opening came into view)
  await page.addStyleTag({ content: `.chunk[data-n="${start - 1}"] p { line-height: 3 !important; }` });
  await page.waitForTimeout(400);
  expect(Math.abs(await belowBars(page, title) - 8)).toBeLessThanOrEqual(3);
});

test('a new text size keeps the entry at the top', async ({ page }) => {
  await page.goto('/#/read');
  // the text in place, however long it takes to come (until 18/11 fixed waits, which a slow link missed: the next
  // chunk arrived after the measure and moved the entry)
  await page.waitForLoadState('networkidle');
  await scrollBy(page, 3000);
  await page.waitForTimeout(600);
  await page.waitForLoadState('networkidle');
  const before = await page.evaluate(() => {
    const pad = parseFloat(getComputedStyle(document.querySelector('.main')!).paddingTop);
    const a = Array.from(document.querySelectorAll('article.e')).find((e) => e.getBoundingClientRect().bottom > pad + 20)!;
    return { id: a.id, top: a.getBoundingClientRect().top };
  });
  await page.getByRole('button', { name: 'תצוגה' }).click();
  await page.getByRole('button', { name: 'הגדל' }).click();
  await page.getByRole('button', { name: 'הגדל' }).click();
  await page.waitForTimeout(400);
  await page.waitForLoadState('networkidle');
  const top = await page.evaluate((id) => document.getElementById(id)!.getBoundingClientRect().top, before.id);
  expect(Math.abs(top - before.top)).toBeLessThanOrEqual(3);
});

test('a section chosen again goes back to its start', async ({ page }, info) => {
  const wide = info.project.name.startsWith('wide');
  const secs = await toc(page);
  const plain = secs.find((s) => s.kind !== 'front' && s.chunks.every((c) => !c.letter) && s.chunks.length > 1)!;
  const first = chunkN(plain.chunks[0]);
  const choose = async () => {
    if (!wide) {
      await page.locator('.where').click();
      await page.locator('.sheet .tl-sec', { hasText: plain.title }).first().click();
    } else await page.locator('.tocside .tl-sec', { hasText: plain.title }).first().click();
  };
  // the chunk in the page before each measure, however long it takes to come (until 19/11 fixed waits, which the
  // preview's slow link missed)
  const chunk = `.chunk[data-n="${first}"]`;
  await page.goto('/#/c/' + first);
  await expect(page.locator(chunk)).toBeVisible({ timeout: 15_000 });
  await page.waitForLoadState('networkidle');
  await scrollBy(page, 2500);
  await page.waitForTimeout(600);
  await page.waitForLoadState('networkidle');
  expect(await belowBars(page, chunk)).toBeLessThan(-1000);
  await choose();
  await expect(page.locator(chunk)).toBeAttached({ timeout: 15_000 });
  await page.waitForTimeout(500);
  await page.waitForLoadState('networkidle');
  expect(Math.abs(await belowBars(page, chunk) - 8)).toBeLessThanOrEqual(3);
});

// the user, 17/11/2026: in the card of "דעת אלהים", a click on one of its references did nothing
test('a reference in the text opens its card, and a reference inside the card opens that one\'s card', async ({ page }) => {
  await page.goto('/#/read');
  await page.waitForTimeout(500);
  // a reference whose entry's preview holds a reference of its own
  const ref = page.locator('.reader a.x[data-to]');
  await expect(ref.first()).toBeVisible();
  let opened = false;
  for (let i = 0; i < 20 && !opened; i++) {
    await ref.nth(i).click();
    await expect(page.locator('.sheet-ref .sh-hw')).toBeVisible();
    if (await page.locator('.sheet-ref .sh-text a.x[data-to]').count()) opened = true;
    else await page.keyboard.press('Escape');
  }
  expect(opened, 'a card with a reference in it').toBe(true);
  const inner = page.locator('.sheet-ref .sh-text a.x[data-to]').first();
  const to = await inner.getAttribute('data-to');
  const text = () => page.locator('.sheet-ref .sh-text').innerHTML();
  const before = await text();
  await inner.click();
  await expect.poll(text, { message: 'the card shows the referenced entry' }).not.toBe(before);
  const hw = await page.evaluate(async (id) => {
    const el = document.getElementById(id!);
    return el && el.querySelector('.hw') ? el.querySelector('.hw')!.textContent!.trim() : null;
  }, to);
  if (hw) await expect(page.locator('.sheet-ref .sh-hw')).toHaveText(hw);
  await expect(page.locator('.sheethost')).toHaveCount(1);
});

// the user, 18/11/2026, a card of מוסר: "very nice that there are 8 more entries named מוסר. how does one see them?
// it must be accessible"
test('a card\'s "ועוד N ערכים" opens their list; one of them opens in the card', async ({ page }, info) => {
  const rows: [string, string | null][] = await (await page.request.get('/data/index/entries.json')).json();
  const count = new Map<string, number>();
  for (const r of rows) if (r[1]) count.set(r[1].trim(), (count.get(r[1].trim()) || 0) + 1);
  const hwOf = new Map(rows.map((r) => [r[0], r[1] ? r[1].trim() : '']));
  // the first reference in the book to an entry whose headword other entries share
  let at: { n: number; to: string } | null = null;
  for (const s of await toc(page)) {
    for (const c of s.chunks) {
      const html = await (await page.request.get('/data/' + c.file)).text();
      for (const m of html.matchAll(/class="x" data-to="([^"]+)"/g)) {
        const to = m[1].replace(/&quot;/g, '"').replace(/&amp;/g, '&');
        if ((count.get(hwOf.get(to) || '') || 0) > 2) { at = { n: chunkN(c), to }; break; }
      }
      if (at) break;
    }
    if (at) break;
  }
  expect(at, 'a reference to a shared headword').not.toBeNull();
  const hw = hwOf.get(at!.to)!;
  await page.goto('/#/c/' + at!.n);
  const ref = page.locator(`.reader a.x[data-to="${at!.to.replace(/"/g, '\\"')}"]`).first();
  await ref.scrollIntoViewIfNeeded();
  await ref.click();
  await expect(page.locator('.sheet-ref .sh-hw')).toHaveText(hw);
  const more = page.locator('.sheet-ref .sh-more');
  await expect(more).toHaveText(`ועוד ${count.get(hw)! - 1} ערכים בשם "${hw}"`);
  await more.click();
  const items = page.locator('.sheet-ref .sh-others li a');
  await expect(items).toHaveCount(count.get(hw)! - 1);
  await expect(items.first().locator('.o-snip')).not.toBeEmpty();
  // the list is in sight and can be reached: its last item scrolls into view inside the card
  await items.last().scrollIntoViewIfNeeded();
  await expect(items.last()).toBeInViewport();
  await page.screenshot({ path: info.outputPath('others.png') });
  const before = await page.locator('.sheet-ref .sh-text').innerHTML();
  await items.first().click();
  await expect.poll(() => page.locator('.sheet-ref .sh-text').innerHTML()).not.toBe(before);
  await expect(page.locator('.sheet-ref .sh-hw')).toHaveText(hw);
  await expect(page.locator('.sheethost')).toHaveCount(1);
});

// the user, 17/11/2026: "נספחות in the menu leads to פתח, א, ב: not clear enough; when one clicks פתח, the first
// lines are a kind of contents"; "the מחקרים start with a kind of contents too ... worth putting it at the side"
test('the appendices: the contents in the text and beside it lead to their parts; the names list; "מכתב א"', async ({ page }, info) => {
  const wide = info.project.name.startsWith('wide');
  type P = { t: string; n: number; lw?: string; names?: number };
  const secs = (await toc(page)) as (Sec & { parts?: P[] })[];
  const s = secs.find((x) => x.parts && x.parts.length)!;
  expect(s, 'a section made of parts').toBeTruthy();
  const parts = s.parts!;
  const start = chunkN(s.chunks[0]);
  await page.goto('/#/c/' + start);
  // the contents in the text: a link to each part, each opening its part's heading at the top
  const nav = page.locator(`.chunk[data-n="${start}"] nav.parts a`);
  await expect(nav).toHaveText(parts.map((p) => p.t));
  await nav.nth(1).click();
  // (the address then names the entry at the top, as anywhere in the reader)
  const head = (k: number) => `.chunk[data-n="${parts[k].n}"] h2.part`;
  await expect(page.locator(head(1))).toHaveText(parts[1].t);
  await page.waitForTimeout(400);
  expect(Math.abs(await belowBars(page, `.chunk[data-n="${parts[1].n}"]`) - 8)).toBeLessThanOrEqual(3);
  expect(await belowBars(page, head(1))).toBeLessThan(60);
  // the names list of the first part: folded in the text, each name a link to its entry
  const named = parts.findIndex((p) => p.names);
  await page.goto('/#/c/' + parts[named].n);
  const det = page.locator(`.chunk[data-n="${parts[named].n}"] details.names`);
  await expect(det).toBeVisible();
  await expect(det.locator('li').first()).toBeHidden();
  await det.locator('summary').click();
  await expect(det.locator('li')).toHaveCount(parts[named].names!);
  await page.screenshot({ path: info.outputPath('names-in-text.png') });
  // beside the text (wide) or in the contents sheet (phone): the section's row, open at this part, its names open
  if (!wide) await page.locator('.where').click();
  const side = page.locator(wide ? '.tocside' : '.sheet');
  const row = side.locator('.tl-row.cur');
  await expect(row.locator('.tl-sec')).toContainText(s.title);
  await expect(row.locator('.tl-part > button:first-child')).toHaveText(parts.map((p) => p.t));
  await expect(row.locator('.tl-part > button.cur')).toHaveText(parts[named].t);
  await expect(row.locator('.tl-names li')).toHaveCount(parts[named].names!);
  // in sight: the column beside the text scrolled to the part (until 18/11 it stayed at the book's start)
  await expect(row.locator('.tl-part > button.cur')).toBeInViewport();
  expect(await row.locator('.tile, .tl-part > button').allTextContents()).not.toContain('פתח');
  const lettered = parts.find((p) => p.lw);
  if (lettered) {
    const tiles = row.locator('.tl-letters .tile');
    await expect(tiles.first()).toHaveText(lettered.lw + ' א');
  }
  await page.screenshot({ path: info.outputPath('names-beside.png') });
  // a name opens its entry
  const name = row.locator('.tl-names li a').nth(3);
  const href = (await name.getAttribute('href'))!;
  await name.click();
  await expect(page).toHaveURL(new RegExp(href.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '$'));
  const id = decodeURIComponent(href.slice('#/e/'.length));
  await expect(page.locator(`article.e[id="${id}"]`)).toBeVisible();
  // the letters of the last part: "מכתב א" in the text and in the bar; no letter rail
  if (lettered) {
    const n = chunkN(s.chunks.find((c) => c.letter === 'א')!);
    await page.goto('/#/c/' + n);
    await expect(page.locator(`.chunk[data-n="${n}"] h3.part-let`).first()).toHaveText(lettered.lw + ' א');
    await scrollBy(page, 300);
    await expect(page.locator('.where')).toContainText(lettered.lw + ' א');
    if (!wide) await expect(page.locator('.rail a')).toHaveCount(0);
  }
});

// until 14/12/2026 the reader, naming the entry at the top in the address, could write over a link just followed
// (before the browser's hashchange): the link did nothing. Here both fall in one frame, the link first.
test('a link followed while the text scrolls opens its place', async ({ page }) => {
  const secs = await toc(page);
  const s = secs.find((x) => x.short === 'ערכים כלליים')!;
  const from = chunkN(s.chunks[0]), to = chunkN(s.chunks[s.chunks.length - 1]);
  await page.goto('/#/c/' + from);
  await expect(page.locator(`.chunk[data-n="${from}"] article.e`).first()).toBeVisible();
  await expect(page).toHaveURL(/#\/e\//);
  await page.waitForTimeout(600);
  await page.evaluate((n) => new Promise<void>((done) => {
    requestAnimationFrame(() => { location.hash = '#/c/' + n; done(); });
    window.scrollBy(0, 1500);
    window.dispatchEvent(new Event('scroll'));
  }), to);
  await expect(page.locator(`.chunk[data-n="${to}"]`)).toBeVisible();
});

// the user, 17/11/2026, a phone screenshot: "the letters at the side are too small to be useful in phone, and they
// don't always appear" (only sections with letter headings had them)
test('the letter rail on a phone: big enough for a finger, in an alphabetical section too; a finger slides to a letter', async ({ page }, info) => {
  test.skip(info.project.name.startsWith('wide'), 'the rail is on phones');
  const secs = await toc(page);
  const rail = page.locator('.rail a');
  // a section with letter headings keeps its rail
  await page.goto('/#/c/' + chunkN(secs.find((s) => s.short === 'ערכים כלליים')!.chunks[0]));
  await expect(rail.first()).toBeVisible();
  expect(await rail.count()).toBeGreaterThanOrEqual(20);
  // בעלי חיים has no letter headings; its headwords are in alphabetical order
  await page.goto('/#/c/' + chunkN(secs.find((s) => s.short === 'בעלי חיים')!.chunks[0]));
  await page.waitForTimeout(600);
  await page.waitForLoadState('networkidle');     // the rail settled (a slow link laid it out again after the measure)
  await expect(rail.first()).toBeVisible();
  expect(await rail.count()).toBeGreaterThanOrEqual(8);
  const sizes = await rail.evaluateAll((els) => els.map((e) => ({ h: e.getBoundingClientRect().height, f: parseFloat(getComputedStyle(e).fontSize) })));
  for (const s of sizes) {
    expect(s.h).toBeGreaterThanOrEqual(22);
    expect(s.f).toBeGreaterThanOrEqual(13);
  }
  // a finger down on the first letter, sliding to the fifth, lifting there
  const mid = async (i: number) => { const b = (await rail.nth(i).boundingBox())!; return { x: b.x + b.width / 2, y: b.y + b.height / 2 }; };
  const a = await mid(0), b = await mid(4);
  const want = (await rail.nth(4).textContent())!;
  if (page.context().browser()!.browserType().name() === 'chromium') {
    const cdp = await page.context().newCDPSession(page);
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [a] });
    await expect(page.locator('.rail-bubble')).toHaveText((await rail.nth(0).textContent())!);
    for (let k = 1; k <= 6; k++) {
      await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: a.x, y: a.y + (b.y - a.y) * k / 6 }] });
    }
    await expect(page.locator('.rail-bubble')).toHaveText(want);
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  } else {
    // WebKit has no touch slide outside Chromium's CDP: a tap on the fifth letter
    await page.touchscreen.tap(b.x, b.y);
  }
  await expect(page.locator('.rail-bubble')).toHaveCount(0);
  // the entry at the top is the letter's first, and the rail marks the letter
  await page.waitForTimeout(800);
  const top = await page.evaluate(() => {
    const pad = parseFloat(getComputedStyle(document.querySelector('.main')!).paddingTop);
    const art = Array.from(document.querySelectorAll('article.e')).find((e) => e.getBoundingClientRect().bottom > pad + 20)!;
    return art.querySelector('.hw')!.textContent!.replace(/[^א-ת]/g, '');
  });
  expect(top[0].replace(/[ךםןףץ]/, (c) => ({ ך: 'כ', ם: 'מ', ן: 'נ', ף: 'פ', ץ: 'צ' } as Record<string, string>)[c])).toBe(want);
  await expect(page.locator('.rail a.cur')).toHaveText(want);
});

// the centre of the first element matching sel that is wholly on screen, below the bars (scrolling on until one is)
async function onScreen(page: Page, sel: string) {
  for (let i = 0; i < 30; i++) {
    const at = await page.evaluate((s) => {
      const pad = parseFloat(getComputedStyle(document.querySelector('.main')!).paddingTop);
      for (const el of Array.from(document.querySelectorAll(s))) {
        const r = el.getBoundingClientRect();
        if (r.width && r.top > pad + 40 && r.bottom < innerHeight - 160) return { x: r.left + r.width / 2, y: r.top + r.height / 2 };
      }
      return null;
    }, sel);
    if (at) return at;
    // the page itself, not the wheel: over the contents column the wheel scrolls the contents
    await page.evaluate(() => window.scrollBy(0, 500));
    await page.waitForTimeout(250);
  }
  throw new Error('nothing on screen matches ' + sel);
}

// the user, 17/11/2026: "when hovering over a note or a reference, can it open the popup window?"
test('wide screens: the mouse resting on a reference opens its card, kept while the mouse is in it', async ({ page }, info) => {
  await page.goto('/#/read');
  await page.waitForTimeout(600);
  const ref = await onScreen(page, '.reader a.x[data-to]');
  const peek = page.locator('.sheethost.peek .sheet-ref');
  await page.mouse.move(ref.x, ref.y);
  if (!info.project.name.startsWith('wide')) {
    await page.waitForTimeout(900);
    await expect(page.locator('.sheethost')).toHaveCount(0);     // phones: a tap opens it, not the mouse
    return;
  }
  await expect(peek.locator('.sh-hw')).toBeVisible({ timeout: 2000 });
  await expect(page.locator('.scrim')).toHaveCount(0);
  // across the text into the card in 20 steps, and resting there. One call: step by step from the test, the
  // crossing took over 2 s when the machine was busy (21/11/2026), and the card rightly closed on the way
  const card = (await peek.boundingBox())!;
  const to = { x: card.x + card.width / 2, y: card.y + Math.min(60, card.height / 2) };
  await page.mouse.move(to.x, to.y, { steps: 20 });
  await page.waitForTimeout(1000);
  await expect(peek, 'kept while the mouse is in it').toBeVisible();
  // out to the contents column: gone
  const side = (await page.locator('.tocside').boundingBox())!;
  await page.mouse.move(side.x + side.width / 2, side.y + side.height / 2, { steps: 4 });
  await expect(page.locator('.sheethost')).toHaveCount(0, { timeout: 2000 });
  // a note mark too
  const fn = await onScreen(page, '.reader sup.fn[data-fn]');
  await page.mouse.move(fn.x, fn.y);
  await expect(page.locator('.sheethost.peek .sheet-note .sh-text')).toBeVisible({ timeout: 2000 });
  await page.mouse.move(side.x + side.width / 2, side.y + side.height / 2, { steps: 4 });
  await expect(page.locator('.sheethost')).toHaveCount(0, { timeout: 2000 });
  // a click on the reference: an ordinary card, which stays when the mouse goes
  const ref2 = await onScreen(page, '.reader a.x[data-to]');
  await page.mouse.click(ref2.x, ref2.y);
  await expect(page.locator('.sheethost:not(.peek) .sheet-ref .sh-hw')).toBeVisible();
  await expect(page.locator('.scrim')).toHaveCount(1);
  await page.mouse.move(side.x + side.width / 2, side.y + side.height / 2, { steps: 4 });
  await page.waitForTimeout(1000);
  await expect(page.locator('.sheet-ref')).toBeVisible();
});

// the site's screenshots, 17/11/2026: a short source broke over two lines ("[ר"מ" / "קיז]"), as two tags
test('a short source is never split over two lines', async ({ page }) => {
  await page.goto('/#/read');
  // the text, however long it takes to come (until 18/11 a fixed 600 ms, which a slow link missed)
  await expect(page.locator('.reader .src.nb').nth(10)).toBeAttached({ timeout: 15_000 });
  for (let i = 0; i < 4; i++) {          // a few screens of the dictionary
    const r = await page.evaluate(() => {
      const nb = Array.from(document.querySelectorAll<HTMLElement>('.reader .src.nb'));
      const split = nb.filter((s) => s.getClientRects().length > 1).map((s) => s.textContent);
      return { n: nb.length, split };
    });
    expect(r.n, 'short sources in the page').toBeGreaterThan(10);
    expect(r.split).toEqual([]);
    await page.evaluate(() => window.scrollBy(0, 3000));
    await page.waitForTimeout(400);
  }
});

// the user, 17/11/2026: "a link to a footnote, not only to an entry"
test('a link to a footnote, opened afresh, shows the entry with that note\'s card; closing it stays closed', async ({ page }) => {
  await page.goto('/#/read');
  await page.waitForTimeout(600);
  await onScreen(page, '.reader article.e sup.fn[data-fn]');
  const want = await page.evaluate(() => {
    const pad = parseFloat(getComputedStyle(document.querySelector('.main')!).paddingTop);
    const sup = Array.from(document.querySelectorAll<HTMLElement>('.reader article.e sup.fn[data-fn]'))
      .find((s) => s.getBoundingClientRect().top > pad)!;
    const tpl = sup.closest('.chunk')!.querySelector<HTMLTemplateElement>(`template[id="fn-${sup.dataset.fn}"]`)!;
    const div = document.createElement('div');
    div.innerHTML = tpl.innerHTML;
    return { id: sup.closest('article')!.id, num: sup.textContent!.trim(), text: div.textContent!.trim().slice(0, 40) };
  });
  // the card's own link, as its button copies it
  const link = '/#/e/' + encodeURIComponent(want.id).replace(/%2F/g, '/') + '?n=' + want.num;
  await page.goto('about:blank');
  await page.goto(link);
  await expect(page.locator('.sheet-note .sh-sec')).toHaveText('הערה ' + want.num, { timeout: 8000 });
  await expect(page.locator('.sheet-note .sh-text')).toContainText(want.text);
  await expect(page.locator('.sheet-note').getByRole('button', { name: 'העתק עם קישור' })).toBeVisible();
  await expect(page.locator('#' + (await page.evaluate((id) => CSS.escape(id), want.id)))).toBeVisible();
  expect(page.url()).not.toContain('?n=');
  await page.keyboard.press('Escape');
  await page.waitForTimeout(600);
  await expect(page.locator('.sheethost')).toHaveCount(0);
});

// F7 (docs/plan-stable-ids.md): a shared link whose entry left the book. Its id's number was never issued (the
// registry never gives a number twice), so it stays gone in every build.
test('a link to an entry not in this version: the start, a card that says so, and a search for its headword', async ({ page }, info) => {
  await page.goto('/#/e/' + encodeURIComponent('ערכים כלליים/אהבה~999').replace(/%2F/g, '/'));
  const card = page.locator('.sheet-ref');
  await expect(card.locator('.sheet-body p')).toHaveText('הערך אינו בגרסה זו של הספר.', { timeout: 15000 });
  await expect(page.locator('.reader article.e').first()).toBeAttached({ timeout: 15000 });
  await page.screenshot({ path: info.outputPath('gone-card.png') });
  await card.getByRole('button', { name: 'חפש "אהבה"' }).click();
  await expect(page).toHaveURL(/#\/search\?q=/);
  await expect(page.locator('a.hit').first()).toBeVisible({ timeout: 15000 });
});

// the user, 17/11/2026: "the tabs aren't communicated well enough in phone. maybe like Chrome, with a plus sign"
test('phones: a + beside the tabs\' counter; wide screens: the tab strip\'s own + instead', async ({ page }, info) => {
  await page.goto('/#/');
  const plus = page.locator('.acts .act-new');
  if (info.project.name.startsWith('wide')) {
    await expect(plus).toBeHidden();
    await expect(page.locator('.tabstrip .ts-new')).toBeVisible();
    return;
  }
  await expect(plus).toBeVisible();
  const b = (await plus.boundingBox())!;
  expect(b.width).toBeGreaterThanOrEqual(40);              // a finger's target
  const counter = page.getByRole('button', { name: 'לשוניות' });
  await expect(counter).toHaveText('1');
  const c = (await counter.boundingBox())!;
  expect(Math.abs(c.y - b.y)).toBeLessThan(4);             // on one line, side by side
  expect(Math.abs((c.x + c.width) - b.x) < 8 || Math.abs((b.x + b.width) - c.x) < 8).toBe(true);
  await page.goto('/#/saved');
  await plus.click();
  await expect(page).toHaveURL(/#\/$/);
  await expect(counter).toHaveText('2');
});

// F1: until 18/11/2026 the page waited for Google's font stylesheet before showing anything (on a weak connection
// the browser tests timed out waiting for the page to load); the font is the site's own now
test('the page loads nothing from other sites; the text is set in the site\'s own font', async ({ page }) => {
  const urls: string[] = [];
  page.on('request', (r) => { urls.push(r.url()); });
  await page.goto('/#/read');
  await expect(page.locator('.reader article.e').first()).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  const origin = new URL(page.url()).origin;
  expect(urls.filter((u) => !u.startsWith(origin) && !u.startsWith('data:'))).toEqual([]);
  const loaded = await page.evaluate(() => Array.from(document.fonts)
    .filter((f) => f.family.replace(/["']/g, '') === 'Frank Ruhl Libre Variable' && f.status === 'loaded').length);
  expect(loaded).toBeGreaterThan(0);
  const fam = await page.locator('.reader article.e').first().evaluate((el) => getComputedStyle(el).fontFamily);
  expect(fam.replace(/["']/g, '').split(',')[0].trim()).toBe('Frank Ruhl Libre Variable');
});

// a reader's suggestion, 18/11/2026: remove a saved entry from the saved list without opening it; and the user's
// "make light mode the default" (a device in dark mode opens the site light)
test('saved: the ✕ removes a row without opening it, "בטל" brings it back; light on a dark device', async ({ page }, info) => {
  await page.emulateMedia({ colorScheme: 'dark' });
  const rows = (await (await page.request.get('/data/index/entries.json')).json()) as [string, string | null, number, number][];
  const secs = await toc(page);
  const pick = rows.filter((r) => r[1]).slice(100, 103).map((r, i) => ({ id: r[0], hw: r[1], sec: secs[r[3]].short, t: 3 - i }));
  await page.addInitScript((v) => { if (!localStorage.getItem('milon.saved')) localStorage.setItem('milon.saved', v); }, JSON.stringify(pick));
  await page.goto('/#/saved');
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  const x = page.locator('.page .list li .x');
  await expect(x).toHaveCount(3);
  const b = (await x.nth(1).boundingBox())!;
  expect(b.width).toBeGreaterThanOrEqual(40);              // a finger's target
  await page.screenshot({ path: info.outputPath('saved.png') });
  await x.nth(1).click();
  await expect(x).toHaveCount(2);
  await expect(page).toHaveURL(/#\/saved$/);
  const undo = page.locator('.undo');
  await expect(undo).toContainText(pick[1].hw!);
  await expect(undo).toBeInViewport();
  await page.screenshot({ path: info.outputPath('saved-undo.png') });
  await undo.getByRole('button', { name: 'בטל' }).click();
  await expect(x).toHaveCount(3);
  await expect(page.locator('.page .list li b').nth(1)).toHaveText(pick[1].hw!);
});

test('the mouse wheel over the contents column scrolls the contents, not the text', async ({ page }, info) => {
  test.skip(!info.project.name.startsWith('wide'), 'the column is on wide screens only');
  await page.goto('/#/read');
  const side = page.locator('.tocside');
  await expect(side.locator('.tl-row').first()).toBeVisible();
  // the reader's first open scrolls the page to the dictionary's start: wait for it, not for a fixed time (on a
  // deployed site its chunk came after the 500 ms this test waited, and the page's jump was taken for the wheel's)
  await expect(page.locator('.reader article.e').first()).toBeAttached({ timeout: 15000 });
  await page.waitForLoadState('networkidle');
  await page.waitForTimeout(300);
  const y0 = await page.evaluate(() => window.scrollY);
  const box = (await side.boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.wheel(0, 400);
  await page.waitForTimeout(400);
  expect(await side.evaluate((e) => e.scrollTop)).toBeGreaterThan(100);
  expect(await page.evaluate(() => window.scrollY)).toBe(y0);
  // at the column's end the wheel stays there too
  await side.evaluate((e) => { e.scrollTop = e.scrollHeight; });
  await page.waitForTimeout(100);
  await page.mouse.wheel(0, 600);
  await page.waitForTimeout(400);
  expect(await page.evaluate(() => window.scrollY)).toBe(y0);
});
