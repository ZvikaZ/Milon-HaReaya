import { isPeek, peekSheet, sheet, unpeek, type SheetState } from './state';

// Hover previews on wide screens with a mouse (the user, 17/11/2026: "when hovering over a note or a reference,
// can it open the popup window?"). The mouse resting on a reference (°) or a note mark opens its card beside the
// text, as Wikipedia's link previews do; the card stays while the mouse moves into it, and goes when the mouse
// leaves both, when the page scrolls, or on Escape. A click on the reference keeps the card (an ordinary one).
// Phones and touch screens: no hover; a tap opens the card as before.

export const OPEN_MS = 350;     // resting this long on a reference opens its card (passing over it doesn't)
// the time to cross from the reference into its card, which stands beside the column (up to ~600px away)
export const CLOSE_MS = 600;

let openT = 0;
let closeT = 0;
let onCard = false;
let over: Element | null = null;      // the reference or note mark under the mouse

export function canPeek(): boolean {
  return typeof window.matchMedia === 'function'
    && window.matchMedia('(min-width: 960px) and (hover: hover) and (pointer: fine)').matches;
}

/** The mouse came onto a reference or a note mark: its card, made by `make`, opens after OPEN_MS. */
export function hoverOn(el: Element, make: () => SheetState & { peek: true }) {
  if (el === over) return;
  over = el;
  window.clearTimeout(closeT);
  window.clearTimeout(openT);
  if (!canPeek()) return;
  openT = window.setTimeout(() => { if (over === el) peekSheet(make()); }, OPEN_MS);
}

/** The mouse left the reference or note mark. */
export function hoverOff() {
  over = null;
  window.clearTimeout(openT);
  window.clearTimeout(closeT);
  closeT = window.setTimeout(() => { if (!onCard && !over) unpeek(); }, CLOSE_MS);
}

export function cardEnter() { onCard = true; window.clearTimeout(closeT); }
export function cardLeave() { onCard = false; hoverOff(); }

/** Nothing pending (a click, a new page). */
export function hoverReset() {
  window.clearTimeout(openT);
  window.clearTimeout(closeT);
  over = null;
  onCard = false;
}

// the card belongs where the mouse rested: scrolling the page or another page takes it away
const away = () => { if (isPeek(sheet.get())) { hoverReset(); unpeek(); } };
window.addEventListener('scroll', away, { passive: true });
window.addEventListener('hashchange', away);
