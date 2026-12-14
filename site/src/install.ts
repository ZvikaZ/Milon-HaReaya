// The iPhone/iPad "add to home screen" hint (docs/plan-iphone-install.md): iOS never offers to install a site, so the
// start page says how, until it is closed or the app runs from the home screen. Everything is read when asked (the
// tests change the user agent per test), never at import.
import { load, save, store } from './store';
import { inApp } from './native';

type Nav = { userAgent: string; maxTouchPoints?: number; standalone?: boolean };

// an iPhone, an iPod, or an iPad (which, since iPadOS 13, says Macintosh but has a touch screen)
export function isIos(nav: Nav): boolean {
  if (/iPhone|iPad|iPod/.test(nav.userAgent)) return true;
  return /Macintosh/.test(nav.userAgent) && (nav.maxTouchPoints || 0) > 1;
}

// running from the home screen: Safari's own flag, or the manifest's display mode
export function isStandalone(nav: Nav, mm?: (q: string) => { matches: boolean }): boolean {
  if (nav.standalone === true) return true;
  return typeof mm === 'function' && mm('(display-mode: standalone)').matches;
}

export function showIosHint(): boolean {
  if (typeof navigator === 'undefined' || inApp()) return false;   // the App Store app is installed already
  const mm = typeof matchMedia === 'function' ? (q: string) => matchMedia(q) : undefined;
  return isIos(navigator as Nav) && !isStandalone(navigator as Nav, mm) && !load('iosHint', false);
}

export function closeIosHint() { save('iosHint', true); }

// ---- a computer: "install on this computer" (docs/plan-desktop-install.md; the Rav, 21/11/2026, couldn't find the
// browser's own button). Chrome and Edge send `beforeinstallprompt` when the site can be installed and isn't (again
// after an uninstall), so the event itself is the signal; Safari on a Mac (17+) installs from File → Add to Dock.
type PromptEvent = Event & { prompt(): Promise<void>; userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }> };
export const installEvent = store<PromptEvent | null>(null);

// a phone or a tablet: Android has the Play app (a second icon would be the site), iOS its own hint
const MOBILE = /Android|Mobi|iPhone|iPad|iPod/;

/** At start, before anything renders (the event often comes before the first render). */
export function startInstall() {
  if (typeof window === 'undefined') return;
  window.addEventListener('beforeinstallprompt', (e) => {
    if (MOBILE.test(navigator.userAgent)) return;          // the browser's own way stays on phones
    e.preventDefault();
    installEvent.set(e as PromptEvent);
  });
  window.addEventListener('appinstalled', () => installEvent.set(null));
}

// Safari 17 or later on a Mac (not an iPad, which says Macintosh too), not another browser on a Mac
export function isMacSafari17(nav: Nav): boolean {
  const ua = nav.userAgent;
  if (!/Macintosh/.test(ua) || isIos(nav) || /Chrome|Chromium|Edg|OPR|Firefox|FxiOS|CriOS/.test(ua)) return false;
  const v = /Version\/(\d+)/.exec(ua);
  return !!v && Number(v[1]) >= 17;
}

// any of the installed app's display modes
const APP_MODES = ['standalone', 'window-controls-overlay', 'minimal-ui', 'fullscreen'];

/** What the start page offers: the browser's dialog, Safari's menu item, or nothing. */
export function desktopInstall(ev: PromptEvent | null): 'prompt' | 'safari' | null {
  return load('installHint', false) ? null : canInstall(ev);
}

/** The same, the start page's note closed or not: the settings offer it always (the user, 21/11/2026: one who
 *  closed the note "but later regrets"). */
export function canInstall(ev: PromptEvent | null): 'prompt' | 'safari' | null {
  if (typeof navigator === 'undefined' || inApp()) return null;
  const nav = navigator as Nav;
  // called through a function: a detached matchMedia throws ("Illegal invocation") in browsers
  const mm = typeof matchMedia === 'function' ? (q: string) => window.matchMedia(q) : null;
  if (nav.standalone === true || (mm && APP_MODES.some((m) => mm(`(display-mode: ${m})`).matches))) return null;
  if (MOBILE.test(nav.userAgent) || isIos(nav)) return null;
  if (ev) return 'prompt';
  return isMacSafari17(nav) ? 'safari' : null;
}

/** The button: the browser's dialog; accepted or not, the event is spent (a new one comes if it can be offered again). */
export async function installNow(): Promise<boolean> {
  const ev = installEvent.get();
  if (!ev) return false;
  installEvent.set(null);
  try {
    await ev.prompt();
    return (await ev.userChoice).outcome === 'accepted';
  } catch {
    return false;
  }
}

// ---- the phone apps (the user, 14/12/2026): Google Play, and the iPhone app's trial version through TestFlight
export const PLAY = 'https://play.google.com/store/apps/details?id=com.haramaty.zvika.milon';
export const TESTFLIGHT = 'https://apps.apple.com/app/testflight/id899247664';
export const IPHONE_BETA = 'https://testflight.apple.com/join/EyKbUhKe';

/** Not inside the apps themselves: the iPhone's (Apple rejects an app that points to another store) and Android's
 *  (the site in a window of its own, or in a WebView where the phone has no browser for it). */
export function showPhoneApps(): boolean {
  if (typeof navigator === 'undefined' || inApp()) return false;
  if (!/Android/.test(navigator.userAgent)) return true;
  const mm = typeof matchMedia === 'function' ? (q: string) => window.matchMedia(q) : undefined;
  return !/; wv\)/.test(navigator.userAgent) && !isStandalone(navigator as Nav, mm);
}

export function closeInstallHint() { save('installHint', true); }
export function reopenInstallHint() { save('installHint', false); }
