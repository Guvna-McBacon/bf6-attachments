# Battlefield 6 attachments and build maker

An unofficial fan site: every attachments cost, gains and losses on every gun, and a build maker with shareable links.

**Credit:** the weapon data comes from [BF6 Weapon Analyzer](https://github.com/raymdl/BF6-Weapon-Analyzer) by raymdl and its contributors. This site is not connected to Electronic Arts or Battlefield Studios.

## How the daily update works

Every day at 09:17 UTC the site downloads the analyzer's latest data, works out the gains and losses again, checks the result and publishes it.

The numbers follow the analyzer, so after a game patch they change once that project has updated.

If the new data looks broken, for example guns are missing, a whole kind of effect has vanished or costs make no sense, the update is refused. The site keeps the last good version and the run shows as failed, which GitHub emails a notification. If the change turns out to be real, run the workflow by hand with **Accept a large change** ticked. If the run says the source data "changed shape", `updater/build.py` needs adapting.

## Other hosts

The `site` folder can be dropped on any static host, such as Netlify or Cloudflare Pages, but the daily update runs only on GitHub.

## What is in here

| Path | What it is |
|---|---|
| `site/` | The website. No build step, no tracking, nothing loaded from other sites. |
| `site/data/` | The current weapon data. Written by the updater, so don't edit it by hand. |
| `updater/update.py` | Downloads, checks and saves the data. |
| `updater/build.py` | Works out what each attachment changes. |
| `updater/test_update.py` | Tests for the safety checks: `python -m unittest discover updater` |
| `.github/workflows/site.yml` | The daily schedule and publishing. |

To try it on your own computer, run `python -m http.server -d site` in this folder and open http://localhost:8000. Opening `index.html` directly does not work.

The Barlow fonts are under the SIL Open Font License, in `site/fonts/OFL.txt`.
