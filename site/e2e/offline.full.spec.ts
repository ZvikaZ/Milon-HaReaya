import { expect, test, type Page } from '@playwright/test';

// F9 (docs/plan-offline-book.md 5, 5a.8): "שמירה" saves the whole book; offline, after a reload, the app starts
// with its font, a part never read opens, and every kind of search works: the text (search/, text/), exact (pos/),
// "did you mean" (terms/). Then "הסרה": the saved files leave the device.
test.setTimeout(240_000);

type Sec = { short: string; chunks: { file: string }[] };
const chunkN = (c: { file: string }) => parseInt(c.file.replace(/\D/g, ''), 10);

async function searchFor(page: Page, q: string) {
  await page.goto('/#/search?q=' + encodeURIComponent(q));
  await expect(page.locator('.results')).toHaveAttribute('aria-busy', 'false', { timeout: 20_000 });
}

test('the whole book saved: offline after a reload, reading and every search work; removed, its files go', async ({ page, context }, info) => {
  test.skip(info.project.name === 'wide-full', 'one screen is enough: the phone, Chrome and WebKit');
  // a part far from the start, never opened before going offline
  const secs: Sec[] = (await (await page.request.get('/data/toc.json')).json()).sections;
  const far = chunkN(secs[secs.length - 2].chunks[secs[secs.length - 2].chunks.length - 1]);

  const row = page.locator('.page.home .offline');
  if (info.project.name === 'iphone-full') {
    // an iPhone's browser tab keeps its storage apart from the home-screen app's (plan 5a.6): it says so
    await page.goto('/#/');
    await expect(row).toContainText('הוסיפו את המילון למסך הבית');
    await expect(row.locator('button')).toHaveCount(0);
    // the home-screen app: Safari's flag set
    await page.addInitScript(() => Object.defineProperty(navigator, 'standalone', { value: true, configurable: true }));
  }
  await page.goto('/#/');
  await page.reload();
  await expect(row.locator('.btn')).toHaveText('שמירה');
  await expect(row).toContainText('MB');
  await row.locator('.btn').click();   // before the worker controls the page, maybe: the page saves by itself
  await expect(row.locator('.bar')).toBeVisible();
  await expect(row).toContainText('כל הספר שמור במכשיר', { timeout: 200_000 });
  await page.screenshot({ path: info.outputPath('saved.png') });

  // the save may end before the worker controls this page (plan 5a.8); the next load is the worker's once it is active
  expect(await page.evaluate(() => navigator.serviceWorker.ready.then((r) => !!r.active))).toBe(true);
  const saved = () => page.evaluate(async () => (await (await caches.open('data-v1')).keys()).filter((r) => r.url.includes('?v=')).length);
  const list = (await (await page.request.get('/data/offline.json?v=x')).json()) as { files: unknown[] };
  expect(await saved()).toBe(list.files.length + 1);   // every listed file, and the list itself
  const read = new Set<string>();   // what the page itself asks for from here on
  page.on('request', (r) => read.add(r.url()));

  // Playwright's WebKit cuts the network before the worker under its offline emulation: a full reload fails
  // ("WebKit encountered an internal error") and so does a fetch of a saved file, though a worker controls the
  // page and the file is in its cache under that very URL (checked 19/11). Reading offline is tested in Chrome.
  if (info.project.name !== 'iphone-full') {
    await context.setOffline(true);
    await page.reload();
    await expect(page.locator('.page.home .offline')).toContainText('כל הספר שמור במכשיר');
    expect(await page.evaluate(() => document.fonts.ready.then(() => document.fonts.check('16px "Frank Ruhl Libre Variable"', 'א')))).toBe(true);
    await readOffline(page, far);
    await context.setOffline(false);
  }

  // removed: the saved files leave the device's storage, and the row offers to save again. (A part opened offline
  // afterwards may still load from the browser's own HTTP cache, which saving filled too and no page can clear: so
  // the storage itself is checked, not an offline read.)
  await page.goto('/#/');
  await page.locator('.page.home .offline .link').click();
  await expect(page.locator('.page.home .offline .btn')).toHaveText('שמירה');
  // the worker caches again what the page reads, and the page goes on reading by itself (the open part's neighbours,
  // the search's files once idle): a file still there must be one of those, never one only the save brought
  expect(read.size).toBeLessThan(list.files.length / 2);
  const left = await page.evaluate(async () => (await (await caches.open('data-v1')).keys()).map((r) => r.url).filter((u) => u.includes('?v=')));
  expect(left.filter((u) => !read.has(u))).toEqual([]);
});

// offline: a part never opened, a text search, an exact search, "did you mean"
async function readOffline(page: Page, far: number) {
  await page.goto('/#/c/' + far);
  await expect(page.locator(`.chunk[data-n="${far}"] article.e`).first()).toBeVisible({ timeout: 15_000 });

  await searchFor(page, 'גאולה');
  await expect(page.locator('a.hit').first()).toBeVisible();
  await expect(page.locator('a.hit mark').first()).toBeVisible();
  await expect(page.locator('.results .empty')).toHaveCount(0);

  await searchFor(page, '"לשם רמח"ל"');
  await expect(page.locator('.smode')).toBeVisible();
  await expect(page.locator('a.hit').first()).toBeVisible();

  await searchFor(page, 'גאולע');
  await expect(page.locator('.dym')).toContainText('גאולה');
}
