import { test, type Page } from '@playwright/test';
import path from 'node:path';

// The Play Store listing's pictures (playwright.store.config.ts): four phone screens and the feature graphic.
const OUT = path.resolve(process.cwd(), 'test-results/store');

const settle = (page: Page, ms = 1500) => page.waitForLoadState('networkidle').then(() => page.waitForTimeout(ms));

test('store pictures', async ({ page, browser }) => {
  const shot = (name: string) => page.screenshot({ path: path.join(OUT, name + '.png') });

  // 1. the start: the book's contents
  await page.goto('/#/');
  await settle(page);
  await shot('1-home');

  // 2. reading: the general entries, a little into the text
  await page.goto('/#/search?q=' + encodeURIComponent('אמונה'));
  await settle(page);
  await page.locator('.sugg li a').first().click();
  await settle(page);
  await shot('2-reader');

  // 3. a reference opens its card
  const ref = page.locator('.reader a.x[data-to]');
  for (let i = 0; i < Math.min(8, await ref.count()); i++) {
    if (!(await ref.nth(i).isVisible())) continue;
    await ref.nth(i).click();
    await settle(page, 800);
    if (await page.locator('.sheet-ref').count()) break;
  }
  await shot('3-card');

  // 4. search: the headwords, then the words found in the text
  await page.goto('/#/search?q=' + encodeURIComponent('תשובה'));
  await settle(page);
  await shot('4-search');

  // the feature graphic, 1024×500: the icon and the name, in the site's own font and colours. The icon is the
  // full-size one (icon-512.png); icon.svg is the 64-px favicon, whose מ looks wrong when enlarged.
  const fg = await browser.newPage({ viewport: { width: 1024, height: 500 }, deviceScaleFactor: 1 });
  await fg.goto('/#/');
  await settle(fg, 800);
  await fg.evaluate(() => {
    document.body.innerHTML = `
      <div style="position:fixed;inset:0;display:flex;align-items:center;justify-content:center;gap:56px;
        background:#41587A;direction:rtl;font-family:var(--text, serif);color:#FCF5E3">
        <div>
          <div style="font-size:112px;font-weight:700;line-height:1.05">מילון הראיה</div>
          <div style="font-size:40px;margin-top:18px;opacity:.92">מושגים בתורת הרב קוק, לקריאה ולעיון</div>
        </div>
        <img src="/icon-512.png" style="width:300px;height:300px">
      </div>`;
  });
  await fg.waitForTimeout(800);
  await fg.screenshot({ path: path.join(OUT, 'feature-graphic.png') });
});
