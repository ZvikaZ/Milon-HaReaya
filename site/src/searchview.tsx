import { Fragment } from 'preact';
import { useEffect, useRef, useState } from 'preact/hooks';
import { store, useStore } from './store';
import { entryHash, go, parse, route } from './route';
import { loadIndex, loadToc } from './data';
import { addSearch, openEntryInNewTab, searches } from './state';
import { Icon } from './icons';
import { didYouMean, headsReady, isExact, loadHeads, searchText, suggest, unquote, type Hit, type Sugg } from './search';

// Search as you type (docs/next-phase-web-apps.md 4.4): headwords first, then the text. The query lives in the
// address (#/search?q=...), and two boxes write it: on phones the page's own box, at the top of the screen
// (direction A; B had it at the bottom); on wide screens the box in the header (the page's box is hidden there).

export const wide = () => window.matchMedia('(min-width: 960px)').matches;

// The search's own files (the entry index and the headwords: about 1 MB, 130 KB as sent), loaded before they are
// needed: when a search box gets focus, the search tab or button is pressed, and once the app is idle (main.tsx).
// Until 17/11/2026 they loaded when the search screen opened: on the deployed site the first letters typed found
// nothing for a second or more, with no sign of loading (e2e/search.full.spec.ts, run on the preview link).
let searchP: Promise<void> | null = null;
let searchLoaded = false;
export function prepareSearch(): Promise<void> {
  if (!searchP) {
    searchP = loadToc().then(() => Promise.all([loadIndex(), loadHeads()])).then(() => {
      if (!headsReady()) throw new Error('search/heads.json');
      searchLoaded = true;
    });
    searchP.catch(() => { searchP = null; });     // a phone that lost its signal: the next try fetches again
  }
  return searchP;
}

// what the boxes call while typing: the address follows the query without adding history steps
export function setQuery(v: string) {
  const h = v ? '#/search?q=' + encodeURIComponent(v) : '#/search';
  if (route.get().name === 'search') {
    history.replaceState(history.state, '', h);
    route.set(parse(h));
  } else go(h);
}

// the first result, for Enter in either box
export const firstHit = store<string | null>(null);
export function openResult(id: string, q: string) {
  addSearch(q);
  go(entryHash(id));
}
export function searchKey(e: KeyboardEvent, q: string) {
  if (e.key === 'Escape') { setQuery(''); return; }
  if (e.key === 'Enter') {
    e.preventDefault();
    const id = firstHit.get();
    if (id) openResult(id, q);
  }
}

type Group = { hw: string; sec: string; id: string; n: number; fuzzy?: boolean };
// `hq`: the query the text's hits are for. While the search for a newer one runs, the older hits stay, dimmed.
// `dym`: "did you mean" for `hq`, when the text found nothing (#9); emptied at every keystroke.
type Found = { q: string; groups: Group[]; hits: Hit[]; hq: string; total: number; match: (w: string) => boolean; dym: string[] } | null;

// the same headword in the same section is one row ("אהבה, ערכים כלליים, 4 ערכים"), opening the first; quote
// marks aside ("אמון" and אמון are one headword)
const bare = (s: string) => s.replace(/["'״׳]/g, '').trim();
function group(s: Sugg[]): Group[] {
  const out: Group[] = [];
  for (const x of s) {
    const g = out.find((y) => bare(y.hw) === bare(x.hw) && y.sec === x.sec);
    if (g) g.n++; else out.push({ hw: x.hw, sec: x.sec, id: x.id, n: 1, fuzzy: x.fuzzy });
  }
  return out;
}
// The headword rows for a query: up to 6 headwords. Many entries share a headword (12 are "אמונה"), so the
// suggestions are taken wide before grouping; until 17/11/2026 the first 12 were grouped, and "אמונה" showed one
// row, hiding "אמונה לעומת בטחון" and the rest. Headwords one typo away (they come only when nothing else does): 3.
export const headRows = (t: string) => {
  const g = group(suggest(t, 80));
  return g.slice(0, g.length && g[0].fuzzy ? 3 : 6);
};
// What Enter opens: a headword found as typed; else the first hit of the text; else a headword one typo away. A
// near headword at once would open it before the text's hits came (a word of the text that is no headword).
const lead = (groups: Group[], hits: Hit[] | null) =>
  groups[0] && !groups[0].fuzzy ? groups[0].id : !hits ? null : hits[0] ? hits[0].id : groups[0] ? groups[0].id : null;

export function SearchView({ q }: { q: string }) {
  const [found, setFound] = useState<Found>(null);
  const [busy, setBusy] = useState(false);
  const [ready, setReady] = useState(searchLoaded);
  const [failed, setFailed] = useState(false);
  const gen = useRef(0);
  const timer = useRef(0);
  const input = useRef<HTMLInputElement>(null);
  const recent = useStore(searches);
  const load = () => {
    setFailed(false);
    prepareSearch().then(() => setReady(true), () => setFailed(true));
  };

  useEffect(() => {
    if (!searchLoaded) load();
    if (!wide() && input.current && !q) input.current.focus();
    return () => {
      window.clearTimeout(timer.current);
      firstHit.set(null);
      delete document.documentElement.dataset.typing;
    };
  }, []);

  // every change of the query (either box, back, a link): the headwords at once (they are in memory), the text
  // after a short pause in the typing. Until 17/11/2026 both waited, and for a moment after each letter the screen
  // showed the previous letters' headwords (the user: "something in search while typing doesn't work well").
  useEffect(() => {
    if (!ready) return;
    const g = ++gen.current;
    const t = q.trim();
    window.clearTimeout(timer.current);
    if (!t) { setFound(null); setBusy(false); firstHit.set(null); return; }
    const groups = headRows(t);
    setFound((f) => (f ? { ...f, q: t, groups, dym: [] } : { q: t, groups, hits: [], hq: '', total: 0, match: () => false, dym: [] }));
    firstHit.set(lead(groups, null));
    setBusy(true);
    timer.current = window.setTimeout(async () => {
      const r = await searchText(t);
      if (g !== gen.current) return;
      // nothing in the text: "did you mean" before the screen says so, the line and the empty text together
      let dym: string[] = [];
      if (!r.total && !r.exact) {
        dym = await didYouMean(t);
        if (g !== gen.current) return;
      }
      setFound({ q: t, groups, hits: r.hits, hq: t, total: r.total, match: r.match, dym });
      firstHit.set(lead(groups, r.hits));
      setBusy(false);
    }, found ? 120 : 0);
  }, [q, ready]);

  const t = q.trim();
  const fresh = !!found && found.hq === t;
  const empty = ready && found && fresh && !busy && t && found.groups.length === 0 && found.hits.length === 0;
  // the exact switch puts the query in quotes, or takes them away: the query (and the address) stays the one state
  const ex = isExact(t);
  const words = unquote(t).trim();
  const flip = () => {
    setQuery(ex ? words : '"' + words + '"');
    if (!wide() && input.current) input.current.focus();
  };
  // a click opens the entry here; Ctrl/⌘+click or the middle button in a new tab
  const open = (id: string, hw: string) => ({
    onClick: (e: MouseEvent) => {
      e.preventDefault();
      if (e.ctrlKey || e.metaKey) { addSearch(q); openEntryInNewTab(id, hw); } else openResult(id, q);
    },
    onAuxClick: (e: MouseEvent) => {
      if (e.button !== 1) return;
      e.preventDefault();
      addSearch(q);
      openEntryInNewTab(id, hw);
    },
  });
  return (
    <div class="page search">
      <form class="sbox" role="search" onSubmit={(e) => e.preventDefault()}>
        <Icon n="search" />
        <input ref={input} type="search" enterKeyHint="search" value={q} placeholder="חיפוש ערך או מילה" aria-label="חיפוש"
          autoComplete="off" autoCorrect="off" spellcheck={false}
          onInput={(e) => setQuery((e.currentTarget as HTMLInputElement).value)} onKeyDown={(e) => searchKey(e, q)}
          onFocus={() => { document.documentElement.dataset.typing = '1'; }}
          onBlur={() => { delete document.documentElement.dataset.typing; }} />
        {(busy || (t && !ready && !failed)) && <span class="spin" aria-hidden="true" />}
        {q && <button type="button" class="clear" aria-label="נקה" onClick={() => { setQuery(''); input.current && input.current.focus(); }}><Icon n="x" size={18} /></button>}
      </form>
      <div class="results" aria-busy={!ready}>
        {t && words && (
          <div class="smode">
            <button type="button" class={'exact' + (ex ? ' on' : '')} aria-pressed={ex} onClick={flip}>מדויק</button>
            {ex && <span>המילים כפי שנכתבו, כולן; הקרובות זו לזו קודם</span>}
          </div>
        )}
        {t && found && fresh && !busy && found.dym.length > 0 && (
          <p class="dym">האם התכוונת: {found.dym.map((s, i) => (
            <Fragment key={s}>{i > 0 ? ', ' : ''}<button type="button" class="link" onClick={() => {
              setQuery(s);
              if (!wide() && input.current) input.current.focus();
            }}>{s}</button></Fragment>))}?</p>
        )}
        {t && !ready && !failed && <p class="empty loading">טוען את החיפוש…</p>}
        {failed && (
          <p class="empty">החיפוש לא נטען: אין חיבור לרשת. <button class="link" onClick={load}>נסו שוב</button></p>
        )}
        {!t && (
          recent.length ? (
            <section class="recent">
              <h2>חיפושים אחרונים</h2>
              <div class="chips">{recent.slice(0, 12).map((x) => (
                <button key={x.q} onClick={() => setQuery(x.q)}>{x.q}</button>))}</div>
              <button class="link" onClick={() => searches.set([])}>נקה חיפושים אחרונים</button>
            </section>
          ) : <p class="empty">הקלידו ערך או מילה. התוצאות מופיעות תוך כדי הקלדה: קודם הערכים, אחר כך כל מקום בספר שהמילה מופיעה בו. מילים במירכאות ("לשם רמח"ל") נמצאות רק כפי שנכתבו.</p>
        )}
        {t && found && found.groups.length > 0 && (
          <section>
            <h2>ערכים</h2>
            {found.groups[0].fuzzy && <h3 class="tier">בכתיב קרוב</h3>}
            <ul class={'sugg' + (found.groups[0].fuzzy ? ' near' : '')}>{found.groups.map((g) => (
              <li key={g.id}><a href={entryHash(g.id)} {...open(g.id, g.hw)}>
                <span class="t"><Head hw={g.hw} q={words} /></span>
                <span class="s">{g.sec}{g.n > 1 ? ', ' + g.n + ' ערכים' : ''}</span>
              </a></li>))}</ul>
          </section>
        )}
        {t && found && found.hits.length > 0 && (
          <section class={'hits' + (fresh ? '' : ' stale')} aria-busy={!fresh}>
            <h2>בכל הטקסט{!fresh ? '' : found.total > found.hits.length ? ` (${found.hits.length} הראשונים מתוך ${found.total})` : ` (${found.total})`}</h2>
            {found.hits.map((h, i) => (
              <Fragment key={h.id}>
                {/* where the hits holding every word as written end and the looser ones begin */}
                {i > 0 && !h.asWritten && found.hits[i - 1].asWritten && <h3 class="tier">גם בצורות אחרות</h3>}
                <a class="hit" href={entryHash(h.id)} {...open(h.id, h.hw)}>
                  <span class="h">{h.hw || h.sec}{h.hw ? <span>{h.sec}</span> : null}</span>
                  <span class="p"><Marked text={h.snip} match={found.match} /></span>
                </a>
              </Fragment>))}
          </section>
        )}
        {empty && (ex
          ? <p class="empty">לא נמצא דבר עבור {t} בחיפוש מדויק. <button class="link" onClick={flip}>חיפוש לא מדויק</button> מוצא גם צורות וכתיב אחרים.</p>
          : <p class="empty">לא נמצא דבר עבור "{t}". נסו מילה קצרה יותר, צורה אחרת של המילה או כתיב אחר.</p>)}
      </div>
    </div>
  );
}

// The header's box on wide screens: the same query, typed where the eye already is.
export function HeaderSearch({ q, on }: { q: string; on: boolean }) {
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => { if (on && wide() && input.current) input.current.focus(); }, [on]);
  return (
    <form class="searchpill" role="search" onSubmit={(e) => e.preventDefault()}>
      <Icon n="search" size={18} />
      <input ref={input} type="search" value={on ? q : ''} placeholder="חיפוש ערך או מילה" aria-label="חיפוש"
        autoComplete="off" autoCorrect="off" spellcheck={false} onFocus={() => { prepareSearch().catch(() => undefined); }}
        onInput={(e) => setQuery((e.currentTarget as HTMLInputElement).value)} onKeyDown={(e) => searchKey(e, q)} />
      {on && q && <button type="button" class="clear" aria-label="נקה" onClick={() => { setQuery(''); input.current && input.current.focus(); }}><Icon n="x" size={16} /></button>}
    </form>
  );
}

// the typed beginning of a headword, marked
function Head({ hw, q }: { hw: string; q: string }) {
  if (q && hw.startsWith(q) && q.length < hw.length) return <><mark>{q}</mark>{hw.slice(q.length)}</>;
  if (hw === q) return <mark>{hw}</mark>;
  return <>{hw}</>;
}

// a snippet with the words the query matched marked
function Marked({ text, match }: { text: string; match: (w: string) => boolean }) {
  const parts = text.split(/(\s+)/);
  return <>{parts.map((p, i) => (i % 2 === 0 && p && match(p) ? <mark key={i}>{p}</mark> : p))}</>;
}
