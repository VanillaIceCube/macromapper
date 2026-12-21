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

Keep the **MacroMapper** reviewer project on the gateway separate from the meal estimation credential. Store the three App private keys and their scoped review gateway keys in both Actions and Dependabot. Use the [template’s reviewer identities](https://github.com/VanillaIceCube/fullstack-template/blob/main/docs/SETUP.md#reviewer-identities). Keep upstream model keys on the metering gateway.

### Agent switches

Set `REVIEW_GATEWAY_HOST` to the approved hostname. Review the seven job-level `id-token: write` grants with the owner before rollout. [Caller requirements](https://github.com/VanillaIceCube/agent-hub/blob/main/docs/MAINTENANCE.md#caller-changes)

- `CODEX_REVIEWS_ENABLED=true` allows metered reviews. Leaving it off blocks required reviews. Keep `AGENT_HUB_REVIEW_PUBLISHING_ENABLED` off until the preview passes. Collaboration and replies have [separate switches](https://github.com/VanillaIceCube/agent-hub/blob/main/docs/SETUP.md#agent-switches).
- `CODEX_TRIAGE_ENABLED=true` permits triage. Enable alert reconciliation separately with `AGENT_HUB_SECURITY_TRIAGE_ENABLED=true` and the Actions secret `ROBOCOP_TRIAGE_KEY`. Enable Clerk Kent with `AGENT_HUB_ISSUE_TRIAGE_ENABLED=true` after retiring any Django feedback worker. Board intake runs independently.

### Issue intake

Store `JUDEVERSE_PROJECT_TOKEN`, `CLERK_KENT_PRIVATE_KEY` and the dedicated gateway key `CLERK_KENT_TRIAGE_KEY` as Actions secrets. Set `CLERK_KENT_APP_ID` as an Actions variable. [Board setup](https://github.com/VanillaIceCube/infrastructure/blob/main/docs/SETUP.md#judeverse-project-intake) · [Clerk Kent setup](https://github.com/VanillaIceCube/agent-hub/blob/main/docs/SETUP.md#github-issue-intake)

### Application credentials

Use one server-side meal estimation key in **MacroMapper** for all accounts. The [deployment workflow](../.github/workflows/ci-deploy.yml) reads the Actions secret `MACROMAPPER_OPENAI_API_KEY`. Keep reviewer keys and [Clerk Kent feedback triage](FEEDBACK.md) separate. Use mocks for development. Never copy the production key to a workstation or browser.

1. During an authorized rollout, verify the project, key inventory and workflow consumers before changing any secret. Production reads the configured key on the next app release.
2. In **Django admin → Estimates → AI budgets**, confirm the shared monthly limit is **$5**. Choose **Add AI budget**, select the verified owner's account and save a separate **$5** limit before opening paid traffic. Confirm the two rows. Admin privileges alone confer no separate allowance. [Monthly accounting](../backend/README.md#monthly-ai-spending)
3. With explicit approval for paid tests, check an owner estimate and a shared estimate. Confirm the same key in OpenAI usage and different budget rows in Django. Verify reviewers, alerts and feedback still use their own credentials before any separately authorized key retirement.

### Main branch required checks

Protect `main` with reviewed pull requests and resolved review threads. Require the common, application, and reviewer check profiles from GitHub Actions and preserve the existing PR-only bypass. Compare the exact contexts and reviewer results on fresh human and Dependabot heads before changing the ruleset. [Required check profiles](https://github.com/VanillaIceCube/infrastructure/blob/main/.github/config/required-checks.json) · [Application ruleset and activation sequence](https://github.com/VanillaIceCube/fullstack-template/blob/main/docs/SETUP.md#main-branch-required-checks)

After changing reviewer settings, verify a same-repository PR and a Dependabot PR independently. Confirm that the three native verdicts and required checks belong to the current head. After changing a meal-estimation key, test a non-catalog estimate in the affected environment. [Pipeline triggers](WORKFLOWS.md)
