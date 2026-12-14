import { afterEach, describe, expect, it, vi } from 'vitest';
import { closeIosHint, isIos, isStandalone, showIosHint, showPhoneApps } from '../src/install';

const IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1';
const IPAD_AS_MAC = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Safari/605.1.15';
const ANDROID = 'Mozilla/5.0 (Linux; Android 15; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Mobile Safari/537.36';
const WINDOWS = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36';
const CHROME_IOS = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/140.0 Mobile/15E148 Safari/604.1';

const no = () => ({ matches: false });
const yes = () => ({ matches: true });

describe('isIos', () => {
  it('an iPhone, in Safari or Chrome', () => {
    expect(isIos({ userAgent: IPHONE })).toBe(true);
    expect(isIos({ userAgent: CHROME_IOS })).toBe(true);
  });
  it('an iPad that says Macintosh, by its touch screen', () => {
    expect(isIos({ userAgent: IPAD_AS_MAC, maxTouchPoints: 5 })).toBe(true);
  });
  it('not a Mac, Android or Windows', () => {
    expect(isIos({ userAgent: IPAD_AS_MAC, maxTouchPoints: 0 })).toBe(false);
    expect(isIos({ userAgent: IPAD_AS_MAC })).toBe(false);
    expect(isIos({ userAgent: ANDROID, maxTouchPoints: 5 })).toBe(false);
    expect(isIos({ userAgent: WINDOWS, maxTouchPoints: 10 })).toBe(false);
  });
});

describe('isStandalone', () => {
  it('Safari\'s flag, or the display mode', () => {
    expect(isStandalone({ userAgent: IPHONE, standalone: true }, no)).toBe(true);
    expect(isStandalone({ userAgent: IPHONE, standalone: false }, yes)).toBe(true);
    expect(isStandalone({ userAgent: IPHONE, standalone: false }, no)).toBe(false);
    expect(isStandalone({ userAgent: IPHONE })).toBe(false);
  });
});

describe('showPhoneApps', () => {
  const ua = (v: string) => Object.defineProperty(navigator, 'userAgent', { configurable: true, value: v });
  const mm = (standalone: boolean) => vi.stubGlobal('matchMedia', () => ({ matches: standalone }));
  afterEach(() => { vi.unstubAllGlobals(); delete (navigator as unknown as Record<string, unknown>).userAgent; });
  it('in a browser, on a computer or a phone', () => {
    mm(false);
    expect(showPhoneApps()).toBe(true);
    ua(ANDROID);
    expect(showPhoneApps()).toBe(true);
  });
  it('not in the Android app: a window of its own, or a WebView', () => {
    ua(ANDROID); mm(true);
    expect(showPhoneApps()).toBe(false);
    ua(ANDROID.replace('Pixel 8)', 'Pixel 8; wv)')); mm(false);
    expect(showPhoneApps()).toBe(false);
  });
  it('still in the dictionary installed on a computer', () => {
    mm(true);
    expect(showPhoneApps()).toBe(true);
  });
});

describe('showIosHint', () => {
  const set = (k: string, v: unknown) => Object.defineProperty(navigator, k, { value: v, configurable: true });
  afterEach(() => {
    for (const k of ['userAgent', 'maxTouchPoints', 'standalone']) delete (navigator as unknown as Record<string, unknown>)[k];
    localStorage.clear();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('on an iPhone in the browser, until closed', () => {
    set('userAgent', IPHONE);
    vi.stubGlobal('matchMedia', no);
    expect(showIosHint()).toBe(true);
    closeIosHint();
    expect(localStorage.getItem('milon.iosHint')).toBe('true');
    expect(showIosHint()).toBe(false);
  });
  it('not from the home screen', () => {
    set('userAgent', IPHONE);
    set('standalone', true);
    expect(showIosHint()).toBe(false);
  });
  it('not on Android', () => {
    set('userAgent', ANDROID);
    expect(showIosHint()).toBe(false);
  });
  it('storage that throws: shown, no exception', () => {
    set('userAgent', IPHONE);
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('blocked'); });
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('blocked'); });
    expect(showIosHint()).toBe(true);
    expect(() => closeIosHint()).not.toThrow();
  });
});

// On a computer (docs/plan-desktop-install.md; the Rav couldn't find the browser's install button, 21/11/2026)
describe('install on a computer', () => {
  const MAC_SAFARI = (v: number) => `Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/${v}.0 Safari/605.1.15`;
  const MAC_CHROME = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36';
  const FIREFOX = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:140.0) Gecko/20100101 Firefox/140.0';
  const set = (k: string, v: unknown) => Object.defineProperty(navigator, k, { value: v, configurable: true });
  const prompt = (outcome: 'accepted' | 'dismissed') => Object.assign(new Event('beforeinstallprompt', { cancelable: true }), {
    prompt: vi.fn(() => Promise.resolve()), userChoice: Promise.resolve({ outcome }),
  });
  afterEach(async () => {
    for (const k of ['userAgent', 'maxTouchPoints', 'standalone']) delete (navigator as unknown as Record<string, unknown>)[k];
    localStorage.clear();
    vi.unstubAllGlobals();
    (await import('../src/install')).installEvent.set(null);
  });

  it('Chrome or Edge: the button once the browser offers it; not before, not on a phone, not in the app', async () => {
    const I = await import('../src/install');
    vi.stubGlobal('matchMedia', no);
    set('userAgent', WINDOWS);
    expect(I.desktopInstall(null), 'no offer: installed already, or Firefox').toBeNull();
    const ev = prompt('accepted');
    expect(I.desktopInstall(ev as never)).toBe('prompt');
    set('userAgent', ANDROID);
    expect(I.desktopInstall(ev as never), 'Android has the Play app').toBeNull();
    set('userAgent', WINDOWS);
    vi.stubGlobal('matchMedia', (q: string) => ({ matches: q.includes('window-controls-overlay') }));
    expect(I.desktopInstall(ev as never), 'the installed app itself').toBeNull();
  });

  it('the event is kept from the start (on a computer only); the button runs it once; installed: gone', async () => {
    const I = await import('../src/install');
    set('userAgent', WINDOWS);
    I.startInstall();
    const ev = prompt('accepted');
    window.dispatchEvent(ev);
    expect(ev.defaultPrevented, 'the browser\'s own bar held back').toBe(true);
    expect(I.installEvent.get()).toBe(ev);
    expect(await I.installNow()).toBe(true);
    expect(ev.prompt).toHaveBeenCalledTimes(1);
    expect(I.installEvent.get(), 'spent').toBeNull();
    expect(await I.installNow()).toBe(false);
    window.dispatchEvent(prompt('dismissed'));
    window.dispatchEvent(new Event('appinstalled'));
    expect(I.installEvent.get()).toBeNull();
    set('userAgent', ANDROID);
    const phone = prompt('accepted');
    window.dispatchEvent(phone);
    expect(phone.defaultPrevented).toBe(false);
    expect(I.installEvent.get()).toBeNull();
  });

  it('Safari 17+ on a Mac: the menu item in words; not older Safari, Chrome on a Mac, an iPad or Firefox', async () => {
    const I = await import('../src/install');
    vi.stubGlobal('matchMedia', no);
    set('userAgent', MAC_SAFARI(17));
    expect(I.desktopInstall(null)).toBe('safari');
    set('userAgent', MAC_SAFARI(16));
    expect(I.desktopInstall(null)).toBeNull();
    set('userAgent', MAC_CHROME);
    expect(I.desktopInstall(null)).toBeNull();
    set('userAgent', MAC_SAFARI(18));
    set('maxTouchPoints', 5);
    expect(I.desktopInstall(null), 'an iPad').toBeNull();
    set('maxTouchPoints', 0);
    set('userAgent', FIREFOX);
    expect(I.desktopInstall(null)).toBeNull();
  });

  it('closed: not again (its own key, not the iPhone hint\'s)', async () => {
    const I = await import('../src/install');
    vi.stubGlobal('matchMedia', no);
    set('userAgent', MAC_SAFARI(17));
    I.closeIosHint();
    expect(I.desktopInstall(null)).toBe('safari');
    I.closeInstallHint();
    expect(I.desktopInstall(null)).toBeNull();
    expect(I.canInstall(null), 'the settings offer it still').toBe('safari');
    I.reopenInstallHint();
    expect(I.desktopInstall(null)).toBe('safari');
  });
});

// 21/11/2026: desktopInstall called a detached matchMedia; a browser throws "Illegal invocation" and the start page
// broke (the test stubs were plain functions, which don't care)
describe('install: matchMedia as a browser has it', () => {
  afterEach(() => { delete (navigator as unknown as Record<string, unknown>).userAgent; vi.unstubAllGlobals(); localStorage.clear(); });
  it('is called on window', async () => {
    const I = await import('../src/install');
    Object.defineProperty(navigator, 'userAgent', { value: WINDOWS, configurable: true });
    vi.stubGlobal('matchMedia', function (this: unknown) {
      if (this !== window) throw new TypeError('Illegal invocation');
      return { matches: false };
    });
    expect(() => I.desktopInstall(null)).not.toThrow();
  });
});
