// The site inside the iPhone app (docs/plan-ios-app.md 2). The app is the same site, wrapped by Capacitor: its
// bridge puts `window.Capacitor` and the native plugins (`window.Capacitor.Plugins`) in the page before any script.
// Everything here is asked at run time, so the site has one build and no dependency on Capacitor; in a browser
// none of it does anything.
//
// This module reads no stored value when it is imported: main.tsx imports it before the stores exist.

type Plugin = { [method: string]: (opts?: unknown) => Promise<unknown> };
type Listening = { addListener(ev: string, cb: (d: unknown) => void): unknown };
type Cap = { isNativePlatform?: () => boolean; Plugins?: Record<string, Plugin & Partial<Listening>> };

const cap = (): Cap | undefined => (typeof window === 'undefined' ? undefined : (window as unknown as { Capacitor?: Cap }).Capacitor);
const plugin = (name: string) => { const c = cap(); return c && c.Plugins ? c.Plugins[name] : undefined; };

export function inApp(): boolean {
  const c = cap();
  try { return !!c && typeof c.isNativePlatform === 'function' && c.isNativePlatform(); } catch { return false; }
}

// The address shared links start with. In the app the page's own is capacitor://localhost/, which opens nowhere.
export const SITE = 'https://milonhareaya.web.app/';
export const linkBase = () => (inApp() ? SITE : location.origin + location.pathname);

// Share a text. In the app: iOS's share sheet (the Share plugin), and a cancel is a cancel. In a browser, as
// before: the browser's share, else (none, or cancelled) `copy`.
export async function share(title: string, text: string, copy: () => void): Promise<void> {
  const p = inApp() ? plugin('Share') : undefined;
  if (p) {
    try { await p.share({ title, text }); } catch { /* cancelled */ }
    return;
  }
  try {
    if (navigator.share) { await navigator.share({ title, text }); return; }
  } catch { /* cancelled */ }
  copy();
}

// The status bar's text against the page's background (Capacitor's names: DARK = light text, for a dark page).
export function statusBar(theme: string) {
  const p = inApp() ? plugin('SystemBars') : undefined;
  if (!p) return;
  const style = theme === 'dark' ? 'DARK' : theme === 'system' ? 'DEFAULT' : 'LIGHT';
  p.setStyle({ style }).catch(() => undefined);
}

// ---- the stored values' copy (plan 2): iOS may wipe a web view's storage when the phone is short of space; the
// Preferences plugin keeps a copy in the app's own settings. `milon.here` marks a storage that was not wiped.
const BACKUP = 'milon.backup';
const HERE = 'milon.here';
let ready = false;
let timer: ReturnType<typeof setTimeout> | undefined;

function storageKeys(): string[] {
  const out: string[] = [];
  for (let i = 0; i < localStorage.length; i++) {
    const k = localStorage.key(i);
    if (k && k.startsWith('milon.') && k !== HERE) out.push(k);
  }
  return out;
}

function writeBackup() {
  if (timer !== undefined) { clearTimeout(timer); timer = undefined; }
  const p = plugin('Preferences');
  if (!ready || !p) return;
  try {
    // a storage wiped while the app ran: keep the copy as it was
    if (localStorage.getItem(HERE) !== '1') return;
    const all: Record<string, string> = {};
    for (const k of storageKeys()) all[k] = localStorage.getItem(k)!;
    p.set({ key: BACKUP, value: JSON.stringify(all) }).catch(() => undefined);
  } catch { /* storage unavailable */ }
}

/** After a stored value changed (store.ts): the copy is written 500 ms later, once for a burst of changes. */
export function backupSoon() {
  if (!ready || !inApp()) return;
  if (timer !== undefined) clearTimeout(timer);
  timer = setTimeout(writeBackup, 500);
}

/** At the app's start, before any store is made (main.tsx): a wiped storage gets the copy back. */
export async function restoreIfWiped(): Promise<void> {
  const p = inApp() ? plugin('Preferences') : undefined;
  if (!p) return;
  try {
    if (localStorage.getItem(HERE) !== '1') {
      const r = (await p.get({ key: BACKUP })) as { value?: string | null } | undefined;
      if (r && r.value) {
        const all = JSON.parse(r.value) as Record<string, unknown>;
        for (const k of Object.keys(all)) {
          if (k.startsWith('milon.') && k !== HERE && typeof all[k] === 'string') localStorage.setItem(k, all[k] as string);
        }
      }
      localStorage.setItem(HERE, '1');
    }
  } catch { /* no copy, or no storage: start as on a first run */ }
  ready = true;
  document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden') writeBackup(); });
}

/** An entry chosen in the phone's search (Spotlight), from the native part (ios/SceneDelegate.swift). */
export function onOpen(go: (id: string) => void) {
  const p = inApp() ? plugin('Milon') : undefined;
  if (!p || !p.addListener) return;
  p.addListener('open', (d) => {
    const id = d && (d as { id?: unknown }).id;
    if (typeof id === 'string' && id) go(id);
  });
}
