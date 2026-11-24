// The user, 24/11/2026: "כל מקום שיש תאריכים, צריך שיהיה תאריך עברי" (hebdate.ts)
import { describe, expect, it } from 'vitest';
import { gematria, hebrewDate } from '../src/hebdate';

describe('the Hebrew date', () => {
  it('numbers in letters: one letter with ׳, several with ״; 15 and 16 as ט״ו, ט״ז', () => {
    expect(gematria(1)).toBe('א׳');
    expect(gematria(10)).toBe('י׳');
    expect(gematria(14)).toBe('י״ד');
    expect(gematria(15)).toBe('ט״ו');
    expect(gematria(16)).toBe('ט״ז');
    expect(gematria(30)).toBe('ל׳');
    expect(gematria(787)).toBe('תשפ״ז');
    expect(gematria(786)).toBe('תשפ״ו');
    expect(gematria(800)).toBe('ת״ת');
    expect(gematria(415)).toBe('תט״ו');
  });

  it('a day of this year: day and month; another year: its year too', () => {
    const now = new Date(2026, 10, 24, 12);                                  // 14 Kislev 5787
    expect(hebrewDate(new Date(2026, 10, 24, 12), now)).toBe('י״ד בכסלו');
    expect(hebrewDate(new Date(2026, 10, 11, 12), now)).toBe('א׳ בכסלו');
    // the year before: 1/9/2026 is 19 Elul 5786 (Rosh Hashana 5787 was 12/9/2026)
    expect(hebrewDate(new Date(2026, 8, 1, 12), now)).toBe('י״ט באלול תשפ״ו');
    expect(hebrewDate(new Date(2026, 8, 12, 12), now)).toBe('א׳ בתשרי');
  });
});
