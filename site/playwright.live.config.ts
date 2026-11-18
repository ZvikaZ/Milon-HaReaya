// The browser tests against the site itself (playwright.config.ts): npm --prefix site run e2e:live
import { config, LIVE_URL } from './playwright.config';

export default config(LIVE_URL);
