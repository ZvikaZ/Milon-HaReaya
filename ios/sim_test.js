// Runs inside the app on the iPhone simulator (ios/sim_test.sh) and reports to the log, "MILON <what>: <value>".
// The step is kept in the app's Preferences, which a wiped web storage keeps: 1 a first start, 2 the wipe,
// 3 the start after it (restored?), 4 a cold start on an entry (-milonOpen). docs/plan-ios-app.md 6.
const log = (k, v) => console.log(`MILON ${k}: ${typeof v === 'string' ? v : JSON.stringify(v)}`);
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
addEventListener('error', (e) => log('ERROR', `${e.message} ${e.filename}:${e.lineno}`));
addEventListener('unhandledrejection', (e) => log('REJECTED', String(e.reason && e.reason.message || e.reason)));
const MARK = JSON.stringify([{ id: 'test/סימולטור', hw: 'סימולטור', sec: 'בדיקה', t: 1 }]);
(async () => {
  const P = window.Capacitor.Plugins;
  const step = +((await P.Preferences.get({ key: 'test-step' })).value || 0) + 1;
  await P.Preferences.set({ key: 'test-step', value: String(step) });
  log('step', step);
  await wait(6000);
  const saved = localStorage.getItem('milon.saved') || '';
  log('state', {
    origin: location.origin, hash: location.hash, here: localStorage.getItem('milon.here'),
    marked: saved.includes('סימולטור'), plugins: Object.keys(P).sort(),
    hint: !!document.querySelector('.ioshint'), offline: !!document.querySelector('section.offline'),
    title: (document.querySelector('.home .title') || {}).textContent || null,
  });
  if (step === 1) {
    localStorage.setItem('milon.saved', MARK);     // copied when the app goes to the background
    location.hash = '#/search?q=' + encodeURIComponent('אמונה');
    await wait(6000);
    log('search', document.querySelectorAll('.sugg li').length);
    const rows = await (await fetch('/data/index/entries.json')).json();
    location.hash = '#/e/' + encodeURIComponent(rows.find((r) => r[1] === 'אמונה')[0]).replace(/%2F/g, '/');
    await wait(5000);
    log('entry', { hash: location.hash, articles: document.querySelectorAll('article.e').length });
  } else if (step === 2) {
    localStorage.clear();                          // as iOS wipes a web view's storage
    log('wiped', localStorage.length);
  } else if (step === 3) {
    log('restored', saved.includes('סימולטור'));
  } else if (step === 4) {
    await wait(3000);
    log('opened', decodeURIComponent(location.hash));
  }
  log('done', step);
})();
