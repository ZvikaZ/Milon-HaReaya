import { useEffect, useState } from 'preact/hooks';
import { useStore } from './store';
import { entryHash } from './route';
import { byNum, loadToc, sections, startChunk } from './data';
import { place, saved, searches, switchTab, tabs, visits } from './state';
import { TocList } from './sheets';

const when = (t: number) => {
  const d = new Date(t);
  const today = new Date();
  if (d.toDateString() === today.toDateString()) return 'היום';
  const y = new Date(today.getTime() - 864e5);
  if (d.toDateString() === y.toDateString()) return 'אתמול';
  return d.toLocaleDateString('he-IL', { day: 'numeric', month: 'long' });
};

// The home screen is the book's table of contents (the user, 17/11/2026: a first visit shows a clear table of
// contents, not the dedication), under the way back to the place, the open tabs and what was searched and read.
export function Home() {
  const p = useStore(place);
  const v = useStore(visits);
  const s = useStore(searches);
  const open = useStore(tabs);
  const [ready, setReady] = useState(false);
  useEffect(() => { loadToc().then(() => setReady(true)); }, []);
  const start = ready ? startChunk() : undefined;
  return (
    <div class="page home">
      <h1 class="title"><span class="tile" aria-hidden="true">מ</span>מילון הראיה</h1>
      <p class="sub">מושגים בתורת הרב קוק, לקריאה ולעיון</p>
      <a class="continue" href="#/read">
        {p ? <><span class="c-label">המשך מ־</span><span class="c-hw">{p.hw || p.sec}</span><span class="c-sec">{p.sec}</span></>
          : <><span class="c-label">התחל לקרוא</span><span class="c-hw">{start ? sections[start.sec].title : 'מראשית המילון'}</span>
            {start && start.letter ? <span class="c-sec">מהאות {start.letter}</span> : null}</>}
      </a>
      {!p && (
        <section class="contents"><h2>תוכן הספר</h2>{ready && <TocList />}</section>
      )}
      {open.length > 1 && (
        <section><h2>לשוניות פתוחות</h2>
          <ul class="list">{open.map((t) => (
            <li key={t.key}><a href={t.hash} onClick={(e) => { e.preventDefault(); switchTab(t.key); }}><b>{t.title}</b></a></li>))}</ul>
        </section>
      )}
      {s.length > 0 && (
        <section><h2>חיפושים אחרונים</h2>
          <div class="chips">{s.slice(0, 8).map((x) => <a key={x.q} href={'#/search?q=' + encodeURIComponent(x.q)}>{x.q}</a>)}</div>
        </section>
      )}
      {v.length > 0 && (
        <section><h2>ערכים אחרונים</h2>
          <ul class="list">{v.slice(0, 5).map((x) => (
            <li key={x.id}><a href={entryHash(x.id)}><b>{x.hw || x.sec}</b><span>{x.sec}</span></a></li>))}</ul>
        </section>
      )}
      {p && (
        <section class="contents"><h2>תוכן הספר</h2>{ready && <TocList cur={byNum.get(p.n)} />}</section>
      )}
    </div>
  );
}

export function SavedView() {
  const list = useStore(saved);
  return (
    <div class="page">
      <h1 class="title small">שמורים</h1>
      {list.length === 0
        ? <p class="empty">עוד לא נשמרו ערכים. כדי לשמור ערך, הקישו על כותרתו בזמן הקריאה ובחרו "שמור".</p>
        : <ul class="list">{list.map((x) => (
            <li key={x.id}><a href={entryHash(x.id)}><b>{x.hw || x.sec}</b><span>{x.sec}</span></a></li>))}</ul>}
    </div>
  );
}

export function HistoryView() {
  const list = useStore(visits);
  const groups: [string, typeof list][] = [];
  for (const x of list) {
    const k = when(x.t);
    const g = groups.find((y) => y[0] === k);
    if (g) g[1].push(x); else groups.push([k, [x]]);
  }
  return (
    <div class="page">
      <h1 class="title small">היסטוריה</h1>
      {list.length === 0 ? <p class="empty">ערכים שתפתחו מחיפוש או מהפניה יופיעו כאן.</p> : groups.map(([k, xs]) => (
        <section key={k}><h2>{k}</h2>
          <ul class="list">{xs.map((x) => (
            <li key={x.id}><a href={entryHash(x.id)}><b>{x.hw || x.sec}</b><span>{x.sec}</span></a></li>))}</ul>
        </section>
      ))}
      {list.length > 0 && <button class="link" onClick={() => visits.set([])}>נקה היסטוריה</button>}
    </div>
  );
}
