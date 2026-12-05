import { test, type Page } from '@playwright/test';
import fs from 'node:fs';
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
  // אמונה's row holds 12 entries: it opens in place (5/12/2026); the first of them, as before
  await page.locator('.sugg button.grp').first().click();
  await page.locator('.sugg .members a').first().click();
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

// The Android launcher icon's foreground (android/app/src/main/res/drawable-nodpi/ic_launcher_foreground.png): the
// agreed icon's cream circle with "מילון הראיה" (icon-512.png), cut out on a transparent 432-px square (108dp at
// xxxhdpi), its diameter the 66dp every launcher mask keeps; the blue is the adaptive icon's background layer.
// (Until 19/11 it was a vector of icon.svg, the favicon's lone מ.)
test('android icon', async ({ browser }) => {
  const pg = await browser.newPage({ viewport: { width: 600, height: 600 }, deviceScaleFactor: 1 });
  await pg.goto('/icon-512.png');
  const png = await pg.evaluate(async () => {
    const img = new Image();
    img.src = '/icon-512.png';
    await img.decode();
    const src = document.createElement('canvas');
    src.width = src.height = 512;
    const s = src.getContext('2d')!;
    s.drawImage(img, 0, 0);
    // the circle's edge on the middle row: the first pixel from the left that is not the background's blue
    const row = s.getImageData(0, 256, 256, 1).data;
    const [r0, g0, b0] = [row[0], row[1], row[2]];
    let x = 0;
    while (x < 256 && Math.abs(row[x * 4] - r0) + Math.abs(row[x * 4 + 1] - g0) + Math.abs(row[x * 4 + 2] - b0) < 40) x++;
    const rad = 256 - x;
    const out = document.createElement('canvas');
    out.width = out.height = 432;
    const o = out.getContext('2d')!;
    const R = 432 * 66 / 108 / 2;
    o.beginPath();
    o.arc(216, 216, R, 0, Math.PI * 2);
    o.clip();
    o.drawImage(src, 256 - rad, 256 - rad, rad * 2, rad * 2, 216 - R, 216 - R, R * 2, R * 2);
    return out.toDataURL('image/png').split(',')[1];
  });
  fs.mkdirSync(OUT, { recursive: true });
  fs.writeFileSync(path.join(OUT, 'ic_launcher_foreground.png'), Buffer.from(png, 'base64'));
});
