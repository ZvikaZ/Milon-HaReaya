// The deploy build's guard (F7, ids-guard.ts): site/dist gets the book only when its ids are recorded.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { guarded, idsProblem } from '../ids-guard';

function webdata(toc: unknown): string {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'milon-guard-'));
  if (toc !== undefined) fs.writeFileSync(path.join(d, 'toc.json'), JSON.stringify(toc));
  return d;
}

describe('the deploy guard', () => {
  it('lets a registered build through', () => {
    expect(idsProblem(webdata({ ids: 'registered', sections: [] }), true)).toBeNull();
  });
  it('refuses partial, none, a toc without ids, and no toc', () => {
    for (const toc of [{ ids: 'partial' }, { ids: 'none' }, { sections: [] }, undefined]) {
      expect(idsProblem(webdata(toc), true), JSON.stringify(toc)).toMatch(/toc\.json/);
    }
  });
  it('lets the tests\' builds through, whatever the ids', () => {
    expect(idsProblem(webdata({ ids: 'none' }), false)).toBeNull();
  });
});

// the iPhone app (docs/plan-ios-app.md 5): its build ships the book's ids inside the app, so it is guarded as a deploy
describe('which builds are guarded', () => {
  const dist = '/s/dist';
  it('the deploy\'s build (site/dist from parser/webdata)', () => {
    expect(guarded({}, dist, dist)).toBe(true);
  });
  it('not the tests\' builds (MILON_DATA, or another folder)', () => {
    expect(guarded({ MILON_DATA: 'test/fixtures/spec-webdata' }, dist, dist)).toBe(false);
    expect(guarded({}, '/s/dist-a', dist)).toBe(false);
  });
  it('the app\'s build, whatever its data and folder', () => {
    expect(guarded({ MILON_APP: '1', MILON_DATA: '/tmp/book' }, '/ios/build/www', dist)).toBe(true);
  });
});
