import { useEffect, useLayoutEffect, useRef, useState } from 'preact/hooks';
import { useStore } from './store';
import { entryHash } from './route';
import { byNum, chunks, entryArticle, loadIndex, loadToc, sections, entryRow, type Section } from './data';
import {
  activeTab, closeSheet, closeTab, isSaved, navigate, openEntryInNewTab, openTab, place, saved, settings, sheet,
  SIZES, SPACINGS, switchTab, tabs, toggleSaved, type SheetState,
} from './state';
import { Icon } from './icons';

const wide = () => window.matchMedia('(min-width: 960px)').matches;

// One sheet at a time: a bottom sheet on phones; on wide screens a card beside the word it came from.
export function SheetHost() {
  const s = useStore(sheet);
  const card = useRef<HTMLDivElement>(null);
  const [pos, setPos] = useState<{ top: number; left: number } | null>(null);

  useLayoutEffect(() => {
    const anchor = s && 'anchor' in s ? s.anchor : undefined;
    if (!s || !anchor || !wide() || !card.current) { setPos(null); return; }
    const h = card.current.offsetHeight;
    const col = document.querySelector('.reader');
    const colLeft = col ? col.getBoundingClientRect().left : anchor.left;
    const left = Math.max(16, colLeft - 360 - 24);
    const top = Math.min(Math.max(80, anchor.top - 40), window.innerHeight - h - 24);
    setPos({ top, left });
  }, [s]);

  useEffect(() => {
    const key = (e: KeyboardEvent) => { if (e.key === 'Escape' && sheet.get()) closeSheet(); };
    window.addEventListener('keydown', key);
    return () => window.removeEventListener('keydown', key);
  }, []);

  if (!s) return null;
  const floating = !!pos;
  return (
    <div class={'sheethost' + (floating ? ' floating' : '')}>
      <div class="scrim" onClick={closeSheet} />
      <div class={'sheet sheet-' + s.kind} ref={card} role="dialog" aria-modal="true"
        style={pos ? { top: pos.top + 'px', left: pos.left + 'px' } : undefined}>
        {!floating && <div class="grip" />}
        <button class="close" aria-label="סגור" onClick={closeSheet}><Icon n="x" size={20} /></button>
        <SheetBody s={s} />
      </div>
    </div>
  );
}

function SheetBody({ s }: { s: SheetState }) {
  switch (s.kind) {
    case 'ref': return <RefPreview id={s.id} />;
    case 'note': return <Note html={s.html} num={s.num} />;
    case 'entry': return <EntryMenu id={s.id} hw={s.hw} sec={s.sec} />;
    case 'toc': return <Toc />;
    case 'settings': return <SettingsPanel />;
    case 'tabs': return <TabsPanel />;
  }
}

function RefPreview({ id }: { id: string }) {
  const [state, setState] = useState<{ html: string; hw: string | null; sec: string; more: number } | null | 'missing'>(null);
  useEffect(() => {
    let live = true;
    entryArticle(id).then(async (r) => {
      if (!live) return;
      if (!r) { setState('missing'); return; }
      const hwEl = r.el.querySelector('.hw');
      const hw = hwEl ? hwEl.textContent!.trim() : null;
      // the article without its headword (shown as the title), cut to its first paragraphs
      const clone = r.el.cloneNode(true) as HTMLElement;
      if (hwEl) { const h = clone.querySelector('.hw'); if (h) h.remove(); }
      const ps = Array.from(clone.querySelectorAll('p'));
      ps.slice(3).forEach((p) => p.remove());
      const rows = await loadIndex();
      const more = hw ? rows.filter((x) => x[1] && x[1].trim() === hw && x[0] !== id).length : 0;
      if (live) setState({ html: clone.innerHTML.replace(/^\s*-\s*/, ''), hw, sec: sections[r.chunk.sec].short, more });
    });
    return () => { live = false; };
  }, [id]);
  if (state === null) return <div class="sheet-body"><p class="muted">טוען…</p></div>;
  if (state === 'missing') return <div class="sheet-body"><p>הערך לא נמצא בגרסה זו של הספר.</p></div>;
  return (
    <div class="sheet-body">
      <h2 class="sh-hw">{state.hw || 'ערך'}</h2>
      <div class="sh-sec">{state.sec}</div>
      <div class="sh-text" dangerouslySetInnerHTML={{ __html: state.html }} />
      {state.more > 0 && <div class="sh-more">ועוד {state.more} ערכים בשם "{state.hw}"</div>}
      <div class="btns">
        <button class="p" onClick={() => navigate(entryHash(id))}>פתח כאן</button>
        <button onClick={() => openEntryInNewTab(id, state.hw)}>פתח בלשונית חדשה</button>
      </div>
    </div>
  );
}

function Note({ html, num }: { html: string; num: string }) {
  return (
    <div class="sheet-body">
      <div class="sh-sec">הערה {num}</div>
      <div class="sh-text note" dangerouslySetInnerHTML={{ __html: html }} />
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
  const [open, setOpen] = useState<number | null>(null);
  useEffect(() => { loadToc().then(() => loadIndex()).then(() => setReady(true)); }, []);
  const cur = p ? byNum.get(p.n) : undefined;
  const curSec = cur ? cur.sec : -1;
  const shown = open === null ? curSec : open;
  const curRef = useRef<HTMLLIElement>(null);
  useEffect(() => { if (curRef.current) curRef.current.scrollIntoView({ block: 'center' }); }, [ready]);
  if (!ready) return <div class="sheet-body"><p class="muted">טוען…</p></div>;
  return (
    <div class="sheet-body toc">
      <h2 class="sh-hw">תוכן</h2>
      <ul>
        {sections.map((s) => (
          <li key={s.sec} ref={s.sec === curSec ? curRef : undefined} class={s.sec === curSec ? 'cur' : ''}>
            <button class="toc-sec" onClick={() => (s.chunks.length > 1 && hasLetters(s) ? setOpen(shown === s.sec ? -1 : s.sec) : navigate('#/c/' + s.chunks[0].n))}>
              {s.title}
            </button>
            {shown === s.sec && hasLetters(s) && (
              <div class="toc-letters">
                {letterStarts(s).map(([l, n]) => (
                  <button key={l} class={cur && cur.letter === l && s.sec === curSec ? 'cur' : ''} onClick={() => navigate('#/c/' + n)}>{l}</button>
                ))}
              </div>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}

const hasLetters = (s: Section) => s.chunks.some((c) => c.letter);
export function letterStarts(s: Section): [string, number][] {
  const out: [string, number][] = [];
  const seen = new Set<string>();
  if (!s.chunks[0].letter) out.push(['פתח', s.chunks[0].n]);
  for (const c of s.chunks) if (c.letter && !seen.has(c.letter)) { seen.add(c.letter); out.push([c.letter, c.n]); }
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
        <div class="seg">{(['system', 'light', 'sepia', 'dark'] as const).map((t) => (
          <button key={t} class={st.theme === t ? 'on' : ''} onClick={() => set({ theme: t })}>
            {{ system: 'אוטומטי', light: 'בהיר', sepia: 'ספיה', dark: 'לילה' }[t]}</button>))}</div></div>
      <div class="row"><span>מראי מקומות</span>
        <div class="seg">
          <button class={st.sources ? 'on' : ''} onClick={() => set({ sources: true })}>הצג</button>
          <button class={!st.sources ? 'on' : ''} onClick={() => set({ sources: false })}>הסתר</button>
        </div></div>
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
