// Line icons, drawn for this site (stroke = currentColor).
const P: Record<string, string> = {
  home: 'M4 11l8-7 8 7v9h-5.5v-6h-5v6H4z',
  read: 'M12 7c-2-1.6-4.6-2-8-2v13c3.4 0 6 .4 8 2 2-1.6 4.6-2 8-2V5c-3.4 0-6 .4-8 2zM12 7v13',
  search: 'M15 15l5 5M16.5 10.5a6 6 0 1 1-12 0 6 6 0 0 1 12 0z',
  saved: 'M7 4h10v16l-5-4-5 4z',
  hist: 'M12 8v4.5l3 1.8M20 12a8 8 0 1 1-16 0 8 8 0 0 1 16 0z',
  aa: 'M3 18l4.5-11L12 18M4.6 14.2h5.8M14 18l3-7 3 7M15 15.6h4',
  x: 'M6 6l12 12M18 6L6 18',
  share: 'M12 4v11M8 8l4-4 4 4M5 13v6h14v-6',
  copy: 'M9 9h10v11H9zM5 15V4h10',
  tab: 'M4 6h16v13H4zM4 10h16',
  plus: 'M12 5v14M5 12h14',
  back: 'M9 6l6 6-6 6',
  minus: 'M5 12h14',
  toc: 'M9 6.5h11M9 12h11M9 17.5h11M4.5 6.5h.5M4.5 12h.5M4.5 17.5h.5',
  chev: 'M6 9.5l6 6 6-6',
};

export function Icon({ n, size = 22 }: { n: keyof typeof P | string; size?: number }) {
  return (
    <svg class="i" width={size} height={size} viewBox="0 0 24 24" aria-hidden="true">
      <path d={P[n]} />
    </svg>
  );
}

export function TabsIcon({ count }: { count: number }) {
  return (
    <span class="tabsicon" aria-hidden="true">
      <svg class="i" width="22" height="22" viewBox="0 0 24 24"><rect x="4" y="4" width="16" height="16" rx="3" /></svg>
      <b>{count}</b>
    </span>
  );
}
