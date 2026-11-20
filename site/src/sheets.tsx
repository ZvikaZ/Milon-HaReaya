import { useEffect, useLayoutEffect, useRef, useState } from 'preact/hooks';
import { useStore } from './store';
import { entryHash, noteHash } from './route';
import {
  byNum, chunks, entryArticle, entryIndex, FRONT_TITLE, headwordOfId, isFront, loadIndex, loadNames, loadToc, resolveId,
  placeName, sections, entryRow, type ChunkInfo, type EntryRow, type NameRow, type Part, type Section,
} from './data';
import {
  activeTab, closeSheet, closeTab, isPeek, isSaved, navigate, openEntryInNewTab, openSheet, openTab, place, saved, settings,
  sheet, SIZES, SPACINGS, switchTab, tabs, toggleSaved, type SheetState,
} from './state';
import { Icon } from './icons';
import { OfflineRow } from './offlinerow';
import { canInstall, installEvent, installNow } from './install';
import { cardEnter, cardLeave, hoverReset } from './peek';
import { snippetsOf } from './search';
import { booksOf, sourceData, type Book } from './sources';

const wide = () => window.matchMedia('(min-width: 960px)').matches;

// One sheet at a time: a bottom sheet on phones; on wide screens a card beside the word it came from.
export function SheetHost() {
  const s = useStore(sheet);
  const card = useRef<HTMLDivElement>(null);
  const [pos, setPos] = useState<{ top: number; left: number } | null>(null);

  useLayoutEffect(() => {
    const anchor = s && 'anchor' in s ? s.anchor : undefined;
    if (!s || !anchor || !wide() || !card.current) { setPos(null); return; }
    const place = () => {
      const el = card.current;
      if (!el) return;
      const h = el.offsetHeight;
      const col = document.querySelector('.reader');
      const colLeft = col ? col.getBoundingClientRect().left : anchor.left;
      const left = Math.max(16, colLeft - 360 - 24);
      const top = Math.max(80, Math.min(anchor.top - 40, window.innerHeight - h - 24));
      setPos((p) => (p && p.top === top && p.left === left ? p : { top, left }));
    };
    place();
    // the card was measured while it said "loading": when the entry arrives it grows, and must stay on screen
    if (typeof ResizeObserver === 'undefined') return;
    const ro = new ResizeObserver(place);
    ro.observe(card.current);
    return () => ro.disconnect();
  }, [s]);

  useEffect(() => {
    const key = (e: KeyboardEvent) => { if (e.key === 'Escape' && sheet.get()) closeSheet(); };
    window.addEventListener('keydown', key);
    return () => window.removeEventListener('keydown', key);
  }, []);

  if (!s) return null;
  const floating = !!pos;
  // a card the mouse opened (peek.ts): the page stays live around it (no scrim), and it goes when the mouse leaves
  const peek = isPeek(s);
  return (
    <div class={'sheethost' + (floating ? ' floating' : '') + (peek ? ' peek' : '')}>
      {!peek && <div class="scrim" onClick={closeSheet} />}
      <div class={'sheet sheet-' + s.kind} ref={card} role="dialog" aria-modal={peek ? undefined : 'true'}
        onMouseEnter={cardEnter} onMouseLeave={cardLeave}
        style={pos ? { top: pos.top + 'px', left: pos.left + 'px' } : undefined}>
        {!floating && <div class="grip" />}
        <button class="close" aria-label="סגור" onClick={closeSheet}><Icon n="x" size={20} /></button>
        <SheetBody s={s} />
      </div>
    </div>
  );
}

// A reference (°) opened in a new tab, titled by its headword (the reader's Ctrl+click and the cards')
export function openRefInNewTab(asked: string) {
  resolveId(asked).then(async (r) => {
    const id = 'id' in r ? r.id : asked;     // gone or offline: the tab says so when it opens
    const i = await entryIndex(id).catch(() => undefined);
    const row = i === undefined ? undefined : entryRow(i);
    openEntryInNewTab(id, row ? row[1] : null);
  });
}

// A reference inside a card (a preview or a note): its own preview takes the card's place, where the card is;
// Ctrl/⌘+click or the middle button opens it in a new tab. The links are the reader's (<a class="x" data-to>, no
// href: the reader handles their clicks), so until 17/11/2026 a click inside a card did nothing (the user).
function cardClick(anchor: DOMRect | undefined) {
  return (e: MouseEvent) => {
    if (e.button > 1) return;
    const src = (e.target as HTMLElement).closest<HTMLElement>('span.src.bk');
    const x = (e.target as HTMLElement).closest<HTMLElement>('a.x');
    if (src && !x && e.button === 0) { hoverReset(); openSheet({ kind: 'src', text: src.textContent || '', books: booksOf(src), anchor }); return; }
    if (!x || !x.dataset.to) return;
    e.preventDefault();
    if (e.ctrlKey || e.metaKey || e.button === 1) openRefInNewTab(x.dataset.to);
    else { hoverReset(); openSheet({ kind: 'ref', id: x.dataset.to, anchor }); }
  };
}

function SheetBody({ s }: { s: SheetState }) {
  switch (s.kind) {
    case 'ref': return <RefPreview id={s.id} anchor={s.anchor} hw={s.hw} />;
    case 'note': return <Note html={s.html} num={s.num} anchor={s.anchor} entry={s.entry} />;
    case 'entry': return <EntryMenu id={s.id} hw={s.hw} sec={s.sec} />;
    case 'src': return <SourceCard text={s.text} books={s.books} />;
    case 'toc': return <Toc />;
    case 'settings': return <SettingsPanel />;
    case 'tabs': return <TabsPanel />;
  }
}

// The other entries of the same headword, under a preview: a button that opens their list, each with its section
// and opening words; a click shows that one in the card, Ctrl/⌘+click or the middle button in a new tab. Until
// 18/11/2026 a line said "ועוד 8 ערכים בשם מוסר" and nothing led to them (the user: "it must be accessible"); the
// same day the section was shown only where it was not the card's (the user: "better to say on each which section
// it is from").
function Others({ id, hw, anchor }: { id: string; hw: string; anchor?: DOMRect }) {
  const [list, setList] = useState<{ id: string; sec: string; snip: string }[] | null>(null);
  const [open, setOpen] = useState(false);
  useEffect(() => {
    let live = true;
    setOpen(false);
    loadIndex().then(async (rows) => {
      const idx: number[] = [];
      rows.forEach((r, i) => { if (r[1] && r[1].trim() === hw && r[0] !== id) idx.push(i); });
      const snips = await snippetsOf(idx);
      if (live) setList(idx.map((i, k) => ({ id: rows[i][0], sec: placeName(rows[i][3], rows[i][2]), snip: snips[k] })));
    });
    return () => { live = false; };
  }, [id, hw]);
  if (!list || !list.length) return null;
  const go = (to: string) => (e: MouseEvent) => {
    if (e.button > 1) return;
    e.preventDefault();
    if (e.ctrlKey || e.metaKey || e.button === 1) openRefInNewTab(to);
    else { hoverReset(); openSheet({ kind: 'ref', id: to, anchor }); }
  };
  return (
    <div class="sh-others">
      <button class="sh-more" aria-expanded={open} onClick={() => setOpen(!open)}>
        <span>ועוד {list.length} ערכים בשם "{hw}"</span><Icon n="chev" size={16} />
      </button>
      {open && (
        <ul>{list.map((o) => (
          <li key={o.id}><a href={entryHash(o.id)} onClick={go(o.id)} onAuxClick={go(o.id)}>
            <span class="o-sec">{o.sec}</span><span class="o-snip">{o.snip || '—'}</span>
          </a></li>
        ))}</ul>
      )}
    </div>
  );
}

// The entry an id named is not in this version of the book (F7: retired with nothing to lead to): say so, and
// offer a search for its headword when the id or the caller knows it
export function Gone({ id, hw }: { id: string; hw?: string | null }) {
  const q = hw || headwordOfId(id);
  return (
    <div class="sheet-body">
      <p>הערך אינו בגרסה זו של הספר.</p>
      {q && <div class="btns"><button class="p" onClick={() => navigate('#/search?q=' + encodeURIComponent(q))}>חפש "{q}"</button></div>}
    </div>
  );
}

function RefPreview({ id: asked, anchor, hw: knownHw }: { id: string; anchor?: DOMRect; hw?: string | null }) {
  type Shown = { html: string; hw: string | null; sec: string; id: string };
  const [state, setState] = useState<Shown | null | 'missing' | 'failed'>(null);
  useEffect(() => {
    let live = true;
    setState(null);
    entryArticle(asked).then(async (r) => {
      if (!live) return;
      if (!r) { setState('missing'); return; }
      const hwEl = r.el.querySelector('.hw');
      const hw = hwEl ? hwEl.textContent!.trim() : null;
      // the article without its headword (shown as the title), cut to its first paragraphs
      const clone = r.el.cloneNode(true) as HTMLElement;
      if (hwEl) { const h = clone.querySelector('.hw'); if (h) h.remove(); }
      const ps = Array.from(clone.querySelectorAll('p'));
      ps.slice(3).forEach((p) => p.remove());
      if (live) setState({ html: clone.innerHTML.replace(/^\s*-\s*/, ''), hw, sec: placeName(r.chunk.sec, r.chunk.n), id: r.id });
    }, () => { if (live) setState('failed'); });
    return () => { live = false; };
  }, [asked]);
  if (state === null) return <div class="sheet-body"><p class="muted">טוען…</p></div>;
  if (state === 'missing') return <Gone id={asked} hw={knownHw} />;
  if (state === 'failed') return <div class="sheet-body"><p>לא ניתן לטעון את הערך כעת. בדקו את החיבור ונסו שוב.</p></div>;
  const id = state.id;    // its id now (an old id is led to it)
  return (
    <div class="sheet-body">
      <h2 class="sh-hw">{state.hw || 'ערך'}</h2>
      <div class="sh-sec">{state.sec}</div>
      <div class="sh-text" onClick={cardClick(anchor)} onAuxClick={cardClick(anchor)} dangerouslySetInnerHTML={{ __html: state.html }} />
      {state.hw && <Others id={id} hw={state.hw} anchor={anchor} />}
      <div class="btns">
        <button class="p" onClick={() => navigate(entryHash(id))}>פתח כאן</button>
        <button onClick={() => openEntryInNewTab(id, state.hw)}>פתח בלשונית חדשה</button>
      </div>
    </div>
  );
}

// A note's card. With its entry known (a mark in the reader), its own link can be shared or copied: the entry's
// address and the note's number (route.ts noteHash; the user, 17/11/2026: "a link to a footnote, not only to an entry")
function Note({ html, num, anchor, entry }: { html: string; num: string; anchor?: DOMRect; entry?: string }) {
  const [copied, setCopied] = useState(false);
  const hwOf = () => {
    const a = entry ? document.getElementById(entry) : null;
    const h = a && a.querySelector('.hw');
    return h ? h.textContent!.trim() : '';
  };
  const text = () => {
    const div = document.createElement('div');
    div.innerHTML = html;
    const head = (hwOf() ? hwOf() + ', ' : '') + 'הערה ' + num;
    return head + '\n' + (div.textContent || '').trim() + '\n' + location.origin + location.pathname + noteHash(entry!, num);
  };
  const copy = async () => {
    try { await navigator.clipboard.writeText(text()); setCopied(true); } catch { setCopied(false); }
  };
  const share = async () => {
    try {
      if (navigator.share) { await navigator.share({ title: 'מילון הראיה', text: text() }); return; }
    } catch { /* cancelled */ }
    copy();
  };
  return (
    <div class="sheet-body">
      <div class="sh-sec">הערה {num}</div>
      <div class="sh-text note" onClick={cardClick(anchor)} onAuxClick={cardClick(anchor)} dangerouslySetInnerHTML={{ __html: html }} />
      {entry && (
        <div class="btns">
          <button onClick={share}><Icon n="share" size={18} />שתף</button>
          <button onClick={copy}><Icon n="copy" size={18} />{copied ? 'הועתק' : 'העתק עם קישור'}</button>
        </div>
      )}
    </div>
  );
}

// A source's card (S1, docs/plan-source-abbreviations.md): the source as printed, then each book it cites, by the
// book's own abbreviation lists; "כל הקיצורים" opens the list at the first book's line
// whose words a source's book holds (the user, 21/11/2026: "add the kind of source, ראיה, רציה, הרב הנזיר"): the
// book's list ("כתבי הרד"ך": הרב הנזיר); "הרצי"ה על" a book: his
export function authorOf(b: Book): string {
  if (b.rz) return 'הרצי"ה';
  const g = b.group.replace(/^כתבי\s+/, '');
  return g === 'הרד"ך' ? 'הרב הנזיר' : g;
}
export function sourceKind(books: Book[]): string {
  const who = books.map(authorOf).filter((a, i, all) => a && all.indexOf(a) === i);
  if (!who.length) return 'מקור';
  return 'מקור מכתבי ' + (who.length === 1 ? who[0] : who.slice(0, -1).join(', ') + ' ו' + who[who.length - 1]);
}

function SourceCard({ text, books }: { text: string; books: Book[] }) {
  const d = sourceData();
  const star = d && d.star && books.some((b) => b.text.includes('*')) ? d.star : null;
  return (
    <div class="sheet-body">
      <div class="sh-sec">{sourceKind(books)}</div>
      <h2 class="sh-src">{text.trim()}</h2>
      <ul class="srcs">{books.map((b) => (
        <li key={b.abbr + (b.rz ? '|rz' : '') + (b.same ? '|same' : '')}>
          <b class="ab">{b.same ? 'שם' : b.abbr}</b>
          <span class="bt">{b.same && <span class="rz">המקור הקודם, {b.abbr}: </span>}{b.rz && <span class="rz">הרצי"ה על </span>}{b.vols ? '(' + b.vols + ') ' : ''}{b.text}</span>
          <span class="grp">{authorOf(b)}</span>
        </li>
      ))}</ul>
      {star && <p class="star">{star}</p>}
      {books.length > 0 && (
        <div class="btns">
          {/* in a new tab: the reading place stays in its own (the user, 21/11/2026) */}
          <button onClick={() => openEntryInNewTab(books[0].id, 'קיצורים')}>כל הקיצורים ‹</button>
        </div>
      )}
    </div>
  );
}

function EntryMenu({ id, hw, sec }: { id: string; hw: string | null; sec: string }) {
  useStore(saved);
  const on = isSaved(id);
  const url = location.origin + location.pathname + entryHash(id);
  const text = () => {
    const a = document.getElementById(id);
    return (a ? a.innerText.trim() : hw || '') + '\n' + url;
  };
  const share = async () => {
    try {
      if (navigator.share) { await navigator.share({ title: hw || 'מילון הראיה', text: text() }); return; }
    } catch { /* cancelled */ }
    copy();
  };
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try { await navigator.clipboard.writeText(text()); setCopied(true); } catch { setCopied(false); }
  };
  return (
    <div class="sheet-body">
      <h2 class="sh-hw">{hw || 'ערך'}</h2>
      <div class="sh-sec">{sec}</div>
      <div class="menu">
        <button onClick={() => toggleSaved({ id, hw, sec })}><Icon n="saved" />{on ? 'הסר מהשמורים' : 'שמור'}</button>
        <button onClick={share}><Icon n="share" />שתף</button>
        <button onClick={copy}><Icon n="copy" />{copied ? 'הועתק' : 'העתק עם קישור'}</button>
        <button onClick={() => openEntryInNewTab(id, hw)}><Icon n="tab" />פתח בלשונית חדשה</button>
      </div>
    </div>
  );
}

function Toc() {
  const p = useStore(place);
  const [ready, setReady] = useState(false);
  const body = useRef<HTMLDivElement>(null);
  useEffect(() => { loadToc().then(() => setReady(true)); }, []);
  useEffect(() => {
    const row = body.current && body.current.querySelector('.tl-row.cur');
    if (row && row.scrollIntoView) row.scrollIntoView({ block: 'center' });
  }, [ready]);
  if (!ready) return <div class="sheet-body"><p class="muted">טוען…</p></div>;
  return (
    <div class="sheet-body toc" ref={body}>
      <h2 class="sh-hw">תוכן</h2>
      <TocList cur={p ? byNum.get(p.n) : undefined} />
    </div>
  );
}

// The table of contents (the home screen, the contents sheet, the column beside the text on wide screens): the
// book's opening pages as one row, "הקדמות", that opens to its parts, then the sections; a section with letters
// opens to its letters, as tiles. The place (`cur`) is marked and its row open.
export function TocList({ cur }: { cur?: ChunkInfo }) {
  const curSec = cur ? sections[cur.sec] : undefined;
  const at = !curSec ? null : isFront(curSec) ? 'front' : 's' + curSec.sec;
  // the row the reader opened, until the place moves to another row (then that row is the open one); kept with
  // the place it was opened at rather than reset by an effect, which runs late and could close a row just opened
  const [st, setSt] = useState<{ at: string | null; open: string | null }>({ at, open: at });
  const open = st.at === at ? st.open : at;
  const toggle = (k: string) => setSt({ at, open: open === k ? null : k });
  const front = sections.filter(isFront);
  return (
    <ul class="toclist">
      {front.length > 0 && (
        <li class={'tl-row' + (at === 'front' ? ' cur' : '')}>
          <button class="tl-sec" aria-expanded={open === 'front'} onClick={() => toggle('front')}>
            <span>{FRONT_TITLE}</span><Icon n="chev" size={18} />
          </button>
          {open === 'front' && (
            <ul class="tl-parts">{front.map((s) => (
              <li key={s.sec}><button class={curSec === s ? 'cur' : ''} onClick={() => navigate('#/c/' + s.chunks[0].n)}>{s.title}</button></li>
            ))}</ul>
          )}
        </li>
      )}
      {sections.filter((s) => !isFront(s)).map((s) => {
        const k = 's' + s.sec;
        if (s.parts && s.parts.length) {
          return <PartsRow key={s.sec} s={s} parts={s.parts} cur={cur} here={at === k} open={open === k} toggle={() => toggle(k)} />;
        }
        const letters = letterStarts(s);
        const lettered = letters.length > 1;
        return (
          <li key={s.sec} class={'tl-row' + (at === k ? ' cur' : '')}>
            <button class="tl-sec" aria-expanded={lettered ? open === k : undefined}
              onClick={() => (lettered ? toggle(k) : navigate('#/c/' + s.chunks[0].n))}>
              <span>{s.title}</span>{lettered && <Icon n="chev" size={18} />}
            </button>
            {lettered && open === k && (
              <div class="tl-letters">{letters.map(([l, n]) => (
                <button key={l} class={'tile' + (l.length > 1 ? ' word' : '') + (cur && cur.sec === s.sec && cur.letter === l ? ' cur' : '')}
                  onClick={() => navigate('#/c/' + n)}>{l}</button>
              ))}</div>
            )}
          </li>
        );
      })}
    </ul>
  );
}

// A section made of parts (the appendices, toc.json sections[].parts): its row opens to the parts' titles, the
// place's part marked. A part's letters are tiles under its title, named by its word ("מכתב א"); a part with a list
// of its entries' names has the list under its title, open while the place is in that part (the user, 17/11/2026:
// "worth putting it at the side"), each name a link to its entry. Until 18/11 the row opened to "פתח, א, ב".
function PartsRow({ s, parts, cur, here, open, toggle }: {
  s: Section; parts: Part[]; cur?: ChunkInfo; here: boolean; open: boolean; toggle: () => void;
}) {
  const at = cur && cur.sec === s.sec ? cur.part : undefined;
  // the names list the reader opened or closed, until the place moves to another part (as TocList's rows)
  const [st, setSt] = useState<{ at: number | undefined; open: number | undefined }>({ at, open: at });
  const names = st.at === at ? st.open : at;
  return (
    <li class={'tl-row' + (here ? ' cur' : '')}>
      <button class="tl-sec" aria-expanded={open} onClick={toggle}>
        <span>{s.title}</span><Icon n="chev" size={18} />
      </button>
      {open && (
        <ul class="tl-parts">{parts.map((p, k) => {
          const letters = p.lw ? letterStarts(s).filter(([l]) => l !== 'פתח' && s.chunks.some((c) => c.letter === l && c.part === k)) : [];
          return (
            <li key={k} class="tl-part">
              <button class={at === k ? 'cur' : ''} onClick={() => navigate('#/c/' + p.n)}>{p.t}</button>
              {letters.length > 0 && (
                <div class="tl-letters">{letters.map(([l, n]) => (
                  <button key={l} class={'tile word' + (cur && cur.sec === s.sec && cur.letter === l ? ' cur' : '')}
                    onClick={() => navigate('#/c/' + n)}>{p.lw + ' ' + l}</button>
                ))}</div>
              )}
              {p.names ? <>
                <button class="tl-names-t" aria-expanded={names === k} onClick={() => setSt({ at, open: names === k ? undefined : k })}>
                  <span>שמות הערכים ({p.names})</span><Icon n="chev" size={16} />
                </button>
                {names === k && <Names sec={s.sec} k={k} />}
              </> : null}
            </li>
          );
        })}</ul>
      )}
    </li>
  );
}

function Names({ sec, k }: { sec: number; k: number }) {
  const [rows, setRows] = useState<NameRow[] | null>(null);
  useEffect(() => {
    let live = true;
    loadNames().then((all) => { if (live) setRows(all[sec + '.' + k] || []); }, () => { if (live) setRows([]); });
    return () => { live = false; };
  }, [sec, k]);
  if (!rows) return <p class="muted tl-wait">טוען…</p>;
  return (
    <ul class="tl-names">{rows.map(([t, id, sub], i) => (
      <li key={i} class={sub ? 'sub' : ''}>{id ? <a href={entryHash(id)}>{t}</a> : <span>{t}</span>}</li>
    ))}</ul>
  );
}

export function letterStarts(s: Section): [string, number][] {
  const out: [string, number][] = [];
  const seen = new Set<string>();
  if (!s.chunks[0].letter) out.push(['פתח', s.chunks[0].n]);
  for (const c of s.chunks) if (c.letter && !seen.has(c.letter)) { seen.add(c.letter); out.push([c.letter, c.n]); }
  return out;
}

// The letters of a section's rail (phones), each with where it goes: the book's letter headings (ערכים כלליים,
// פסוקים, קבלה...); in a section without them whose headwords run in alphabetical order (תורה, בעלי חיים,
// מדרגות אישיות...: 9 sections of the book), the headwords' first letters, each going to the first entry of that
// letter. Until 17/11/2026 only the first kind had a rail (the user: "they don't always appear"). "Alphabetical":
// at most 3 headwords, or 1 in 15, come before the one above them, and 8 letters at least (אישים, האבות, משה are
// by subject: 21 of 55, 21 of 49, 13 of 31; תורה 1 of 186, מקומות וארצות 3 of 57, אותיות 3 of 40).
export type RailLetter = { l: string; href: string; byHw: boolean };
const FINALS: Record<string, string> = { 'ך': 'כ', 'ם': 'מ', 'ן': 'נ', 'ף': 'פ', 'ץ': 'צ' };
export function firstLetter(hw: string | null | undefined): string | null {
  if (hw) for (const ch of hw) if (ch >= 'א' && ch <= 'ת') return FINALS[ch] || ch;
  return null;
}
const railCache = new Map<number, RailLetter[]>();
export function railLetters(s: Section, rows: EntryRow[] | null): RailLetter[] {
  if (s.parts && s.parts.length) return [];     // parts, not an alphabet (its letters are "מכתב א", "מכתב ב")
  const heads = letterStarts(s).filter(([l]) => l !== 'פתח');
  if (heads.length >= 2) return heads.map(([l, n]) => ({ l, href: '#/c/' + n, byHw: false }));
  if (!rows) return [];
  const hit = railCache.get(s.sec);
  if (hit) return hit;
  const first = new Map<string, string>();
  let n = 0, down = 0, prev = '';
  for (const r of rows) {
    if (r[3] !== s.sec) continue;
    const f = firstLetter(r[1]);
    if (!f) continue;
    n++;
    if (prev && f < prev) down++;
    prev = f;
    if (!first.has(f)) first.set(f, r[0]);
  }
  const out = first.size >= 8 && down <= Math.max(3, n / 15)
    ? Array.from(first.keys()).sort().map((l) => ({ l, href: entryHash(first.get(l)!), byHw: true })) : [];
  railCache.set(s.sec, out);
  return out;
}

function SettingsPanel() {
  const st = useStore(settings);
  const set = (k: Partial<typeof st>) => settings.set({ ...st, ...k });
  return (
    <div class="sheet-body settings">
      <h2 class="sh-hw">תצוגה</h2>
      <div class="row"><span>גודל הטקסט</span>
        <div class="stepper">
          <button aria-label="הקטן" disabled={st.size === 0} onClick={() => set({ size: st.size - 1 })}><Icon n="minus" /></button>
          <span class="sample" style={{ fontSize: SIZES[st.size] + 'px' }}>א</span>
          <button aria-label="הגדל" disabled={st.size === SIZES.length - 1} onClick={() => set({ size: st.size + 1 })}><Icon n="plus" /></button>
        </div></div>
      <div class="row"><span>מרווח שורות</span>
        <div class="seg">{SPACINGS.map((_, i) => (
          <button key={i} class={st.spacing === i ? 'on' : ''} onClick={() => set({ spacing: i })}>{['צפוף', 'רגיל', 'מרווח'][i]}</button>))}</div></div>
      <div class="row"><span>רקע</span>
        <div class="seg">{(['light', 'sepia', 'dark', 'system'] as const).map((t) => (
          <button key={t} class={st.theme === t ? 'on' : ''} onClick={() => set({ theme: t })}>
            {{ system: 'אוטומטי', light: 'בהיר', sepia: 'ספיה', dark: 'לילה' }[t]}</button>))}</div></div>
      <div class="row"><span>מראי מקומות</span>
        <div class="seg">
          <button class={st.sources ? 'on' : ''} onClick={() => set({ sources: true })}>הצג</button>
          <button class={!st.sources ? 'on' : ''} onClick={() => set({ sources: false })}>הסתר</button>
        </div></div>
      <OfflineRow />
      <InstallRow />
    </div>
  );
}

// on a computer that can install the site: always here, the start page's note closed or not
function InstallRow() {
  const how = canInstall(useStore(installEvent));
  if (!how) return null;
  return (
    <div class="row"><span>אפליקציה במחשב</span>
      {how === 'prompt'
        ? <div class="btns"><button onClick={() => { installNow(); }}>התקנה במחשב</button></div>
        : <span class="hint-line">בתפריט <span dir="ltr">File</span> בחרו <span dir="ltr">Add to Dock</span></span>}
    </div>
  );
}

function TabsPanel() {
  const list = useStore(tabs);
  const act = useStore(activeTab);
  return (
    <div class="sheet-body tabs">
      <h2 class="sh-hw">לשוניות</h2>
      <ul>
        {list.map((t) => (
          <li key={t.key} class={t.key === act ? 'cur' : ''}>
            <button class="tab-go" onClick={() => switchTab(t.key)}>{t.title}</button>
            <button class="tab-x" aria-label="סגור לשונית" onClick={() => closeTab(t.key)}><Icon n="x" size={18} /></button>
          </li>
        ))}
      </ul>
      <div class="btns"><button onClick={() => openTab('#/', 'בית')}><Icon n="plus" size={18} />לשונית חדשה</button></div>
    </div>
  );
}

// used by views: a section's first chunk
export const firstChunk = (sec: number) => chunks.find((c) => c.sec === sec);
export { entryRow };
