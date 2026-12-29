# Battlefield 6 attachments and build maker

An unofficial fan site: every attachment's cost, gains and losses on every gun, and a build maker with shareable links.

**Credit:** the weapon data comes from [BF6 Weapon Analyzer](https://github.com/raymdl/BF6-Weapon-Analyzer) by raymdl and its contributors. This site is not connected to Electronic Arts or Battlefield Studios.

## Before you make it public

BF6 Weapon Analyzer had no license file when this was built (29 December 2026). Without one, nobody has given permission to republish its data, even with credit. Ask raymdl first. The analyzer's page lists their Discord name and Reddit account, and you can open an issue on its GitHub page.

## Put it online with GitHub Pages (free)

1. On GitHub, create a new **public** repository, for example `bf6-attachments`. Your GitHub username will be part of the address.
2. Choose **Settings > Pages**, and under **Source** pick **GitHub Actions**. Do this before uploading.
3. Unzip this package. On the repository's **Code** tab choose **uploading an existing file**, and drag in everything from inside the folder, including `.github`. Commit to the `main` branch.
   If `.github` is hidden on your computer, turn on hidden files first. The daily update lives there.
4. Open the **Actions** tab. When **Update and publish site** has a green tick, the site is at `https://YOUR-NAME.github.io/bf6-attachments/`.

If the first run failed because step 2 came later, open it in **Actions** and choose **Re-run all jobs**.

## How the daily update works

Every day at 09:17 UTC (GitHub can start late) the site downloads the analyzer's latest data, works out the gains and losses again, checks the result and publishes it. To run it now: **Actions > Update and publish site > Run workflow**.

The numbers follow the analyzer, so after a game patch they change once that project has updated.

If the new data looks broken, for example guns are missing, a whole kind of effect has vanished or costs make no sense, the update is refused. The site keeps the last good version and the run shows as failed, which GitHub normally emails you about. If the change turns out to be real, run the workflow by hand with **Accept a large change** ticked. If the run says the source data "changed shape", `updater/build.py` needs adapting.

## Other hosts

You can drop the `site` folder on any static host, such as Netlify or Cloudflare Pages, but the daily update runs only on GitHub.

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
