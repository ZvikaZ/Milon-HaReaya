// The site inside the iPhone app (docs/plan-ios-app.md 2): Capacitor's bridge (window.Capacitor) is faked here; in
// a browser there is none, and nothing may change.
import { afterEach, describe, expect, it, vi } from 'vitest';

type Fn = ReturnType<typeof vi.fn>;
type Bridge = { prefs: Map<string, string>; share: Fn; setStyle: Fn; listeners: Record<string, (d: unknown) => void>; prefsGet: Fn };

function bridge(opts: { shareRejects?: boolean; prefs?: Record<string, string> } = {}): Bridge {
  const prefs = new Map(Object.entries(opts.prefs || {}));
  const b: Bridge = {
    prefs,
    share: vi.fn(() => (opts.shareRejects ? Promise.reject(new Error('Share canceled')) : Promise.resolve({}))),
    setStyle: vi.fn(() => Promise.resolve()),
    listeners: {},
    prefsGet: vi.fn(({ key }: { key: string }) => Promise.resolve({ value: prefs.has(key) ? prefs.get(key)! : null })),
  };
  (window as unknown as Record<string, unknown>).Capacitor = {
    isNativePlatform: () => true,
    Plugins: {
      Share: { share: b.share },
      SystemBars: { setStyle: b.setStyle },
      Preferences: {
        get: b.prefsGet,
        set: vi.fn(({ key, value }: { key: string; value: string }) => { prefs.set(key, value); return Promise.resolve(); }),
      },
      Milon: { addListener: (ev: string, cb: (d: unknown) => void) => { b.listeners[ev] = cb; return Promise.resolve({ remove() {} }); } },
    },
  };
  return b;
}

const IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148';
const setUA = (ua: string) => Object.defineProperty(navigator, 'userAgent', { value: ua, configurable: true });

afterEach(() => {
  delete (window as unknown as Record<string, unknown>).Capacitor;
  delete (navigator as unknown as Record<string, unknown>).userAgent;
  vi.useRealTimers();
});

describe('in a browser', () => {
  it('is not the app; links are the page\'s own address', async () => {
    const N = await import('../src/native');
    expect(N.inApp()).toBe(false);
    expect(N.linkBase()).toBe(location.origin + location.pathname);
  });
  it('the iPhone hint still shows on an iPhone browser tab', async () => {
    setUA(IPHONE);
    const I = await import('../src/install');
    expect(I.showIosHint()).toBe(true);
  });
  it('share falls back to copy when the browser has no share, as before', async () => {
    const N = await import('../src/native');
    const copy = vi.fn();
    await N.share('t', 'x', copy);
    expect(copy).toHaveBeenCalledTimes(1);
  });
  it('restoreIfWiped does nothing and no backup is written', async () => {
    const N = await import('../src/native');
    await N.restoreIfWiped();
    expect(localStorage.getItem('milon.here')).toBeNull();
  });
});

describe('in the app', () => {
  it('links point to the website', async () => {
    bridge();
    const N = await import('../src/native');
    expect(N.inApp()).toBe(true);
    expect(N.linkBase()).toBe('https://milonhareaya.web.app/');
  });
  it('share goes through the plugin; a cancel copies nothing', async () => {
    const b = bridge({ shareRejects: true });
    const N = await import('../src/native');
    const copy = vi.fn();
    await N.share('t', 'x', copy);
    expect(b.share).toHaveBeenCalledWith({ title: 't', text: 'x' });
    expect(copy).not.toHaveBeenCalled();
  });
  it('no home-screen hint, no computer install, no offline row', async () => {
    bridge();
    setUA(IPHONE);
    const I = await import('../src/install');
    expect(I.showIosHint()).toBe(false);
    expect(I.showPhoneApps(), 'no word of other stores (Apple)').toBe(false);
    expect(I.canInstall(null)).toBeNull();
    vi.stubGlobal('caches', { open: vi.fn(), keys: vi.fn() });
    const O = await import('../src/offline');
    expect((await O.bookState()).k).toBe('unsupported');
  });
  // until 22/12/2026 the first frame drew it, and only the effect after it took it away (seen on GitHub's slow simulator)
  it('no offline row in the first frame either', async () => {
    const { h, render } = await import('preact');
    const { OfflineRow } = await import('../src/offlinerow');
    const box = document.createElement('div');
    render(h(OfflineRow, {}), box);
    expect(box.querySelector('section.offline'), 'a browser: drawn').not.toBeNull();
    render(null, box);
    bridge();
    render(h(OfflineRow, {}), box);
    expect(box.innerHTML).toBe('');
    render(null, box);
  });
  it('the status bar follows the theme (Capacitor: DARK = light text)', async () => {
    const b = bridge();
    const N = await import('../src/native');
    for (const [theme, style] of [['light', 'LIGHT'], ['sepia', 'LIGHT'], ['dark', 'DARK'], ['system', 'DEFAULT']]) {
      N.statusBar(theme);
      expect(b.setStyle).toHaveBeenLastCalledWith({ style });
    }
  });
  it('applying the settings sets the status bar', async () => {
    const b = bridge();
    await import('../src/state');
    expect(b.setStyle).toHaveBeenCalledWith({ style: 'LIGHT' });
  });

  it('a first start: no backup, the marker is set, nothing restored', async () => {
    const b = bridge();
    const N = await import('../src/native');
    await N.restoreIfWiped();
    expect(localStorage.getItem('milon.here')).toBe('1');
    expect(b.prefs.size).toBe(0);
  });
  it('a wiped storage is restored from the backup, without the marker in it', async () => {
    const saved = JSON.stringify([{ id: 'כללי/אמונה', hw: 'אמונה', sec: 'כללי', t: 1 }]);
    bridge({ prefs: { 'milon.backup': JSON.stringify({ 'milon.saved': saved, 'milon.tab': '"t1"' }) } });
    const N = await import('../src/native');
    await N.restoreIfWiped();
    expect(localStorage.getItem('milon.saved')).toBe(saved);
    expect(localStorage.getItem('milon.tab')).toBe('"t1"');
    expect(localStorage.getItem('milon.here')).toBe('1');
  });
  it('a normal start reads no backup', async () => {
    const b = bridge({ prefs: { 'milon.backup': JSON.stringify({ 'milon.saved': '[]' }) } });
    localStorage.setItem('milon.here', '1');
    localStorage.setItem('milon.saved', '[1]');
    const N = await import('../src/native');
    await N.restoreIfWiped();
    expect(b.prefsGet).not.toHaveBeenCalled();
    expect(localStorage.getItem('milon.saved')).toBe('[1]');
  });
  it('no milon.* key is read before the restore ends (the stores are made after it)', async () => {
    bridge({ prefs: { 'milon.backup': JSON.stringify({ 'milon.saved': JSON.stringify([{ id: 'a/b', hw: 'b', sec: 'a', t: 1 }]) }) } });
    const read = vi.spyOn(Storage.prototype, 'getItem');
    const N = await import('../src/native');
    const p = N.restoreIfWiped();
    expect(read.mock.calls.filter(([k]) => k !== 'milon.here')).toEqual([]);
    await p;
    read.mockRestore();
    const S = await import('../src/state');
    expect(S.saved.get().map((x) => x.id)).toEqual(['a/b']);
  });
  it('saving writes one backup, 500 ms later, of every milon.* key but the marker', async () => {
    const b = bridge();
    const N = await import('../src/native');
    await N.restoreIfWiped();
    vi.useFakeTimers();
    const store = await import('../src/store');
    store.save('saved', [1]);
    store.save('tab', 't2');
    expect(b.prefs.has('milon.backup')).toBe(false);
    vi.advanceTimersByTime(500);
    expect(JSON.parse(b.prefs.get('milon.backup')!)).toEqual({ 'milon.saved': '[1]', 'milon.tab': '"t2"' });
  });
  it('the backup is written at once when the app goes to the background', async () => {
    const b = bridge();
    const N = await import('../src/native');
    await N.restoreIfWiped();
    localStorage.setItem('milon.place', '{}');
    Object.defineProperty(document, 'visibilityState', { value: 'hidden', configurable: true });
    document.dispatchEvent(new Event('visibilitychange'));
    delete (document as unknown as Record<string, unknown>).visibilityState;
    expect(JSON.parse(b.prefs.get('milon.backup')!)).toEqual({ 'milon.place': '{}' });
  });
  it('no backup before the check, and none of a storage wiped while running (no marker)', async () => {
    const b = bridge();
    vi.useFakeTimers();
    const store = await import('../src/store');
    store.save('saved', [1]);
    vi.advanceTimersByTime(1000);
    expect(b.prefs.has('milon.backup')).toBe(false);
    const N = await import('../src/native');
    await N.restoreIfWiped();
    localStorage.removeItem('milon.here');
    store.save('saved', [2]);
    vi.advanceTimersByTime(1000);
    expect(b.prefs.has('milon.backup')).toBe(false);
  });
  it('an entry opened from the phone\'s search opens in the reader', async () => {
    const b = bridge();
    const N = await import('../src/native');
    const opened: string[] = [];
    N.onOpen((id) => opened.push(id));
    b.listeners.open({ id: 'כללי/אמונה' });
    expect(opened).toEqual(['כללי/אמונה']);
  });
});
