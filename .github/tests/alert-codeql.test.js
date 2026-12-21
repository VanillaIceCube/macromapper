"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const YAML = require("yaml");

const workflow = YAML.parse(fs.readFileSync(path.join(__dirname, "../workflows/alert-codeql.yml"), "utf8"));

test("codeql triage runs on schedule or manual dispatch in its own queue", () => {
  const job = workflow.jobs.aggregate;
  assert.deepEqual(Object.keys(workflow.on).sort(), ["schedule", "workflow_dispatch"]);
  assert.deepEqual(workflow.on.schedule, [{ cron: "0 0 * * *", timezone: "America/Los_Angeles" }]);
  assert.equal(job.concurrency, "security-alerts-codeql");
  assert.deepEqual(job.with, { feed: "codeql", publish: true });
  assert.equal(workflow.on.workflow_dispatch.inputs.scan_only.default, false);
  assert.equal(job.if, "github.event_name == 'schedule' || !inputs.scan_only");
});

test("the baseline scan uses Infrastructure and runs independently of issue publication", () => {
  const { scan, aggregate } = workflow.jobs;
  assert.equal(aggregate.needs, undefined);
  assert.equal(scan.uses, "VanillaIceCube/infrastructure/.github/workflows/alert-codeql.yml@main");
  assert.equal(scan.permissions["security-events"], "write");
  assert.deepEqual(scan.with, { scan_only: true });
  assert.equal(scan.if, "github.event_name == 'schedule' || inputs.scan_only");
});
