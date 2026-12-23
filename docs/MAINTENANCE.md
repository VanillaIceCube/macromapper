# 🛠️ MacroMapper maintenance

<a id="macromapper-maintenance"></a>

<a id="scope-and-ownership"></a>

## 🧭 Scope and ownership

MacroMapper owns the triggers, tests, credentials, required checks and release configuration for its application. Infrastructure maintains shared CI, scanners, release tooling and project membership. AgentHub handles PR reviews, issue classification and security alert triage. [Shared CI contracts](https://github.com/VanillaIceCube/infrastructure/blob/main/docs/MAINTENANCE.md#shared-ci-for-applications) · [Reviewer contracts](https://github.com/VanillaIceCube/agent-hub/blob/main/docs/MAINTENANCE.md#-reviewers-and-alert-triage)

The [CI orchestrator](../.github/workflows/ci-orchestrator.yml) calls each reviewer directly when [PR reviews are enabled](SETUP.md#agent-switches). All three jobs wait for the same applicable checks and receive identical gate results and filtered reports. Match the repository read permissions on all review and AI triage callers. Keep each publisher’s credentials separate. Agent Hub owns [evidence collection and review publication](https://github.com/VanillaIceCube/agent-hub/blob/main/docs/WORKFLOWS.md#ai-reviews).

For a change to shared code, identify the owner and affected callers before expanding the rollout. Record the decision on the related ticket. FullStackTemplate maintains the cross-repository adoption and promotion procedures. [Shared changes](https://github.com/VanillaIceCube/fullstack-template/blob/main/docs/MAINTENANCE.md#scope-and-ownership) · [Main-first releases](https://github.com/VanillaIceCube/fullstack-template/blob/main/docs/MAINTENANCE.md#main-first-releases)

<a id="updating-the-application-pipelines"></a>

## 🔄 Updating the application pipelines

Change this app’s triggers and permissions in the [CI caller](../.github/workflows/ci-orchestrator.yml). Preserve the job names used by the main branch ruleset. For release-tool updates, synchronize shared files with Infrastructure's `main` and run the release parity check from the repository root. [Repository settings](SETUP.md) · [Release configuration](../deploy/README.md#production-configuration)
