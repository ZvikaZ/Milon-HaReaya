import { expect, test, type Page } from '@playwright/test';

// The iPhone app's pages (playwright.ios.config.ts): ios/build/www in WebKit, with a fake Capacitor bridge as the
// app's (window.Capacitor, its plugins recording their calls). docs/plan-ios-app.md 6.
async function asApp(page: Page, prefs: Record<string, string> = {}) {
  await page.addInitScript((initial) => {
    const calls: unknown[][] = [];
    const prefs = new Map<string, string>(Object.entries(initial));
    const listeners: Record<string, (d: unknown) => void> = {};
    (window as unknown as Record<string, unknown>).__app = { calls, prefs, listeners };
    (window as unknown as Record<string, unknown>).Capacitor = {
      isNativePlatform: () => true,
      Plugins: {
        Share: { share: (o: unknown) => { calls.push(['share', o]); return Promise.resolve({}); } },
        SystemBars: { setStyle: (o: unknown) => { calls.push(['bars', o]); return Promise.resolve(); } },
        Preferences: {
          get: ({ key }: { key: string }) => Promise.resolve({ value: prefs.has(key) ? prefs.get(key) : null }),
          set: ({ key, value }: { key: string; value: string }) => { prefs.set(key, value); return Promise.resolve(); },
        },
        Milon: { addListener: (ev: string, cb: (d: unknown) => void) => { listeners[ev] = cb; return Promise.resolve(); } },
      },
    };
  }, prefs);
  // the app's pages fetch only its own files: anything else would need the network the app may not have
  const outside: string[] = [];
  page.on('request', (r) => { if (!r.url().startsWith('http://localhost:')) outside.push(r.url()); });
  return outside;
}

test('the start page: no install hint, no offline row; the status bar set', async ({ page }) => {
  const outside = await asApp(page);
  await page.goto('/#/');
  await expect(page.locator('.home .contents h2')).toBeVisible();
  await expect(page.locator('.ioshint')).toHaveCount(0);
  await expect(page.locator('.apps')).toHaveCount(0);   // no word of Google Play in Apple's app
  await expect(page.locator('section.offline')).toHaveCount(0);
  await expect(page.locator('.legal a[href="https://milonhareaya.web.app/privacy.html"]')).toBeVisible();   // Apple's 5.1.1
  const calls = await page.evaluate(() => (window as unknown as { __app: { calls: unknown[][] } }).__app.calls);
  expect(calls).toContainEqual(['bars', { style: 'LIGHT' }]);
  expect(await page.evaluate(() => navigator.serviceWorker.getRegistrations().then((r) => r.length))).toBe(0);
  expect(outside).toEqual([]);
});

test('search, an entry, and its link shared as the website\'s', async ({ page }) => {
  const outside = await asApp(page);
  await page.goto('/#/search?q=' + encodeURIComponent('אמונה'));
  await expect(page.locator('.results')).toHaveAttribute('aria-busy', 'false', { timeout: 20_000 });
  expect(await page.locator('.sugg li').count()).toBeGreaterThan(0);
  const id = await page.evaluate(async () => {
    const rows: [string, string | null][] = await (await fetch('/data/index/entries.json?v=x')).json();
    return rows.find((r) => r[1] === 'אמונה')![0];
  });
  await page.goto('/#/e/' + encodeURIComponent(id).replace(/%2F/g, '/'));
  const hw = page.locator('article.e .hw').first();
  await expect(hw).toBeVisible({ timeout: 20_000 });
  await hw.click();
  await page.locator('.menu button', { hasText: 'שתף' }).click();
  const shared = await page.evaluate(() => (window as unknown as { __app: { calls: unknown[][] } }).__app.calls.filter((c) => c[0] === 'share'));
  expect(shared).toHaveLength(1);
  expect((shared[0][1] as { text: string }).text).toContain('https://milonhareaya.web.app/#/e/');
  expect(outside).toEqual([]);
});

test('an entry chosen in the phone\'s search opens in the reader', async ({ page }) => {
  await asApp(page);
  await page.goto('/#/');
  await expect(page.locator('.home .contents h2')).toBeVisible();
  const id = await page.evaluate(async () => {
    const rows: [string, string | null][] = await (await fetch('/data/index/entries.json?v=x')).json();
    return rows.find((r) => r[1] === 'תשובה')![0];
  });
  await page.waitForFunction(() => !!(window as unknown as { __app: { listeners: Record<string, unknown> } }).__app.listeners.open);
  await page.evaluate((i) => (window as unknown as { __app: { listeners: Record<string, (d: unknown) => void> } }).__app.listeners.open({ id: i }), id);
  await expect(page).toHaveURL(/#\/e\//);
  await expect(page.locator(`article.e[id="${id}"]`)).toBeVisible({ timeout: 20_000 });
});

test('a storage iOS wiped: the saved entries come back from the copy', async ({ page }) => {
  const saved = JSON.stringify([{ id: 'x/y', hw: 'שמור', sec: 'כללי', t: 1 }]);
  await asApp(page, { 'milon.backup': JSON.stringify({ 'milon.saved': saved }) });
  await page.goto('/#/saved');
  await expect(page.locator('.list li b', { hasText: 'שמור' })).toBeVisible();
  expect(await page.evaluate(() => localStorage.getItem('milon.here'))).toBe('1');
});
