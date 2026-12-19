import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const workflow = JSON.parse(
  fs.readFileSync(path.join(root, 'workflows', 'startupfast-launch-monitor.json'), 'utf8')
);
const detectNode = workflow.nodes.find((item) => item.name === 'Detect launch changes');
const buildNode = workflow.nodes.find((item) => item.name === 'Build Actor input');
assert.ok(detectNode, 'workflow must contain the Detect launch changes Code node');
assert.ok(buildNode, 'workflow must contain the Build Actor input Code node');
const detectCode = detectNode.parameters.jsCode;
const buildCode = buildNode.parameters.jsCode;
const sampleRows = JSON.parse(
  fs.readFileSync(path.join(root, 'examples', 'real-run.json'), 'utf8')
);

const settings = {
  categories: 'ai, saas',
  sort: 'recent',
  maxResultsPerCategory: 20,
  maxPagesPerCategory: 2,
  slackWebhookUrl: 'https://hooks.slack.com/services/REPLACE/WITH/YOUR/WEBHOOK',
};

function runBuild(config) {
  const $ = (name) => {
    assert.equal(name, 'Set watch settings');
    return { first: () => ({ json: config }) };
  };
  const fn = new Function('$', buildCode);
  return fn($);
}

function runDetect(input, staticData, config = settings) {
  const $input = { all: () => input.map((json) => ({ json })) };
  const $getWorkflowStaticData = (scope) => {
    assert.equal(scope, 'global');
    return staticData;
  };
  const $ = (name) => {
    if (name === 'Set watch settings') return { first: () => ({ json: config }) };
    throw new Error(`unexpected node lookup: ${name}`);
  };
  const fn = new Function('$input', '$getWorkflowStaticData', '$', detectCode);
  return fn($input, $getWorkflowStaticData, $);
}

// Build node parses comma and newline separated categories, dedupes and clamps numeric caps.
const built = runBuild({
  categories: 'AI, saas\nai\nmarketing tools',
  sort: 'upvotes',
  maxResultsPerCategory: 999,
  maxPagesPerCategory: -5,
  slackWebhookUrl: settings.slackWebhookUrl,
});
assert.equal(built.length, 1);
assert.deepEqual(built[0].json.categorySlugs, ['ai', 'saas', 'marketing-tools']);
assert.equal(built[0].json.sort, 'upvotes');
assert.equal(built[0].json.maxResultsPerCategory, 500);
assert.equal(built[0].json.maxPagesPerCategory, 1);
assert.equal(built[0].json.slackWebhookUrl, settings.slackWebhookUrl);
assert.throws(() => runBuild({ categories: ' , ', sort: 'recent' }), /at least one StartupFast category slug/i);
assert.throws(
  () => runBuild({ categories: Array.from({ length: 26 }, (_, i) => `cat-${i}`).join(','), sort: 'recent' }),
  /At most 25 StartupFast category slugs/i
);
assert.throws(() => runBuild({ categories: 'ai', sort: 'popular' }), /sort must be recent, upvotes or alphabetical/);
assert.throws(() => runBuild({ categories: 'a'.repeat(121), sort: 'recent' }), /120 characters or fewer/);

// First run: every returned project is new, ordered by StartupFast rank, with real facts.
const state = {};
let out = runDetect([sampleRows], state);
assert.equal(out.length, 1);
assert.equal(out[0].json.count, 3);
assert.equal(out[0].json.new_count, 3);
assert.equal(out[0].json.updated_count, 0);
assert.equal(out[0].json.subject, 'StartupFast launch monitor: 3 new');
assert.equal(out[0].json.slackWebhookUrl, settings.slackWebhookUrl);
assert.deepEqual(
  out[0].json.projects.map((row) => row.slug),
  ['flatinbox', 'unive', 'dino-ai']
);
const first = out[0].json.projects[0];
assert.equal(first.name, 'FlatInbox');
assert.equal(first.change_type, 'new');
assert.equal(first.upvotes, null);
assert.equal(first.comments, 1);
assert.deepEqual(first.category_slugs, ['saas', 'productivity', 'ai']);
assert.ok(out[0].json.digest.includes('1. FlatInbox (new)'));
assert.ok(out[0].json.digest.includes('categories: SaaS, Productivity, Artificial Intelligence | 0 upvotes | 1 comments'));
assert.ok(out[0].json.digest.includes('tagline: FlatInbox is free business email'));
assert.ok(out[0].json.digest.includes('https://flatinbox.com'));
assert.ok(out[0].json.digest.includes('https://www.startupfa.st/projects/flatinbox'));
assert.ok(out[0].json.digest.includes('Powered by https://apify.com/benthepythondev/startupfast-startups-scraper'));
assert.equal(Object.keys(state.startupFastLaunchesSeen).length, 3);
assert.ok(state.startupFastLaunchesSeen.flatinbox.first_seen);
assert.ok(state.startupFastLaunchesSeen.flatinbox.last_seen);

// Second run with the same rows returns no items, so Slack and Sheets are skipped.
assert.deepEqual(runDetect([sampleRows], state), []);

// Upvote and comment changes are reported with deltas and previous values.
const engaged = sampleRows.map((row, index) => {
  if (index === 0) return { ...row, upvotes: 12, comments: 4 };
  if (index === 1) return { ...row, upvotes: 3 };
  return row;
});
out = runDetect([engaged], state);
assert.equal(out.length, 1);
assert.equal(out[0].json.count, 2);
assert.equal(out[0].json.updated_count, 2);
assert.equal(out[0].json.subject, 'StartupFast launch monitor: 2 updated');
assert.equal(out[0].json.projects[0].slug, 'flatinbox');
assert.deepEqual(out[0].json.projects[0].changed_fields, ['upvotes', 'comments']);
assert.equal(out[0].json.projects[0].upvotes_delta, 12);
assert.equal(out[0].json.projects[0].comments_delta, 3);
assert.equal(out[0].json.projects[0].previous.upvotes, null);
assert.equal(out[0].json.projects[0].previous.comments, 1);
assert.equal(out[0].json.projects[1].slug, 'unive');
assert.deepEqual(out[0].json.projects[1].changed_fields, ['upvotes']);
assert.equal(out[0].json.projects[1].upvotes_delta, 3);
assert.ok(out[0].json.digest.includes('FlatInbox (updated: upvotes ? -> 12; comments 1 -> 4)'));
assert.ok(out[0].json.digest.includes('Unive (updated: upvotes ? -> 3)'));
assert.deepEqual(runDetect([engaged], state), []);

// Category changes are reported as updated without a numeric delta.
const recategorized = engaged.map((row, index) => (
  index === 2 ? { ...row, categories: ['Artificial Intelligence', 'Education Tech'], category_slugs: ['ai', 'edtech'] } : row
));
out = runDetect([recategorized], state);
assert.equal(out.length, 1);
assert.equal(out[0].json.projects[0].slug, 'dino-ai');
assert.deepEqual(out[0].json.projects[0].changed_fields, ['categories', 'category_slugs']);
assert.equal(out[0].json.projects[0].upvotes_delta, 0);
assert.ok(out[0].json.digest.includes('Dino AI (updated: categories, category_slugs)'));

// Name, tagline and website changes are reported as updated.
const renamed = recategorized.map((row, index) => (
  index === 0 ? { ...row, name: 'FlatInbox Pro', tagline: 'New tagline', website_url: 'https://pro.flatinbox.com' } : row
));
out = runDetect([renamed], state);
assert.equal(out.length, 1);
assert.equal(out[0].json.projects[0].slug, 'flatinbox');
assert.deepEqual(out[0].json.projects[0].changed_fields, ['name', 'tagline', 'website_url']);
assert.equal(out[0].json.projects[0].previous.name, 'FlatInbox');
assert.ok(out[0].json.digest.includes('FlatInbox Pro (updated: name, tagline, website_url)'));

// The Actor's empty-result marker, empty arrays and malformed rows are ignored.
assert.deepEqual(runDetect([{ status: 'no_results' }], {}), []);
assert.deepEqual(runDetect([], {}), []);
assert.deepEqual(runDetect([[{ name: 'No slug' }]], {}), []);

// A single object response from the HTTP Request node is accepted.
out = runDetect([sampleRows[0]], {});
assert.equal(out.length, 1);
assert.equal(out[0].json.new_count, 1);

// Duplicate rows collapse to one project.
out = runDetect([sampleRows[0], sampleRows[0]], {});
assert.equal(out[0].json.count, 1);

// State entries older than 90 days are pruned.
const stale = Date.now() - 100 * 24 * 60 * 60 * 1000;
const staleState = {
  startupFastLaunchesSeen: {
    old: { slug: 'old', name: 'Old', last_seen: new Date(stale).toISOString() },
  },
};
out = runDetect([sampleRows[0]], staleState);
assert.equal(out.length, 1);
assert.ok(!('old' in staleState.startupFastLaunchesSeen));
assert.ok('flatinbox' in staleState.startupFastLaunchesSeen);

console.log('workflow code harness: all checks passed');
