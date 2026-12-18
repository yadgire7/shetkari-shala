# Shetkari Shala

Everything behind the [शेतकरी शाळा](https://www.youtube.com/@shetkarishalaMH)
YouTube channel, in one repository.

| App | What it does | Site |
| --- | --- | --- |
| [`apps/mandi-prices`](apps/mandi-prices/README.md) | Daily mandi prices as Marathi pages and a WhatsApp post | bajarbhav.shetkarishala.com |
| [`apps/havaman`](apps/havaman/README.md) | Weather for every Maharashtra taluka, and the alerts used in the price post | havaman.shetkarishala.com |

**Status: not live yet.** The two sites, the schedules and the emails still run
from the old repositories, `yadgire7/mandi-prices` and `yadgire7/havaman`. Until
the steps below are done, make urgent fixes there and copy them here. The app
READMEs were imported as they were, so their setup steps and `-R yadgire7/...`
commands describe the old repositories.

## Working on an app

Each app has its own settings, tests, `requirements.txt` and `.venv`. Run its
commands from its own folder:

```bash
cd apps/havaman
python3 -m venv .venv && ./.venv/bin/pip install --require-hashes -r requirements.txt
./.venv/bin/python -m unittest discover -s tests
```

Workflows live in `.github/workflows/` at the root, because GitHub only reads
them there. To add an app, create `apps/<name>/`, add it to the list in
`tests.yml` and, if it uses pip, to `dependabot.yml`.

## Going live

Scheduled runs are skipped until the repository variable `SCHEDULES_ON` is
`true`, so pushing this repository cannot send a second set of emails. Runs
started by hand are not skipped.

1. ~~Create the GitHub repository and push `main`.~~ Done 18 Dec 2026.
2. Set up hosting. GitHub Pages serves one site per repository and this one has
   two, so `prices.yml` and `weather.yml` build the pages and keep them as an
   artifact but do not publish them. Add a publish step to each, and test on
   temporary addresses.
3. Add the seven secrets listed in `apps/mandi-prices/.env.example` and the
   `SHADOW` variable.
4. Copy the latest `state` branch from the old `mandi-prices` repository.
   Without it, the first run treats every price as new.
5. Turn off the "Mandi prices" and "Weather" workflows in the old repositories,
   set `SCHEDULES_ON` to `true`, then switch the DNS records.
6. On the Mac, copy `.env` into `apps/mandi-prices/` and run
   `scripts/fetcher.sh install` there. It replaces the old schedule.
7. Update the old repository names in the app READMEs,
   `apps/mandi-prices/scripts/check_setup.sh` and
   `apps/mandi-prices/mandi/mirror.py`, then archive the old repositories.
