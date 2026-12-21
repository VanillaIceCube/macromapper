"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const YAML = require("yaml");

const workflow = YAML.parse(fs.readFileSync(path.join(__dirname, "../workflows/ci-orchestrator.yml"), "utf8"));

test("Required CI waits for all gates and restricts reviewer credentials to same-repo PRs", () => {
  const { jobs } = workflow;
  const gates = ["lints", "tests", "codeql", "secrets", "dependency-vulnerability", "dependency-malware"];
  assert.equal(jobs.result.name, "Required CI");
  assert.equal(jobs.result.if, "always()");
  assert.deepEqual(jobs.result.permissions, {});
  const reviewers = {
    "code-review": "OBI_WAN_REVIEW_KEY",
    "build-review": "LINT_EASTWOOD_REVIEW_KEY",
    "security-review": "ROBOCOP_REVIEW_KEY",
  };
  const [policy, decision] = jobs.result.steps;
  assert.equal(policy.with.repository, "VanillaIceCube/infrastructure");
  assert.equal(policy.with.ref, "main");
  assert.equal(policy.with["persist-credentials"], false);
  assert.equal(decision.run, "node policy/.github/scripts/require-ci.js");
  assert.equal(decision.env.RESULTS, "${{ toJSON(needs) }}");
  assert.deepEqual([...jobs.result.needs].sort(), [...gates, ...Object.keys(reviewers)].sort());
  for (const [id, key] of Object.entries(reviewers)) {
    const job = jobs[id];
    assert.ok(job.if.includes("github.event.pull_request.head.repo.full_name == github.repository"));
    assert.equal(job.with.publish, "${{ vars.AGENT_HUB_REVIEW_PUBLISHING_ENABLED == 'true' }}");
    assert.equal(job.secrets[key], "${{ secrets." + key + " }}");
    assert.equal(job.permissions["id-token"], "write");
  }
});
