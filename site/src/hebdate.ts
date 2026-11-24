// The Hebrew date (the user, 24/11/2026: "כל מקום שיש תאריכים, צריך שיהיה תאריך עברי"). The browser's Hebrew
// calendar gives the day, the month's name and the year, but writes the numbers in digits ("14 בכסלו 5787"); here
// they are written in letters, as a calendar prints them: "י״ד בכסלו", "תשפ״ז".

const ONES = ['', 'א', 'ב', 'ג', 'ד', 'ה', 'ו', 'ז', 'ח', 'ט'];
const TENS = ['', 'י', 'כ', 'ל', 'מ', 'נ', 'ס', 'ע', 'פ', 'צ'];
const HUNDREDS = ['', 'ק', 'ר', 'ש', 'ת'];

/** A number 1-999 in letters, with ׳ after one letter and ״ before the last of several (15 ט״ו, 16 ט״ז). */
export function gematria(n: number): string {
  let s = '';
  let h = Math.floor(n / 100) % 10;
  while (h > 4) { s += 'ת'; h -= 4; }
  s += HUNDREDS[h];
  const rest = n % 100;
  if (rest === 15) s += 'טו';
  else if (rest === 16) s += 'טז';
  else s += TENS[Math.floor(rest / 10)] + ONES[rest % 10];
  return s.length === 1 ? s + '׳' : s.slice(0, -1) + '״' + s.slice(-1);
}

type Parts = { day: number; month: string; year: number };
let fmt: Intl.DateTimeFormat | null = null;
function parts(d: Date): Parts {
  fmt ||= new Intl.DateTimeFormat('he-u-ca-hebrew', { day: 'numeric', month: 'long', year: 'numeric' });
  const p: Record<string, string> = {};
  for (const x of fmt.formatToParts(d)) p[x.type] = x.value;
  return { day: Number(p.day), month: p.month, year: Number(p.year) };
}

/** "י״ד בכסלו", and the year ("תשפ״ו") when it isn't this year's. */
export function hebrewDate(d: Date, now = new Date()): string {
  const p = parts(d);
  const s = gematria(p.day) + ' ב' + p.month;
  return p.year === parts(now).year ? s : s + ' ' + gematria(p.year % 1000);
}
