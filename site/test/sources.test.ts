// S1 (docs/plan-source-abbreviations.md): the books a source cites, by the book's abbreviation lists. The cases are
// the book's (the plan's review rounds); the list here is a few of its rows.
import { describe, expect, it } from 'vitest';
import { booksIn, type SourceData } from '../src/sources';

const row = (a: string, t: string, g = 'כתבי הראי"ה', v = ''): [string, string, string, string, string] => [a, v, t, g, 'פתיחה/x/#' + a];
const D: SourceData = {
  rows: [
    row('א"ק', 'אורות הקודש', undefined, 'א־ד'), row('א"ת', 'אורות התורה'), row('א"ת ב', 'אורות התורה, מהדורת הרב אבינר'),
    row('ע"ר', 'עולת ראיה', undefined, 'א, ב'), row('ש"ק', 'שמונה קבצים'), row('מ"ר', 'מאמרי הראיה'),
    row('מ"א', 'מוסר אביך'), row('מא"ה א', 'מאורות הראי"ה, ירח האיתנים'), row('מא"ה ב', 'מאורות הראי"ה, לשבועות'),
    row('פנק\'', 'פנקסי הראי"ה'), row('ב"ר', 'בשמן רענן'), row('א"ש', 'אורות התשובה'), row('ע"א', 'עין איה'),
    row('שי\'', 'שיחות הרצי"ה', 'כתבי הרצי"ה'), row('שי\' ת"ת', 'שיחות הרצי"ה תלמוד תורה', 'כתבי הרצי"ה'),
    row('ש\' רד"ך', 'שעורי רד"ך', 'כתבי הרד"ך'), row('א"ב', 'אפיקים בנגב. *'),
  ],
  aliases: { 'קובץ': 'ש"ק', 'פנק': 'פנק\'', 'אוה"ק': 'א"ק', 'מאמרי הראיה': 'מ"ר', 'עין איה': 'ע"א' },
  star: '* ללא ציון שנת הוצאה.',
};
const abbrs = (s: string) => booksIn(s, D).map((b) => (b.rz ? 'רצי"ה:' : '') + b.abbr);

describe('the books a source cites', () => {
  it('one book; after עפ"י; two books, in order, each once', () => {
    expect(abbrs('[א"ק א עט]')).toEqual(['א"ק']);
    expect(abbrs('[עפ"י ע"ר ב סז]')).toEqual(['ע"ר']);
    expect(abbrs('[עולה עפ"י א"ק ג רמה, ע"ר א יח]')).toEqual(['א"ק', 'ע"ר']);
    expect(abbrs('[ע"ר א קעב, ע"ר א קעז]')).toEqual(['ע"ר']);
  });
  it('the longest abbreviation: two words before one; a volume letter is not a book', () => {
    expect(abbrs('[שי\' ת"ת 192]')).toEqual(['שי\' ת"ת']);
    expect(abbrs('[שי\' ג 241]')).toEqual(['שי\'']);
    expect(abbrs('[א"ת ב יב]')).toEqual(['א"ת ב']);
    expect(abbrs('[א"ק ב תקעג]')).toEqual(['א"ק']);
    expect(abbrs('[מא"ה א קכ]')).toEqual(['מא"ה א']);
    expect(abbrs('[מא"ה ב יז]')).toEqual(['מא"ה ב']);
  });
  it('quote marks as typed or as Hebrew marks alike', () => {
    expect(abbrs('[א״ק א עט]')).toEqual(['א"ק']);
    expect(abbrs('[פנק׳ ג כו]')).toEqual(['פנק\'']);
  });
  it('a ו, ב or וב before it; a word that is a book as written stays itself', () => {
    expect(abbrs('[ע"ר א יח, וא"ק ד ת]')).toEqual(['ע"ר', 'א"ק']);
    expect(abbrs('[ושם קמא, ובע"ר ב נג]')).toEqual(['ע"ר']);
    expect(abbrs('[מובא בשי\' ג 241]')).toEqual(['שי\'']);
    expect(abbrs('[ב"ר קכ]')).toEqual(['ב"ר']);
  });
  it('the names the text uses besides the lists\' (aliases)', () => {
    expect(abbrs('[קובץ ח עח]')).toEqual(['ש"ק']);
    expect(abbrs('[ש"ק, קובץ ב קמב]')).toEqual(['ש"ק']);
    expect(abbrs('[עפ"י אוה"ק ב שצה]')).toEqual(['א"ק']);
    expect(abbrs('[פנק ז\' כג]')).toEqual(['פנק\'']);
    expect(abbrs('[עפ"י מאמרי הראיה 231]')).toEqual(['מ"ר']);
  });
  it('רצי"ה before a book: only that book, labelled; a book both plainly and after it: twice', () => {
    expect(abbrs('[רצי"ה א"ש ה הערה 1]')).toEqual(['רצי"ה:א"ש']);
    expect(abbrs('[הרצי"ה א"ק א כו, ע"ר א ב]')).toEqual(['רצי"ה:א"ק', 'ע"ר']);
    expect(abbrs('[א"ק א ב, רצי"ה א"ק א כו]')).toEqual(['א"ק', 'רצי"ה:א"ק']);
    expect(abbrs('[רצי"ה שם ב]')).toEqual([]);
  });
  it('a number, not a book: after פנקס, סימן, הערה, פרק, אות, עמ\'', () => {
    expect(abbrs('[פנק\' ב השמטות מפנקס מ"א]')).toEqual(['פנק\'']);
    expect(abbrs('[מ"א יב]')).toEqual(['מ"א']);
  });
  it('none: "שם", a Bible book, מבוא הרד"ך (in א"ק), no list', () => {
    expect(abbrs('[שם קעב]')).toEqual([]);
    expect(abbrs('[בראשית א ב]')).toEqual([]);
    expect(abbrs('[א"ק א מבוא הרד"ך כג]')).toEqual(['א"ק']);
    expect(abbrs('[ש\' רד"ך יב]')).toEqual(['ש\' רד"ך']);
    expect(booksIn('[א"ק א עט]', null)).toEqual([]);
  });
  // the user, 21/11/2026: "שם XX means the same book referenced in previous citation"
  it('"שם": the last book of the source before, marked; none before (a verse, nothing): nothing', () => {
    const prev = booksIn('[ע"ר א קכט, א"ק ב תקעג]', D);
    const same = (s: string, p = prev) => booksIn(s, D, p).map((b) => (b.same ? 'שם:' : '') + b.abbr);
    expect(same('[שם קעב]')).toEqual(['שם:א"ק']);
    expect(same('[עפ"י שם קעט]')).toEqual(['שם:א"ק']);
    expect(same('[שם שם ג]')).toEqual(['שם:א"ק']);
    expect(same('[ושם קמא, ובע"ר ב נג]')).toEqual(['שם:א"ק', 'ע"ר']);
    expect(same('[שם קעב]', [])).toEqual([]);
    expect(booksIn('[שם קעב]', D, prev)[0]).toMatchObject({ abbr: 'א"ק', text: 'אורות הקודש', same: true });
  });

  it('a book\'s line, volumes, list and entry', () => {
    expect(booksIn('[א"ק א עט]', D)[0]).toEqual({ abbr: 'א"ק', vols: 'א־ד', text: 'אורות הקודש', group: 'כתבי הראי"ה', id: 'פתיחה/x/#א"ק', rz: false });
  });
});
