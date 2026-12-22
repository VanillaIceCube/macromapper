"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const YAML = require("yaml");

const workflow = YAML.parse(fs.readFileSync(path.join(__dirname, "../workflows/ci-orchestrator.yml"), "utf8"));

test("app lint fixes use the PR branch and the Lint Eastwood key", () => {
  const { lints } = workflow.jobs;
  assert.equal(lints.with.checkout_ref, "${{ github.event.pull_request.head.ref }}");
  assert.deepEqual(lints.secrets, { LINT_EASTWOOD_PRIVATE_KEY: "${{ secrets.LINT_EASTWOOD_PRIVATE_KEY }}" });
});
