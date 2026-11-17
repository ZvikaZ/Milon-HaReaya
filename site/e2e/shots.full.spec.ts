import { test } from '@playwright/test';
import path from 'node:path';

// Screenshots for an eye check, not a test: run only when SHOTS names a folder.
//   SHOTS=<folder> npm --prefix site run e2e -- e2e/shots.full.spec.ts
// Each shot is <project>-<name>.png. Add a screen here when a change needs a look.
const DIR = process.env.SHOTS;

type Sec = { sec: number; short: string; chunks: { file: string }[] };
const chunkN = (c: { file: string }) => parseInt(c.file.replace(/\D/g, ''), 10);

test.skip(!DIR, 'SHOTS=<folder> takes the screenshots');

test('screens', async ({ page }, info) => {
  const shot = (name: string) => page.screenshot({ path: path.join(DIR!, `${info.project.name}-${name}.png`) });
  const secs: Sec[] = (await (await page.request.get('/data/toc.json')).json()).sections;
  const at = (short: string) => '/#/c/' + chunkN(secs.find((s) => s.short === short)!.chunks[0]);
  await page.goto('/#/');
  await page.waitForTimeout(800);
  await shot('home');
  await page.goto(at('בעלי חיים'));
  await page.waitForTimeout(1200);
  await shot('animals');
  await page.goto(at('ערכים כלליים'));
  await page.waitForTimeout(1200);
  await shot('general');
  if (info.project.name.startsWith('phone')) {
    // a finger held on the rail: the bubble
    const b = (await page.locator('.rail a').nth(6).boundingBox())!;
    const cdp = await page.context().newCDPSession(page);
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: b.x + b.width / 2, y: b.y + b.height / 2 }] });
    await page.waitForTimeout(200);
    await shot('rail-finger');
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  }
  await page.goto(at('נספחות'));
  await page.waitForTimeout(1200);
  await shot('appendices');
});
