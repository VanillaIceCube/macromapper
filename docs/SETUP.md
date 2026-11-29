# 🧰 MacroMapper setup

<a id="macromapper-setup"></a>

## 💻 Local development

Start the Docker development profile, migrate the local database and open `http://macromapper.localhost:3000`. The backend listens on port 8000 by default. The Docker guide includes the environment file, database initialization and port overrides. For native development, use the backend and frontend guides. [Local Docker](../deploy/README.md#-local-development) · [Backend](../backend/README.md) · [Frontend](../frontend/README.md)

## 🧪 Verify locally

Sign in with a local test account and open the notifications menu. A successful list request checks both the frontend and the authenticated API. [Frontend checks](../frontend/README.md#-checks) · [Backend checks](../backend/README.md#-checks)

From the repository root, run `python deploy/production/build_bundle.py --check-parity` to check the generated release files. The template lists the shared CI validator commands for an app checkout. [Shared validator commands](https://github.com/VanillaIceCube/fullstack-template/blob/main/docs/SETUP.md#shared-validator-commands)

### Playwright MCP

Set up Playwright MCP once on the machine that runs Codex. You need Node.js 20 or later, npm, and a supported browser. Codex launches the server with an isolated browser profile. [Playwright MCP setup](https://github.com/microsoft/playwright-mcp#codex)

On Windows, run this in PowerShell with the Codex desktop CLI available. It uses the active Node installation and keeps generated browser artifacts in the temporary directory.

```powershell
$node = (Get-Command node.exe -CommandType Application).Source
$npx = Join-Path (Split-Path -Parent $node) 'node_modules/npm/bin/npx-cli.js'
$outputDir = Join-Path $env:TEMP 'codex-playwright-mcp'
codex.exe mcp add playwright -- $node $npx -y '@playwright/mcp@0.0.86' --isolated --output-dir $outputDir
```

On macOS or Linux, use the `codex` and `npx` commands on your `PATH`.

```sh
codex mcp add playwright -- npx -y '@playwright/mcp@0.0.86' --isolated --output-dir "${TMPDIR:-/tmp}/codex-playwright-mcp"
```

Restart Codex and type `/mcp` to confirm `playwright` is connected. Start MacroMapper using the [local Docker guide](../deploy/README.md#local-docker-with-macromapperlocalhost). For signed-in checks, use a local test account and disposable data. Give Codex the flow and its expected result. [Codex MCP setup](https://learn.chatgpt.com/docs/extend/mcp?surface=app#connect-codex-to-an-mcp-server)

> Use Playwright MCP to open `http://macromapper.localhost:3000/login`. Verify that the sign-in form renders and report what you observe.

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

Protect `main` with reviewed pull requests and resolved review threads. Require the common, application, and reviewer check profiles from GitHub Actions and preserve the existing PR-only bypass. Compare the exact contexts and reviewer results on fresh human and Dependabot heads before changing the ruleset. [Required check profiles](https://github.com/VanillaIceCube/infrastructure/blob/main/.github/config/required-checks.json) · [Application ruleset and activation sequence](https://github.com/VanillaIceCube/fullstack-template/blob/main/docs/SETUP.md#main-branch-required-checks)

After changing reviewer settings, verify a same-repository PR and a Dependabot PR independently. Confirm that the three native verdicts and required checks belong to the current head. After changing a meal-estimation key, test a non-catalog estimate in the affected environment. [Pipeline triggers](WORKFLOWS.md)
