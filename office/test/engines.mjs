// Is Safari's engine here? A Playwright can stand without its WebKit: then a WebKit test is skipped, saying so, and not passed.
import { existsSync } from 'node:fs';
const lib = process.env.OFFICE_PLAYWRIGHT;
const here = lib && existsSync((await import(lib)).default.webkit.executablePath());
export const noWebKit = !lib ? 'OFFICE_PLAYWRIGHT names no Playwright'
  : !here && "Playwright's WebKit is not installed here, so Safari's engine was NOT checked; this runs where it is (npx playwright install webkit)";
