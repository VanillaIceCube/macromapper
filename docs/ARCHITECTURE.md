# 🏗️ MacroMapper architecture

<a id="macromapper-architecture"></a>

MacroMapper owns its food catalog, editable estimates, private diary, accounts and MCP tools. A manual meal goes from catalog selection to a saved diary entry without a provider key. An estimate first becomes a proposal. Users can review sources and confidence, correct servings or ingredients, and choose whether to save it. A saved meal keeps its food versions and nutrition snapshot even if the catalog changes later.

<a id="repository-root-and-github"></a>

## 📁 Repository root and GitHub

| Location | What belongs here |
| --- | --- |
| Repository root | [README.md](../README.md) introduces the product, [AGENTS.md](../AGENTS.md) records working agreements, [CHANGELOG.md](../CHANGELOG.md) records user, contributor and operator changes, and [LICENSE.md](../LICENSE.md) contains the license. Update this guide when a folder, owner or dependency changes. Keep repository-wide exclusions in [.gitignore](../.gitignore) and checkout rules in [.gitattributes](../.gitattributes). |
| [.github/](../.github/) | Put dependency ecosystems, directories and schedules in [dependabot.yml](../.github/dependabot.yml). Document repository settings, required checks, reviewer identities and credential setup in [SETUP.md](SETUP.md). |
| [.github/workflows/](../.github/workflows/) | Keep GitHub entry points in workflow YAML. `ci-orchestrator.yml` calls Infrastructure gates and AgentHub reviewers for PRs. `ci-auto-merge.yml` calls the shared Dependabot policy. The three `alert-*.yml` callers select the CodeQL, malware and vulnerability feeds. `ci-deploy.yml` is generated for this app. Record trigger and check changes in the [workflow guide](WORKFLOWS.md). |
| [docs/](./) | Keep repository-wide guides here. This guide covers file placement. [SETUP.md](SETUP.md) covers configuration and [TICKETS.md](TICKETS.md) covers issue tracking. Put pipeline diagrams in [WORKFLOWS.md](WORKFLOWS.md) and automation upkeep in [MAINTENANCE.md](MAINTENANCE.md). |

Write new executable logic under `.github/` in **JavaScript**. If an app-only check needs branching or parsing, add a `.js` script under `.github/scripts/` and call it with Node from the workflow. The current repository calls shared workflows. GitHub reads workflow and Dependabot definitions as YAML. Documentation stays Markdown, and a tool that requires a manifest, lockfile or other data file gets its native format. A workflow can invoke an existing CLI such as the Python bundle builder in `deploy/production/`. Put reusable gate implementations in Infrastructure's `.github/` and shared reviewer or alert-triage workflows in AgentHub's `.github/workflows/`.

<a id="frontend"></a>
<a id="react-frontend"></a>

## 🖥️ Frontend

| Location | What belongs here |
| --- | --- |
| [frontend/](../frontend/) | Vite's `index.html`, npm scripts and dependencies in `package.json` and `package-lock.json`, Vite/Vitest settings in `vite.config.mjs`, and ESLint and Prettier configuration. Browser build inputs are public. [Frontend guide](../frontend/README.md) |
| [frontend/docker/](../frontend/docker/) | Frontend production and hot-reload Dockerfiles, matching Dockerfile-specific ignore files, and the Nginx configuration for the built SPA, deep links and API proxy. Build from the `frontend/` context. |
| [frontend/public/](../frontend/public/) | Static files served as supplied, including `macromapper-mark.png` and the browser app's `manifest.json`. |
| [frontend/src/](../frontend/src/) | Mount React in `index.jsx`, wire the theme, session shell, protected routes and lazy pages in `App.jsx`, and define Material UI tokens and document defaults in `theme.js`. Edit the meal-description examples and selection behavior in `mealEstimateExamples.js`. |

Give every application `.js` or `.jsx` module under `frontend/src/` a sibling `Name.test.js` or `Name.test.jsx`, including entry points and domain modules. The startup and component suites cover `src/theme.js`. Exercise `src/test-helpers/` through its callers. Neither needs a dedicated test. Test stylesheet behavior through the component that imports it. [Startup test](../frontend/src/index.test.jsx)

Put shared styling and document defaults in the Material UI theme and `MuiCssBaseline`. For component-specific CSS, import a sibling `Name.module.css` with the component’s basename. Use Material UI props for small spacing adjustments.

Within [components/](../frontend/src/components/), [pages/](../frontend/src/pages/), [hooks/](../frontend/src/hooks/) and [services/](../frontend/src/services/), place each module and test in one lowercase, hyphen-separated purpose folder. Use PascalCase `.jsx` for components/pages, `useName.js` for hooks, and `.js` for non-JSX logic. A new route also needs a lazy import and route in `App.jsx`.

| Location under `frontend/src/` | What belongs here |
| --- | --- |
| [components/app-core/](../frontend/src/components/app-core/) | Shared controls include the header, drawer, auth form, notifications menu, route boundary, navigation bridge, [date picker](../frontend/src/components/app-core/Calendar.jsx), and [Settings dialog](../frontend/src/components/app-core/SettingsDialog.jsx). The diary and meal editor use the same picker with MacroMapper’s theme. Check the template and sister app when changing shared behavior. |
| [components/app/](../frontend/src/components/app/) | [AppSettings](../frontend/src/components/app/AppSettings.jsx) loads account preferences and supplies the content of the Settings dialog. |
| [components/diary/](../frontend/src/components/diary/) | Views of saved diary records, such as a meal card. |
| [components/meal-editor/](../frontend/src/components/meal-editor/) | The manual and estimate review dialog, editable ingredient rows, catalog picker and search result cards. |
| [components/nutrition/](../frontend/src/components/nutrition/) | `MealItemsSection` owns recipe navigation and the active calorie total. The editor and Meal Log share `MealFoodRow` and `NutritionSourceDetails`. `MacroBalance`, `MacroLegend`, `MacroCalorieBar` and `NutrientFooter` render charts and amounts using display labels and colors from `nutritionPresentation.js`. |
| [pages/authentication/](../frontend/src/pages/authentication/) | Login, registration and password recovery/reset screens, including form submission and navigation. |
| [pages/connections/](../frontend/src/pages/connections/) | Signed-in OAuth consent, action approval and connected-app screens. |
| [pages/diary/](../frontend/src/pages/diary/) | Dated diary route, meal loading, daily totals and opening the editor for a new or existing entry. |
| [hooks/authentication/](../frontend/src/hooks/authentication/) | React session subscriptions and guards for late account-scoped updates in `useSession.js`. |
| [hooks/gestures/](../frontend/src/hooks/gestures/) | Shared touch recognition for the navigation drawer and page refresh. The drawer and refresh indicator render feedback in `components/app-core/`. |
| [hooks/notifications/](../frontend/src/hooks/notifications/) | Notification loading, retries, unread state and pending actions in `useNotifications.js`. |
| [services/authentication/](../frontend/src/services/authentication/) | Auth form API calls, validated return paths and the session store. `sessionState.js` alone owns the browser's access token, refresh token and stored profile fields. |
| [services/connections/](../frontend/src/services/connections/) | OAuth consent, approval, connection listing and revocation requests. |
| [services/http/](../frontend/src/services/http/) | Shared request headers, token refresh/retry, response parsing and error handling. |
| [services/meals/](../frontend/src/services/meals/) | Diary, proposal and food catalog requests through `mealApiClient.js`. |
| [services/navigation/](../frontend/src/services/navigation/) | Navigation and reload operations used by code outside the router. The React side lives in `components/app-core/NavigationBridge.jsx`. |
| [services/settings/](../frontend/src/services/settings/) | Authenticated requests for account preferences. |
| [services/notifications/](../frontend/src/services/notifications/) | Requests to fetch notifications, update read state and clear records. |
| [domain/](../frontend/src/domain/) | Pure JavaScript independent of React and MUI. Export operations through the owning package's `index.js`. UI consumers import from that package entry point. |
| [domain/meal-item/](../frontend/src/domain/meal-item/) | Catalog, proposal and diary adapters in `adapters.js`, portion changes in `portions.js`, and ingredient-tree edits in `tree.js`. |
| [domain/nutrition/](../frontend/src/domain/nutrition/) | Nutrient fields and units in `definitions.js`. `calculations.js` owns snapshot and draft totals, macro calorie conversion, and the bar scale relative to the largest displayed item. Draft ingredient shares include the parent portions eaten. |
| [utils/](../frontend/src/utils/) | Shared display formatting, such as `nutritionFormatting.js` for nutrient amounts. |
| [test-helpers/](../frontend/src/test-helpers/) | Reusable test-only rendering with theme and router providers in `utils.jsx`. Keep feature assertions with the feature. |

For example, change a food's permitted serving options in `backend/apps/foods/portions.py` and cover them in `backend/apps/foods/tests/test_serving_options.py`. If selecting the option changes the editor's calculations, update `frontend/src/domain/meal-item/portions.js` and its sibling test. Changes to the control the user operates belong with `MealItemEditorList.jsx`.

<a id="backend"></a>
<a id="django-backend"></a>

## 🐍 Backend

The feedback app publishes explicit public submissions through the configured GitHub App installation. Django records the publication claim and queues its recovery task in one transaction when triage is enabled. The worker resumes from the issue’s saved classification after a partial failure. Infrastructure verifies Backlog on the JudeVerse project through its existing project workflow. Staff can still review stored private reports and approved handoffs in Django admin. [Setup and review procedure](FEEDBACK.md)

Start at [`triage.run`](../backend/apps/feedback/triage.py) to follow a published report. [`classification.py`](../backend/apps/feedback/classification.py) searches public issues and saves the model’s selections by repository and issue number. [`parents.py`](../backend/apps/feedback/parents.py) checks recent issues for an existing parent or a previous submission before creating a parent. [`links.py`](../backend/apps/feedback/links.py) verifies parent, peer and dependency links. [`branches.py`](../backend/apps/feedback/branches.py) checks published branches and records verified URLs.

| Location | What belongs here |
| --- | --- |
| [backend/](../backend/) | Django's `manage.py`, Python dependencies in `pyproject.toml` with their resolved `uv.lock`, and Ruff settings in `ruff.toml`. Document new API behavior and environment inputs in the [backend guide](../backend/README.md). |
| [backend/config/](../backend/config/) | Project-wide settings, installed apps, email, database and MCP profile configuration in `settings.py`. Mount app URL modules in `urls.py`. Keep process entry points in `asgi.py` and `wsgi.py`. |
| [backend/config/tests/](../backend/config/tests/) | Tests for project configuration, including production settings and email delivery. Account recovery responses belong in the authentication app's tests. |
| [backend/docker/](../backend/docker/) | Backend production and hot-reload Dockerfiles. Pair each with its matching `.dockerignore` here. The build context and the base for ignore patterns are both `backend/`. |
| [backend/apps/](../backend/apps/) | Django packages grouped by the records or behavior they own. Extend the existing app for a new endpoint or rule. Register a new Django app in `config/settings.py` and mount its URL module in `config/urls.py` when it serves HTTP. |

Inside an app, use `models.py` for persistence, `serializers.py` for the request and response contract, `views.py` and `urls.py` for HTTP, and `admin.py` for the admin interface. Foods, estimates, meals, feedback, notifications and settings expose actor-scoped operations in `services.py` for both REST and MCP callers. For example, a change to how a saved meal pins its food version belongs in the meals service and its tests. Both interfaces then use the same rule.

| Domain | Implementation | Schema and behavior tests |
| --- | --- | --- |
| [authentication/](../backend/apps/authentication/) | Custom user, registration, email login, JWT refresh and password recovery/reset under `/auth/`. | [migrations/](../backend/apps/authentication/migrations/) for user schema. [tests/](../backend/apps/authentication/tests/) for registration, login, reset and recovery privacy. |
| [settings/](../backend/apps/settings/) | Account-owned preferences shared by the Settings dialog and MCP tools. | [migrations/](../backend/apps/settings/migrations/) and [tests/](../backend/apps/settings/tests/) for persistence, authentication and validation. |
| [foods/](../backend/apps/foods/) | Shared and personal foods, immutable versions, recipes and sources. Use `identity.py` for canonical identity and fingerprints, `portions.py` for serving rules, `nutrients.py` for fields and units, and `evidence.py` for provenance. Catalog visibility and publication belong here. | [migrations/](../backend/apps/foods/migrations/) for schema and data changes. [tests/](../backend/apps/foods/tests/) for identity, queries, permissions, serving options, version publication and migrations. |
| [estimates/](../backend/apps/estimates/) | Use `services.py` for catalog-first interpretation and the proposal lifecycle. Both REST and MCP reach `provider.py`, which uses `spending.py` to check monthly spending before each paid call and record returned usage independently of proposal publication. | Django admin edits [monthly budgets](../backend/README.md#monthly-ai-spending). [MCP reads](../backend/apps/mcp/README.md#ai-spending) use the same ledger. Cross-account reporting requires a separate OAuth grant and staff permissions. Mock the provider in [tests/](../backend/apps/estimates/tests/). |
| [meals/](../backend/apps/meals/) | Owner-scoped diary entries, drafts, daily totals, and saved snapshots of portions, components, sources and nutrients. Preserve the distinction between an unknown value and zero. | [migrations/](../backend/apps/meals/migrations/) for diary storage. [tests/](../backend/apps/meals/tests/) for entries, drafts, snapshots and component graphs. |
| [feedback/](../backend/apps/feedback/) | `services.py` handles public submissions from REST and MCP. `publishing.py` publishes and recovers GitHub issues. `tasks.py` queues and retries work. `triage.py` applies a saved or new classification to the report and its related issues. | [migrations/](../backend/apps/feedback/migrations/) for reports, handoffs and receipts. [tests/](../backend/apps/feedback/tests/) for intake, handoff, retries and triage. |
| [notifications/](../backend/apps/notifications/) | Recipient-scoped notifications, read state and bulk actions. | [migrations/](../backend/apps/notifications/migrations/) for stored notifications. [tests/](../backend/apps/notifications/tests/) for API and service behavior. |

Generate a numbered migration in the owning app when its database schema changes and review its effect on existing records. Put Django cases in the owning `tests/test_<behavior>.py`. Keep shared setup in fixture modules such as `tests/helpers.py`. The estimates package also keeps reusable serving examples in `natural_serving_fixtures.py`.

### MCP

[backend/apps/mcp/](../backend/apps/mcp/) contains the framework, app tools and client package. The shared framework runs inside MacroMapper. The app owns its OAuth grants, scopes, AI spending and durable receipts. Paid tool requests reserve the work before calling the provider, wait outside the database write transaction, and commit publication with its receipt. MCP operations that delete or archive records require explicit, one-use approval from the signed-in user. [MCP guide](../backend/apps/mcp/README.md)

| Location under `backend/apps/mcp/` | What belongs here |
| --- | --- |
| [framework/](../backend/apps/mcp/framework/) | OAuth, discovery, exact proxy trust, ASGI lifecycle and transport. Change the shared framework in FullStackTemplate's `backend/apps/mcp/framework/` first, then synchronize the reviewed changes into MacroMapper. |
| [framework/tests/](../backend/apps/mcp/framework/tests/) | Shared profile, OAuth and transport tests. Maintain these beside the canonical framework and synchronize them with the runtime. |
| [tools/](../backend/apps/mcp/tools/) | App tool signatures in `server.py`, wire models in `schemas.py`, live scope checks in `permissions.py`, read queries in `queries.py`, and mutation definitions and dispatch in `operations.py`. `services.py` owns request reservations, approval, replay and publication with receipts. `results.py` bounds responses. Call the owning Django services directly. `feedback.py` registers the feedback board and posting tools and calls `apps.feedback.services`. |
| [tools/migrations/](../backend/apps/mcp/tools/migrations/) | Migrations for the app-owned execution receipts, confirmations and actor locks defined in `tools/models.py`. |
| [tools/tests/](../backend/apps/mcp/tools/tests/) | Tool tests for discovery, scope and ownership, approval/replay, paid operations, result limits and transport. Exercise the enabled profile as well as the default backend profile. |
| [chatgpt/](../backend/apps/mcp/chatgpt/) | Client listing in `plugin.json`, public endpoint, OAuth client and requested base scopes in `mcp.json`. The packaged connection requests read-only access. The folder's `.gitignore` excludes ZIP exports and local account metadata. |
| [chatgpt/assets/](../backend/apps/mcp/chatgpt/assets/) | The square PNG export of the MacroMapper mark used by the client listing. |

<a id="local-containers-and-production-releases"></a>

## 🚀 Deployment

| Location | What belongs here |
| --- | --- |
| [deploy/](../deploy/) | Local Compose profiles and their common configuration. Edit `compose.hotswap.yml` for source-mounted development, `compose.yml` and `nginx.conf` for standalone HTTPS, and `.env.example` for public sample inputs. The local env and SQLite file are ignored. Workstation HTTPS certificates go in the ignored root `certs/`. Keep local and production instructions together in the [deployment guide](../deploy/README.md). |
| [deploy/production/](../deploy/production/) | App-specific `app.json` declares services, exact trusted gateway, networks, private environment inputs and readiness. `compose.yml` describes MacroMapper's two production services. Update these for an app deployment contract change. [Production guide](../deploy/README.md#-production-releases) |
| [deploy/production/workers/](../deploy/production/workers/) | Infrastructure supplies the host worker modules included in each release bundle. `feedback_worker.py` prepares the Django worker, stops it before the SQLite backup and starts it after web readiness checks pass. The worker runs `triage_feedback` in `backend/apps/feedback/tasks.py`. |
| [deploy/tests/](../deploy/tests/) | Release tests, with shared cases synchronized from Infrastructure. |
| [deploy/tests/unit/](../deploy/tests/unit/) | Isolated release guards, such as timeout handling and readiness outcomes. |
| [deploy/tests/integration/](../deploy/tests/integration/) | Bundle, preflight, Compose and disposable Docker launch tests. MacroMapper's own enabled-profile and issuer expectations live in `test_mcp_app_policy.py`. |

For a change to the shared release process, edit `deploy/build_bundle.py`, `deploy/release.py`, `deploy/tests/` or `deploy/workflow.yml` in **Infrastructure**. Synchronize the copies with Infrastructure's `main`. The [bundle builder](../deploy/production/build_bundle.py) lists the shared tests and renders [.github/workflows/ci-deploy.yml](../.github/workflows/ci-deploy.yml) from the upstream workflow and app policy. Check adoption with `python deploy/production/build_bundle.py --check-parity`. Production ingress and host operations belong to Infrastructure. MacroMapper releases its own images from an owner-promoted `env-prod` revision.
