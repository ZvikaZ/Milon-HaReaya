// The deploy build's guard (F7, docs/plan-stable-ids.md): the book's data goes into site/dist, the folder deployed,
// only when its entry ids are recorded in the parser's id registry (toc.json says "registered"). A build whose ids
// were not recorded ("partial": a slice, a failed or unguarded build; "none": the spec, another --file) would put
// ids on the site that a later build may give to other entries, and shared links would open the wrong entry.
// The tests' builds (MILON_DATA, other outDirs) are not the deploy and are let through.
import fs from 'node:fs';
import path from 'node:path';

export function idsProblem(webdata: string, deploy: boolean): string | null {
  if (!deploy) return null;
  let ids: unknown;
  try {
    ids = JSON.parse(fs.readFileSync(path.join(webdata, 'toc.json'), 'utf8')).ids;
  } catch (e) {
    return webdata + '/toc.json: cannot be read (' + String(e) + ')';
  }
  if (ids === 'registered') return null;
  return webdata + '/toc.json says ids: ' + JSON.stringify(ids) + ', not "registered": these ids are not recorded in '
    + 'parser/web_ids.json, so the deploy build refuses them. Build the whole book: `uv run src/main.py --web --load '
    + 'dict_100.pkl` in parser/ (its report says why ids were not recorded)';
}

// Which builds the guard holds: the deploy's (site/dist from parser/webdata) and the iPhone app's (MILON_APP=1,
// docs/plan-ios-app.md 5: the app carries the book's ids inside it, whatever folder its data came from).
export function guarded(env: Record<string, string | undefined>, outDir: string, dist: string): boolean {
  return env.MILON_APP === '1' || (!env.MILON_DATA && outDir === dist);
}
