import { useEffect, useRef, useState } from 'preact/hooks';
import { useStore } from './store';
import { entryHash } from './route';
import { byNum, loadToc, sections, startChunk } from './data';
import { place, saved, searches, switchTab, tabs, visits, type Saved } from './state';
import { TocList } from './sheets';
import { Icon } from './icons';
import { SITE } from './native';
import { closeInstallHint, closeIosHint, desktopInstall, installEvent, installNow, IPHONE_BETA, PLAY, reopenInstallHint, showIosHint, showPhoneApps, TESTFLIGHT } from './install';
import { OfflineRow } from './offlinerow';
import { hebrewDate } from './hebdate';

// a saved or history row's link; a row whose entry is not in this version of the book says so (migrate.ts, F7): it
// still opens, and its card offers a search for the headword
function EntryLink({ x }: { x: { id: string; hw: string | null; sec: string; gone?: boolean } }) {
  return (
    <a href={entryHash(x.id)} class={x.gone ? 'gone' : undefined}>
      <b>{x.hw || x.sec}</b><span>{x.gone ? (x.sec ? x.sec + ' · ' : '') + 'אינו בגרסה זו של הספר' : x.sec}</span>
    </a>
  );
}

const when = (t: number) => {
  const d = new Date(t);
  const today = new Date();
  if (d.toDateString() === today.toDateString()) return 'היום';
  const y = new Date(today.getTime() - 864e5);
  if (d.toDateString() === y.toDateString()) return 'אתמול';
  return hebrewDate(d, today);    // the user, 24/11/2026: dates in the Hebrew calendar (hebdate.ts)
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
      <IosHint />
      <InstallHint />
      <OfflineRow />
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
            <li key={x.id}><EntryLink x={x} /></li>))}</ul>
        </section>
      )}
      {p && (
        <section class="contents"><h2>תוכן הספר</h2>{ready && <TocList cur={byNum.get(p.n)} />}</section>
      )}
      <PhoneApps />
      {/* the license of the model that helps choose the circle links asks for credit (CC BY 4.0;
          docs/plan-xref-nlp-build.md): at the foot, so it pushes nothing down */}
      <p class="credit">הקישורים בין הערכים נעזרים במודל{' '}
        <a href="https://huggingface.co/dicta-il/dictabert-joint" target="_blank" rel="noopener">DictaBERT של דיקטה (CC BY 4.0)</a>
      </p>
      {/* by the site's full address: in the iPhone app these pages open in the browser (Apple's guideline 5.1.1 asks
          for the privacy policy inside the app too) */}
      <p class="credit legal">
        <a href={SITE + 'privacy.html'} target="_blank" rel="noopener">מדיניות פרטיות</a>{' · '}
        <a href={SITE + 'support.html'} target="_blank" rel="noopener">תמיכה ויצירת קשר</a>
      </p>
    </div>
  );
}

// The phone apps, at the start page's foot (the user, 14/12/2026): Google Play, and the iPhone's trial version with
// the steps to install it, closed until asked for.
function PhoneApps() {
  if (!showPhoneApps()) return null;
  return (
    <section class="apps"><h2>אפליקציות לטלפון</h2>
      <ul class="list">
        <li><a href={PLAY} target="_blank" rel="noopener"><b>אנדרואיד</b><span>להתקנה מ־Google Play</span></a></li>
        <li>
          <details>
            <summary><b>אייפון ואייפד</b><span>גרסת ניסיון: איך מתקינים</span></summary>
            <p>ההתקנה דרך TestFlight, האפליקציה הרשמית של Apple לגרסאות בדיקה.</p>
            <ol>
              <li>מתקינים את <a href={TESTFLIGHT} target="_blank" rel="noopener">TestFlight מה־App Store</a> (ללא עלות).</li>
              <li>פותחים באייפון את <a href={IPHONE_BETA} target="_blank" rel="noopener">הקישור להצטרפות לבדיקה</a>,
                ולוחצים על <span dir="ltr">Accept</span> ואחר כך על <span dir="ltr">Install</span>.</li>
            </ol>
            <p>האפליקציה תופיע במסך הבית, ועל עדכונים תגיע התראה מ־TestFlight. נשמח לכל הערה, תקלה או הצעה: צלמו מסך
              באפליקציה ובחרו <span dir="ltr">Share Beta Feedback</span>.</p>
          </details>
        </li>
      </ul>
    </section>
  );
}

// On an iPhone or iPad, until closed: how to put the dictionary on the home screen (docs/plan-iphone-install.md).
// Any iOS browser can do it from its share button (at the bottom or the top of the screen: the icon shows which
// button; the words "bottom or top" made it 4 lines on a phone).
function IosHint() {
  const [on, setOn] = useState(showIosHint);
  if (!on) return null;
  return (
    <aside class="ioshint">
      <p>
        <b>מילון הראיה כאפליקציה</b>
        לחצו על כפתור השיתוף <Icon n="share" size={16} /> ובחרו בהוספה למסך הבית.
      </p>
      <button type="button" class="close" aria-label="סגירה" onClick={() => { closeIosHint(); setOn(false); }}>
        <Icon n="x" size={18} />
      </button>
    </aside>
  );
}

// On a computer (docs/plan-desktop-install.md): Chrome and Edge's install dialog from a button, Safari's menu item
// in words; until closed, installed, or (Safari) closed only, as it can't tell the Dock has it.
// Closed: a line in its place says where it went, with "בטל" (the user, 21/11/2026: one who closes it "but later
// regrets"); the settings offer the install always.
function InstallHint() {
  const ev = useStore(installEvent);
  const [closed, setClosed] = useState(false);
  const how = desktopInstall(ev);
  if (closed) {
    return (
      <p class="installed-off">
        ההודעה לא תוצג שוב. אפשר להתקין גם מההגדרות.
        <button type="button" onClick={() => { reopenInstallHint(); setClosed(false); }}>בטל</button>
      </p>
    );
  }
  if (!how) return null;
  return (
    <aside class="ioshint">
      <p>
        <b>מילון הראיה כאפליקציה במחשב</b>
        {how === 'prompt'
          ? 'בחלון משלו, ופתיחה מתפריט התחל או משולחן העבודה.'
          : <>בתפריט <span dir="ltr">File</span> בחרו <span dir="ltr">Add to Dock</span>.</>}
      </p>
      {how === 'prompt' && <button type="button" class="install" onClick={() => { installNow(); }}>התקנה במחשב</button>}
      <button type="button" class="close" aria-label="סגירה" onClick={() => { closeInstallHint(); setClosed(true); }}>
        <Icon n="x" size={18} />
      </button>
    </aside>
  );
}

// The saved entries. Each row has its ✕: removed without opening the entry (a reader's suggestion, 18/11/2026: "אפשרות
// להסיר ערך שמור ישירות מעמוד השמורים"); "בטל" puts it back in its place for a few seconds after.
export function SavedView() {
  const list = useStore(saved);
  const [undo, setUndo] = useState<{ item: Saved; at: number } | null>(null);
  const timer = useRef(0);
  useEffect(() => () => window.clearTimeout(timer.current), []);
  const remove = (x: Saved, at: number) => {
    saved.set(saved.get().filter((y) => y.id !== x.id));
    setUndo({ item: x, at });
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setUndo(null), 8000);
  };
  const restore = () => {
    if (!undo) return;
    const l = saved.get().filter((y) => y.id !== undo.item.id);
    l.splice(Math.min(undo.at, l.length), 0, undo.item);
    saved.set(l);
    setUndo(null);
  };
  return (
    <div class="page">
      <h1 class="title small">שמורים</h1>
      {list.length === 0
        ? <p class="empty">עוד לא נשמרו ערכים. כדי לשמור ערך, הקישו על כותרתו בזמן הקריאה ובחרו "שמור".</p>
        : <ul class="list">{list.map((x, i) => (
            <li key={x.id} class="rm">
              <EntryLink x={x} />
              <button type="button" class="x" title="הסר מהשמורים" aria-label={'הסר את ' + (x.hw || x.sec) + ' מהשמורים'}
                onClick={() => remove(x, i)}><Icon n="x" size={18} /></button>
            </li>))}</ul>}
      {undo && (
        <p class="undo" role="status">
          <span>"{undo.item.hw || undo.item.sec}" הוסר מהשמורים</span>
          <button type="button" onClick={restore}>בטל</button>
        </p>
      )}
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
            <li key={x.id}><EntryLink x={x} /></li>))}</ul>
        </section>
      ))}
      {list.length > 0 && <button class="link" onClick={() => visits.set([])}>נקה היסטוריה</button>}
    </div>
  );
}
