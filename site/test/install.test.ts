import { afterEach, describe, expect, it, vi } from 'vitest';
import { closeIosHint, isIos, isStandalone, showIosHint } from '../src/install';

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
