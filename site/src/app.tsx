import { useEffect, useRef, useState } from 'preact/hooks';
import { useStore } from './store';
import { entryHash, go, isReader, noteHash, parse, quietHash, resultHash, route, type Route } from './route';
import { byNum, entryIndex, entryRow, loadIndex, loadToc, placeName, resolveId, sections, startChunk, type EntryRow } from './data';
import { migrate, migrated } from './migrate';
import { markerFor, predsOf, prepareQuery } from './search';
import { Reader } from './reader';
import {
  activeTab, addVisit, closeTab, openSheet, openTab, place, switchTab, tabs, updateTab, type Place,
} from './state';
import { Icon, TabsIcon } from './icons';
import { SheetHost, TocList, firstLetter, openRefInNewTab, railLetters } from './sheets';
import { Home, SavedView, HistoryView } from './views';
import { HeaderSearch, SearchView, prepareSearch } from './searchview';
import { hoverOff, hoverOn, hoverReset } from './peek';
import { booksOf } from './sources';

// the finger on the way to search: its files start loading before the screen opens
const warmSearch = () => { prepareSearch().catch(() => undefined); };

// Direction A, "Jerusalem ceramic" (design/mockups/index.html): a classic app frame, the bars always in sight.
export function App() {
  const r = useStore(route);
  const reading = isReader(r);
  // the stored ids brought up to this build, in the background (migrate.ts, F7)
  useEffect(() => { migrate(); }, []);
  return (
    <div class={'app' + (reading ? ' reading' : '')}>
      <Header r={r} />
      <TabStrip />
      {reading && <TocSide />}
      <main class="main">
        {reading ? <ReaderView r={r} /> :
          r.name === 'search' ? <SearchView q={r.q} /> :
          r.name === 'saved' ? <SavedView /> :
          r.name === 'history' ? <HistoryView /> : <Home />}
      </main>
      {reading && <LetterRail />}
      {reading && <Progress />}
      <TabBar r={r} />
      <SheetHost />
    </div>
  );
}

function Header({ r }: { r: Route }) {
  const p = useStore(place);
  const t = useStore(tabs);
  const reading = isReader(r);
  return (
    <header class="top">
      <a class="brand" href="#/"><span class="tile" aria-hidden="true">מ</span>מילון הראיה</a>
      {reading && p ? (
        <button class="where" onClick={() => openSheet({ kind: 'toc' })} aria-label="תוכן">
          <span class="w-sec">{p.sec}</span>{p.hw ? <span class="w-hw">{p.hw}</span> : p.letter ? <span class="w-hw">{p.letter}</span> : null}
        </button>
      ) : <span class="where-title">{titleOf(r)}</span>}
      <nav class="topnav">
        <a href="#/" class={r.name === 'home' ? 'on' : ''}>תוכן</a>
        <a href="#/read" class={reading ? 'on' : ''}>קריאה</a>
        <a href="#/saved" class={r.name === 'saved' ? 'on' : ''}>שמורים</a>
        <a href="#/history" class={r.name === 'history' ? 'on' : ''}>היסטוריה</a>
      </nav>
      <HeaderSearch q={r.name === 'search' ? r.q : ''} on={r.name === 'search'} />
      <div class="acts">
        <button class="act-search" aria-label="חיפוש" onPointerDown={warmSearch} onClick={() => go('#/search')}><Icon n="search" /></button>
        <button aria-label="תצוגה" onClick={() => openSheet({ kind: 'settings' })}><Icon n="aa" /></button>
        {/* phones: a new tab beside the tabs' counter, as in Chrome's toolbar (the user, 17/11: "the tabs aren't
            communicated well enough in phone"); wide screens have the + at the end of the tab strip */}
        <button class="act-new" aria-label="לשונית חדשה" title="לשונית חדשה" onClick={() => openTab('#/', 'בית')}><Icon n="plus" /></button>
        <button aria-label="לשוניות" title="הלשוניות הפתוחות" onClick={() => openSheet({ kind: 'tabs' })}><TabsIcon count={t.length} /></button>
      </div>
    </header>
  );
}

// wide screens: the open tabs, always in sight, as in a browser (on phones they are behind the counter button)
function TabStrip() {
  const list = useStore(tabs);
  const act = useStore(activeTab);
  return (
    <nav class="tabstrip" aria-label="לשוניות">
      {list.map((t) => (
        <div key={t.key} class={'ts-tab' + (t.key === act ? ' on' : '')}>
          <button class="ts-go" onClick={() => switchTab(t.key)} title={t.title}>{t.title}</button>
          {list.length > 1 && <button class="ts-x" aria-label={'סגור את ' + t.title} onClick={() => closeTab(t.key)}><Icon n="x" size={14} /></button>}
        </div>
      ))}
      <button class="ts-new" aria-label="לשונית חדשה" title="לשונית חדשה" onClick={() => openTab('#/', 'בית')}><Icon n="plus" size={16} /></button>
    </nav>
  );
}

const titleOf = (r: Route) =>
  r.name === 'search' ? 'חיפוש' : r.name === 'saved' ? 'שמורים' : r.name === 'history' ? 'היסטוריה' : '';

function TabBar({ r }: { r: Route }) {
  const items: [string, string, string, boolean][] = [
    ['#/', 'toc', 'תוכן', r.name === 'home'],
    ['#/read', 'read', 'קריאה', isReader(r)],
    ['#/search', 'search', 'חיפוש', r.name === 'search'],
    ['#/saved', 'saved', 'שמורים', r.name === 'saved'],
    ['#/history', 'hist', 'היסטוריה', r.name === 'history'],
  ];
  return (
    <nav class="tabbar">
      {items.map(([h, i, t, on]) => (
        <a key={h} href={h} class={on ? 'on' : ''} aria-current={on ? 'page' : undefined}
          onPointerDown={i === 'search' ? warmSearch : undefined}><Icon n={i} /><span>{t}</span></a>
      ))}
    </nav>
  );
}

// how far into the book the place is: a thin line above the tab bar
function Progress() {
  const p = useStore(place);
  const frac = p ? Math.min(1, Math.max(0, p.frac)) : 0;
  return <div class="prog" aria-hidden="true"><i style={{ width: (frac * 100).toFixed(2) + '%' }} /></div>;
}

// wide screens: the table of contents beside the text, the place marked. When the reader comes to another section
// (or another part of a section made of parts), the column scrolls to it, unless it is in sight already: the
// appendices' names list is beside the text only if one sees it (until 18/11/2026 the column stayed at the
// book's start). Within a section it stays where the reader put it.
function TocSide() {
  const p = useStore(place);
  const [ready, setReady] = useState(false);
  const side = useRef<HTMLElement>(null);
  useEffect(() => { loadToc().then(() => setReady(true)); }, []);
  const c = ready && p ? byNum.get(p.n) : undefined;
  const at = c ? c.sec + ':' + (c.part === undefined ? '' : c.part) : '';
  useEffect(() => {
    const box = side.current;
    if (!box || !at) return;
    // after the row has opened (TocList renders the place's row open)
    requestAnimationFrame(() => {
      const el = box.querySelector<HTMLElement>('.tl-part > button.cur') || box.querySelector<HTMLElement>('.tl-row.cur');
      if (!el) return;
      const r = el.getBoundingClientRect(), b = box.getBoundingClientRect();
      if (r.top >= b.top && r.bottom <= b.bottom) return;
      box.scrollTop += r.top - b.top - 12;
    });
  }, [at]);
  if (!ready) return <aside class="tocside" />;
  return <aside class="tocside" aria-label="תוכן" ref={side}><TocList cur={c} /></aside>;
}

// Phones: the current section's letters at the edge of the text (sheets.tsx, railLetters). A finger slides along
// the rail and a large bubble shows the letter under it; lifting it goes there, as in a phone's contacts. Until
// 17/11/2026 the letters were 11px links 19px apart, too small to hit (the user's phone screenshot).
function LetterRail() {
  const p = useStore(place);
  const [rows, setRows] = useState<EntryRow[] | null>(null);
  const [, setReady] = useState(0);
  const [touch, setTouch] = useState<{ i: number; y: number } | null>(null);
  const nav = useRef<HTMLElement>(null);
  const lifted = useRef(0);         // when a finger last left the rail: the click that follows is not a second jump
  useEffect(() => {
    loadToc().then(() => setReady(1));
    loadIndex().then(setRows, () => undefined);
  }, []);
  const c = p ? byNum.get(p.n) : undefined;
  if (!p || !c || !sections[c.sec]) return null;
  const letters = railLetters(sections[c.sec], rows);
  if (letters.length < 2) return null;
  const cur = letters[0].byHw ? firstLetter(p.hw) : c.letter;
  // the letter under the finger, by its height on the rail
  const at = (e: PointerEvent) => {
    const kids = Array.from(nav.current!.children) as HTMLElement[];
    let i = kids.findIndex((k) => e.clientY < k.getBoundingClientRect().bottom);
    if (i < 0) i = kids.length - 1;
    const r = kids[i].getBoundingClientRect();
    return { i, y: r.top + r.height / 2 };
  };
  return (
    <>
      <nav class="rail" aria-label="אותיות" ref={nav}
        onPointerDown={(e) => {
          if (e.pointerType === 'mouse') return;         // a mouse clicks the links
          e.preventDefault();
          (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
          setTouch(at(e));
        }}
        onPointerMove={(e) => { if (touch) setTouch(at(e)); }}
        onPointerUp={(e) => {
          if (!touch) return;
          const t = at(e);
          setTouch(null);
          lifted.current = Date.now();
          go(letters[t.i].href);
        }}
        onPointerCancel={() => setTouch(null)}
        onClickCapture={(e) => { if (Date.now() - lifted.current < 600) e.preventDefault(); }}>
        {letters.map((x, i) => (
          <a key={x.l} href={x.href} class={(x.l === cur ? 'cur' : '') + (touch && touch.i === i ? ' on' : '')}>{x.l}</a>
        ))}
      </nav>
      {touch && <div class="rail-bubble" aria-hidden="true" style={{ top: touch.y + 'px' }}>{letters[touch.i].l}</div>}
    </>
  );
}

function ReaderView({ r }: { r: Route }) {
  const box = useRef<HTMLDivElement>(null);
  const eng = useRef<Reader | null>(null);
  const saveT = useRef(0);

  useEffect(() => {
    eng.current = new Reader(box.current!, {
      place(pl) {
        const p: Place = pl;
        quietHash(entryHash(p.id));
        window.clearTimeout(saveT.current);
        saveT.current = window.setTimeout(() => {
          place.set(p);
          updateTab(entryHash(p.id), p.hw || p.sec);
        }, 250);
      },
      ref(id, el) { hoverReset(); openSheet({ kind: 'ref', id, anchor: el.getBoundingClientRect() }); },
      refNewTab: openRefInNewTab,
      note(html, num, el, entry) { hoverReset(); openSheet({ kind: 'note', html, num, anchor: el.getBoundingClientRect(), entry }); },
      hover(h) {
        if (!h) { hoverOff(); return; }
        hoverOn(h.el, () => h.kind === 'ref'
          ? { kind: 'ref', id: h.id, anchor: h.el.getBoundingClientRect(), peek: true }
          : h.kind === 'src'
            ? { kind: 'src', text: h.el.textContent || '', books: booksOf(h.el), anchor: h.el.getBoundingClientRect(), peek: true }
            : { kind: 'note', html: h.html, num: h.num, anchor: h.el.getBoundingClientRect(), peek: true, entry: h.entry });
      },
      entry(id, hw, sec) { openSheet({ kind: 'entry', id, hw, sec }); },
      source(text, el) { hoverReset(); openSheet({ kind: 'src', text, books: booksOf(el), anchor: el.getBoundingClientRect() }); },
      // B hid the bars while reading; A keeps them in sight (a tap and the scrolling direction are not used now)
      tap() {},
      scrollDir() {},
    });
    return () => { eng.current!.destroy(); eng.current = null; };
  }, []);

  // every navigation opens, also to where the reader already is: a section chosen again in the contents after
  // some scrolling goes back to its start (the user, 17/11/2026; until then the reader stayed put, as the address
  // named the same place). Each route.set is a navigation (hashchange, go, navigate), a new object each time.
  useEffect(() => {
    let live = true;
    (async () => {
      await loadToc();
      const e = eng.current;
      if (!e || !live) return;
      if (r.name === 'entry') {
        // an id from before this build (a shared link, a tab) is led to its entry's id now, and the address says
        // the new one (F7); an entry no longer in the book: the start, and a card that says so
        const res = await resolveId(r.id);
        if (!live) return;
        // offline: the reader's "no connection" state, and this address again when the connection is back
        if ('failed' in res) { e.offline(() => { if (live) route.set(parse(location.hash)); }); return; }
        if ('gone' in res) { await e.open(startChunk().n); if (live) openSheet({ kind: 'ref', id: r.id }); return; }
        const id = res.id;
        if (id !== r.id) quietHash(r.q ? resultHash(id, r.q, r.note) : r.note ? noteHash(id, r.note) : entryHash(id));
        // opened from a search result (#/e/<id>?q=...): the query's words, as the search counts them (F8); stop.json
        // only, fetched while the entry loads
        const matchP = r.q
          ? prepareQuery(r.q).then((pq) => { const ps = predsOf(pq); return (words: string[]) => markerFor(ps, words); })
          : Promise.resolve(undefined);
        // a link to a note (#/e/<id>?n=3): the entry, then its note's card. The address drops the note and the query
        // first, so closing the card (history.back() to this step) doesn't come back to the link and open it again.
        const note = async () => {
          const match = await matchP;
          if (!live) return;
          if (r.note || r.q) quietHash(entryHash(id));
          if (match) e.markWords(id, match);
          if (r.note) e.openNote(id, r.note, match);
        };
        // the stored place's chunk, when the stored ids are this build's (else its `n` may name another chunk)
        const p = place.get();
        if (p && p.id === id && migrated()) { await e.open(p.n, id); await note(); return; }
        const i = await entryIndex(id);
        const row = i === undefined ? undefined : entryRow(i);
        if (!live) return;
        if (row) {
          addVisit({ id: row[0], hw: row[1], sec: placeName(row[3], row[2]) });
          await e.open(row[2], row[0], 0, true);
          await note();
        } else await e.open(startChunk().n);
      } else if (r.name === 'chunk') {
        await e.open(r.n);
      } else {
        // the stored place, once it is this build's (migrate.ts); nothing read yet: the dictionary's start, after
        // the book's opening pages (they are in the contents)
        await migrate();
        if (!live) return;
        const p = place.get();
        await e.open(p ? p.n : startChunk().n, p ? p.id : undefined);
      }
    })();
    loadIndex();
    return () => { live = false; };
  }, [r]);

  return <div class="reader" ref={box} />;
}
