"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const YAML = require("yaml");

const workflow = YAML.parse(fs.readFileSync(path.join(__dirname, "../workflows/ci-orchestrator.yml"), "utf8"));

test("reviewers receive the application gate results and evidence from the same PR run", () => {
  const build = workflow.jobs["build-review"].with;
  assert.equal(build.lint_result, "${{ needs.lints.result }}");
  assert.equal(build.test_result, "${{ needs.tests.result }}");
  assert.equal(build.lint_evidence, "${{ toJSON(needs.lints.outputs) }}");
  assert.equal(build.test_evidence, "${{ toJSON(needs.tests.outputs) }}");

  const security = workflow.jobs["security-review"].with;
  assert.equal(security.secret_scan_result, "${{ needs.secrets.result }}");
  assert.equal(security.codeql_result, "${{ needs.codeql.result }}");
  for (const scope of ["status", "python", "javascript", "actions"]) {
    assert.equal(security["codeql_scope_" + scope], "${{ needs.codeql.outputs.scope_" + scope + " }}");
  }
  assert.equal(security.dependency_vulnerability_result, "${{ needs.dependency-vulnerability.result }}");
  assert.equal(security.dependency_malware_result, "${{ needs.dependency-malware.result }}");
});
