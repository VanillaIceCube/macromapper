# 🛠️ MacroMapper maintenance

<a id="macromapper-maintenance"></a>

<a id="scope-and-ownership"></a>

## 🧭 Scope and ownership

MacroMapper owns the triggers, tests, credentials, required checks and release configuration for its application. The pipeline calls Infrastructure for CI gates and release tooling and AgentHub for AI reviews and alert triage. [Shared CI contracts](https://github.com/VanillaIceCube/infrastructure/blob/main/docs/MAINTENANCE.md#shared-ci-for-applications) · [Reviewer contracts](https://github.com/VanillaIceCube/agent-hub/blob/main/docs/MAINTENANCE.md#-reviewers-and-alert-triage)

For a change to shared code, identify the owner and affected callers before expanding the rollout. Record the decision on the related ticket. FullStackTemplate maintains the cross-repository adoption and promotion procedures. [Shared changes](https://github.com/VanillaIceCube/fullstack-template/blob/main/docs/MAINTENANCE.md#scope-and-ownership) · [Main-first releases](https://github.com/VanillaIceCube/fullstack-template/blob/main/docs/MAINTENANCE.md#main-first-releases)

<a id="updating-the-application-pipelines"></a>

## 🔄 Updating the application pipelines

Change this app’s triggers and permissions in the [CI caller](../.github/workflows/ci-orchestrator.yml). Preserve the job names used by the main branch ruleset. For release-tool updates, synchronize the reviewed Infrastructure revision in the app manifest and run the release parity check from the repository root. [Repository settings](SETUP.md) · [Release configuration](../deploy/README.md#production-configuration)
