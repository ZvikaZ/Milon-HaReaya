// Layer 2: the stored state (state.ts) in happy-dom, with its history and localStorage: tabs, saved entries,
// visits, searches, old stored values, sheets against the browser's history, and the reader's settings.
import { afterEach, describe, expect, it, vi } from 'vitest';

type Listener = () => void;

/** A controllable prefers-color-scheme: the test flips `dark` and calls the change listeners. */
function stubMedia(dark = false) {
  const m = {
    dark,
    listeners: [] as Listener[],
    flip(v: boolean) { m.dark = v; m.listeners.slice().forEach((f) => f()); },
  };
  vi.stubGlobal('matchMedia', (q: string) => ({
    media: q,
    get matches() { return /dark/.test(q) ? m.dark : false; },
    addEventListener: (_: string, f: Listener) => { m.listeners.push(f); },
    removeEventListener: () => {},
    addListener: (f: Listener) => { m.listeners.push(f); },
    removeListener: () => {},
  }));
  return m;
}

/** A fresh state.ts, the address set first (route.ts reads it as it loads). */
async function fresh(hash = '#/read') {
  location.hash = hash;
  return import('../src/state');
}
const tick = (ms = 10) => new Promise((r) => setTimeout(r, ms));

afterEach(() => {
  vi.restoreAllMocks();
  document.documentElement.removeAttribute('style');
  document.documentElement.removeAttribute('data-theme');
  document.documentElement.removeAttribute('data-sources');
  document.head.querySelectorAll('meta[name=theme-color], style[data-test]').forEach((e) => e.remove());
});

describe('tabs', () => {
  it('start with one tab at the reading place', async () => {
    stubMedia();
    const St = await fresh();
    expect(St.tabs.get()).toHaveLength(1);
    expect(St.tabs.get()[0].hash).toBe('#/read');
    expect(St.currentTab().key).toBe(St.activeTab.get());
  });

  it('are at most MAX_TABS (6)', async () => {
    stubMedia();
    const St = await fresh();
    expect(St.MAX_TABS).toBe(6);
    for (let i = 0; i < 10; i++) St.openTab('#/c/' + i, 'c' + i);
    expect(St.tabs.get()).toHaveLength(6);
  });

  it('drop the oldest tab that is not the active one when a 7th is opened', async () => {
    stubMedia();
    const St = await fresh();
    const first = St.tabs.get()[0].key;   // active, and the oldest
    for (let i = 1; i <= 5; i++) { St.switchTab(first); St.openTab('#/c/' + i, 'c' + i); }
    const keys = St.tabs.get().map((t) => t.key);
    expect(keys).toHaveLength(6);
    St.switchTab(first);
    St.openTab('#/c/99', 'c99');
    const after = St.tabs.get();
    expect(after).toHaveLength(6);
    expect(after.some((t) => t.key === first)).toBe(true);          // the one being read stays
    expect(after.some((t) => t.key === keys[1])).toBe(false);        // the oldest other tab went
    expect(after[after.length - 1].hash).toBe('#/c/99');
  });

  it('drop the oldest tab when it is not the active one', async () => {
    stubMedia();
    const St = await fresh();
    const first = St.tabs.get()[0].key;
    for (let i = 1; i <= 5; i++) St.openTab('#/c/' + i, 'c' + i);   // the newest is active now
    expect(St.tabs.get()).toHaveLength(6);
    St.openTab('#/c/99', 'c99');
    expect(St.tabs.get().some((t) => t.key === first)).toBe(false);
    expect(St.tabs.get()).toHaveLength(6);
  });

  it('make the new tab active and go to its address', async () => {
    stubMedia();
    const St = await fresh();
    St.openTab('#/saved', 'שמורים');
    expect(St.currentTab().hash).toBe('#/saved');
    expect(location.hash).toBe('#/saved');
  });

  it('closing the active tab moves to the one after it', async () => {
    stubMedia();
    const St = await fresh();
    St.openTab('#/c/1', 'a');
    St.openTab('#/c/2', 'b');
    const [t0, t1, t2] = St.tabs.get().map((t) => t.key);
    St.switchTab(t1);
    St.closeTab(t1);
    expect(St.tabs.get().map((t) => t.key)).toEqual([t0, t2]);
    expect(St.activeTab.get()).toBe(t2);
    expect(location.hash).toBe('#/c/2');
  });

  it('closing the active last tab moves to the one before it', async () => {
    stubMedia();
    const St = await fresh();
    St.openTab('#/c/1', 'a');
    St.openTab('#/c/2', 'b');
    const [, t1, t2] = St.tabs.get().map((t) => t.key);
    expect(St.activeTab.get()).toBe(t2);
    St.closeTab(t2);
    expect(St.activeTab.get()).toBe(t1);
    expect(location.hash).toBe('#/c/1');
  });

  it('closing a tab that is not active keeps the active one', async () => {
    stubMedia();
    const St = await fresh();
    St.openTab('#/c/1', 'a');
    const [t0, t1] = St.tabs.get().map((t) => t.key);
    St.closeTab(t0);
    expect(St.activeTab.get()).toBe(t1);
    expect(St.tabs.get().map((t) => t.key)).toEqual([t1]);
  });

  it('closing an unknown tab does nothing', async () => {
    stubMedia();
    const St = await fresh();
    const before = St.tabs.get();
    St.closeTab('nope');
    expect(St.tabs.get()).toEqual(before);
  });

  it('closing the only tab leaves a fresh one at the reading place', async () => {
    stubMedia();
    const St = await fresh();
    const old = St.tabs.get()[0].key;
    St.closeTab(old);
    expect(St.tabs.get()).toHaveLength(1);
    expect(St.tabs.get()[0].key).not.toBe(old);
    expect(St.tabs.get()[0].hash).toBe('#/read');
    expect(St.activeTab.get()).toBe(St.tabs.get()[0].key);
  });

  it('get unique keys even when opened within one millisecond', async () => {
    stubMedia();
    vi.spyOn(Date, 'now').mockReturnValue(1_700_000_000_000);
    const St = await fresh();
    const seen: string[] = [];
    for (let i = 0; i < 5; i++) { St.openTab('#/c/' + i, 'c'); seen.push(St.activeTab.get()); }
    expect(new Set(seen).size).toBe(5);
    expect(new Set(St.tabs.get().map((t) => t.key)).size).toBe(St.tabs.get().length);
  });

  it('switchTab goes to the tab’s address', async () => {
    stubMedia();
    const St = await fresh();
    St.openTab('#/saved', 'a');
    St.openTab('#/history', 'b');
    const [, ta] = St.tabs.get().map((t) => t.key);
    St.switchTab(ta);
    expect(St.activeTab.get()).toBe(ta);
    expect(location.hash).toBe('#/saved');
  });

  it('switchTab to an unknown key does nothing', async () => {
    stubMedia();
    const St = await fresh();
    const active = St.activeTab.get();
    St.switchTab('nope');
    expect(St.activeTab.get()).toBe(active);
  });

  it('updateTab changes the address and title of the active tab only', async () => {
    stubMedia();
    const St = await fresh();
    St.openTab('#/c/1', 'a');
    const [t0] = St.tabs.get();
    St.updateTab('#/c/7', 'seven');
    expect(St.currentTab()).toMatchObject({ hash: '#/c/7', title: 'seven' });
    expect(St.tabs.get()[0]).toEqual(t0);
  });

  it('are kept across a reload', async () => {
    stubMedia();
    const St = await fresh();
    St.openTab('#/c/1', 'a');
    const keys = St.tabs.get().map((t) => t.key);
    const active = St.activeTab.get();
    vi.resetModules();
    const St2 = await fresh('#/c/1');
    expect(St2.tabs.get().map((t) => t.key)).toEqual(keys);
    expect(St2.activeTab.get()).toBe(active);
  });
});

describe('saved entries', () => {
  it('toggle on and off', async () => {
    stubMedia();
    const St = await fresh();
    const e = { id: 'א/ב', hw: 'ב', sec: 'א' };
    expect(St.isSaved(e.id)).toBe(false);
    St.toggleSaved(e);
    expect(St.isSaved(e.id)).toBe(true);
    expect(St.saved.get()).toHaveLength(1);
    St.toggleSaved(e);
    expect(St.isSaved(e.id)).toBe(false);
    expect(St.saved.get()).toHaveLength(0);
  });

  it('put the newest first', async () => {
    stubMedia();
    const St = await fresh();
    St.toggleSaved({ id: 'a', hw: 'a', sec: 's' });
    St.toggleSaved({ id: 'b', hw: 'b', sec: 's' });
    expect(St.saved.get().map((s) => s.id)).toEqual(['b', 'a']);
  });
});

describe('history of visits', () => {
  it('removes a duplicate and puts the entry first', async () => {
    stubMedia();
    const St = await fresh();
    St.addVisit({ id: 'a', hw: 'a', sec: 's' });
    St.addVisit({ id: 'b', hw: 'b', sec: 's' });
    St.addVisit({ id: 'a', hw: 'a', sec: 's' });
    expect(St.visits.get().map((v) => v.id)).toEqual(['a', 'b']);
  });

  it('keeps at most 200, the newest', async () => {
    stubMedia();
    const St = await fresh();
    for (let i = 0; i < 250; i++) St.addVisit({ id: 'e' + i, hw: null, sec: 's' });
    const v = St.visits.get();
    expect(v).toHaveLength(200);
    expect(v[0].id).toBe('e249');
    expect(v[199].id).toBe('e50');
  });
});

describe('recent searches', () => {
  it('keep at most 50, the newest', async () => {
    stubMedia();
    const St = await fresh();
    for (let i = 0; i < 70; i++) St.addSearch('q' + i);
    const s = St.searches.get();
    expect(s).toHaveLength(50);
    expect(s[0].q).toBe('q69');
    expect(s[49].q).toBe('q20');
  });

  it('drop a duplicate and put it first', async () => {
    stubMedia();
    const St = await fresh();
    St.addSearch('אהבה');
    St.addSearch('אמונה');
    St.addSearch('אהבה');
    expect(St.searches.get().map((s) => s.q)).toEqual(['אהבה', 'אמונה']);
  });

  it('ignore a blank query', async () => {
    stubMedia();
    const St = await fresh();
    St.addSearch('');
    St.addSearch('   ');
    expect(St.searches.get()).toEqual([]);
  });

  it('are trimmed', async () => {
    stubMedia();
    const St = await fresh();
    St.addSearch('  אהבה ');
    St.addSearch('אהבה');
    expect(St.searches.get().map((s) => s.q)).toEqual(['אהבה']);
  });
});

describe('old or unavailable storage', () => {
  const seed = (key: string, v: unknown) => localStorage.setItem('milon.' + key, JSON.stringify(v));

  for (const [label, wrong] of [['a string', 'old'], ['an object', { a: 1 }], ['a number', 7]] as const) {
    it(`falls back to the default tabs when they were saved as ${label}`, async () => {
      stubMedia();
      seed('tabs', wrong);
      const St = await fresh();
      expect(Array.isArray(St.tabs.get())).toBe(true);
      expect(St.tabs.get()).toHaveLength(1);
      expect(St.currentTab().hash).toBe('#/read');
    });
  }

  for (const key of ['visits', 'saved', 'searches'] as const) {
    it(`falls back to an empty list when ${key} were saved as an object`, async () => {
      stubMedia();
      seed(key, { old: true });
      const St = await fresh();
      expect(St[key].get()).toEqual([]);
    });

    it(`falls back to an empty list when ${key} were saved as a string`, async () => {
      stubMedia();
      seed(key, 'old');
      const St = await fresh();
      expect(St[key].get()).toEqual([]);
    });
  }

  it('does not crash on addVisit after visits were saved as an object', async () => {
    stubMedia();
    seed('visits', { old: true });
    const St = await fresh();
    expect(() => St.addVisit({ id: 'a', hw: null, sec: 's' })).not.toThrow();
    expect(St.visits.get().map((v) => v.id)).toEqual(['a']);
  });

  it('falls back to the default settings when they were saved as a string', async () => {
    stubMedia();
    seed('settings', 'old');
    const St = await fresh();
    expect(St.settings.get()).toEqual({ size: 2, spacing: 1, theme: 'light', sources: true, v: 2 });
    expect(document.documentElement.style.getPropertyValue('--fs')).toBe('19px');
  });

  it('keep the settings an older version stored, and take a newer setting from the default', async () => {
    stubMedia();
    seed('settings', { size: 4, theme: 'dark', spacing: 'wide' });   // no `sources`; `spacing` of the wrong type
    const St = await fresh();
    expect(St.settings.get()).toEqual({ size: 4, spacing: 1, theme: 'dark', sources: true, v: 2 });
  });

  it('falls back to the default for a stored active tab of the wrong type', async () => {
    stubMedia();
    seed('tab', { old: true });
    const St = await fresh();
    expect(typeof St.activeTab.get()).toBe('string');
    expect(St.currentTab()).toBeTruthy();
  });

  it('survives unparsable stored text', async () => {
    stubMedia();
    localStorage.setItem('milon.tabs', '{not json');
    localStorage.setItem('milon.visits', '[');
    const St = await fresh();
    expect(St.tabs.get()).toHaveLength(1);
    expect(St.visits.get()).toEqual([]);
  });

  it('survives a localStorage that throws', async () => {
    stubMedia();
    const boom = () => { throw new Error('storage blocked'); };
    vi.stubGlobal('localStorage', { getItem: boom, setItem: boom, removeItem: boom, clear: boom, key: boom, length: 0 });
    const St = await fresh();
    expect(St.tabs.get()).toHaveLength(1);
    expect(() => St.addVisit({ id: 'a', hw: null, sec: 's' })).not.toThrow();
    expect(() => St.addSearch('x')).not.toThrow();
    expect(() => St.toggleSaved({ id: 'a', hw: null, sec: 's' })).not.toThrow();
    expect(St.visits.get()).toHaveLength(1);   // the value still lives in memory
    expect(St.isSaved('a')).toBe(true);
  });
});

describe('sheets and history', () => {
  it('opening a sheet adds one history step', async () => {
    stubMedia();
    const St = await fresh();
    const n = history.length;
    St.openSheet({ kind: 'toc' });
    expect(St.sheet.get()).toEqual({ kind: 'toc' });
    expect(history.length).toBe(n + 1);
  });

  it('opening sheet B while A is open adds no second history step', async () => {
    stubMedia();
    const St = await fresh();
    St.openSheet({ kind: 'toc' });
    const n = history.length;
    St.openSheet({ kind: 'settings' });
    expect(history.length).toBe(n);
    expect(St.sheet.get()).toEqual({ kind: 'settings' });
  });

  it('closeSheet then the popstate it causes does not navigate away', async () => {
    stubMedia();
    const St = await fresh('#/saved');
    await tick();
    const R = await import('../src/route');
    St.openSheet({ kind: 'toc' });
    const hash = location.hash;
    const route = R.route.get();
    St.closeSheet();
    window.dispatchEvent(new PopStateEvent('popstate'));
    await tick(30);
    expect(St.sheet.get()).toBeNull();
    expect(location.hash).toBe(hash);
    expect(R.route.get()).toEqual(route);
  });

  it('closeSheet goes back one history step, once', async () => {
    stubMedia();
    const St = await fresh();
    const back = vi.spyOn(history, 'back');
    St.openSheet({ kind: 'toc' });
    St.closeSheet();
    expect(back).toHaveBeenCalledTimes(1);
  });

  it('a double Escape (closeSheet twice) closes one sheet and leaves the page', async () => {
    stubMedia();
    const St = await fresh();
    const back = vi.spyOn(history, 'back');
    St.openSheet({ kind: 'toc' });
    St.closeSheet();
    St.closeSheet();
    expect(back).toHaveBeenCalledTimes(1);   // the second one must not go back past the page
    expect(St.sheet.get()).toBeNull();
  });

  it('closeSheet with no sheet open does not go back', async () => {
    stubMedia();
    const St = await fresh();
    const back = vi.spyOn(history, 'back');
    St.closeSheet();
    expect(back).not.toHaveBeenCalled();
  });

  it('the browser’s Back closes the sheet and stays on the page', async () => {
    stubMedia();
    const St = await fresh('#/saved');
    await tick();
    St.openSheet({ kind: 'tabs' });
    window.dispatchEvent(new PopStateEvent('popstate'));
    expect(St.sheet.get()).toBeNull();
    expect(location.hash).toBe('#/saved');
  });

  it('a sheet can be opened again after Back closed it, with a new history step', async () => {
    stubMedia();
    const St = await fresh();
    St.openSheet({ kind: 'toc' });
    window.dispatchEvent(new PopStateEvent('popstate'));
    const n = history.length;
    St.openSheet({ kind: 'toc' });
    expect(history.length).toBe(n + 1);
    expect(St.sheet.get()).toEqual({ kind: 'toc' });
  });

  it('navigate() from inside a sheet replaces the sheet’s step', async () => {
    stubMedia();
    const St = await fresh('#/saved');
    await tick();
    const R = await import('../src/route');
    St.openSheet({ kind: 'toc' });
    const n = history.length;
    St.navigate('#/history');
    expect(history.length).toBe(n);
    expect(location.hash).toBe('#/history');
    expect(R.route.get()).toEqual({ name: 'history' });
    expect(St.sheet.get()).toBeNull();
  });

  it('after navigate() from a sheet, one Back leaves the new place', async () => {
    stubMedia();
    const St = await fresh('#/saved');
    await tick();
    St.openSheet({ kind: 'toc' });
    St.navigate('#/history');
    history.back();
    await tick(50);
    expect(location.hash).toBe('#/saved');
  });

  it('a popstate that arrives after navigate() does not reopen anything', async () => {
    stubMedia();
    const St = await fresh('#/saved');
    await tick();
    const R = await import('../src/route');
    St.openSheet({ kind: 'toc' });
    St.navigate('#/history');
    window.dispatchEvent(new PopStateEvent('popstate'));
    await tick(30);
    expect(St.sheet.get()).toBeNull();
    expect(R.route.get()).toEqual({ name: 'history' });
    expect(location.hash).toBe('#/history');
  });

  it('navigate() with no sheet open just goes there', async () => {
    stubMedia();
    const St = await fresh('#/saved');
    await tick();
    const R = await import('../src/route');
    St.navigate('#/history');
    await tick(30);
    expect(location.hash).toBe('#/history');
    expect(R.route.get()).toEqual({ name: 'history' });
  });

  it('a sheet opened after navigate() gets its own step again', async () => {
    stubMedia();
    const St = await fresh('#/saved');
    await tick();
    St.openSheet({ kind: 'toc' });
    St.navigate('#/history');
    const n = history.length;
    St.openSheet({ kind: 'settings' });
    expect(history.length).toBe(n + 1);
  });
});

describe('settings', () => {
  const root = () => document.documentElement;

  it('apply the stored defaults as the page loads', async () => {
    stubMedia(false);
    await fresh();
    expect(root().style.getPropertyValue('--fs')).toBe('19px');
    expect(root().style.getPropertyValue('--lh')).toBe('1.85');
    expect(root().dataset.theme).toBe('light');
    expect(root().dataset.sources).toBe('on');
  });

  it('each text size sets --fs', async () => {
    stubMedia();
    const St = await fresh();
    St.SIZES.forEach((px, i) => {
      St.settings.set({ ...St.settings.get(), size: i });
      expect(root().style.getPropertyValue('--fs')).toBe(px + 'px');
    });
  });

  it('each spacing sets --lh', async () => {
    stubMedia();
    const St = await fresh();
    St.SPACINGS.forEach((lh, i) => {
      St.settings.set({ ...St.settings.get(), spacing: i });
      expect(root().style.getPropertyValue('--lh')).toBe(String(lh));
    });
  });

  it('each theme sets data-theme', async () => {
    stubMedia(false);
    const St = await fresh();
    for (const [theme, want] of [['light', 'light'], ['sepia', 'sepia'], ['dark', 'dark'], ['system', 'light']] as const) {
      St.settings.set({ ...St.settings.get(), theme });
      expect(root().dataset.theme).toBe(want);
    }
  });

  it('sources on and off set data-sources', async () => {
    stubMedia();
    const St = await fresh();
    St.settings.set({ ...St.settings.get(), sources: false });
    expect(root().dataset.sources).toBe('off');
    St.settings.set({ ...St.settings.get(), sources: true });
    expect(root().dataset.sources).toBe('on');
  });

  const seed = (v: unknown) => localStorage.setItem('milon.settings', JSON.stringify(v));

  // the user, 18/11/2026: "make light mode the default" (until then a dark device opened the site dark)
  it('the default is light, on a dark device too', async () => {
    stubMedia(true);
    const St = await fresh();
    expect(St.settings.get().theme).toBe('light');
    expect(root().dataset.theme).toBe('light');
  });

  it("settings stored before 18/11 with 'system' become light once; the rest of them kept", async () => {
    stubMedia(true);
    seed({ size: 3, spacing: 0, theme: 'system', sources: false });
    const St = await fresh();
    expect(St.settings.get()).toEqual({ size: 3, spacing: 0, theme: 'light', sources: false, v: 2 });
    expect(root().dataset.theme).toBe('light');
    expect(JSON.parse(localStorage.getItem('milon.settings')!).theme).toBe('light');
  });

  it("'system' chosen since then is kept, and a dark choice from before too", async () => {
    stubMedia(true);
    seed({ size: 2, spacing: 1, theme: 'system', sources: true, v: 2 });
    let St = await fresh();
    expect(St.settings.get().theme).toBe('system');
    expect(root().dataset.theme).toBe('dark');
    vi.resetModules();
    seed({ size: 2, spacing: 1, theme: 'dark', sources: true });
    St = await fresh();
    expect(St.settings.get().theme).toBe('dark');
  });

  it('theme system starts dark when the device is dark', async () => {
    stubMedia(true);
    seed({ theme: 'system', v: 2 });
    await fresh();
    expect(root().dataset.theme).toBe('dark');
  });

  it('theme system follows a prefers-color-scheme change', async () => {
    const m = stubMedia(false);
    seed({ theme: 'system', v: 2 });
    await fresh();
    expect(root().dataset.theme).toBe('light');
    m.flip(true);
    expect(root().dataset.theme).toBe('dark');
    m.flip(false);
    expect(root().dataset.theme).toBe('light');
  });

  it('a chosen theme ignores a prefers-color-scheme change', async () => {
    const m = stubMedia(false);
    const St = await fresh();
    St.settings.set({ ...St.settings.get(), theme: 'light' });
    m.flip(true);
    expect(root().dataset.theme).toBe('light');
    St.settings.set({ ...St.settings.get(), theme: 'sepia' });
    m.flip(false);
    expect(root().dataset.theme).toBe('sepia');
  });

  it('are stored and applied again after a reload', async () => {
    stubMedia();
    const St = await fresh();
    St.settings.set({ size: 4, spacing: 2, theme: 'dark', sources: false, v: 2 });
    root().removeAttribute('style');
    vi.resetModules();
    await fresh();
    expect(root().style.getPropertyValue('--fs')).toBe('23.5px');
    expect(root().style.getPropertyValue('--lh')).toBe('2.1');
    expect(root().dataset.theme).toBe('dark');
    expect(root().dataset.sources).toBe('off');
  });

  it('survive a matchMedia without change listeners (old Safari)', async () => {
    vi.stubGlobal('matchMedia', () => ({ matches: false, addListener() {} }));
    await expect(fresh()).resolves.toBeTruthy();
    expect(root().dataset.theme).toBe('light');
  });

  describe('the theme-color meta', () => {
    // The page's stylesheet gives --paper per theme; happy-dom resolves custom properties from it.
    function addPaper() {
      const style = document.createElement('style');
      style.setAttribute('data-test', '1');
      style.textContent = ':root{--paper:#F5F7FB} :root[data-theme=dark]{--paper:#101418} :root[data-theme=sepia]{--paper:#F4ECD8}';
      document.head.appendChild(style);
    }
    function addMeta() {
      const meta = document.createElement('meta');
      meta.setAttribute('name', 'theme-color');
      meta.setAttribute('content', '#000000');
      document.head.appendChild(meta);
      return meta;
    }

    it('follows the theme', async () => {
      stubMedia(false);
      addPaper();
      const meta = addMeta();
      const St = await fresh();
      expect(meta.getAttribute('content')).toBe('#F5F7FB');
      St.settings.set({ ...St.settings.get(), theme: 'dark' });
      expect(meta.getAttribute('content')).toBe('#101418');
      St.settings.set({ ...St.settings.get(), theme: 'sepia' });
      expect(meta.getAttribute('content')).toBe('#F4ECD8');
    });

    it('follows a prefers-color-scheme change under the system theme', async () => {
      const m = stubMedia(false);
      addPaper();
      const meta = addMeta();
      localStorage.setItem('milon.settings', JSON.stringify({ theme: 'system', v: 2 }));
      await fresh();
      m.flip(true);
      expect(meta.getAttribute('content')).toBe('#101418');
    });

    it('is left alone when the page has no such meta', async () => {
      stubMedia();
      addPaper();
      const St = await fresh();
      expect(() => St.settings.set({ ...St.settings.get(), theme: 'dark' })).not.toThrow();
    });
  });
});
