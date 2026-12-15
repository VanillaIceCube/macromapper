"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const YAML = require("yaml");

const workflow = YAML.parse(fs.readFileSync(path.join(__dirname, "../workflows/ci-record-deployment.yml"), "utf8"));

test("only completed production deployments and verified restores are reported", () => {
  const deploy = YAML.parse(fs.readFileSync(path.join(__dirname, "../workflows/ci-deploy.yml"), "utf8"));
  assert.deepEqual(workflow.on.workflow_run, { workflows: [deploy.name], branches: ["env-prod"], types: ["completed"] });
  const { restore_verified } = workflow.on.workflow_dispatch.inputs;
  assert.equal(restore_verified.type, "boolean");
  assert.equal(restore_verified.required, true);
  assert.deepEqual(workflow.permissions, {});
  const { record } = workflow.jobs;
  assert.deepEqual(record.permissions, { actions: "read", contents: "read", deployments: "write" });
  assert.equal(record.uses, "VanillaIceCube/infrastructure/.github/workflows/ci-record-deployment.yml@main");
});
