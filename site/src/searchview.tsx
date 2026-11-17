import { useEffect, useRef, useState } from 'preact/hooks';
import { useStore } from './store';
import { entryHash, go } from './route';
import { loadIndex, loadToc } from './data';
import { addSearch, searches } from './state';
import { Icon } from './icons';
import { loadHeads, searchText, suggest, type Hit, type Sugg } from './search';

// Search as you type (docs/next-phase-web-apps.md 4.4): headwords first, then the text. On phones the box sits at
// the bottom, within the thumb's reach (direction B); on wide screens at the top of the column.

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
  const [text, setText] = useState(q);
  const [found, setFound] = useState<Found>(null);
  const [busy, setBusy] = useState(false);
  const gen = useRef(0);
  const timer = useRef(0);
  const input = useRef<HTMLInputElement>(null);
  const recent = useStore(searches);

  useEffect(() => {
    loadToc().then(() => Promise.all([loadIndex(), loadHeads()])).then(() => run(text));
    if (input.current && window.matchMedia('(hover: hover)').matches) input.current.focus();
    else if (input.current && !q) input.current.focus();
    return () => { window.clearTimeout(timer.current); delete document.documentElement.dataset.typing; };
  }, []);

  // the address changed under us (back, a link to another query)
  useEffect(() => {
    if (q !== text) { setText(q); run(q); }
  }, [q]);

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
    if (!t) { setFound(null); setBusy(false); return; }
    const groups = group(suggest(t, 12)).slice(0, 6);
    setFound((f) => ({ q: t, groups, hits: f && f.q && t.startsWith(f.q) ? f.hits : [], total: f ? f.total : 0, match: f ? f.match : () => false }));
    setBusy(true);
    const r = await searchText(t);
    if (g !== gen.current) return;
    setFound({ q: t, groups, hits: r.hits, total: r.total, match: r.match });
    setBusy(false);
  }

  function onInput(v: string) {
    setText(v);
    history.replaceState(history.state, '', v ? '#/search?q=' + encodeURIComponent(v) : '#/search');
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => run(v), 120);
  }

  function open(id: string) {
    addSearch(text);
    go(entryHash(id));
  }

  function onKey(e: KeyboardEvent) {
    if (e.key === 'Escape') { onInput(''); return; }
    if (e.key === 'Enter') {
      e.preventDefault();
      const first = found && (found.groups[0] ? found.groups[0].id : found.hits[0] && found.hits[0].id);
      if (first) open(first);
    }
  }

  const t = text.trim();
  const empty = found && !busy && t && found.groups.length === 0 && found.hits.length === 0;
  return (
    <div class="page search">
      <div class="results">
        {!t && (
          recent.length ? (
            <section class="recent">
              <h2>חיפושים אחרונים</h2>
              <div class="chips">{recent.slice(0, 12).map((x) => (
                <button key={x.q} onClick={() => { onInput(x.q); run(x.q); }}>{x.q}</button>))}</div>
              <button class="link" onClick={() => searches.set([])}>נקה חיפושים אחרונים</button>
            </section>
          ) : <p class="empty">הקלידו ערך או מילה. התוצאות מופיעות תוך כדי הקלדה: קודם הערכים, אחר כך כל מקום בספר שהמילה מופיעה בו.</p>
        )}
        {t && found && found.groups.length > 0 && (
          <section>
            <h2>ערכים</h2>
            <ul class="sugg">{found.groups.map((g) => (
              <li key={g.id}><a href={entryHash(g.id)} onClick={(e) => { e.preventDefault(); open(g.id); }}>
                <span class="t"><Head hw={g.hw} q={t} /></span>
                <span class="s">{g.sec}{g.n > 1 ? ', ' + g.n + ' ערכים' : ''}</span>
              </a></li>))}</ul>
          </section>
        )}
        {t && found && found.hits.length > 0 && (
          <section>
            <h2>בכל הטקסט{found.total > found.hits.length ? ` (${found.hits.length} הראשונים מתוך ${found.total})` : ` (${found.total})`}</h2>
            {found.hits.map((h) => (
              <a key={h.id} class="hit" href={entryHash(h.id)} onClick={(e) => { e.preventDefault(); open(h.id); }}>
                <span class="h">{h.hw || h.sec}{h.hw ? <span>{h.sec}</span> : null}</span>
                <span class="p"><Marked text={h.snip} match={found.match} /></span>
              </a>))}
          </section>
        )}
        {empty && <p class="empty">לא נמצא דבר עבור "{t}". נסו מילה קצרה יותר, צורה אחרת של המילה או כתיב אחר.</p>}
      </div>
      <form class="sbox" role="search" onSubmit={(e) => e.preventDefault()}>
        <Icon n="search" />
        <input ref={input} type="search" enterKeyHint="search" value={text} placeholder="חיפוש ערך או מילה" aria-label="חיפוש"
          autoComplete="off" autoCorrect="off" spellcheck={false}
          onInput={(e) => onInput((e.currentTarget as HTMLInputElement).value)} onKeyDown={onKey}
          onFocus={() => { document.documentElement.dataset.typing = '1'; }}
          onBlur={() => { delete document.documentElement.dataset.typing; }} />
        {busy && <span class="spin" aria-hidden="true" />}
        {text && <button type="button" class="clear" aria-label="נקה" onClick={() => { onInput(''); input.current && input.current.focus(); }}><Icon n="x" size={18} /></button>}
      </form>
    </div>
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
