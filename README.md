# StartupFast Launch Monitor with n8n, Slack and Google Sheets

This repository contains an importable **n8n workflow** and a matching **GitHub Action** that run the [StartupFast Scraper](https://apify.com/benthepythondev/startupfast-startups-scraper) Apify Actor for one or more StartupFast category slugs, compare each startup project with the previous run, and send new projects plus upvote, comment, tagline, website and category changes to Slack with optional Google Sheets rows. It is built for founders watching competitor launches, VCs and scouts following new products, agencies building prospect lists and market researchers tracking categories such as AI, SaaS or developer tools.

The workflow needs one Apify API token and n8n workflow static data. It needs no StartupFast account, StartupFast login, database, LLM key or separate scraping code. The Actor reads public StartupFast category pages.

## What is in this repository

- `workflows/startupfast-launch-monitor.json`: importable n8n workflow with sticky notes, a Set node for every watch setting, one Actor request for all categories, snapshot diffing, a Slack digest and Google Sheets append.
- `action.yml` and `scripts/run_startupfast_watch.py`: composite GitHub Action and standard-library Python CLI that run the same Actor, keep changes in a JSON state file, and write a JSON array of changed projects plus a plain-text digest.
- `examples/real-run.json`: three real project rows returned by the live Actor run on 18 December 2026 (run `2cKNKyaDXvjQyxZYE`) for the input `{"categorySlugs": ["ai"], "sort": "recent", "maxResultsPerCategory": 3, "maxPagesPerCategory": 1}`.
- `examples/input-real-run.json`: the input used for that live run.
- `data/actor.json`: snapshot of the public Apify Store metadata and current pricing events.
- `tests/`: offline tests for the workflow JSON, the Code node logic, the runner CLI, the committed real run and the published bundle.
- `docs/listing-research.md` and `docs/launch-plan.md`: listing research and launch notes.

## Quick start in n8n

1. Create an n8n **HTTP Request** credential of type **Header Auth**. Set the header name to `Authorization` and the value to `Bearer YOUR_APIFY_TOKEN` (the full header looks like `Authorization: Bearer YOUR_APIFY_TOKEN`). Never put a token in the workflow JSON.
2. In n8n, create a new workflow, choose **Import from File** and select `workflows/startupfast-launch-monitor.json`.
3. Open **Set watch settings** and edit `categories`, `sort`, `maxResultsPerCategory`, `maxPagesPerCategory` and `slackWebhookUrl`. The defaults watch `ai, saas` by recent launches, request up to 20 projects per category, cap source pages at 2 and leave a placeholder Slack webhook.
4. Select your Header Auth credential on **Run StartupFast Scraper**.
5. Replace the Google Sheet ID on **Append to Google Sheets** or disable that node if you only need the Slack digest.
6. Click **Execute workflow** once to seed the snapshot, then activate **Daily schedule**.

If no projects are returned, or every returned project matches the snapshot, the Code node returns no items and the Slack and Google Sheets nodes are skipped.

## Watch settings

| Setting | Default | What it does |
|---|---|---|
| `categories` | `ai, saas` | Comma or newline separated StartupFast category slugs such as `ai`, `saas`, `marketing-tools`, `developer-tools`, `ecommerce`, `finance-tech`, `productivity` or `open-source`. Duplicates are removed and slugs are normalized; at most 25 slugs per run. |
| `sort` | `recent` | Category sort order passed to the Actor: `recent`, `upvotes` or `alphabetical`. |
| `maxResultsPerCategory` | `20` | Maximum projects requested per category from 1 to 500. |
| `maxPagesPerCategory` | `2` | Maximum source pages fetched per category from 1 to 50. StartupFast currently returns 10 cards per page. |
| `slackWebhookUrl` | placeholder | Slack incoming webhook used by **Send Slack digest**. |

The workflow sends all category slugs to the Actor in one request as `{"categorySlugs": [...], "sort": "...", "maxResultsPerCategory": N, "maxPagesPerCategory": M}`. StartupFast projects that appear under several requested categories are merged by the Actor into one row with every matched category, so one run produces one row per project.

## Output fields

Each new or changed project becomes one row. The Slack digest shows the name, change type, categories, upvotes, comments, a trimmed tagline, the product website and the StartupFast listing URL.

| Field | Example |
|---|---|
| `change_type` | `new` or `updated` |
| `changed_fields` | `["upvotes", "comments"]` for an updated project, `[]` for a new project |
| `previous` | Previous values for the changed fields, for example `{"upvotes": 12, "comments": 4}` |
| `upvotes_delta` | `5` when upvotes grew by five |
| `comments_delta` | `2` when the comment count grew by two |
| `slug` | `flatinbox` |
| `name` | `FlatInbox` |
| `tagline` | `FlatInbox is free business email on your own domain...` |
| `project_url` | `https://www.startupfa.st/projects/flatinbox` |
| `website_url` | `https://flatinbox.com` |
| `logo_url` | StartupFast-hosted logo URL |
| `categories` | `["SaaS", "Productivity", "Artificial Intelligence"]` |
| `category_slugs` | `["saas", "productivity", "ai"]` |
| `upvotes` | `0` or `null` when the card has no vote count |
| `comments` | `1` |
| `rank` | `1` |
| `source_rank` | `1` within the first page the project appeared on |
| `matched_categories` | `["ai"]` for the requested categories that returned the project |
| `category_ranks` | `{"ai": 1}` |
| `source_url` | Category page URL fetched for the run |
| `scraped_at` | Actor run timestamp |
| `first_seen` | Timestamp when the snapshot first saw this project |
| `last_seen` | Timestamp of the latest run that returned this project |

## How change detection works

The snapshot is keyed by StartupFast project slug. The first run marks every returned project as `new`. Later runs mark a project `updated` when its `name`, `tagline`, `website_url`, `categories`, `category_slugs`, `upvotes` or `comments` differ from the stored values, and record the previous values plus `upvotes_delta` and `comments_delta`. New projects come first ordered by rank, then updated projects, both sorted by rank and engagement.

Rankings (`rank`, `source_rank` and `category_ranks`) are not compared because they move whenever other launches appear. Projects that disappear from a result page are not reported as removed, because page caps and sorting can move a project out of the returned rows without the project changing. In n8n the snapshot lives in workflow static data. In the GitHub Action it lives in a JSON state file. State entries not seen for 90 days are pruned. Change detection runs after the Actor returns rows, so a scheduled run still pays Actor per-result charges for every row the Actor saves, including rows the workflow already saw.

## GitHub Action

The same repository ships a composite GitHub Action for scheduled or CI runs without n8n:

```yaml
name: StartupFast launch monitor

on:
  schedule:
    - cron: "0 8 * * *"
  workflow_dispatch:

jobs:
  startupfast:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: benthepythondev00/startupfast-startups-scraper-n8n-workflow@v1.0.0
        with:
          apify_token: ${{ secrets.APIFY_TOKEN }}
          categories: "ai, saas"
          sort: "recent"
          max_results: "20"
          max_pages: "2"
          state_file: startupfast-launches-state.json
          output_path: startupfast-launches.json
```

The Action writes the JSON array to `output_path` and exposes five outputs: `count`, `new_count`, `updated_count`, `digest` and `output_path`. Commit the state file or cache it between workflow runs so later runs compare against the previous snapshot.

Run the same runner locally with Python 3.9 or newer:

```bash
APIFY_TOKEN=your_token python3 scripts/run_startupfast_watch.py \
  --categories "ai, saas" \
  --max-results 20 \
  --max-pages 2 \
  --state-file startupfast-launches-state.json \
  --output startupfast-launches.json
```

Add `--dry-run` to print the Actor input, the worst-case project upper bound and the estimated maximum cost without making a request.

## Cost and data source

The workflow and runner code are MIT licensed and free. Apify bills the Actor separately under pay-per-event pricing. On 18 December 2026 the Apify Store page listed the Actor from $0.80 per 1,000 results. The active pricing events on that date were $0.00005 per run start and $0.001 per saved project on the Free plan, $0.000045 and $0.0009 on Bronze, $0.0000425 and $0.00085 on Silver, and $0.00004 and $0.0008 on Gold. One workflow run for `categories = "ai, saas"` with `maxResultsPerCategory = 20` costs at most $0.00005 plus 40 result events, about $0.04005 on the Free plan. The committed live run for `categorySlugs = ["ai"]`, `maxResultsPerCategory = 3` saved three projects and cost $0.00005 plus $0.003, about $0.00305. Check the [Actor page](https://apify.com/benthepythondev/startupfast-startups-scraper) for current rates before your first paid run.

StartupFast is a public product launch directory. Its terms at [startupfa.st/legal/terms](https://www.startupfa.st/legal/terms) say StartupFast is an open source project licensed under the Startup Fast License, and list acceptable-use rules including not collecting user data without permission and not using the service for unauthorized commercial purposes. Its [robots.txt](https://www.startupfa.st/robots.txt) allows crawling of public pages and disallows `/admin/`, `/api/`, `/dashboard/`, `/_next/` and `/auth/`. The Actor reads only public, server-rendered category cards without signing in and exports the public card fields plus the product website link. It does not scrape project detail pages, founder identities, contact emails or private data. This repository links only to StartupFast documentation and Apify-native URLs. Confirm that your use of the exported project names and descriptions follows StartupFast's terms and the laws that apply to you.

## Compared with other n8n and GitHub options

| Option | What it offers | How this repository differs |
|---|---|---|
| [memo23/startupfast-scraper](https://apify.com/memo23/startupfast-scraper) | StartupFast Actor from $0.80 per 1,000 result rows with detail-page fields, optional contact-email enrichment and an in-Actor incremental mode. | Ships a scheduled n8n workflow, Slack digest, Google Sheets append and GitHub Action with a state file, over our $0.80 per 1,000 results card Actor. No email enrichment or detail-page crawl. |
| [getascraper/startupfast-scraper](https://apify.com/getascraper/startupfast-scraper) | StartupFast Actor from $0.66 per 1,000 records with tech stacks, platforms, pricing type and launch date. | Adds the missing workflow and Action around the cheaper card-level Actor; does not claim detail-page fields such as tech stack. |
| [blackfalcondata/startupfast-scraper](https://apify.com/blackfalcondata/startupfast-scraper) | StartupFast Actor from $0.90 per 1,000 results with query or URL inputs and in-Actor incremental mode. | Delivers the change digest to Slack and Google Sheets and runs from n8n or GitHub Actions without depending on an in-Actor state key. |
| [maximedupre/product-hunt-scraper](https://apify.com/maximedupre/product-hunt-scraper) | Product Hunt Actor from $3.40 per 1,000 products, 1,284 total users. | Watches StartupFast instead of Product Hunt at $0.80 per 1,000 results, with a ready n8n workflow and Action. |
| Plain Apify API or Task | Calls the Actor on a schedule and stores datasets. | Adds slug-level snapshot diffing, 90-day pruning, a Slack digest, Google Sheets rows and a reusable Action without writing glue code. |
| n8n template store | No template for `startupfast` existed on 18 December 2026 (`totalWorkflows: 0`). | This repository is the importable workflow file; n8n template submissions are currently skipped. |

## FAQ

### Does it need a StartupFast account or login?
No. The Actor reads public StartupFast category pages and the workflow needs only an Apify API token.

### Is there an n8n workflow for the StartupFast Scraper?
Yes. Import `workflows/startupfast-launch-monitor.json` with **Import from File**, attach a Header Auth credential, seed the snapshot and activate the schedule.

### How much does a run cost?
On the Free plan on 18 December 2026, a run costs $0.00005 to start plus $0.001 per saved project. Two categories at 20 results each cost at most about $0.04005. Check the Actor page for current rates and plan tiers.

### Can it monitor more than one category in one run?
Yes. Put up to 25 comma or newline separated slugs in `categories`. The Actor receives them in one request and merges duplicate projects across categories into one row.

### How does change detection avoid duplicate alerts?
The n8n Code node and the Python runner keep a snapshot keyed by StartupFast slug. A project seen on an earlier run is only reported when its tracked fields change; unchanged runs return no items and skip Slack and Google Sheets.

### Why are rank changes and removed projects not reported?
Rank and source position move whenever other launches appear, and result caps can shift a project out of the returned rows. Comparing rankings would create noisy updates, and removed projects would need a full directory crawl that costs more.

### Is a GitHub Action available without n8n?
Yes. Use `benthepythondev00/startupfast-startups-scraper-n8n-workflow@v1.0.0` with an `APIFY_TOKEN` secret, or run `scripts/run_startupfast_watch.py` directly with Python 3.9 or newer.

### What does the workflow do when an empty category returns no projects?
The Actor raises an error when no public projects are found for the supplied categories, so the HTTP Request node fails visibly. If a response contains the optional `{"status": "no_results"}` marker or an empty array, the Code node ignores it and returns no items instead of sending an empty digest.

## License

MIT. See `LICENSE`.
