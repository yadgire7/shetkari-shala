// Act 5: real prices and weather for the chosen district.
//
// Both are our own sites, and publish one small page per district. Nothing is
// made up: if a page can't be read, or doesn't look as expected, its card shows
// no figures and keeps its link. Page text is only ever set as text, never HTML.
import { daily, links } from '../content';
import { districts, type District } from '../districts';

/** Crops most districts grow, in the order we would rather show them. */
const CROPS = ['सोयाबीन', 'कांदा', 'कापूस', 'तूर', 'हरभरा', 'गहू', 'ज्वारी', 'मका', 'तांदूळ', 'टोमॅटो'];
const NUMBER = /^[०-९,]+$/;
const TEMPS = /^-?[०-९]+° \/ -?[०-९]+°$/;

interface Price {
  crop: string;
  kind: string;
  price: string;
  date: string;
}

/** Same digits as the rest of the page (100+, 3-4). */
const latin = (text: string) => text.replace(/[०-९]/g, (digit) => String(digit.charCodeAt(0) - 0x966));
const clean = (node: Node | null | undefined) => (node?.textContent ?? '').replace(/\s+/g, ' ').trim();
/** An element's own text, without its badges and translations. */
const ownText = (el: Element | null) => clean([...(el?.childNodes ?? [])].find((n) => n.nodeType === Node.TEXT_NODE && clean(n)));

const pages = new Map<string, Promise<Document>>();
function page(url: string) {
  let found = pages.get(url);
  if (!found) {
    found = fetch(url, { signal: AbortSignal.timeout(10_000), credentials: 'omit' }).then(async (response) => {
      if (!response.ok) throw new Error(String(response.status));
      return new DOMParser().parseFromString(await response.text(), 'text/html');
    });
    pages.set(url, found);
    found.catch(() => pages.delete(url)); // choosing the district again retries
  }
  return found;
}

/** The page is fine but has no prices; the message is the site's own. */
class NoPrices extends Error {}

function readPrices(doc: Document) {
  // One market, so the three prices belong together: the one selling the crops
  // highest on our list.
  let best: { market: string; rows: Price[]; score: number } | undefined;
  for (const section of doc.querySelectorAll('main section')) {
    const rows: Price[] = [];
    for (const tr of section.querySelectorAll('tbody tr')) {
      const crop = clean(tr.querySelector('.crop'));
      if (!crop) continue; // another grade of the crop above
      const price = clean(tr.querySelector('.num strong'));
      const kind = clean(tr.querySelector('.kind'));
      const date = clean(tr.querySelector('.kind')?.nextElementSibling);
      if (NUMBER.test(price) && date) rows.push({ crop, kind, price, date });
    }
    const points = ({ crop }: Price) => (CROPS.includes(crop) ? 2 * CROPS.length - CROPS.indexOf(crop) : 1);
    rows.sort((a, b) => points(b) - points(a)).splice(3);
    const score = rows.reduce((sum, row) => sum + points(row), 0);
    const market = clean(section.querySelector('h2'));
    if (market && score > (best?.score ?? 0)) best = { market, rows, score };
  }
  if (best) return best;
  const only = clean(doc.querySelector('main > p:only-child'));
  if (only.startsWith('गेल्या')) throw new NoPrices(latin(only));
  throw new Error('no prices');
}

function readWeather(doc: Document, { slug, hq }: District) {
  const row = doc.querySelector(`.list a[href="${hq ?? slug}/"]`);
  const temps = ownText(row?.querySelector('.temps') ?? null);
  const taluka = ownText(row?.querySelector('.name') ?? null);
  if (!taluka || !TEMPS.test(temps)) throw new Error('no forecast');
  const alerts = doc.querySelector('.alerts');
  return {
    temps,
    taluka,
    icon: clean(row!.querySelector('.h-icon')),
    alerts: clean(alerts),
    warn: !!alerts && !alerts.classList.contains('none'),
    updated: clean([...doc.querySelectorAll('footer p')].find((p) => clean(p).startsWith('अंदाज घेतला'))),
  };
}

/** Was this "… १८ डिसें २०२६, …" line written today, in India? */
function isToday(updated: string) {
  const [, day, year] = /(\d+) \S+ (\d{4})/.exec(latin(updated)) ?? [];
  const now = new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Kolkata', day: 'numeric', year: 'numeric', month: 'numeric' }).formatToParts();
  const part = (type: string) => now.find((p) => p.type === type)?.value;
  return Number(day) === Number(part('day')) && year === part('year');
}

const card = (feed: string) => document.querySelector<HTMLElement>(`[data-feed="${feed}"]`)!;

/** Fills one card, or leaves it with its link. `still` is false if another district was chosen meanwhile. */
async function show(feed: 'prices' | 'weather', district: District, still: () => boolean, fill: (doc: Document, set: (name: string, text: string) => void) => void) {
  const box = card(feed);
  const url = `${links[feed]}${district.slug}/`;
  const fallback = box.querySelector<HTMLElement>('[data-fallback]')!;
  const parts = box.querySelectorAll<HTMLElement>('[data-live], [data-note]');
  box.querySelector<HTMLAnchorElement>(':scope > a')!.href = url;
  box.querySelector('[data-place]')!.textContent = district.name;
  parts.forEach((part) => (part.hidden = true));
  fallback.hidden = false;
  fallback.textContent = daily.loading;
  try {
    const doc = await page(url);
    if (!still()) return;
    fill(doc, (name, text) => (box.querySelector(`[data-${name}]`)!.textContent = latin(text)));
    parts.forEach((part) => (part.hidden = false));
    fallback.hidden = true;
  } catch (error) {
    if (still()) fallback.textContent = error instanceof NoPrices ? error.message : daily.failed;
  }
}

export function startDaily() {
  const select = document.querySelector<HTMLSelectElement>('#district')!;
  const status = document.querySelector('[data-daily-status]')!;
  let turn = 0;

  const load = async () => {
    const district = districts.find(({ slug }) => slug === select.value)!;
    const mine = ++turn;
    const still = () => mine === turn;
    await Promise.all([
      show('prices', district, still, (doc, set) => {
        const { market, rows } = readPrices(doc);
        set('market', market);
        set('updated', `${clean(doc.querySelector('.updated'))}.`);
        card('prices').querySelector('[data-rows]')!.replaceChildren(
          ...rows.map(({ crop, kind, price, date }) => {
            const tr = document.createElement('tr');
            const th = document.createElement('th');
            th.scope = 'row';
            const small = document.createElement('small');
            small.textContent = latin([kind, date].filter(Boolean).join(', '));
            th.append(crop, small);
            const td = document.createElement('td');
            td.textContent = `₹${latin(price)}`;
            tr.append(th, td);
            return tr;
          }),
        );
      }),
      show('weather', district, still, (doc, set) => {
        const { temps, taluka, icon, alerts, warn, updated } = readWeather(doc, district);
        set('temps', temps);
        set('today', isToday(updated) ? daily.weather.today : '');
        set('taluka', taluka);
        set('icon', icon);
        set('alerts', (warn ? '⚠ ' : '') + alerts);
        set('updated', `${updated}.`);
      }),
    ]);
    return still() ? district : undefined;
  };

  select.addEventListener('change', async () => {
    status.textContent = daily.loading;
    const district = await load();
    if (district) status.textContent = `${district.name}: ${daily.prices.title}, ${daily.weather.title}`;
  });
  // Keyboard users: bring the focused link's card up before the next one covers it.
  document.querySelector('#daily')!.addEventListener('focusin', (event) => {
    const link = event.target as HTMLElement;
    const box = link.closest<HTMLElement>('.daily-card');
    if (!box || !link.matches(':focus-visible')) return;
    const { position, top } = getComputedStyle(box);
    if (position !== 'sticky') return;
    box.style.position = 'static'; // to measure where it sits before sticking
    const start = box.getBoundingClientRect().top + scrollY;
    box.style.position = '';
    requestAnimationFrame(() => scrollTo({ top: start - parseFloat(top), behavior: 'instant' }));
  });
  // Nothing is fetched until the section is close.
  new IntersectionObserver(
    (entries, observer) => {
      // One call can carry several records, so the first may already be out of date.
      if (!entries.some((entry) => entry.isIntersecting)) return;
      observer.disconnect();
      load();
    },
    { rootMargin: '100% 0px' },
  ).observe(document.querySelector('#daily')!);
}
