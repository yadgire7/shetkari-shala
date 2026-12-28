// The बाजारभाव card reads the price site's HTML. This runs its reader on pages
// made by the price site's own builder, so changing one without the other fails.
// Needs Python with apps/mandi-prices/requirements.txt (PYTHON picks which one).
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { after, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { parseHTML } from 'linkedom';
import { NoPrices, readPrices } from '../src/scripts/readPrices.ts';

const site = mkdtempSync(join(tmpdir(), 'price-pages-'));
after(() => rmSync(site, { recursive: true }));
execFileSync(process.env.PYTHON ?? 'python3', [fileURLToPath(new URL('price_pages.py', import.meta.url)), site], { stdio: 'inherit' });

const read = (slug) => readPrices(parseHTML(readFileSync(join(site, slug, 'index.html'), 'utf8')).document);

test("today's prices: the best market, one row per crop, each with its own date", () => {
  assert.deepEqual(read('nashik'), {
    market: 'लासलगाव',
    rows: [
      { crop: 'सोयाबीन', kind: 'पिवळा · चांगली प्रत', price: '७,९००', date: '२४ नोव्हें' },
      { crop: 'कांदा', kind: 'उन्हाळी · चांगली प्रत', price: '४,२५०', date: '२५ नोव्हें' },
      { crop: 'टोमॅटो', kind: 'स्थानिक · चांगली प्रत', price: '१,०५०', date: '२५ नोव्हें' },
    ],
    updated: '२५ नोव्हें, दुपार १:००',
  });
});

test("only an older day's prices: shown with that day's date", () => {
  const { market, rows } = read('pune');
  assert.equal(market, 'पुणे (मोशी)');
  assert.deepEqual(rows.map(({ crop, price, date }) => [crop, price, date]), [['टोमॅटो', '१,१५०', '२४ नोव्हें']]);
});

test("no prices: the site's own message", () => {
  assert.throws(() => read('akola'), (error) => {
    assert.ok(error instanceof NoPrices);
    assert.equal(error.message, 'आज भाव आलेले नाहीत. बाजार समिती बंद असू शकते. कालचे भावही उपलब्ध नाहीत.');
    return true;
  });
});

test('a page we do not recognise is an error, not "no prices"', () => {
  const { document } = parseHTML('<!doctype html><main><section><h2>लासलगाव</h2></section></main>');
  assert.throws(() => readPrices(document), (error) => !(error instanceof NoPrices));
});
