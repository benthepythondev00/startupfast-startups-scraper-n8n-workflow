#!/usr/bin/env python3
"""Run the StartupFast Scraper Apify Actor and save new or changed startup projects.

Standard library only. Used by the GitHub Action and usable as a CLI.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

DEFAULT_ENDPOINT = (
    "https://api.apify.com/v2/acts/"
    "benthepythondev~startupfast-startups-scraper/run-sync-get-dataset-items"
)
ACTOR_URL = "https://apify.com/benthepythondev/startupfast-startups-scraper"
DEFAULT_CATEGORIES = "ai, saas"
DEFAULT_SORT = "recent"
DEFAULT_MAX_RESULTS = 20
DEFAULT_MAX_PAGES = 2
MAX_CATEGORIES = 25
MAX_RESULTS_PER_CATEGORY = 500
MAX_PAGES_PER_CATEGORY = 50
STATE_MAX_AGE_DAYS = 90
START_PRICE_USD = 0.00005
RESULT_PRICE_USD = 0.001
SORT_OPTIONS = ("recent", "upvotes", "alphabetical")
CHANGE_FIELDS = (
    "name",
    "tagline",
    "website_url",
    "categories",
    "category_slugs",
    "upvotes",
    "comments",
)


def env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise SystemExit(f"{name} must be an integer, got {raw!r}") from exc


def clean(value: object) -> str:
    if value is None:
        return ""
    return str(value).strip()


def to_int_or_none(value: object) -> int | None:
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return int(number)


def as_list(value: object) -> list[str]:
    if not isinstance(value, (list, tuple)):
        return []
    return [item for item in (clean(entry) for entry in value) if item]


def normalize_slug(value: object) -> str:
    slug = re.sub(r"[^a-z0-9-]+", "-", clean(value).lower()).strip("-")
    return slug


def parse_categories(value: object) -> list[str]:
    if isinstance(value, str):
        parts = value.replace("\n", ",").split(",")
    elif isinstance(value, (list, tuple)):
        parts = list(value)
    else:
        raise ValueError("categories must be a comma-separated string or a list")
    categories: list[str] = []
    seen: set[str] = set()
    for part in parts:
        if not clean(part):
            continue
        if len(clean(part)) > 120:
            raise ValueError("each category slug must be 120 characters or fewer")
        slug = normalize_slug(part)
        if not slug or slug in seen:
            continue
        seen.add(slug)
        categories.append(slug)
    if not categories:
        raise ValueError("at least one StartupFast category slug is required")
    if len(categories) > MAX_CATEGORIES:
        raise ValueError(f"at most {MAX_CATEGORIES} StartupFast category slugs per run")
    return categories


def parse_sort(value: object) -> str:
    sort = clean(value).lower() or DEFAULT_SORT
    if sort not in SORT_OPTIONS:
        raise ValueError("sort must be recent, upvotes or alphabetical")
    return sort


def build_input(
    *,
    categories: object = DEFAULT_CATEGORIES,
    sort: object = DEFAULT_SORT,
    max_results: object = DEFAULT_MAX_RESULTS,
    max_pages: object = DEFAULT_MAX_PAGES,
) -> dict:
    category_list = parse_categories(categories)
    sort_value = parse_sort(sort)
    if isinstance(max_results, bool):
        raise ValueError("max_results must be an integer between 1 and 500")
    try:
        results = int(max_results)
    except (TypeError, ValueError) as exc:
        raise ValueError("max_results must be an integer between 1 and 500") from exc
    if not 1 <= results <= MAX_RESULTS_PER_CATEGORY:
        raise ValueError("max_results must be between 1 and 500")
    if isinstance(max_pages, bool):
        raise ValueError("max_pages must be an integer between 1 and 50")
    try:
        pages = int(max_pages)
    except (TypeError, ValueError) as exc:
        raise ValueError("max_pages must be an integer between 1 and 50") from exc
    if not 1 <= pages <= MAX_PAGES_PER_CATEGORY:
        raise ValueError("max_pages must be between 1 and 50")
    upper_bound = len(category_list) * results
    return {
        "categories": category_list,
        "sort": sort_value,
        "maxResultsPerCategory": results,
        "maxPagesPerCategory": pages,
        "actor_input": {
            "categorySlugs": category_list,
            "sort": sort_value,
            "maxResultsPerCategory": results,
            "maxPagesPerCategory": pages,
        },
        "max_results_upper_bound": upper_bound,
        "estimated_max_cost_usd": round(START_PRICE_USD + RESULT_PRICE_USD * upper_bound, 6),
    }


def normalize_project(row: dict, category: str = "") -> dict:
    return {
        "slug": normalize_slug(row.get("slug") or row.get("id")),
        "name": clean(row.get("name")),
        "tagline": clean(row.get("tagline")),
        "project_url": clean(row.get("project_url")),
        "website_url": clean(row.get("website_url")),
        "logo_url": clean(row.get("logo_url")),
        "categories": as_list(row.get("categories")),
        "category_slugs": as_list(row.get("category_slugs")),
        "upvotes": to_int_or_none(row.get("upvotes")),
        "comments": to_int_or_none(row.get("comments")),
        "source_rank": to_int_or_none(row.get("source_rank")),
        "matched_categories": as_list(row.get("matched_categories"))
        or ([category] if category else []),
        "category_ranks": row.get("category_ranks") if isinstance(row.get("category_ranks"), dict) else {},
        "rank": to_int_or_none(row.get("rank")),
        "source_url": clean(row.get("source_url")),
        "scraped_at": clean(row.get("scraped_at")),
        "source": clean(row.get("source")) or "StartupFast",
    }


def parse_projects(response: object, category: str = "") -> list[dict]:
    """Accept the dataset JSON array, a single item, or a wrapped data object."""
    rows: object = response
    if isinstance(response, dict) and isinstance(response.get("data"), list):
        rows = response["data"]
    if isinstance(response, dict) and isinstance(response.get("items"), list):
        rows = response["items"]
    if isinstance(rows, dict):
        rows = [rows]
    if not isinstance(rows, list):
        return []
    out: list[dict] = []
    seen: set[str] = set()
    for row in rows:
        if not isinstance(row, dict) or row.get("status") == "no_results":
            continue
        project = normalize_project(row, category)
        if not project["slug"]:
            continue
        if project["slug"] in seen:
            continue
        seen.add(project["slug"])
        out.append(project)
    out.sort(key=lambda row: (
        row["rank"] if row["rank"] is not None else 10**9,
        -(row["upvotes"] if row["upvotes"] is not None else -1),
        -(row["comments"] if row["comments"] is not None else -1),
        row["name"].lower(),
    ))
    return out


def _snapshot_of(entry: dict) -> dict:
    return {
        "slug": normalize_slug(entry.get("slug") or entry.get("id")),
        "name": clean(entry.get("name")),
        "tagline": clean(entry.get("tagline")),
        "project_url": clean(entry.get("project_url")),
        "website_url": clean(entry.get("website_url")),
        "logo_url": clean(entry.get("logo_url")),
        "categories": as_list(entry.get("categories")),
        "category_slugs": as_list(entry.get("category_slugs")),
        "upvotes": to_int_or_none(entry.get("upvotes")),
        "comments": to_int_or_none(entry.get("comments")),
        "source_rank": to_int_or_none(entry.get("source_rank")),
        "matched_categories": as_list(entry.get("matched_categories")),
        "category_ranks": entry.get("category_ranks") if isinstance(entry.get("category_ranks"), dict) else {},
        "rank": to_int_or_none(entry.get("rank")),
        "source_url": clean(entry.get("source_url")),
        "scraped_at": clean(entry.get("scraped_at")),
        "source": clean(entry.get("source")) or "StartupFast",
    }


def detect_changes(
    rows: list[dict],
    state: object,
    *,
    observed_at: str = "",
) -> tuple[list[dict], dict]:
    """Compare normalized projects with the previous snapshot keyed by StartupFast slug."""
    previous_state = state if isinstance(state, dict) else {}
    next_state = {
        key: dict(value) if isinstance(value, dict) else value
        for key, value in previous_state.items()
    }
    now = observed_at or datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    changes: list[dict] = []
    seen_keys: set[str] = set()
    for raw in rows:
        if not isinstance(raw, dict) or raw.get("status") == "no_results":
            continue
        project = normalize_project(raw)
        if not project["slug"]:
            continue
        key = project["slug"]
        if key in seen_keys:
            continue
        seen_keys.add(key)
        prev = previous_state.get(key)
        if not isinstance(prev, dict):
            next_state[key] = {**project, "first_seen": now, "last_seen": now}
            changes.append({
                **project,
                "change_type": "new",
                "changed_fields": [],
                "previous": {},
                "upvotes_delta": 0,
                "comments_delta": 0,
                "first_seen": now,
                "last_seen": now,
            })
            continue
        before = _snapshot_of(prev)
        changed_fields: list[str] = []
        for field in CHANGE_FIELDS:
            if before[field] != project[field]:
                changed_fields.append(field)
        first_seen = clean(prev.get("first_seen")) or now
        if not changed_fields:
            next_state[key] = {
                **project,
                "first_seen": first_seen,
                "last_seen": now,
            }
            continue
        previous = {field: before[field] for field in changed_fields}
        upvotes_delta = (project["upvotes"] or 0) - (before["upvotes"] or 0)
        comments_delta = (project["comments"] or 0) - (before["comments"] or 0)
        next_state[key] = {**project, "first_seen": first_seen, "last_seen": now}
        changes.append({
            **project,
            "change_type": "updated",
            "changed_fields": changed_fields,
            "previous": previous,
            "upvotes_delta": upvotes_delta,
            "comments_delta": comments_delta,
            "first_seen": first_seen,
            "last_seen": now,
        })

    try:
        now_stamp = datetime.fromisoformat(now.replace("Z", "+00:00")).timestamp()
    except ValueError:
        now_stamp = datetime.now(timezone.utc).timestamp()
    cutoff = now_stamp - STATE_MAX_AGE_DAYS * 24 * 60 * 60
    for key in list(next_state):
        entry = next_state[key]
        if not isinstance(entry, dict):
            continue
        seen = clean(entry.get("last_seen"))
        if not seen:
            continue
        try:
            stamp = datetime.fromisoformat(seen.replace("Z", "+00:00")).timestamp()
        except ValueError:
            continue
        if stamp < cutoff:
            next_state.pop(key, None)

    changes.sort(key=lambda row: (
        0 if row["change_type"] == "new" else 1,
        row["rank"] if row["rank"] is not None else 10**9,
        -(row["upvotes"] if row["upvotes"] is not None else -1),
        -(row["comments"] if row["comments"] is not None else -1),
        row["name"].lower(),
    ))
    return changes, next_state


def _short_tagline(value: object, limit: int = 160) -> str:
    tagline = clean(value)
    if len(tagline) <= limit:
        return tagline
    return tagline[: limit - 3].rstrip() + "..."


def format_digest(changes: list[dict]) -> str:
    if not changes:
        return "StartupFast launch monitor: no changes"
    counts = {"new": 0, "updated": 0}
    for change in changes:
        counts[change.get("change_type")] = counts.get(change.get("change_type"), 0) + 1
    parts = []
    if counts["new"]:
        parts.append(f"{counts['new']} new")
    if counts["updated"]:
        parts.append(f"{counts['updated']} updated")
    subject = "StartupFast launch monitor: " + ", ".join(parts)
    lines = []
    for index, change in enumerate(changes, start=1):
        status = change.get("change_type") or "changed"
        if status == "updated":
            bits = []
            previous = change.get("previous") or {}
            changed_fields = change.get("changed_fields") or []
            if "upvotes" in changed_fields:
                bits.append(
                    f"upvotes {previous.get('upvotes') if previous.get('upvotes') is not None else '?'}"
                    f" -> {change.get('upvotes') if change.get('upvotes') is not None else '?'}"
                )
            if "comments" in changed_fields:
                bits.append(
                    f"comments {previous.get('comments') if previous.get('comments') is not None else '?'}"
                    f" -> {change.get('comments') if change.get('comments') is not None else '?'}"
                )
            others = [field for field in changed_fields if field not in ("upvotes", "comments")]
            if others:
                bits.append(", ".join(others))
            status = "updated: " + "; ".join(bits)
        categories = change.get("categories") or []
        meta = [
            "categories: " + (", ".join(categories) if categories else "none"),
            f"{change.get('upvotes') or 0} upvotes",
            f"{change.get('comments') or 0} comments",
        ]
        block = [
            f"{index}. {change.get('name') or '?'} ({status})",
            " | ".join(meta),
        ]
        tagline = _short_tagline(change.get("tagline"))
        if tagline:
            block.append("tagline: " + tagline)
        if change.get("website_url"):
            block.append(str(change["website_url"]))
        if change.get("project_url"):
            block.append(str(change["project_url"]))
        lines.append("\n".join(block))
    return subject + "\n\n" + "\n\n".join(lines) + f"\n\nPowered by {ACTOR_URL}"


def request_projects(endpoint: str, payload: dict, token: str, *, probe: bool = False, timeout: int = 300) -> object:
    url = f"{endpoint}?timeout={timeout}&format=json&clean=true"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "User-Agent": "startupfast-startups-scraper-n8n-workflow/1.0",
    }
    if probe:
        headers["X-IE-Probe"] = "1"
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout + 30) as response:
            body = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:500]
        raise RuntimeError(f"Apify Actor request failed with HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Apify Actor request failed: {exc.reason}") from exc
    try:
        return json.loads(body) if body.strip() else []
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Apify Actor returned non-JSON output: {body[:200]}") from exc


def write_github_output(path: str, outputs: dict[str, str]) -> None:
    with open(path, "a", encoding="utf-8") as handle:
        for key, value in outputs.items():
            if "\n" in value:
                handle.write(f"{key}<<STARTUPFAST_EOF\n{value}\nSTARTUPFAST_EOF\n")
            else:
                handle.write(f"{key}={value}\n")


def load_state(path: str) -> dict:
    if not path:
        return {}
    state_path = pathlib.Path(path)
    if not state_path.is_file():
        return {}
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"state file {path} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise SystemExit(f"state file {path} must contain a JSON object keyed by project slug")
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the StartupFast Scraper Actor and save new or changed startup projects."
    )
    parser.add_argument("--token", default=os.environ.get("APIFY_TOKEN") or os.environ.get("STARTUPFAST_APIFY_TOKEN"))
    parser.add_argument("--categories", default=os.environ.get("STARTUPFAST_CATEGORIES", DEFAULT_CATEGORIES))
    parser.add_argument("--sort", default=os.environ.get("STARTUPFAST_SORT", DEFAULT_SORT))
    parser.add_argument("--max-results", type=int, default=env_int("STARTUPFAST_MAX_RESULTS", DEFAULT_MAX_RESULTS))
    parser.add_argument("--max-pages", type=int, default=env_int("STARTUPFAST_MAX_PAGES", DEFAULT_MAX_PAGES))
    parser.add_argument("--state-file", default=os.environ.get("STARTUPFAST_STATE_FILE", ""))
    parser.add_argument("--output", default=os.environ.get("STARTUPFAST_OUTPUT_PATH", "startupfast-launches.json"))
    parser.add_argument("--github-output", default="")
    parser.add_argument("--endpoint", default=os.environ.get("STARTUPFAST_ENDPOINT", DEFAULT_ENDPOINT))
    parser.add_argument("--probe", action="store_true", help="Add the X-IE-Probe header for live QA checks")
    parser.add_argument("--dry-run", action="store_true", help="Print the Actor input and exit without a request")
    args = parser.parse_args(argv)

    try:
        payload = build_input(
            categories=args.categories,
            sort=args.sort,
            max_results=args.max_results,
            max_pages=args.max_pages,
        )
    except ValueError as exc:
        print(f"Invalid input: {exc}", file=sys.stderr)
        return 2

    if args.dry_run:
        print(json.dumps({
            "endpoint": args.endpoint,
            "actor_input": payload["actor_input"],
            "max_results_upper_bound": payload["max_results_upper_bound"],
            "estimated_max_cost_usd": payload["estimated_max_cost_usd"],
        }, indent=2))
        return 0

    if not args.token:
        print("Set APIFY_TOKEN or pass --token", file=sys.stderr)
        return 2

    try:
        response = request_projects(args.endpoint, payload["actor_input"], args.token, probe=args.probe)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    rows = parse_projects(response)

    state = load_state(args.state_file)
    changes, next_state = detect_changes(rows, state)
    digest = format_digest(changes)
    new_count = sum(1 for change in changes if change.get("change_type") == "new")
    updated_count = sum(1 for change in changes if change.get("change_type") == "updated")

    output_path = pathlib.Path(args.output)
    if output_path.parent and not output_path.parent.exists():
        output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(changes, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if args.state_file:
        state_path = pathlib.Path(args.state_file)
        if state_path.parent and not state_path.parent.exists():
            state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps(next_state, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")

    print(digest)
    print(f"\nSaved {len(changes)} new or changed startup projects to {output_path}")
    if args.github_output:
        write_github_output(
            args.github_output,
            {
                "count": str(len(changes)),
                "new_count": str(new_count),
                "updated_count": str(updated_count),
                "digest": digest,
                "output_path": str(output_path),
            },
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
