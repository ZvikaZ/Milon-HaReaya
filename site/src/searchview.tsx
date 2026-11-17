import { useEffect, useRef, useState } from 'preact/hooks';
import { store, useStore } from './store';
import { entryHash, go, parse, route } from './route';
import { loadIndex, loadToc } from './data';
import { addSearch, openEntryInNewTab, searches } from './state';
import { Icon } from './icons';
import { loadHeads, searchText, suggest, type Hit, type Sugg } from './search';

// Search as you type (docs/next-phase-web-apps.md 4.4): headwords first, then the text. The query lives in the
// address (#/search?q=...), and two boxes write it: on phones the page's own box, at the bottom within the thumb's
// reach (direction B); on wide screens the box in the header (the page's box is hidden there).

export const wide = () => window.matchMedia('(min-width: 960px)').matches;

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

type Group = { hw: string; sec: string; id: string; n: number };
type Found = { q: string; groups: Group[]; hits: Hit[]; total: number; match: (w: string) => boolean } | null;

// the same headword in the same section is one row ("אהבה, ערכים כלליים, 4 ערכים"), opening the first
function group(s: Sugg[]): Group[] {
  const out: Group[] = [];
  for (const x of s) {
    const g = out.find((y) => y.hw === x.hw && y.sec === x.sec);
    if (g) g.n++; else out.push({ hw: x.hw, sec: x.sec, id: x.id, n: 1 });
  }
  return out;
}

export function SearchView({ q }: { q: string }) {
  const [found, setFound] = useState<Found>(null);
  const [busy, setBusy] = useState(false);
  const [ready, setReady] = useState(false);
  const gen = useRef(0);
  const timer = useRef(0);
  const input = useRef<HTMLInputElement>(null);
  const recent = useStore(searches);

  useEffect(() => {
    loadToc().then(() => Promise.all([loadIndex(), loadHeads()])).then(() => setReady(true));
    if (!wide() && input.current && !q) input.current.focus();
    return () => {
      window.clearTimeout(timer.current);
      firstHit.set(null);
      delete document.documentElement.dataset.typing;
    };
  }, []);

  // every change of the query (either box, back, a link): search after a short pause
  useEffect(() => {
    if (!ready) return;
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => run(q), found ? 120 : 0);
  }, [q, ready]);

  // the phone's keyboard: keep the box above it (iOS leaves fixed elements under the keyboard)
  useEffect(() => {
    const vv = window.visualViewport;
    if (!vv) return;
    const fit = () => {
      const kb = Math.max(0, window.innerHeight - vv.height - vv.offsetTop);
      document.documentElement.style.setProperty('--kb', kb > 80 ? kb + 'px' : '0px');
    };
    vv.addEventListener('resize', fit);
    vv.addEventListener('scroll', fit);
    return () => {
      vv.removeEventListener('resize', fit);
      vv.removeEventListener('scroll', fit);
      document.documentElement.style.setProperty('--kb', '0px');
    };
  }, []);

  async function run(v: string) {
    const g = ++gen.current;
    const t = v.trim();
    if (!t) { setFound(null); setBusy(false); firstHit.set(null); return; }
    const groups = group(suggest(t, 12)).slice(0, 6);
    setFound((f) => ({ q: t, groups, hits: f && f.q && t.startsWith(f.q) ? f.hits : [], total: f ? f.total : 0, match: f ? f.match : () => false }));
    firstHit.set(groups[0] ? groups[0].id : null);
    setBusy(true);
    const r = await searchText(t);
    if (g !== gen.current) return;
    setFound({ q: t, groups, hits: r.hits, total: r.total, match: r.match });
    if (!groups[0]) firstHit.set(r.hits[0] ? r.hits[0].id : null);
    setBusy(false);
  }

  const t = q.trim();
  const empty = ready && found && !busy && t && found.groups.length === 0 && found.hits.length === 0;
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
      <div class="results">
        {!t && (
          recent.length ? (
            <section class="recent">
              <h2>חיפושים אחרונים</h2>
              <div class="chips">{recent.slice(0, 12).map((x) => (
                <button key={x.q} onClick={() => setQuery(x.q)}>{x.q}</button>))}</div>
              <button class="link" onClick={() => searches.set([])}>נקה חיפושים אחרונים</button>
            </section>
          ) : <p class="empty">הקלידו ערך או מילה. התוצאות מופיעות תוך כדי הקלדה: קודם הערכים, אחר כך כל מקום בספר שהמילה מופיעה בו.</p>
        )}
        {t && found && found.groups.length > 0 && (
          <section>
            <h2>ערכים</h2>
            <ul class="sugg">{found.groups.map((g) => (
              <li key={g.id}><a href={entryHash(g.id)} {...open(g.id, g.hw)}>
                <span class="t"><Head hw={g.hw} q={t} /></span>
                <span class="s">{g.sec}{g.n > 1 ? ', ' + g.n + ' ערכים' : ''}</span>
              </a></li>))}</ul>
          </section>
        )}
        {t && found && found.hits.length > 0 && (
          <section>
            <h2>בכל הטקסט{found.total > found.hits.length ? ` (${found.hits.length} הראשונים מתוך ${found.total})` : ` (${found.total})`}</h2>
            {found.hits.map((h) => (
              <a key={h.id} class="hit" href={entryHash(h.id)} {...open(h.id, h.hw)}>
                <span class="h">{h.hw || h.sec}{h.hw ? <span>{h.sec}</span> : null}</span>
                <span class="p"><Marked text={h.snip} match={found.match} /></span>
              </a>))}
          </section>
        )}
        {empty && <p class="empty">לא נמצא דבר עבור "{t}". נסו מילה קצרה יותר, צורה אחרת של המילה או כתיב אחר.</p>}
      </div>
      <form class="sbox" role="search" onSubmit={(e) => e.preventDefault()}>
        <Icon n="search" />
        <input ref={input} type="search" enterKeyHint="search" value={q} placeholder="חיפוש ערך או מילה" aria-label="חיפוש"
          autoComplete="off" autoCorrect="off" spellcheck={false}
          onInput={(e) => setQuery((e.currentTarget as HTMLInputElement).value)} onKeyDown={(e) => searchKey(e, q)}
          onFocus={() => { document.documentElement.dataset.typing = '1'; }}
          onBlur={() => { delete document.documentElement.dataset.typing; }} />
        {busy && <span class="spin" aria-hidden="true" />}
        {q && <button type="button" class="clear" aria-label="נקה" onClick={() => { setQuery(''); input.current && input.current.focus(); }}><Icon n="x" size={18} /></button>}
      </form>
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
        autoComplete="off" autoCorrect="off" spellcheck={false}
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
