// "Reading without a connection" (F9, docs/plan-offline-book.md 4): the whole book saved on the device, from the
// start page (under the continue card) and the settings sheet. No browser dialogs: "הסרה" loses nothing that cannot
// be downloaded again.
import { useEffect } from 'preact/hooks';
import { useStore } from './store';
import { inApp } from './native';
import { book, bookMB, refreshBook, removeBook, saveBook, stopSaving } from './offline';

const pct = (p: number) => Math.floor(p * 100) + '%';

export function OfflineRow() {
  const s = useStore(book);
  useEffect(() => { refreshBook().catch(() => undefined); }, []);
  // the iPhone app: never, from the first frame (the store says 'unsupported' only after the effect)
  if (inApp() || s.k === 'unsupported') return null;
  const mb = bookMB();
  const go = () => { saveBook().catch(() => undefined); };
  let body;
  if (s.k === 'iosTab') {
    body = <p>באייפון: הוסיפו את המילון למסך הבית, ושמרו את הספר משם.</p>;
  } else if (s.k === 'none') {
    body = <>
      <p>שמירת כל הספר במכשיר, לקריאה ולחיפוש בלי חיבור לרשת{mb ? ` (כ־${mb} MB)` : ''}.</p>
      <button type="button" class="btn" onClick={go}>שמירה</button>
    </>;
  } else if (s.k === 'saving') {
    body = <>
      <p>{s.update ? 'מעדכן לגרסה החדשה של הספר… ' : 'שומר… '}{pct(s.p)}</p>
      <div class="bar" role="progressbar" aria-valuenow={Math.floor(s.p * 100)} aria-valuemin={0} aria-valuemax={100}>
        <span style={{ width: pct(s.p) }} />
      </div>
      <button type="button" class="btn quiet" onClick={stopSaving}>עצירה</button>
    </>;
  } else if (s.k === 'partial') {
    body = <>
      <p>נשמר חלק מהספר ({pct(s.p)}).{s.err === 'quota' ? ' אין מספיק מקום במכשיר.' : s.err ? ' ההורדה נעצרה.' : ''}</p>
      <button type="button" class="btn" onClick={go}>המשך</button>
    </>;
  } else {
    body = <>
      <p>כל הספר שמור במכשיר: קריאה וחיפוש גם בלי חיבור.</p>
      <button type="button" class="link" onClick={() => { removeBook().catch(() => undefined); }}>הסרה</button>
    </>;
  }
  return (
    <section class={'offline offline-' + s.k} aria-live="polite">
      <h2>קריאה בלי רשת</h2>
      <div class="o-card">{body}</div>
    </section>
  );
}
