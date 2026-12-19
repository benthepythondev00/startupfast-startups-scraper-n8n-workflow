# Listing research: StartupFast Launch Monitor with n8n, Slack and Google Sheets (github)

Date: 2026-12-18
Store: github

## Search terms

- `startupfast n8n`: rank before: not found of 0 (GitHub repository search 2026-12-18; n8n template search `startupfast` returned `totalWorkflows: 0`)
- `startupfast workflow`: rank before: not found of 0 (GitHub repository search 2026-12-18; only three unrelated startupfast repositories exist and none ships a workflow)
- `startup directory n8n`: rank before: not found of 1 (GitHub repository search 2026-12-18; the only result is `azn8/n8n-nodes-azn8`, 0 stars, a community node for a different directory; n8n template search returned `totalWorkflows: 21`)
- `startup scraper n8n`: rank before: not found of 7 (GitHub repository search 2026-12-18; n8n template search returned `totalWorkflows: 1`)
- `startupfast` in Apify Store: our Actor `benthepythondev/startupfast-startups-scraper` rank before: #3 of 5 (Apify Store API search 2026-12-18); `startup directory scraper`: not found of 100, `startup scraper`: not found of 100, `startup leads`: not found of 100, `product launch scraper`: not found of 100
- `startupfast-startups-scraper-n8n-workflow`: target repository `benthepythondev00/startupfast-startups-scraper-n8n-workflow` was free on 2026-12-18 (`gh api repos/benthepythondev00/startupfast-startups-scraper-n8n-workflow` answered 404)

## Rivals

- [memo23/startupfast-scraper](https://apify.com/memo23/startupfast-scraper): "StartupFa.st Scraper ($1/1K) - Launches, Websites & Emails"; Store page from $0.80 per 1,000 result rows (Free plan $0.001 per result plus $0.005 start, optional contact-email $0.05 and additional-data $0.001); 24 total users, 0 monthly users, no ratings; leads with 37 categories, detail-page fields, `incrementalMode` and `stateKey` inside the Actor, optional contact-email enrichment and MCP use, but ships no n8n workflow, GitHub Action, Slack digest or Google Sheets rows.
- [getascraper/startupfast-scraper](https://apify.com/getascraper/startupfast-scraper): "Startup Fast Scraper: Launches, Websites, Tech Stacks & Pricing"; Store page from $0.66 per 1,000 startup records (Free plan $0.00088 per row plus $0.00005 start); 3 total users, 2 monthly users, 4.0 from 2 ratings; leads with 37 categories, tech stacks, platforms, pricing type, launch date and social links, but ships no workflow, Action or change tracking.
- [iskander/startupfast-scraper](https://apify.com/iskander/startupfast-scraper): "Startupfast Scraper"; Store page from $1.00 per 1,000 results (Free plan $0.001 per result plus $0.00005 start and $0.008 per detail); 3 total users, 2 monthly users, no ratings; the README is minimal and documents no input examples, workflow or monitoring path.
- [blackfalcondata/startupfast-scraper](https://apify.com/blackfalcondata/startupfast-scraper): "Startupfast Startup Directory Scraper [Just $0.9]"; Store page from $0.90 per 1,000 results (Free plan $0.0009 per row plus $0.000045 start); 1 total user, 0 monthly users, no ratings, 0.0% runs succeeded; leads with query or `startUrls`, tech stack, platforms, pricing type, launch date and an in-Actor incremental mode, but ships no n8n workflow, GitHub Action or delivery templates.
- [maximedupre/product-hunt-scraper](https://apify.com/maximedupre/product-hunt-scraper): "Collect Product Hunt products, launches, and maker profiles from leaderboards, categories, topics, collections, keyword searches, and URLs"; Store page from $3.40 per 1,000 products ($0.005 start plus $0.0034 per scraped product on Free); 1,284 total users, 183 monthly users, 4.33 from 5 ratings; the category leader by users. Reviewers report "Memory issues but its pretty good" (4 stars) and "Great scraper, but it does not scrape links to videos." (3 stars). It covers Product Hunt, not StartupFast.
- [michael.g/y-combinator-scraper](https://apify.com/michael.g/y-combinator-scraper): "Extract startup leads, founder emails, LinkedIn profiles, hiring data, and more from YC companies and founders."; Store page from $10.00 per 1,000 results ($0.15 per dataset item); 1,699 total users, 19 monthly users, 5.00 from 34 ratings; the review leader by count. One 5-star reviewer notes that `selecting the "Scrape All Companies" actually scrapes all of YC's directory, not just what you set in the input run field`. It covers Y Combinator, not StartupFast.

## Applied

- Title: `StartupFast Launch Monitor: n8n Workflow and GitHub Action`
- Repository: `benthepythondev00/startupfast-startups-scraper-n8n-workflow` with tag `v1.0.0` so the GitHub Action is usable as `uses: benthepythondev00/startupfast-startups-scraper-n8n-workflow@v1.0.0`
- Headline: Importable n8n workflow and GitHub Action that run the StartupFast Scraper Apify Actor for up to 25 StartupFast category slugs in one run, detect new projects and upvote, comment, tagline, website, name or category changes across runs, and send a digest to Slack with optional Google Sheets rows.
- Description: Leads with the concrete output (slug, name, tagline, project_url, website_url, logo_url, categories, category_slugs, upvotes, comments, rank, source_rank, matched_categories, category_ranks, source_url, scraped_at, change_type, changed_fields, previous, upvotes_delta, comments_delta, first_seen, last_seen), both delivery paths (n8n and GitHub Action), one Actor run for all categories, slug-level dedupe and 90-day state pruning plus dated Apify cost facts. The FAQ answers cost, credentials, multiple categories, removed or re-ranked projects, empty runs and GitHub Actions.
- Why: none of the four StartupFast Actors on the Store ships an importable n8n workflow or GitHub Action. `memo23/startupfast-scraper` has in-Actor incremental mode and `blackfalcondata/startupfast-scraper` has one too, but neither packages a scheduled workflow, Slack digest, Google Sheets rows or an Action release; the other two ship only the Actor. The two category leaders by users, `maximedupre/product-hunt-scraper` and `michael.g/y-combinator-scraper`, cover different directories at $10 to $3.40 per 1,000 rows. This repository wraps our StartupFast Actor at $0.80 per 1,000 results with launch monitoring, delta reporting and two delivery paths in one MIT bundle.

## Feature baseline

- StartupFast project rows with name, tagline, website, categories, upvotes, comments and listing URL: baseline (4 of 6 rivals: the four StartupFast Actors); ours: yes, tested by `test_committed_real_run_and_snapshot` and `test_runner_build_and_parse`
- No StartupFast login or account needed: baseline (4 of 6 rivals: all four StartupFast Actors read public pages without a login); ours: yes, tested by `test_docs_and_metadata` and the live run in `examples/real-run.json`
- Category slug input: baseline (4 of 6 rivals: the four StartupFast Actors accept category slugs); ours: yes, tested by `test_build_node_reads_settings` and `test_runner_build_and_parse`
- JSON dataset output: baseline (6 of 6 rivals: every Actor page states dataset export); ours: yes, tested by `test_cli_against_mock_apify_endpoint` and `test_runner_build_and_parse`
- Base price at or below $1.00 per 1,000 results: baseline (3 of 6 rivals: memo23, getascraper and blackfalcondata); ours: yes, from $0.80 per 1,000 results on paid plans and $0.001 per result on Free, tested by `test_committed_real_run_and_snapshot`
- One Actor run for multiple categories with duplicate projects merged: differentiator (0 of 6 rivals ship a workflow; our Actor merges duplicates across requested categories); ours: yes, tested by `test_http_node_maps_inputs_to_actor` and `test_runner_build_and_parse`
- New project detection and upvote, comment, tagline, website, name and category change detection across runs: differentiator (0 of 6 rivals ship cross-run workflow diffs; memo23 and blackfalcondata keep incremental state inside their Actors only); ours: yes, tested by `test_code_node_harness` and `test_runner_detect_changes_and_digest`
- 90-day state pruning keyed by StartupFast slug: differentiator (0 of 6 rivals); ours: yes, tested by `test_code_node_harness` and `test_runner_detect_changes_and_digest`
- Slack digest plus Google Sheets rows: differentiator (0 of 6 rivals); ours: yes, configured in the workflow JSON and digest format tested by `test_code_node_harness` and `test_runner_detect_changes_and_digest`
- GitHub Action with persisted JSON state file and v1.0.0 release: differentiator (0 of 6 rivals); ours: yes, tested by `test_docs_and_metadata` and `test_cli_against_mock_apify_endpoint`
- Tech stack, platforms, pricing type and launch date from detail pages: differentiator (getascraper, blackfalcondata, memo23); ours: missing (card fields only; no detail-page crawl)
- Contact email enrichment: differentiator (memo23); ours: missing (website URL only; no email enrichment)

## AI search (GEO/AEO)

- "Is there an n8n workflow for the StartupFast Scraper?": answered by the README title, intro and `workflows/startupfast-launch-monitor.json`
- "How do I monitor new StartupFast launches in n8n?": answered by the README "Quick start in n8n" steps and the workflow sticky note "Start here"
- "How much does the StartupFast Scraper cost per run?": answered by the README "Cost and data source" section with dated Free plan event prices and the Actor page link
- "Can I run StartupFast launch monitoring from GitHub Actions without n8n?": answered by the README "GitHub Action" section, `action.yml` and the FAQ
- "Does the StartupFast Scraper need a StartupFast account or login?": answered by the README intro and the FAQ
- "How does the workflow avoid duplicate launch alerts?": answered by the README "How change detection works" section and the FAQ

## Rank after live

(day 7 and day 30 reads are appended here by the engine)
