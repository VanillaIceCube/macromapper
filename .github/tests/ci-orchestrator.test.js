"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const YAML = require("yaml");

const workflow = YAML.parse(fs.readFileSync(path.join(__dirname, "../workflows/ci-orchestrator.yml"), "utf8"));

test("app builds and bookkeeping participate in Required CI", () => {
  const { build, result, "bookkeeping-review": clerk } = workflow.jobs;
  assert.equal(build.with.application, true);
  assert.ok(result.needs.includes("build"));
  assert.ok(result.needs.includes("bookkeeping-review"));
  assert.equal(clerk.with.build_result, "${{ needs.build.result }}");
  assert.equal(clerk.secrets.CLERK_KENT_OPENAI_API_KEY, "${{ secrets.CLERK_KENT_REVIEW_OPENAI_API_KEY }}");
  assert.equal(workflow.jobs["security-review"].secrets.ROBOCOP_OPENAI_API_KEY, "${{ secrets.ROBOCOP_OPENAI_API_KEY }}");
});

test("app lint fixes use the PR branch and the Lint Eastwood key", () => {
  const { lints } = workflow.jobs;
  assert.equal(lints.with.checkout_ref, "${{ github.event.pull_request.head.ref }}");
  assert.deepEqual(lints.secrets, { LINT_EASTWOOD_PRIVATE_KEY: "${{ secrets.LINT_EASTWOOD_PRIVATE_KEY }}" });
});
