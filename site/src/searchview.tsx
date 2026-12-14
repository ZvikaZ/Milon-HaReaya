import { Fragment } from 'preact';
import { useEffect, useLayoutEffect, useRef, useState } from 'preact/hooks';
import { store, useStore } from './store';
import { entryHash, go, parse, replaceHash, resultHash, route } from './route';
import { loadIndex, loadToc } from './data';
import { addSearch, openTab, searches } from './state';
import { Icon } from './icons';
import {
  didYouMean, headsReady, isExact, loadHeads, markerFor, searchText, shownFor, snippetsOf, suggest, unquote, type Hit, type Preds,
  type Shown,
  type Sugg,
} from './search';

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
    replaceHash(h);
    route.set(parse(h));
  } else go(h);
}

// The exact switch, inside the search box (both boxes): it puts the query in quotes, or takes them away, so the
// query (and the address) stays the one state. Until 19/11/2026 it sat above the results, and on a wide screen,
// whose box is in the header, far from the box (the user: "why isn't it near the search bar?").
export function ExactSwitch({ q, input }: { q: string; input: { current: HTMLInputElement | null } }) {
  const t = q.trim();
  const words = unquote(t).trim();
  if (!t || !words) return null;
  const ex = isExact(t);
  return (
    <button type="button" class={'exact' + (ex ? ' on' : '')} aria-pressed={ex} title="המילים כפי שנכתבו בלבד"
      onClick={() => {
        setQuery(ex ? words : '"' + words + '"');
        if (input.current && (wide() || document.activeElement === input.current)) input.current.focus();
      }}>מדויק</button>
  );
}

// The first result, for Enter in either box. `text`: a hit of the text, opened with its words marked (F8); `num`:
// its words are in that note, whose card opens.
export type First = { id: string; text: boolean; num?: string };
export const firstHit = store<First | null>(null);
export function openResult(id: string, q: string, text = false, num?: string) {
  addSearch(q);
  go(text ? resultHash(id, q, num) : entryHash(id));
}
export function searchKey(e: KeyboardEvent, q: string) {
  if (e.key === 'Escape') { setQuery(''); return; }
  if (e.key === 'Enter') {
    e.preventDefault();
    const f = firstHit.get();
    if (f) openResult(f.id, q, f.text, f.num);
  }
}

// `members`: the row's entries, in the suggestions' order (the first is `id`, what Enter opens)
type Group = { hw: string; sec: string; id: string; n: number; fuzzy?: boolean; members: { id: string; idx: number }[] };
// `hq`: the query the text's hits are for. While the search for a newer one runs, the older hits stay, dimmed.
// `dym`: "did you mean" for `hq`, when the text found nothing (#9); emptied at every keystroke.
type Found = { q: string; groups: Group[]; hits: Hit[]; hq: string; total: number; match: (w: string) => boolean; preds: Preds; dym: string[] } | null;

// the same headword in the same section is one row ("אהבה, ערכים כלליים, 4 ערכים"); quote marks aside ("אמון"
// and אמון are one headword). Until 5/12/2026 the row opened the first entry, with no way to the others (the
// user: "דמיון, 2 ערכים" gave one of them); now a click opens the row in place, listing them (GroupRow).
const bare = (s: string) => s.replace(/["'״׳]/g, '').trim();
function group(s: Sugg[]): Group[] {
  const out: Group[] = [];
  for (const x of s) {
    const g = out.find((y) => bare(y.hw) === bare(x.hw) && y.sec === x.sec);
    if (g) { g.n++; g.members.push({ id: x.id, idx: x.idx }); }
    else out.push({ hw: x.hw, sec: x.sec, id: x.id, n: 1, fuzzy: x.fuzzy, members: [{ id: x.id, idx: x.idx }] });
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
const lead = (groups: Group[], hits: Hit[] | null): First | null =>
  groups[0] && !groups[0].fuzzy ? { id: groups[0].id, text: false } : !hits ? null
    : hits[0] ? { id: hits[0].id, text: true, num: hits[0].shown && hits[0].shown.note }
      : groups[0] ? { id: groups[0].id, text: false } : null;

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
    // asked of this screen's own state, not of `searchLoaded`: the files may have come between its first render and
    // here, and it would say "loading" for good (until 14/12/2026)
    if (!ready) load();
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
  // Before the paint (layout effect): until 14/12/2026 one frame held neither "loading" nor the headwords.
  useLayoutEffect(() => {
    if (!ready) return;
    const g = ++gen.current;
    const t = q.trim();
    window.clearTimeout(timer.current);
    if (!t) { setFound(null); setBusy(false); firstHit.set(null); return; }
    const groups = headRows(t);
    setFound((f) => (f ? { ...f, q: t, groups, dym: [] } : { q: t, groups, hits: [], hq: '', total: 0, match: () => false, preds: [], dym: [] }));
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
      setFound({ q: t, groups, hits: r.hits, hq: t, total: r.total, match: r.match, preds: r.preds, dym });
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
  // a click opens the entry here; Ctrl/⌘+click or the middle button in a new tab. A hit of the text opens with its
  // words marked, and its note's card when its words are in a note (F8).
  const open = (id: string, hw: string, text = false, num?: string) => {
    const hash = text ? resultHash(id, t, num) : entryHash(id);
    return {
      onClick: (e: MouseEvent) => {
        e.preventDefault();
        if (e.ctrlKey || e.metaKey) { addSearch(q); openTab(hash, hw || 'קריאה'); } else openResult(id, q, text, num);
      },
      onAuxClick: (e: MouseEvent) => {
        if (e.button !== 1) return;
        e.preventDefault();
        addSearch(q);
        openTab(hash, hw || 'קריאה');
      },
    };
  };
  const lazy = useLazyShown(found);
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
        <ExactSwitch q={q} input={input} />
        {q && <button type="button" class="clear" aria-label="נקה" onClick={() => { setQuery(''); input.current && input.current.focus(); }}><Icon n="x" size={18} /></button>}
      </form>
      <div class="results" aria-busy={!ready}>
        {t && words && ex && <p class="smode">חיפוש מדויק: המילים כפי שנכתבו, כולן; הקרובות זו לזו קודם</p>}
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
              // keyed by the query too: a new query closes an open row
              <li key={found.q + '|' + g.id}>{g.n > 1
                ? <GroupRow g={g} q={words} open={open} />
                : <a href={entryHash(g.id)} {...open(g.id, g.hw)}>
                  <span class="t"><Head hw={g.hw} q={words} /></span>
                  <span class="s">{g.sec}</span>
                </a>}</li>))}</ul>
          </section>
        )}
        {t && found && found.hits.length > 0 && (
          <section class={'hits' + (fresh ? '' : ' stale')} aria-busy={!fresh}>
            <h2>בכל הטקסט{!fresh ? '' : found.total > found.hits.length ? ` (${found.hits.length} הראשונים מתוך ${found.total})` : ` (${found.total})`}</h2>
            {found.hits.map((h, i) => (
              <Fragment key={h.id}>
                {/* where the hits holding every word as written end and the looser ones begin */}
                {i > 0 && !h.asWritten && found.hits[i - 1].asWritten && <h3 class="tier">גם בצורות אחרות</h3>}
                {(() => {
                  const s = h.shown || (lazy.hq === found.hq ? lazy.m.get(h.id) : undefined);
                  // the headword is marked too: an entry found by its headword alone ("גרא" → גוריא) showed
                  // nothing marked (the user, 19/11: "the second search result isn't highlighted")
                  const match = s ? markerFor(found.preds, (h.hw + ' ' + s.lead + ' ' + (s.pass || '')).split(/\s+/))
                    : found.match;
                  return (
                    <a class="hit" href={resultHash(h.id, found.hq, s && s.note)} ref={s ? undefined : lazy.ref(h.id)}
                      {...open(h.id, h.hw, true, s && s.note)}>
                      <span class="h">{h.hw ? <Marked text={h.hw} match={match} /> : h.sec}{h.hw ? <span>{h.sec}</span> : null}</span>
                      {s ? <ShownText s={s} match={match} />
                        : <span class="p"><Marked text={h.snip} match={match} /></span>}
                    </a>
                  );
                })()}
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

// A headword row of several entries (5/12/2026, docs/plan-search-groups.md): a button that opens in place, listing
// each entry by its opening words (snip/, the text hits' files), fetched on the first open. A click on one opens
// it; Ctrl+click or the middle button, in a new tab, as every result.
type Opener = (id: string, hw: string) => { onClick: (e: MouseEvent) => void; onAuxClick: (e: MouseEvent) => void };
// A file that did not come (a lost signal) names the entries by their headword for now; the next opening retries.
// The row lives as long as its query (keyed by it), so a late answer only fills a row still shown.
function GroupRow({ g, q, open }: { g: Group; q: string; open: Opener }) {
  const [on, setOn] = useState(false);
  const [snips, setSnips] = useState<string[] | null>(null);
  const asked = useRef(false);
  const alive = useRef(true);
  useEffect(() => () => { alive.current = false; }, []);
  const toggle = () => {
    const now = !on;
    setOn(now);
    if (now && !asked.current) {
      asked.current = true;
      snippetsOf(g.members.map((x) => x.idx), true).then(
        (s) => { if (alive.current) setSnips(s); },
        () => { asked.current = false; if (alive.current) setSnips(g.members.map(() => '')); });
    }
  };
  const list = 'grp-' + g.id.replace(/\s/g, '_');     // aria-controls is a list of ids: no spaces
  return (
    <Fragment>
      <button type="button" class={'grp' + (on ? ' on' : '')} aria-expanded={on} aria-controls={list} onClick={toggle}>
        <span class="t"><Head hw={g.hw} q={q} /></span>
        <span class="s">{g.sec + ', ' + g.n + ' ערכים'}<span aria-hidden="true"><Icon n="chev" size={16} /></span></span>
      </button>
      {on && (
        <ul class="members" id={list}>{g.members.map((x, i) => (
          // each its own card: as one block of lines they read as one paragraph (the user, 5/12; numbers and
          // bullets beside them were tried and dropped)
          <li key={x.id}><a href={entryHash(x.id)} {...open(x.id, g.hw)}>
            <span>{snips ? (snips[i] || g.hw) : '…'}</span>
          </a></li>))}</ul>
      )}
    </Fragment>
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
      {on && <ExactSwitch q={q} input={input} />}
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

// What a hit of the text shows (F8 + #60, docs/plan-result-text.md 5): the entry's opening words, "…", the words
// found. Words found in a note are a block of their own under the opening, set apart as a note (the user, 19/11:
// "make a visual note that it's a footnote, also in the search result"): its number, a smaller size, a rule.
// `match`: the row's marker (markerFor over the headword and these words: the strongest form per query word).
function ShownText({ s, match }: { s: Shown; match: (w: string) => boolean }) {
  const open = s.lead ? <><Marked text={s.lead} match={match} />{s.leadCut ? ' …' : ''}</> : null;
  if (s.pass === null) return <span class="p">{open}</span>;
  // one "…" between the opening and the passage (the opening's)
  const dots = s.cutStart && !(s.note === undefined && open && s.leadCut);
  const pass = <>{dots ? '… ' : ''}<Marked text={s.pass} match={match} />{s.cutEnd ? ' …' : ''}</>;
  if (s.note !== undefined) {
    return (
      <>
        {open && <span class="p p-lead">{open}</span>}
        <span class="p-note"><span class="n-lab">הערה <b>{s.note}</b></span> {pass}</span>
      </>
    );
  }
  return <span class="p">{open}{open ? ' ' : ''}{pass}</span>;
}

// Rows past the first FIRST_SHOWN (or whose text came too late): their words found when the row comes within 600 px
// of the view. One observer for the list; a row is observed while it shows its snippet; what comes for an older
// query is dropped.
function useLazyShown(found: Found) {
  const [got, setGot] = useState<{ hq: string; m: Map<string, Shown> }>({ hq: '', m: new Map() });
  const cur = useRef(found);
  cur.current = found;
  const io = useRef<IntersectionObserver | null>(null);
  const els = useRef(new Map<string, Element>());
  const ids = useRef(new WeakMap<Element, string>());
  useEffect(() => {
    if (typeof IntersectionObserver === 'undefined') return undefined;
    const o = new IntersectionObserver((es) => {
      for (const e of es) {
        if (!e.isIntersecting) continue;
        o.unobserve(e.target);
        const f = cur.current;
        const id = ids.current.get(e.target);
        const h = f && f.hits.find((x) => x.id === id);
        if (!f || !h) continue;
        const hq = f.hq;
        shownFor([h.idx], f.preds).then(([s]) => {
          if (!s || !cur.current || cur.current.hq !== hq) return;
          setGot((g) => {
            const m = g.hq === hq ? new Map(g.m) : new Map<string, Shown>();
            m.set(h.id, s);
            return { hq, m };
          });
        });
      }
    }, { rootMargin: '600px 0px' });
    io.current = o;
    els.current.forEach((el) => o.observe(el));
    return () => { o.disconnect(); io.current = null; };
  }, []);
  const ref = (id: string) => (el: Element | null) => {
    const prev = els.current.get(id);
    if (prev && prev !== el && io.current) io.current.unobserve(prev);
    if (!el) { els.current.delete(id); return; }
    els.current.set(id, el);
    ids.current.set(el, id);
    if (io.current) io.current.observe(el);
  };
  return { hq: got.hq, m: got.m, ref };
}

// a snippet with the words the query matched marked
function Marked({ text, match }: { text: string; match: (w: string) => boolean }) {
  const parts = text.split(/(\s+)/);
  return <>{parts.map((p, i) => (i % 2 === 0 && p && match(p) ? <mark key={i}>{p}</mark> : p))}</>;
}
