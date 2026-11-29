# MacroMapper setup

## 💻 Local development

Start the Docker development profile, migrate the local database and open `http://macromapper.localhost:3000`. The backend listens on port 8000 by default. The Docker guide includes the environment file, database initialization and port overrides. For native development, use the backend and frontend guides. [Local Docker](../deploy/README.md#-local-development) · [Backend](../backend/README.md) · [Frontend](../frontend/README.md)

## 🧪 Verify locally

With the development profile running, open `http://macromapper.localhost:3000` and confirm the app can reach its backend. For a native checkout, run the frontend suite from `frontend/` with `npm test` and the backend suite from the repository root with `uv run --locked --project backend python backend/manage.py test backend`. [Frontend checks](../frontend/README.md) · [Backend checks](../backend/README.md)

From the repository root, run `python deploy/production/build_bundle.py --check-parity` to check the generated release files. The template lists the shared CI validator commands for an app checkout. [Shared validator commands](https://github.com/VanillaIceCube/fullstack-template/blob/main/docs/SETUP.md#shared-validator-commands)

## ⚙️ Repository settings

MacroMapper uses the FullStackTemplate application baseline for Actions permissions, native issue tracking and workflow-based CodeQL. When restoring settings, use that checklist and compare it with this repo's workflows and Dependabot configuration. [Application baseline](https://github.com/VanillaIceCube/fullstack-template/blob/main/docs/SETUP.md#-github-settings) · [Dependabot configuration](../.github/dependabot.yml) · [Ticket fields](TICKETS.md)

### Reviewer credentials

This repo owns the **MacroMapper · AI Reviewers** project. Set `OPENAI_REVIEWERS_PROJECT_ID` to its project ID. Keep the three reviewers’ private keys and OpenAI keys in both this repo’s Actions and Dependabot secret stores. The template lists the exact variable names, secrets and reviewer permissions. [Reviewer identities](https://github.com/VanillaIceCube/fullstack-template/blob/main/docs/SETUP.md#reviewer-identities)

### Application credentials

Meal estimation uses separate local and production keys, independent of the reviewer project.

| OpenAI project | Exact key display name | Destination |
| --- | --- | --- |
| `MacroMapper Production` | `Prod · Application · AI Estimate` | Actions repository secret `MACROMAPPER_OPENAI_API_KEY` used by `ci-deploy.yml` |
| `MacroMapper Development` | `Local · Application · AI Estimate` | `MACROMAPPER_OPENAI_API_KEY` in ignored `backend/.env` (native) or `deploy/.env` (Docker) |

After changing the local key, restart the native backend or recreate the Docker backend. Production reads its new key on the next authorized app release. Verify a non-catalog estimate in the affected environment and check usage in its OpenAI project before retiring the previous key. [Local estimation setup](../deploy/README.md#-local-estimation-key) · [Production setup](../deploy/README.md#production-configuration)

### Main branch required checks

Protect `main` with reviewed pull requests and resolved review threads. The app's CI publishes individual lint, test, security and reviewer checks. Require the named CodeQL scope and analyzer jobs. A standalone `CodeQL` check can stay pending when no analyzer is in scope. Distinguish the read-only `Auto Merge` job from the `Dependabot Policy` follow-up. Compare emitted names and successful reviewer results on the current head before changing the ruleset. [Local CI jobs](../.github/workflows/ci-orchestrator.yml) · [Application ruleset and activation sequence](https://github.com/VanillaIceCube/fullstack-template/blob/main/docs/SETUP.md#main-branch-required-checks)

After changing reviewer settings, verify a same-repository PR and a Dependabot PR independently. Confirm that the three native verdicts and required checks belong to the current head. After changing a meal-estimation key, test a non-catalog estimate in the affected environment. [Pipeline triggers](WORKFLOWS.md)
