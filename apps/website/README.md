# Landing page

The शेतकरी शाळा landing page, www.shetkarishala.com. One scroll follows a season
from seed to harvest: a static [Astro](https://astro.build) page with scroll-driven
clips (GSAP and Lenis on desktop only).

```bash
cd apps/website
npm ci
npm run dev       # work on it, at http://localhost:4321
npm run build     # check types and build into dist/
npm run preview   # see the built page
npm test          # check the price card can read the price pages (needs Python with PyYAML)
```

Merging a change does not publish it. Run the "Website" workflow from the Actions
tab, or:

```bash
gh workflow run website.yml
```

## Where things are

| To change | Edit |
| --- | --- |
| Any word or link | `src/content.ts` |
| One scene | `src/components/Act*.astro`, and its section in `src/styles/global.css` |
| How it moves on desktop | `src/scripts/scrubbed.ts` |
| How it moves on phones, and the reduced-motion page | `src/scripts/story.ts` |
| Live prices and weather | `src/scripts/daily.ts`, `src/scripts/readPrices.ts` |

Keep to the numbers and links the channel supplied: no invented figures,
testimonials or quotes.

## Live prices and weather

The cards in Act 5 read the district pages of bajarbhav.shetkarishala.com and
havaman.shetkarishala.com in the visitor's browser. **If you change the markup of
those pages, check `src/scripts/readPrices.ts` (prices) and `readWeather` in
`src/scripts/daily.ts`.** `npm test` runs the price reader on pages from the real
builder; the weather reader has no such test. When a page can't be read, the card
shows no figures and keeps its link.

## Clips and pictures

The files in `public/media` and `public/topics` are made from full-size masters in
`media-src/`, which is too large for git. Keep your own copy of that folder; the
originals are also in the Higgsfield library. With the masters in place:

```bash
bash scripts/encode-media.sh     # clips (needs ffmpeg with x264 and SVT-AV1)
node scripts/make-images.mjs     # posters, covers, logo and icons
bash scripts/make-og.sh          # the picture shown when the page is shared
```

Their names don't change, so visitors may see an old clip for up to a day.
