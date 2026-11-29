# MacroMapper maintenance

## Scope and ownership

MacroMapper owns the triggers, tests, credentials, required checks and release configuration for its application. The pipeline calls Infrastructure for CI gates and release tooling and AgentHub for AI reviews and alert triage. [Shared CI contracts](https://github.com/VanillaIceCube/infrastructure/blob/main/docs/MAINTENANCE.md#shared-ci-for-applications) · [Reviewer contracts](https://github.com/VanillaIceCube/agent-hub/blob/main/docs/MAINTENANCE.md#-reviewers-and-alert-triage)

Follow fullstack-template's [canonical shared ownership and rollout policy](https://github.com/VanillaIceCube/fullstack-template/blob/main/docs/MAINTENANCE.md#scope-and-ownership)
for repository applicability, canonical source ownership, downstream acceptance and
[main-first releases](https://github.com/VanillaIceCube/fullstack-template/blob/main/docs/MAINTENANCE.md#main-first-releases).
Preserve app-specific profiles and Infrastructure's separate owner authorization,
Required CI and host operations. A shared parent closes only after required downstream
adoptions are merged and verified or explicitly deferred with owner/tracking/acceptance.

Flag shared changes in the owning repository and identify affected callers before expanding the rollout. [Setup and permissions](SETUP.md) · [File placement](ARCHITECTURE.md)

## Updating the application pipelines

Change this app’s triggers and permissions in the [CI caller](../.github/workflows/ci-orchestrator.yml). Preserve the job names used by the main branch ruleset. For release-tool updates, synchronize the reviewed Infrastructure revision in the app manifest and run the release parity check from the repository root. [Repository settings](SETUP.md) · [Release configuration](../deploy/README.md#production-configuration)
