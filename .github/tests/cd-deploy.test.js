"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const YAML = require("yaml");
const { app } = require("../../deploy/production/app.json");

const workflow = YAML.parse(fs.readFileSync(path.join(__dirname, "../workflows/cd-deploy.yml"), "utf8"));

test("production runs require the owner on env-prod and serialize deployments", () => {
  const job = workflow.jobs["build-and-deploy"];
  assert.deepEqual(workflow.on.push.branches, ["env-prod"]);
  assert.deepEqual(workflow.concurrency, { group: app + "-production-deploy", "cancel-in-progress": false });
  assert.ok(job.if.includes("github.ref == 'refs/heads/env-prod'"));
  for (const actor of ["github.actor", "github.triggering_actor"]) {
    assert.ok(job.if.includes(actor + " == github.repository_owner"));
  }
  const steps = job.steps;
  const parity = steps.findIndex(step => step.run?.includes("build_bundle.py --check-parity"));
  const login = steps.findIndex(step => step.uses?.startsWith("docker/login-action@"));
  assert.ok(parity >= 0 && parity < login);
  assert.equal(steps.at(-1).name, "Activate only " + app);
});
