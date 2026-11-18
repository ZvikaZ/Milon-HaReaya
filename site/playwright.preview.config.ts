// The browser tests against the preview channel (playwright.config.ts): npm --prefix site run e2e:preview
import { config, PREVIEW_URL } from './playwright.config';

export default config(PREVIEW_URL);
