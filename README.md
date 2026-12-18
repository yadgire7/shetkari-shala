# Shetkari Shala

Everything behind the [शेतकरी शाळा](https://www.youtube.com/@shetkarishalaMH)
YouTube channel, in one repository.

| App | What it does | Site |
| --- | --- | --- |
| [`apps/mandi-prices`](apps/mandi-prices/README.md) | Daily mandi prices as Marathi pages and a WhatsApp post | bajarbhav.shetkarishala.com |
| [`apps/havaman`](apps/havaman/README.md) | Weather for every Maharashtra taluka, and the alerts used in the price post | havaman.shetkarishala.com |
| [`apps/website`](apps/website/README.md) | The channel's landing page: one scroll from seed to harvest | www.shetkarishala.com |

**Status: live since 18 Dec 2026.** All three sites are published from this
repository. A few leftovers of the move from the old repositories,
`yadgire7/mandi-prices` and `yadgire7/havaman`, are listed under "Finishing the
move". The app READMEs were imported as they were, so their setup steps and
`-R yadgire7/...` commands still describe the old repositories.

## Working on an app

The landing page uses Node; see [its README](apps/website/README.md). Each of
the other two has its own settings, tests, `requirements.txt` and `.venv`. Run
its commands from its own folder:

```bash
cd apps/havaman
python3 -m venv .venv && ./.venv/bin/pip install --require-hashes -r requirements.txt
./.venv/bin/python -m unittest discover -s tests
```

Workflows live in `.github/workflows/` at the root, because GitHub only reads
them there. To add an app, create `apps/<name>/` and add it to `tests.yml` and
`dependabot.yml`.

## Hosting

The sites are published to Cloudflare Pages, because GitHub Pages serves only
one site per repository. The `publish` job in each workflow uploads the built
pages with the pinned tool in `hosting/`, and is skipped until Cloudflare is
connected. `hosting/` also holds the not-found page (without it, Cloudflare
answers every wrong address with the home page) and the rule that keeps the
temporary addresses out of search results. The landing page brings its own
copies of those two.

| Site | Cloudflare project | Temporary address |
| --- | --- | --- |
| Prices | `shetkari-bajarbhav` | shetkari-bajarbhav.pages.dev |
| Weather | `shetkari-havaman` | shetkari-havaman.pages.dev |
| Landing page | `shetkari-website` | shetkari-website.pages.dev |

To connect it, in this order:

1. In the Cloudflare dashboard create an API token with one permission:
   Account, Cloudflare Pages, Edit. Save it as the repository secret
   `CLOUDFLARE_API_TOKEN`.
2. Save the Cloudflare account ID as the repository variable
   `CLOUDFLARE_ACCOUNT_ID`. This switches the publish jobs on.
3. Run the "Cloudflare setup" workflow once for each project. If a temporary
   address is taken, Cloudflare adds a suffix to it.

To move a domain, once its temporary address looks right: first add the domain
to the project (Custom domains), then point its CNAME in GoDaddy at the
temporary address. The other way round, the site fails with error 522. The
main domain and its DNS stay at GoDaddy.

The landing page lives at `www`, because Cloudflare accepts the bare
`shetkarishala.com` only if it also runs the domain's DNS. GoDaddy forwards the
bare domain to `www` (permanent, 301). Merging a change to the page does not
publish it: run the "Website" workflow.

## Finishing the move

Scheduled runs happen only while the repository variable `SCHEDULES_ON` is
`true`. It has been since 18 Dec 2026. Still to do:

1. Turn off the "Weather" workflow in the old `havaman` repository. It still runs
   every 4 hours. ("Mandi prices" in the old repository is already off.)
2. On the Mac, copy `.env` into `apps/mandi-prices/` and run
   `scripts/fetcher.sh install` there. Until then the Mac keeps sending its prices
   to the old repository, so this one has no backup if the cloud fetch fails.
3. Update the old repository names in the app READMEs,
   `apps/mandi-prices/scripts/check_setup.sh` and
   `apps/mandi-prices/mandi/mirror.py`, then archive the old repositories.
