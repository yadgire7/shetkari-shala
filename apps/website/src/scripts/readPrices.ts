// Reads one district's page of our own price site (built by
// apps/mandi-prices/mandi/pages.py). In a file of its own, with no imports, so
// that tests/readPrices.test.mjs can run it on pages from the real builder.

/** Crops most districts grow, in the order we would rather show them. */
const CROPS = ['सोयाबीन', 'कांदा', 'कापूस', 'तूर', 'हरभरा', 'गहू', 'ज्वारी', 'मका', 'तांदूळ', 'टोमॅटो'];
const PRICE = /^₹([०-९,]+)$/;
/** "२४ नोव्हें", also at the start of "२४ नोव्हें चा भाव". */
const DATE = /^[०-९]+ \S+/;

export interface Price {
  crop: string;
  kind: string;
  price: string;
  date: string;
}

export const clean = (node: Node | null | undefined) => (node?.textContent ?? '').replace(/\s+/g, ' ').trim();
/** An element's own text, without its badges, units and icons. */
export const ownText = (el: Element | null) =>
  clean([...(el?.childNodes ?? [])].find((n) => n.nodeType === 3 /* text */ && clean(n)));

/** The page is fine but has no prices; the message is the site's own. */
export class NoPrices extends Error {}

export function readPrices(doc: Document) {
  const updated = clean(doc.querySelector('.ctx .when'));
  const markets = doc.querySelectorAll('section.m');
  // A page of older prices has this card too, above its markets.
  const empty = doc.querySelector('section.empty');
  if (!markets.length && empty) throw new NoPrices([...empty.querySelectorAll('p')].map(clean).join(' '));

  // One market, so the three prices belong together: the one selling the crops
  // highest on our list.
  let best: { market: string; rows: Price[]; score: number } | undefined;
  for (const section of markets) {
    const latest = clean(section.querySelector('.mh .d'));
    const rows: Price[] = [];
    // One row per crop, and not an older one if the crop has a newer price.
    const older = (row: Element) => Number(!!row.querySelector('.old'));
    for (const row of [...section.querySelectorAll('.r')].sort((a, b) => older(a) - older(b))) {
      const crop = ownText(row.querySelector('h3'));
      if (!crop || rows.some((other) => other.crop === crop)) continue;
      const price = PRICE.exec(ownText(row.querySelector('.mp')))?.[1];
      const date = DATE.exec(older(row) ? clean(row.querySelector('.old')) : latest)?.[0];
      if (price && date) rows.push({ crop, kind: clean(row.querySelector('.v')), price, date });
    }
    const points = ({ crop }: Price) => (CROPS.includes(crop) ? 2 * CROPS.length - CROPS.indexOf(crop) : 1);
    rows.sort((a, b) => points(b) - points(a)).splice(3);
    const score = rows.reduce((sum, row) => sum + points(row), 0);
    const market = clean(section.querySelector('.mh h2'));
    if (market && score > (best?.score ?? 0)) best = { market, rows, score };
  }
  if (!best || !updated) throw new Error('no prices');
  return { market: best.market, rows: best.rows, updated };
}
