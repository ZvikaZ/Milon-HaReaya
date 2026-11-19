// The iPhone/iPad "add to home screen" hint (docs/plan-iphone-install.md): iOS never offers to install a site, so the
// start page says how, until it is closed or the app runs from the home screen. Everything is read when asked (the
// tests change the user agent per test), never at import.
import { load, save } from './store';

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
  if (typeof navigator === 'undefined') return false;
  const mm = typeof matchMedia === 'function' ? (q: string) => matchMedia(q) : undefined;
  return isIos(navigator as Nav) && !isStandalone(navigator as Nav, mm) && !load('iosHint', false);
}

export function closeIosHint() { save('iosHint', true); }
