// The deploy build's guard (F7, ids-guard.ts): site/dist gets the book only when its ids are recorded.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { idsProblem } from '../ids-guard';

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
