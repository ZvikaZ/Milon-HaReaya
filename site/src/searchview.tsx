import { go } from './route';
import { Icon } from './icons';

// Placeholder until the search module lands (headword suggestions + full-text, docs/next-phase-web-apps.md 3.4, 4.4).
export function SearchView({ q }: { q: string }) {
  return (
    <div class="page search">
      <form class="sbox" onSubmit={(e) => { e.preventDefault(); const v = (e.currentTarget.elements.namedItem('q') as HTMLInputElement).value; go('#/search?q=' + encodeURIComponent(v)); }}>
        <Icon n="search" /><input name="q" value={q} placeholder="חיפוש ערך או מילה" autoFocus />
      </form>
    </div>
  );
}
