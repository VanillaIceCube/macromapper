# Changelog

All notable changes to this project are documented in this file.

## 2026-12-24

### Added

- Pull requests now show independent build results and a Clerk Kent review of linked issues, PR details, documentation and changelogs.

### Changed

- Issue and security alert triage now share the `AGENT_HUB_TRIAGE_*` switch, model and reasoning effort. PR review settings and API keys stay separate.
- Operators can track OpenAI usage separately for PR reviews, issue triage and security triage. Configure `CLERK_KENT_REVIEW_OPENAI_API_KEY` for reviews and `ROBOCOP_TRIAGE_OPENAI_API_KEY` for alerts.

## 2026-12-22

### Fixed

- The maintenance guide now links to Agent Hub’s AI review instructions for inspecting evidence and previewing verdicts.

### Changed

- Disabled PR reviews now skip all three reviewers and model calls. Enabled reviews publish directly. CI gates and Dependabot approval requirements still apply.
- Dependabot Policy now listens for the renamed CI orchestrator. The previous CI title is retired.

## 2026-12-21

### Changed

- All three PR reviewers now wait for the same CI checks and receive the same scan reports. AI triage and review jobs share repository read permissions.
- Use `cd-deploy.yml` and `cd-record-deployment.yml` for releases. CI and scheduled CodeQL scans now use Infrastructure’s `gate-codeql.yml`.
- Clerk Kent’s issue workflow adds opened and reopened issues to JudeVerse even when AI triage is off. Use `triage-issues.yml` for manual retries.
- PR reviewers can read CI logs and artifacts through Agent Hub. CI sends lint and test results directly and leaves log collection to the shared reviewer tools.

## 2026-12-20

### Fixed

- Browser Back now closes the navigation drawer, Settings, profile and notifications so you can use the previous page.
- Pulling down slowly from a button at the top of a refreshable page now refreshes the page in mobile Chrome.

## 2026-12-19

### Fixed

- Preserve older diary citations and unverified ingredient adjustments when upgrading saved meals. Historical source labels stay with the logged portion and leave catalog verification unchanged.

## 2026-12-18

### Added

- Mark a day complete or reopen it below the Meal Log, even when the day is empty or has very few calories. Connected MCP clients can read and change the same status. Saving or removing a meal reopens the affected days.
- Show provenance and confidence on individual foods and proposal reviews only. Saved meals and Snacks no longer have a single source or score.
- Log snacks throughout the day in one diary entry below the numbered meals. Review and edit the day's shared 2,000-character note as you add foods. Each meal or Snacks entry can hold 50 foods. Stale drafts stay open for review if another client changes the entry.
- MCP clients that estimate their own foods can include the provider and model alongside citations when creating a public food. MacroMapper records the labels as client-reported and leaves the nutrition unverified.
- Create a food from **My Foods** or directly in **Map Your Meal**, including during AI review. Review the serving, nutrients, ingredients and audience before saving. In the meal editor, the new food joins the draft without saving the meal.
- Build a recipe inside another recipe with **Add ingredient → Create ingredient**. Review the visibility of each new food and save them together. Only the finished dish goes into the meal.

### Fixed

- If a meal or Snacks entry changes while the delete dialog is open, the diary keeps the updated entry and asks you to review it again.

### Changed

- Food labels distinguish MacroMapper estimates, estimates from external AI clients and exact values supplied by users. The same labels appear in the catalog, meal editor and diary.
- Missing nutrient values, adjusted estimate labels and food names now use a regular hyphen throughout MacroMapper.

### Breaking changes

- The catalog and diary use `/api/food-items/` and `/api/meal-entries/`. REST, the web app and MCP use the [current field names](backend/README.md#food-catalog-api) for food identity, serving choices, evidence, meals, revisions and AI spending. Unsupported request fields are rejected.
- Manual foods require explicit visibility. Only homemade foods can be created as private. Earlier private data stays private.
- Saved revision trees and stored verification labels are migrated. Existing meal totals, version identities and source links are preserved. Pending approvals for the preceding contract cannot execute. [Release and recovery](deploy/README.md#food-and-diary-contract-changes)

## 2026-12-17

### Added

- Filter the food catalog by Homemade and credit a recipe creator with an optional byline.

### Fixed

- Meal review retains product codes, including leading zeros.
- Marking a notification read or unread in admin now updates its read time just as it does in the app.
- New nutrition citations require successful retrieval and at least one recorded nutrient value. Estimates with no qualifying source can still be saved.
- Invalid nutrient payloads and ingredients without a current version return validation errors before saving.

### Changed

- Meal items and ingredients now use `food_version_evidence` for the same relationship. Budget and usage fields identify the spending limit, reasoning effort, shared budget and web search count.
- Proposals read the meal title, date, notes and `meal_items` from `current_revision`. Numbered revisions retain the previous meal contents and record the `revision_type`.
- Meal proposals now store `estimation_method` as `catalog` or `ai` separately from the provider.
- New proposal revisions record the meal date with the title, notes and foods. A saved date or notes change now appears in history even when the AI makes no food changes. Deleting a saved meal leaves the original proposal accepted.
- Saved meals, proposals and revisions now store the meal’s `title`.
- Each logged ingredient now has a `MealIngredient` row with its own quantity, nutrition evidence and private edits.
- `MealItem.food_version_evidence` identifies the check used at logging. The catalog uses `FoodVersionEvidence.is_preferred` to select evidence for display. Both logged portions and their ingredients use `portion_key`.
- Logged portions use the current food name and producer, even in older meals. Serving details come from the version used at logging. Saved nutrition totals and ingredient edits stay with the meal.
- Editing nutrition or ingredients in a meal keeps the change in that meal. The original food stays available with its original nutrition and visibility, and My Foods stays free of automatic copies.
- The `FoodIngredient` model records the recipe, ingredient, position and servings. Existing recipes and the catalog API keep their ingredient order.
- `NutritionSource` links each citation to its `food_version_evidence` record and stores its `publisher` and `retrieved_facts`.
- Food evidence now separates `holistic_provenance` from required `nutrient_provenance`. Verified AI estimates retain their AI attribution, and manual entries record the origin of each supplied nutrient.
- Catalog filters and food payloads use visibility (Public or Private), origin, producer and product code. Existing private foods stay private.
- Food, version and evidence records use `signature` for matching. New citations, confidence scores and verification can support the same nutrition without creating another version. A change to how a recipe calculates nutrition still creates a version.
- Each observation keeps its own sources and confidence. The catalog can use stronger evidence while preserving original AI attribution and the evidence used for past meals.

### Removed

- Food migration `0012` permanently removes the old links from private copies to their originals and unused migration metadata. Existing foods, meal records and source citations remain.
- Market and product links no longer split one food into separate catalog entries. Sources still retain regional evidence.

## 2026-12-16

### Fixed

- A failed diary request no longer shows an empty day or zero entries. Retry the request without leaving the selected date.
- The password reset heading fits on one line on narrow phones.

### Changed

- The selection slides between General, Bug and Feature in Send feedback. With reduced motion enabled, it changes immediately.
- The feedback confirmation now uses the app’s colors and keeps View issue within reach on narrow screens.
- Obi-Wan receives the vulnerability and malware results when reviewing Dependabot lockfile updates.
- On phones, Connected Apps shows Revoke below the client ID so long app names have the full row.
- Links on sign-in and account forms have a larger tap area.
- The meal editor confirms when you add or restore a food. The latest removal has an Undo button that stays available while you edit.
- The navigation drawer gives the logo and close button more room. Settings and Send feedback now share a compact header, with a single full-width button to post feedback.
- Choose General, Bug or Feature directly in Send feedback. Settings and feedback now share the same dialog layout.
- Sign-in and recovery pages fit the visible phone screen. Keyboard focus is easier to see across the app.

### Removed

- Reopening Send feedback no longer shows View last issue. View issue remains in the confirmation after posting.
- The frontend lint tools now resolve `minimatch` 11.0.10 without a temporary npm override.

## 2026-12-15

### Changed

- Unread notifications now highlight the entire row, including the action button. Dividers separate errors and individual notifications, and a spinner shows which action is pending.
- A failed meal deletion keeps the named meal in the dialog. Retry deletes that meal, and Cancel leaves it alone.
- If **Mark all read** fails, the error appears above the unread items with a **Retry** button.
- Retry a failed notification action or a Connected apps load in place. After posting feedback, reopen **Send feedback** to find the last issue. Account actions now use **Sign in**, **Create account** and **Sign out**.

- Both Docker images now run Django through Uvicorn. Turning MCP on or off keeps the same server and trusted proxy settings.

## 2026-12-14

### Added

- Each GitHub workflow has a matching test directly in [`.github/tests/`](.github/tests/). The [test command](docs/ARCHITECTURE.md#repository-root-and-github) runs them alongside Infrastructure’s shared CI checks.

### Changed

- Use [agent switches](docs/SETUP.md#agent-switches) for PR review publishing and triage. Public posting now uses `DJANGO_PUBLIC_FEEDBACK_ENABLED` in GitHub Actions and Django.
- [Contributor guidance](AGENTS.md#simplify-the-change) now calls for updating callers together and letting outdated callers fail clearly.
- The [workflow guide](docs/WORKFLOWS.md#new-github-issues) explains when Clerk Kent runs and how to finish triage on an existing issue.

## 2026-12-12

### Added

- Administrators can set monthly meal AI budgets for the shared pool or individual users, choose models including GPT-6 Luna, GPT-6.1 Terra, GPT-6.2 Sol and GPT-6.3 Astra, adjust reasoning through Max where supported, and review estimated spending by month. [Setup instructions](docs/SETUP.md#application-credentials)
- AI estimates can start while the monthly balance is positive. A final call or overlapping calls can exceed the limit. Admin distinguishes paused budgets from exhausted ones and shows unconfirmed requests separately. Manual logging remains available.
- Connected users can check their AI budget and monthly usage through [read-only MCP tools](backend/apps/mcp/README.md#ai-spending). Authorized administrators can grant a connection separate access to spending reports across accounts.

### Changed

- Each app or MCP feedback submission opens a GitHub issue and returns its link. Agent Hub handles triage. If a post times out, check GitHub before submitting again. [Release settings](docs/FEEDBACK.md#production-release)
- Connected Apps now shows the full client ID below each app name, with Revoke beside the name so it stays in reach on narrow screens.

## 2026-12-09

### Changed

- Release checks allow the shared gateway to serve Sabo on its own network. Application containers stay on their existing networks.
- `DJANGO_FEEDBACK_PUBLIC_ENABLED` now controls public feedback on its own. Background triage remains independent.
- The frontend declares `@mui/utils` directly for its accessible labels.
- Notifications now ignore extra board and list metadata while still checking the destination before navigation.
- Clerk Kent can link Mera Mera no Mi Chest issues to related feedback across JudeVerse applications.

### Removed

- Removed PyYAML from the backend development environment.
- Removed the private feedback submission endpoint. Existing reports and approved handoffs remain available in Django admin. Public GitHub feedback is unchanged.

## 2026-12-06

### Fixed

- On mobile, the Meal Diary action and overflow buttons support drawer swipes and pull-to-refresh. Tapping still opens the selected action.
- The Meal Diary responds to a shorter pull and keeps its content steady while the refresh indicator moves. The navigation drawer opens with a shorter left swipe.

### Changed

- MacroMapper feedback keeps its original issue URL when Clerk Kent creates or reuses a shared parent and links confirmed sister issues. Simultaneous reports can create duplicate parents for daily triage to resolve. [Feedback triage](docs/FEEDBACK.md#automatic-triage)

## 2026-12-05

### Added

- The navigation drawer follows a leftward swipe on the Meal Diary before opening or sliding back on release. Swipe right to close it or pull down at the top of the diary to refresh the selected day’s meals and totals.
- Connected MCP clients can open the feedback board and post public GitHub issues with the account owner’s feedback permission.
- MacroMapper records the outcome of each production promotion in GitHub Deployments, linked to its Actions attempt and image digests. [Deployment records](deploy/README.md#github-deployment-records)

### Fixed

- The summary and original feedback on new Clerk Kent issues wrap to fit the page.
- Deployments now restore the host account’s ownership of the uploaded worker directory before validating the release.
- The Python release builder now packages Clerk Kent’s signing key directly. Only the release ID goes to the workflow output.
- Feedback now returns the issue link even if GitHub cannot restore Backlog. Retrying an unchanged report opens the same issue.

### Changed

- The [contributor guide](AGENTS.md#commit-attribution) credits Codex in commit messages after verifying that OpenAI Codex is the active agent and helped make the changes.
- Clerk Kent now links to the parent issue below the submission details. Standalone feedback gets no extra line, and triage no longer posts a separate comment.
- New feedback issues show “PC” instead of “Computer” in the browser and device line.
- Release checks now compare shared deployment files with Infrastructure's `main`. The app manifest no longer needs a commit update. [Release checks](deploy/README.md#release-checks)
- Public feedback returns its GitHub link immediately. A Django worker handles classification and retries. Production pauses the worker before backing up SQLite and checks for missing credentials before stopping the app. [Feedback setup](docs/FEEDBACK.md#production-release)
- Feedback routes, serializers and intake tests now live in the feedback app. The MCP feedback tools and their transport test live with the other connector tools. [Backend architecture](docs/ARCHITECTURE.md#backend)
- The feedback form shows characters remaining below Description starting at 1,500 of 2,000 characters.
- The Send feedback and Settings icons align with the navigation rows and use the same 20 px size.
- Clerk Kent classifies each feedback issue and links it to the best matching open ticket when one covers the same work. A standalone report also receives a Type, Priority, Domain and Size.
- Django controls MCP discovery for the browser. Changing the backend setting takes effect on page reload without rebuilding the frontend. The local Docker example lists editable settings.
- Configuration reviews now trace environment variables to their readers and check that documented overrides take effect. [Contributor guide](AGENTS.md#simplify-the-change)

## 2026-12-04

### Added

- Send feedback opens a centered dialog on desktop and phone. Users can choose General Feedback, Bug Report, or Feature Request. A note below Description links to the public Feedback Board on GitHub. Signed-in users can post feedback, open their issue and retry a failed submission with their draft intact. Historical private reports remain available to authorized staff.

### Changed

- New and reopened issues enter the JudeVerse project through Infrastructure’s reusable Triage Project workflow. [Project intake setup](https://github.com/VanillaIceCube/infrastructure/blob/main/docs/SETUP.md#judeverse-project-intake)

## 2026-12-03

### Fixed

- Connection and approval headings use the app’s dark text color and identify the main content. Long client IDs wrap so Revoke stays visible on phones.

### Changed

- The Meal Diary drawer link can open in another tab and identifies both diary routes as current. Unread notifications include an “Unread” label beside the title.

## 2026-12-02

### Added

- The README includes the meal-mapping demo and illustrated examples of restaurant estimates, nutrition sources, and mobile meal building.

### Fixed

- Bottom notifications center the message, status icon, and close button. Long usernames wrap on narrow screens.
- Updated the frontend lint tools’ locked minimatch dependency to 11.0.10 to address the open pattern-matching advisories.

## 2026-12-01

### Added

- A phone browser test checks that tapping outside the Calendar keeps the editor open and preserves its date.

### Fixed

- The meal editor flags invalid or incomplete dates and requires a valid date before saving a meal or applying an AI adjustment.
- On phones, each Meal Log card aligns the meal number, three-dot menu, and chevron above the title. Both icons sit in their own 24 px buttons. Tap the chevron to open or close meal details.

### Changed

- The Meal Diary shows Today beside the date controls on desktop and inside the calendar on phones.
- Each notification has a separate action to mark it as read. Once read, its trash button deletes it from the panel.
- Frontend component styles use colocated CSS modules that Vitest loads in jsdom. The theme owns document-wide styles, and application suites cover shared test helpers.
- Settings uses the shared responsive dialog with MacroMapper’s theme. Account preferences load when the dialog opens.
- Frontend tests check unread notification styling through the rendered menu. The diary date picker also has a phone touch regression test.
- Meal Log gives saved meal titles the full card width. Open the ellipsis menu to edit or delete a meal. The adjacent chevron opens the food list on phones and toggles all visible food details on desktop. [#519](https://github.com/VanillaIceCube/macromapper/issues/519)
- Expanded foods and recipes share a left-edge highlight in the Meal Log and meal editor. In Edit Meal, tap the food header to expand its details. On phones, the ingredient shortcut sits immediately left of the chevron and opens the recipe.

## 2026-11-30

### Added

- Select a food’s ingredient count to open its recipe. The breadcrumb shows the active recipe’s calories and takes you back to the meal or a parent recipe. [#519](https://github.com/VanillaIceCube/macromapper/issues/519)

### Fixed

- Clicking outside the meal date calendar keeps the meal editor and its draft open.
- The breadcrumb menu for earlier recipes uses the app theme on desktop and mobile. [#519](https://github.com/VanillaIceCube/macromapper/issues/519)

### Changed

- The Meal Diary and meal editor use the shared `Calendar` component with MacroMapper’s mineral and cream colors. The month and year menus support keyboard navigation on desktop and a compact layout on phones.
- Edit quantity, serving unit and calories inline in Map Your Meal and Edit meal. Open Details to edit an ingredient’s macro grams or inspect its sources. Each row has a trash button. Undo restores the last removal. [#519](https://github.com/VanillaIceCube/macromapper/issues/519)
- Meal Log keeps each food’s portion, calories and macro bar visible when its details are collapsed. [#519](https://github.com/VanillaIceCube/macromapper/issues/519)

## 2026-11-29

### Added

- Open Settings from the navigation drawer. The account settings API and scoped MCP tools share the same empty preference set. [#515](https://github.com/VanillaIceCube/macromapper/issues/515)
- Document when to use Context7 and how to set up Playwright MCP for local browser checks. [Contributor guide](AGENTS.md) · [Playwright MCP setup](docs/SETUP.md#playwright-mcp)

### Fixed

- Right-align the Meal Diary calendar with its date control. Center the month and year between the navigation arrows and show adjacent-month dates in a muted color to complete each week. [#255](https://github.com/VanillaIceCube/macromapper/issues/255)
- Show account Settings in the navigation drawer only while signed in.
- Align the wordmark with the compass in the header and drawer, and line up the header controls with the diary card. [#519](https://github.com/VanillaIceCube/macromapper/issues/519)

### Changed

- Daily Summary shows the Macro Balance arc and every meal’s calorie total, daily share and macro mix. Bars scale to the highest-calorie meal, with slim rows on phones. [#519](https://github.com/VanillaIceCube/macromapper/issues/519)
- Meal Log keeps fiber, sodium, sugar and cholesterol beneath each saved meal’s arc. On phones, expand a meal to see its foods or use the edit and delete controls beside its name. [#519](https://github.com/VanillaIceCube/macromapper/issues/519)
- Map Your Meal shows the catalog beside the draft on desktop and in Find food and Your meal tabs on phones. Portion edits update the chart and totals. Saved meals show their provenance and confidence. [#519](https://github.com/VanillaIceCube/macromapper/issues/519)
- The header and sidebar use “Meal Diary.” On phones, Go to today is in the calendar so the date arrows stay in place. [#519](https://github.com/VanillaIceCube/macromapper/issues/519)

### Removed

- Remove the diary and drawer taglines, introductory sign-in copy and visible Login heading. [#519](https://github.com/VanillaIceCube/macromapper/issues/519)

## 2026-11-28

### Added

- Map repository file placement and document contributor agreements for readable code, focused documentation, ownership and parity across JudeVerse. [Architecture](docs/ARCHITECTURE.md) · [Contributor guide](AGENTS.md)
- Document issue fields, relationships and status changes around a plain description. [Ticket structure](docs/TICKETS.md)
- Diagram GitHub pipelines by trigger and document automation upkeep. [Workflows](docs/WORKFLOWS.md) · [Maintenance](docs/MAINTENANCE.md)
- Document local setup and optional production checks with the DigitalOcean Docker Agent. [Setup](docs/SETUP.md) · [Verification](AGENTS.md#-verification)

### Fixed

- Correct the connector guide’s approval rules for edits, paid estimates and deletions. [MCP permissions](backend/apps/mcp/README.md#available-capabilities)

### Changed

- Summarize every applicable pull request check in `Required CI` and align the required check list with the other JudeVerse apps. [Branch protection](docs/SETUP.md#main-branch-required-checks)
- Link the workflow guide to the shared CI and manual alert instructions, and fix references to meal-estimate settings and the frontend dependency override.
- Use the repository’s `AGENT_HUB_PUBLISH_REVIEWS` setting to control native PR review publication.
- Collect food identity, portions, evidence and saved-meal rules in the backend guide. Link to them from the frontend and MCP guides.
- Combine local Docker, production releases, verification and recovery in the [deployment guide](deploy/README.md).

## 2026-11-27

### Fixed

- Fix Dependabot policy failures when CodeQL skips an unaffected language.
- Restrict AI review requests to the generated review context and security-alert files.
- Extract the verified Actionlint binary into a fresh runner directory on each install.

### Changed

- Follow the `main` branches of Infrastructure and AgentHub for shared CI updates.
- Call Infrastructure for deterministic CI and Dependabot policy, and AgentHub for reviews and alert triage. Keep the application triggers, production release and test suites here.
- Schedule CodeQL ticket updates at midnight Pacific alongside vulnerability and malware ticket updates. The default-branch CodeQL scan runs independently.

## 2026-11-26

### Changed

- Update the shared release source pin to the equivalent Infrastructure commit after its history rewrite.
- Link RoboCop tickets to their alert-tracking peers and replacements, and support a designated parent issue.
- Track security alerts through their source references and native fields, preserve issue labels, and assign a primary Domain even when alerts span components. Use the GitHub issue closure timestamp for completion.

## 2026-11-25

### Changed

- Track security alerts in native GitHub Issues using RoboCop's existing installation token and repository issue fields. Create remediation tickets as Bug, assign the Domain from affected files, and record relative effort as Size.
- Update CodeQL to 4.39.4, Dependency Review to 5.0.1 and GitHub App token creation to 3.4.0. Restore Dependabot updates for the PyYAML development pin and lock 6.0.4.
- Adopt jest-dom 8 and Gunicorn 27.0.1. Refresh the Python 3.12 Bookworm image digest, keep future Docker updates on that Python line, and defer TypeScript 7.0.x for ESLint compatibility.
- Save SQLite and both existing app containers before migrations and stop both services on a failed deployment health check. Match the shared CI workflows.
- Compare the shared launcher, tests and workflow directly with the Infrastructure commit in `deploy/production/app.json`.
- Rename the GitHub automation guide to `.github/_README.md` so the repository homepage shows the root README.

### Removed

- Remove the unused helper for manually merging shared catalog foods. Previously merged foods and their saved meal references remain readable.

## 2026-11-24

### Added

- Run the shared Gitleaks secret scan on pull requests and pass its result to RoboCop.

### Fixed

- Install the hash-pinned uv wheel directly so Python checks can start on hosted Linux runners.
- Supply the legacy malware scanner’s pinned semver dependency and include automation lockfile changes when the PR base predates the scanner migration.
- Pin application deployment parity checks to the Infrastructure commit that supplies the updated workflow template.
- Require the current auto-merge run's pending Dependabot Policy check before enabling native auto-merge.

### Changed

- Organize GitHub automation tests by implementation name and check that each top-level suite has a matching source.
- Allow Dependabot to accept a skipped file-specific check when the changed-file list is empty.
- Use the automation manifest for the CI Node version. A frontend-only manifest edit selects the frontend checks independently of automation tests.
- Standardize GitHub automation programs and tests on JavaScript and move saved test data to `.github/fixtures/`. Use verb-first action and script names with matching entry files and dedicated tests.
- Group GitHub automation by how it runs. Standalone programs live in `.github/scripts/` alongside workflows, reusable actions and tests. Pull-request CI checks the layout.
- Simplify lint, test and security gates, consolidate CodeQL pin validation, and use Dependency Review’s native diagnostics.
- Check changed public npm and PyPI lockfile versions against GitHub and OpenSSF malware advisories before merging.
- Require explicit workflow-level permissions, compare proposed write grants with the exact base commit, and verify them again using reviewed default-branch code.
- Raise existing security groups to at least P1 for unknown source severity.
- Run full CodeQL scans and Dependabot alert tracking daily at midnight Pacific. Track CodeQL alerts after the scheduled scan succeeds.
- Run CodeQL for scoped pull requests, daily full scans, and manual requests, and skip duplicate scans after merges to main.
- Include Dependabot findings of every severity in grouped Project issues. Critical findings raise priority to P0 and high findings to at least P1.
- Limit reviewer lockfile exclusions to the regular frontend npm lockfile, align CodeQL evidence and narrow CI permissions.
- Align test-gate paths, frontend build sequencing, backend test profiles, and automation checks across the app repositories.
- Rename the hot-swap Dockerfiles and their matching ignore files to mirror compose.hotswap.yml.

## 2026-11-23

### Fixed

- Label the OAuth client ID correctly on the Connected Apps consent and approval screens.
- Preserve the open meal draft, catalog filters, and loaded diary when the access token refreshes.
- Ignore late authentication responses after leaving the form or changing sessions.
- Reject unreviewed gateway network attachments during app release preflight while allowing approved companion routes to be absent; retain app-specific network and trusted-peer checks.
- Explain why failure-reporting stream errors preserve the original release outcome.

### Changed

- Cancel older CI runs when a new run starts for the same pull request.
- Install the pinned Actionlint release directly in the CI workflow.
- Inline CI validation and reporting in the workflows that use them.
- Remove the automated production promotion comment workflows.
- Remove the generated CI workflow inventory and its architecture drift check.
- Review GitHub Actions write permissions in workflow PRs and remove the separate approval file.
- Give each of the four authentication forms an accessible name.
- Match the meal editor’s reading and keyboard order to its visible sections.
- Give unnamed diary entries and drafts a numbered name without calling AI.
- Require `food_item_id` for catalog food references in REST and MCP mutations and use it in the meal editor.

## 2026-11-22

### Changed

- Use `anymail.backends.resend.EmailBackend` directly in the repository Actions `DJANGO_EMAIL_BACKEND` variable.
- Select the verified saved app controller and policy automatically for rollback; preserve their original readiness through recovery and later deployments while retaining explicit database choices and deployment locks.
- Limit production preflight policy to this app's route networks and exact trusted peers; Infrastructure retains full-host topology checks.
- Add readable production release and recovery progress, failing-step context, command exit codes and private-record pointers from the shared engine; preserve transaction order and private subprocess output.
- Put routine production release and recovery steps first in the existing guide; retain detailed setup, migration history, commands, section links and operational prerequisites in the same README.
- Rename local deployment files to `compose.yml`, `compose.hotswap.yml`, `.env.example` and `nginx.conf`; update setup, validation and test references while preserving configuration and runtime behavior.
- Align local Compose descriptions, readable startup-command formatting and environment-example sections across applications; preserve app-specific identities, isolated subnets and MacroMapper AI settings.

### Removed

- Stop recopying retired root-level Compose, proxy, script and environment files into new recovery sets; retain effective runtime, matched previous releases and SQLite recovery data.
- Remove the incoming port-policy fallback for recovered releases without a saved policy; require their checksummed accepted policy instead.
- Remove retired Resend backend-name conversion from Django settings and the shared bundle builder; new production bundles require an explicit maintained Anymail or SMTP backend.
- Remove the unused deployment root hint, repeated frontend build-argument selector and completed parity-checker cleanup migration.
- Remove repeated frontend proxy headers and combine matching backend routes while retaining redirects, query strings and existing API timeouts.

## 2026-11-16

### Fixed

- Guard standalone HTTPS routing for Django admin and DRF static assets so they continue to reach the backend instead of the frontend fallback.
- Keep the production release guide's source pin and canonical links aligned with app configuration, and reject documentation drift during repository validation.
- Remove the retired consumer parity checker only after successful shared-source synchronization; preserve it on failed validation and reject unsafe cleanup paths before writes.
- Clarify missing-only SQLite initialization and file checks before either local Compose profile starts, preserving existing databases.

### Changed

- Align production Compose layout and operational comments across applications while preserving existing service, network and port behavior.
- Align production release guides across applications with consistent configuration, authorization, recovery, MCP, maintenance and verification guidance while preserving app-specific policy and onboarding safeguards.
- Align MCP enablement with the shared environment switch, preserve exact ASGI proxy trust while disabled, and retain explicit application enablement policies.
- Align local deployment profiles across applications: loopback-only ports, private backend networks, exact proxy trust, Uvicorn/Vite reload, matching MCP/browser origins and streaming routes, safe forwarded headers, cache controls and local setup instructions.
- Fold shared release verification and synchronization into the existing bundle builder; keep CI/deployment parity gates and store the immutable Infrastructure source pin in the existing app configuration.

### Removed

- Remove obsolete `DJANGO_FORCE_SCRIPT_NAME` support and its example/release-policy fields; retain unprefixed application and static URLs.
- Remove the standalone release parity checker and per-application shared-source JSON file while retaining their automated checks.
- Remove the optional local certificate PowerShell helper and document direct certificate generation for standalone local HTTPS.

## 2026-11-15

### Fixed

- Reject malformed notification display, identity, read-state and navigation fields before publishing list or mark-read results; preserve usable header controls, cached rows and retries.
- Resolve header, navigation drawer and authentication logos against Vite's base URL so prefixed deployments load the existing public artwork.
- Discard JWT refresh results after logout or a new login, align post-refresh session expiry, and preserve pending connection navigation.
- Validate notification lists before rendering and retain usable error and retry controls.
- Release meal save and estimation controls after network failures while preserving drafts; ignore stale daily diary responses after date changes.
- Return a newly signed action ticket after approval so the existing Cancel control works immediately without reloading; preserve the original action expiry and reject stale tickets.
- Verify the backend production/development uv bootstrap against reviewed binary wheel hashes for every platform in the pinned Python base; reject altered artifacts and source distributions across all three applications.
- Disclose delegated MCP changes, permanent deletions and paid AI access accurately on OAuth consent; preserve host consent/safety controls, require separate app approval for archive/deletion, and retain read-only default grants.
- Remove the meal/estimate service import cycle by keeping actor-scoped reviewed draft saving with proposal orchestration; REST and MCP share the same authorization and transaction boundaries.
- Verify the CI uv bootstrap against a reviewed wheel SHA-256 before installation across all four repositories; reject unsupported runner targets and source distributions.
- Return structured reconnect guidance for expired or under-scoped MCP connections while keeping object denials separate and sanitizing unexpected failures.
- Align authentication request validation, duplicate-registration handling and exact password preservation across applications; reject malformed reset credentials with HTTP 400 and roll back failed signup onboarding.
- Require a nonblank production signing key consistently.

### Changed

- Centralize reactive frontend session ownership and notification lifecycle handling, isolate account changes and stale async results, and lazy-load route pages with usable loading and reload recovery across the shared application family.
- Make the Field Atlas theme the source for global palette, nutrient, radius and derived CSS tokens; move shared focus and app-bar styling into Material UI defaults while preserving contextual layouts and accessibility rules.
- Add direct authentication-shell, nutrition-card and macro-bar regressions; separate meal-item adapter and tree coverage while retaining public API workflows.
- Pair frontend tests with the owning source basename and extension, consolidate behavior and integration cases without losing coverage, and align applicable shared regression checks.
- Use semantic authentication and Connected Apps links, align common frontend dependency ranges, and standardize Vite environment, router base and build-output configuration.
- Execute MCP additions, field/item edits and paid AI directly under their scopes with durable UUID receipts/reservations; require separate signed-in app approval only for archive/deletion: exact signed previews, five-minute expiry, token/owner/client binding, cancellation, stale-state rejection and durable one-use execution. MCP bearers and caller booleans cannot approve.
- Clarify and regression-test MCP token scope resolution: omitted or blank scope continues to require the application's baseline scope, with identical framework coverage across applications.
- Raise the complete source-diff limit for all three AI reviewers to 2 MB (2,000,000 bytes) across all four repositories; preserve fail-closed incomplete reviews and all other context, token and model settings.
- Expose 16 read/direct-execute/optional-prepare/confirm tools retaining all 19 actions; automatic UUIDs recover saved outcomes and paid reservations prevent duplicate provider calls. The existing Connections screen hosts trusted approval with framing protection.
- Separate MCP permissions, action dispatch, authenticated services, actor-scoped queries and bounded results; retain private Confirmation state and add durable receipts through the existing unreleased migration.
- Use `services.py` consistently for actor-scoped domain business operations and name proposal recipe-tree helpers `recipe_edits.py`; REST and MCP share those services.
- Share actor-scoped catalog, diary, proposal and notification operations directly between REST and MCP; remove synthetic REST requests/viewset calls while retaining ownership, paid-provider guards and bounded-result behavior.
- Organize backend tests into owning `tests/` packages with descriptive behavior names and fixture-only helpers; group estimates by recipe, catalog, proposal and natural-serving behavior, and separate MCP catalog operations from approval, execution and replay checks while preserving discovery/coverage.
- Use Django OAuth Toolkit's built-in MCP client registration, remove custom management commands and document explicit public-client onboarding and validation behavior (#428).

### Removed

- Remove the obsolete static-file storage selector while preserving current storage behavior.
- Remove catalog audit/consolidation management commands and their command-only tests and instructions; retain domain services and historical data.

## 2026-11-14

### Fixed

- Distinguish the frontend router basename, Vite asset base and API origin in configuration guidance; retain domain-root deployment behavior.
- Correct the frontend route guide: `/` and `/diary` both show the protected meal diary.
- Use Vitest globals in the flat ESLint configuration instead of allowing Jest-only globals.
- Pin the production frontend builder to the existing multi-platform Node 26 digest used by frontend development.
- Reject unsafe paths, symlinks and duplicate members in exported ChatGPT ZIPs, bound archive expansion, and cover hostile exports with offline regressions.

### Changed

- Standardize README heading emojis, sentence case, reference labels and Markdown spacing while preserving substantive content, code examples and existing anchors.
- Move the author's original note from the frontend guide to the project README, preserving its wording.
- Move frontend connection contracts into session guidance and product intent beside route behavior; keep related guides as final navigation.
- Align frontend npm commands: production builds run strict lint first and `lint:fix` applies available lint fixes.
- Document frontend API configuration through development Compose and production build arguments, and exclude local frontend env files from Docker build contexts.
- Rename shared frontend test support to `src/test-helpers/`, retain application and feature tests beside their implementation, and preserve application-specific helper behavior.
- Consolidate shared frontend test setup, helpers and suites under `src/tests/`, update imports and discovery paths, and retain App, startup and feature tests beside their implementation.
- Replace mocked frontend startup wiring checks with real React entry-point integration coverage for the signed-out login route, isolated state and blocked network access.
- Consolidate global styles in `frontend/src/index.css`, remove the redundant app stylesheet, and preserve the Atlas theme, shared controls and reduced-motion rules.
- Group frontend Dockerfiles and Nginx configuration in `frontend/docker/`; update Compose, build workflows and Docker dependency discovery while retaining the frontend build context.
- Resolve favicon, Apple touch icon and web manifest URLs through the Vite base URL for consistent public asset paths.
- Align the default ChatGPT listing with its read-only OAuth grant and document explicit configuration and new consent for broader variants.
- Export ChatGPT artwork as a square binary PNG instead of embedding its raster data in SVG, preserving its appearance while keeping the complete PR within review limits.
- Consolidate durable documentation into existing owning READMEs, move the active CI inventory beside workflow guidance, and repair links and architecture regressions.
- Restore consistent changelog titles, chronological dates, ordered categories, and spacing while preserving historical entries.
- Align shared agent instructions across the repository family while preserving application-specific contracts and Infrastructure authorization controls.
- Move active CI helpers into `.github/tools/`, browser helpers beside `frontend/e2e/` journeys, and the MCP checker into `backend/`; update callers, path filters, regressions, and owning guides while preserving existing checks and isolation.
- Move the local certificate helper into `deploy/`.
- Consolidate MCP framework, tools and ChatGPT guidance into one `apps/mcp/README.md`, preserving permissions, tool catalogs and connection instructions.
- Replace the custom Resend backend with pinned django-anymail, preserving existing credentials, backend selectors, bounded timeouts and password-reset privacy while removing the temporary email wrapper package.
- Separate provider email delivery into `apps/email/`, keeping password-reset behavior and privacy coverage in authentication.
- Group Django application packages under `backend/apps/`, group shared MCP `framework/`, application `tools/` and `chatgpt/` packaging under `apps.mcp` and project configuration to `backend/config/`, preserving existing app labels, database tables and migration identities.
- Move backend/frontend Docker exclusions beside each production/development Dockerfile using Dockerfile-specific ignore files while preserving build contexts and frontend configuration inputs.
- Replace Conda and requirements-file setup with uv-managed environments, Python 3.12 declared in `pyproject.toml`, committed dependency locks, and synchronized CI/Docker tooling (#426).
- Group backend Dockerfiles in `backend/docker/`; update Compose, build workflows and Docker dependency discovery while retaining the backend build context (FullStackTemplate #337).

### Removed

- Remove the unused shared AI-review publisher error binding and synchronize the release builder without its unused origin constant to Infrastructure source `15b9bdfaf7530de4979dce0ee3cef6baffa814ac`.
- Remove unused exports from internal meal conversion, nutrient calculation, authentication, and theme helpers, plus the unused activity color token.
- Remove the obsolete `STATICFILES_STORAGE` declaration ignored by Django 6; preserve the existing active static-file storage behavior.
- Remove the unreferenced primary-color CSS alias; retain the Field Atlas tokens used by the application.
- Remove centralized frontend lint-configuration, theme/MUI compatibility and domain-architecture suites and their unused direct `@babel/parser` dependency; preserve shared support and all colocated application, component and service tests.
- Remove the custom frontend development entrypoint and automatic dependency reinstall; start Vite directly and install changed dependencies manually in the development container.
- Remove frontend end-to-end suites, Playwright configuration and dependencies, browser-test helpers and CI jobs; retain component, backend, action-local and shared release checks.
- Remove the root `scripts/` folder and retired production deployment/bundle compatibility stubs.
- Remove duplicate documentation indexes, redirects, stale narratives and historical receipts after preserving useful contracts. Remove obsolete tour, design and visual-receipt screenshots; retain the author’s original note in the frontend guide.
- Remove the root `tests/` directory and its CI invocations; retain backend, frontend/browser, action-local, and shared release suites.
- Remove unused MCP framework source-pin and hash-manifest metadata; retain coordinated source review and runtime tests.
- Remove the local ChatGPT package/listing builders and their test modules; retain source manifests/artwork and ordinary/MCP runtime checks.
- Inline the production server selection in the Dockerfile and remove the standalone server launcher, preserving MCP enablement and Gunicorn worker/thread/timeout settings.
- Remove the standalone shared MCP framework checker and its CI invocation; retain framework source pins, manifests and backend/MCP test profiles.

## 2026-11-13

### Changed

- Standardize root ignore rules across the repository family for local environments, builds, caches, test reports, databases, and certificates; keep configuration examples and dependency lockfiles visible.
- Standardize GitHub documentation across the four repositories: setup in `.github/README.md`, workflow behavior in `.github/workflows/README.md`, and shared reviewer/action contracts in `.github/actions/README.md`.
- Consolidate current backend, frontend, and style guidance into the existing folder READMEs; remove separate reference/style files and historical duplication.
- Standardize ChatGPT package metadata, artwork, offline validation, portable archives, and existing-listing overlays under `backend/app_mcp/chatgpt/` ([FullStackTemplate #324](https://github.com/VanillaIceCube/FullStackTemplate/issues/324)).
- Rename the shared MCP Python package to `app_mcp`, consolidate source pins and hashes beside it, and retain its existing Django app label and OAuth behavior ([FullStackTemplate #324](https://github.com/VanillaIceCube/FullStackTemplate/issues/324)).
- Reorganize the main README as a project introduction with folder guides; consolidate setup, API/workflow references, scripts, tests, and documentation indexes with consistent emoji headings.
- Move shared MCP documentation beside the framework, retain legacy guide links, and make application MCP and plugin guides discoverable from the backend.
- Align the license text, formatting, and 2025-2026 copyright with FullStackTemplate and the other application repositories.

### Removed

- Delete historical Batch 2/3 parity reports and hash snapshots, completed authentication adoption audits, and the estimates test-preservation audit; remove obsolete links without moving or consolidating documentation.

## 2026-11-11

### Added

- Food-specific natural serving sizes, immutable shared estimate evidence, canonical food/version fingerprints, and an explicit dry-run duplicate consolidation command that retains historical references (#258, #70).

### Fixed

- Support validated AI ingredient moves across composite and meal levels, nested quantity edits, and durable hierarchy snapshots without duplicate ingredients (#256).
- Represent consumed recipe fractions on the composite parent while retaining full-recipe ingredients and full separately consumed add-ons; reject conflicting edits and honor explicit exclusions (#257).
- Separate generic food names from size descriptions; selecting food-specific sizes preserves count and recalculates nutrition, and selected sizes survive diary save/reload (#258).
- Reuse canonical shared foods and equivalent versions across repeated estimates, choose the current version deterministically, and preserve genuine private overrides (#70).
- Reject nutrition-empty shared foods while retaining legitimate partial values and zeroes; add a read-only catalog audit with explicit-ID quarantine that preserves diary/version history (#92).
- Require estimation research and retain matched official source, serving and nutrient evidence, with distinct missing-source and retrieval-failure outcomes (#77).
- Preserve source-level classification, official parent values and AI component evidence across proposals, catalog reuse and diary snapshots; show mixed/partial evidence and clear verification after user edits (#69).
- Keep successful MCP nonpaid meal mutations committed exactly once when expanded output exceeds the existing node/byte limits; return an explicit bounded receipt instead of rolling back a valid write (#393).
- Adapt diary and meal-item page sizes to the output budget, expose accurate summary/truncation markers, and direct oversized single-item review to the saved meal in MacroMapper (#393).
- Validate draft catalog references and components during MCP preview, explain the separately confirmed personal-food creation step for manual foods, and return safe actionable confirmation errors (#394).
- Update MCP test fixtures to import from the estimates helper module after decomposition, and correct root-level Django test commands to discover the full backend suite.
- Handle non-JSON Connections API responses with safe HTTP status errors, preserve structured OAuth errors, and reject invalid success payloads without exposing response bodies. Reuse the existing safe parser and cover consent, listing, revocation and session recovery regressions ([shared rollout](https://github.com/VanillaIceCube/FullStackTemplate/issues/311)).
- Keep responsive Diary layout assertions compatible with jsdom 31 CSSOM whitespace and viewport-aware computed styles, preserving mobile and desktop layout checks.
- Refresh transitive development-only Zod to 4.6.7 to resolve GHSA-mrhx-c7xc-m3w5.

### Changed

- Organize all 59 estimates tests into focused proposal, adjustment, admin and provider modules with shared fixtures, preserving their assertions, decorators and subtests. Document Django discovery and the test-preservation inventory.
- Expose meal-item and nutrition domain entry points for frontend consumers; enforce public UI imports, unique exports, UI independence and acyclic dependencies in architecture tests.
- Align transitive Babel core 7.29.13 and its compatible helper patches with Notoli and FullStackTemplate while retaining the separate direct Babel parser 8 dependency.
- Upgrade the frontend test environment to jsdom 31.
- Upgrade all CodeQL init/analyze entry points atomically to v4.39.3 and regenerate the checked workflow source inventory.
- Synchronize the pinned Infrastructure release standard for docker/login-action v4.8.0, including the canonical action-upgrade parity regression, and refresh the workflow source inventory.

### Removed

- Remove retired Jules notebooks, persona prompts and active operating instructions after the linked PRs merged and a fresh open-PR inventory passed (#368); preserve general maintenance guidance, historical evidence and independent CI/security/release controls.

## 2026-11-07

### Added

- Add mobile/desktop date, Food & Servings and meal-review presentation checks using isolated browser fixtures, and restore the earlier food-alignment unit regression.

### Fixed

- Anchor the browser-native Meal Diary date picker to its existing visible trigger instead of an offset 1x1 input. Preserve the restored navigation alignment and compact button widths, Food & Servings alignment and empty-date safety; add production-build/mobile anchor and picker-opening regression coverage.
- Keep a valid diary date when the native input is cleared, preventing the next-day action from throwing and blanking the page.

### Changed

- Record the cancelled coordinated rollback and clarified #382 visual restoration: keep the pre-#377 date-control alignment, sizing and placement while preserving its independent date safety guard, earlier Food & Servings functionality and all security/release safeguards. Historical batch/rollback evidence remains; #255/#200 are not declared accepted by this source change.
- Revert product batch #377 after owner-reported site-wide regressions, restoring the previous diary date controls while retaining the earlier Food & Servings heading/alignment implementation. The minor date-picker defect may return as the accepted recovery tradeoff.
- Withdraw the batch acceptance and remove its added visual test command, fixture suite and batch-only unit assertions. Retain the original investigation/screenshots below as historical evidence; preserve all preceding security and release safeguards and current application data.

## 2026-11-06

### Added

- Managed production-promotion impact summaries from the actual current target comparison, with bounded metadata, owned-comment updates and race/permission coverage.
- Source-linked Mermaid CI/CD architecture and checked per-repository workflow/action inventories, preserving application and gateway trust differences.
- Bounded, attributed human discussion context and conservative App-owned reviewer follow-ups, with adversarial, stale-head, idempotency and permission regressions.
- Safe Responses token/latency evidence, dated partial cost estimates and validated owner configuration/recovery controls; existing Luna model selection is preserved.

### Fixed

- Anchor the native diary date picker to the visible date button and keep date
  navigation at the right edge on phones, tablets, and desktops.
- Add regression coverage for the existing Food & Servings heading and full-cell
  centering of calories, confidence, and provenance, including wrapped context.
- Restore security-alert action loading by resolving repository variables in caller workflows and passing validated explicit composite inputs.
- Cover default, empty, explicit and invalid configuration plus empty/nonempty mocked alert pipelines and all three caller contracts.
- Transactional email failures now expose safe categories/status codes without exception payloads, tracebacks or recipient/token data; reset responses remain generic.
- Resend requests use a finite bounded timeout, with explicit safe fallback and mocked coverage for failure policy and both fail_silently modes.
- Architecture guidance no longer presents completed reviewer credential migration or obsolete test/runtime assumptions as future work.
- Reviewer ownership no longer falls back to persona-name matching; old-head verdicts are rejected and writer runs serialize.

## 2026-11-05

### Added

- Shared isolated authentication browser tests with disposable data and local-only reset mail.
- Repository syntax/Compose validation and mocked request/history/lint attribution coverage.
- Shared development dependency lifecycle regression for fresh, unchanged, changed and failed installs.
- Immutable workflow-policy and bounded changed-version malware regression coverage.
- Evidence-based Python malware scanning decision and shared release upgrade regression.

### Fixed

- Preserve early, failing and late CI diagnostics within bounded reviewer context and failure artifacts.
- Missing or invalid dependency evidence now fails PR malware review visibly.
- Bound malware classification to repository source advisories instead of scanning the global catalogue.
- Recover the exact structured concurrent-close response only after verifying saved lifecycle state and body.
- Recover omitted alert refs deterministically and interrupted Project synchronization without duplicate issues or resetting planning.
- Retry inconsistent exact-head Dependabot check readiness safely and route signed SHA-only Action updates to manual review.

### Changed

- Use bulk form setup for validation/API unit cases while retaining typed happy paths and assertions.
- Pin development Node/Miniforge multi-platform image digests and refresh frontend dependencies only when manifests change.
- Explicit scanner/path-filter grants support read-only repository defaults; unused orchestration issue writes removed.
- Adopt the reviewed Infrastructure release template/test contract with readable Action versions.

## 2026-11-03

### Fixed

- Collect usage evidence for every Dependabot dependency and use each major update's own versions and ecosystem for upstream release evidence.
- Preserve independent AI review findings during duplicate suppression and require valid HTTP(S) sources in major-upgrade briefs.
- Verify the accepted and incoming frontend port policies independently during production releases.

## 2026-11-02

### Fixed

- Enforce configured password validators before registration, including similarity to the final username/email; reject non-string passwords without creating users.
- Prevent concurrent auth submissions, preserve request headers through JWT refresh, and remove stale/blank session profile fields.
- Make notification loads retryable, preserve failed actions for retry, and disable overlapping item/bulk actions through response parsing. Bulk operations use explicit transactions.
- Hold native Dependabot auto-merge behind a required policy result for each head; validate signed group metadata, paginate all open dependency alerts and support configured reviewer bot identities.
- Reject missing or invalid AI reviewer events instead of converting them into successful comments; adopt the canonical persona/fork/verdict regression suite.
- Adopt FullStackTemplate protected Dependabot auto-merge and atomic CodeQL regressions, requiring current-head approvals, live protected-branch checks and idempotent native activation; remove the PR-token merge path (FullStackTemplate #240).
- Resolve the transitive minimatch advisory with a scoped modern-version override and regenerated frontend lockfile; document parent API compatibility and removal checks ([FullStackTemplate #267](https://github.com/VanillaIceCube/FullStackTemplate/issues/267)).

### Changed

- Group all CodeQL action entry points in coordinated Dependabot version and security updates while preserving existing schedules and review gates ([FullStackTemplate #271](https://github.com/VanillaIceCube/FullStackTemplate/issues/271)).

## 2026-10-31

### Fixed

- Keep MCP proposal lists and review reads available after large paid estimates: return summary lists and paginated current items without repeated revision snapshots, preserve one-use confirmations, and provide sanitized diagnostic references for tool failures (#339).

## 2026-10-30

### Added

- Implement app-owned MacroMapper MCP/OAuth with separate read, confirmed-write and paid-estimate permissions, existing-account consent and Connected Apps revocation; reuse the canonical framework and application services.

### Changed

- Enable the reviewed MacroMapper MCP production profile and frontend connection UI with exact existing gateway trust, metadata/challenge readiness, additive OAuth/confirmation migrations and retained disabled-controller recovery for first activation.
- Synchronize the canonical release test pin to `a6712af44a65efbe349daf2d215bb1ca638b3a9e`, covering app-owned enabled MCP policy without changing the shared deployment controller or workflow.
- Use GPT-6 Luna for all OpenAI PR reviewers and security-alert grouping while preserving existing review gates, isolated credentials and token budgets.
- Remove the unreleased central MCP resource, shared-issuer credential requirements and enabled rollout policy; restore app-owned optional OAuth scaffolding with MacroMapper MCP disabled and meal/nutrition MCP deferred. Preserve website, REST, AI estimation and existing production history.
- Reconcile existing production merge history into main without changing runtime source; document main-first reviewed releases, back-merging exceptional production fixes and intentional release lag while MCP activation dependencies remain pending.

## 2026-10-29

### Added

- Prepare optional MacroMapper MCP food search, meal diary and nutrition totals, plus scoped, explicit preview/one-time confirmation for meal creation and replacement using existing snapshot validation; source defaults stay off and production activation awaits coordinated issuer/client/ingress acceptance.
- Add fixed central-issuer bounded introspection, explicit links to existing active users, ownership isolation, additive link/confirmation migrations, negative security/transport tests and client/recovery instructions.

### Fixed

- Adopt the same reviewed Infrastructure release fixture pin `ee9c0d40421a8b3f4886340b188a21e86c6429cf` across all consumers, including exact app-mode topology and metadata content-type checks.
- Lock meal/catalog state throughout MCP confirmation, including an early SQLite writer barrier, with real concurrent website-edit/catalog-update tests that preserve the newer committed data.
- Prepare and test a separately staged disabled-policy rollback tool so a failed first enabled rollout can restore its captured disabled backend without incompatible MCP readiness, immutable-bundle edits or bypassing the failure barrier.

### Changed

- Adopt canonical MCP source `5a9294d550ec946a51b34bb2438a6c04ecc13461` for the external-issuer seam; preserve ordinary login/REST JWTs and AI estimation without exposing AI billing through MCP.
- Prepare the dedicated introspection secret in the existing private release env bundle and an enabled app-specific production policy with exact `172.20.0.3` trust, required secret/readiness and explicit disabled recovery; run enabled app and isolated canonical-provider tests in CI without extending common release code.
- Align app-owned central rollout policy with the five gateway route networks while preserving exact Notoli trust, companion outages and ordinary website/REST health; document explicit disabled-profile ordering before matched legacy recovery.

## 2026-10-28

### Changed

- Restore merged Marty PR learning records and Nora's historical nutrient-relocation attribution; document existing component-snapshot validation and meal-adjustment cleanup invariants without repeating prior fix entries.

## 2026-10-27

### Fixed

- Keep tiny estimated food weights positive after rounding so portion conversions do not divide by zero.

### Changed

- Adopt Docker login v4.7.0 from the pinned Infrastructure release template while preserving deployment parity and app-specific configuration.

## 2026-10-20

### Added

- Add the reusable, hash-pinned MCP/OAuth framework and isolated consent, token lifecycle and transport tests.

### Fixed

- Fail closed on incomplete dependency reviews and retain sanitized structured evidence with a bounded RoboCop report.
- Preserve alert history and Project metadata before auto-close; verify concurrent closure without suppressing unrelated API errors and use the current Work type field.

### Changed

- Provide opt-in ASGI startup and optional consent/Connected Apps pages; retain ordinary REST/Gunicorn behavior with MCP disabled by default.
- Keep production MCP explicitly disabled; meal and nutrition tools remain outside this framework rollout.

## 2026-10-19

### Changed

- Separate Obi-Wan, Lint Eastwood, and RoboCop OpenAI secrets, including RoboCop alert aggregation; pass only each reviewer's own credentials, stage `OPENAI_REVIEWERS_PROJECT_ID` independently, and document the deferred per-repository key migration.
- Document independent production and local estimation credentials while preserving `MACROMAPPER_OPENAI_API_KEY` and the existing release procedure.

## 2026-10-18

### Fixed

- Aligned the security-alert workflow test with the reviewed GitHub App token
  action v3.3.0 pin so intentional dependency updates pass automation checks.

### Changed

- Synchronized the shared Infrastructure release-test source pin with the
  template adoption work while preserving this application's release runtime,
  deployment workflow, and network/trust policy.
- Updated Nora and Marty to v3: one open PR per agent, with repeat runs maintaining the existing PR and integrating current main.

## 2026-10-17

### Removed

- Retire the recurring Jules Kira downstream-reconciliation role, delete its external schedule, and preserve the evidence and remaining findings through explicit tickets.

## 2026-10-11

### Added

- Enforce pinned shared-source parity for release tools, workflow stages and five equivalent deployment test modules.
- Verify app-specific readiness/configuration, offline recovery packaging and rejection of shared code/test/workflow drift.
- Add app-only production Compose, immutable digest bundles, protected maintenance/app locks, complete configuration/image/environment/SQLite recovery, explicit rollback and bounded readiness checks.
- Validate raw credentials and Compose boundaries with disposable containers, and exercise SQLite/failure recovery and lock contention on Linux.
- Document the PR #239 component audit, release/recovery gaps, local evidence,
  and reconciliation of the VM audit for MacroMapper #240 and Notoli #904.
- Add shared production ingress artifacts that preserve Notoli's existing
  networks and route MacroMapper through its public proxy.
- Save consistent SQLite and release recovery files before production migrations
  and test routing, Compose merges, database preservation, and failed migrations.

### Fixed

- Allow slow meal estimates within coordinated two-minute server/proxy limits, with a shared 110-second AI deadline and controlled JSON errors instead of worker termination.
- Bound SDK concurrency, disable automatic retries and serve ordinary API requests alongside AI waits; retain drafts and explain the two-minute wait.
- Keep estimation and blank-name meal naming waits outside SQLite transactions while committing catalog/proposal or meal/item writes atomically, so concurrent writes are not held behind slow AI calls.
- Adopt the shared release client identity so Cloudflare accepts public readiness probes without changing edge protections or response checks.
- Pin remaining external CI/composite actions to their existing version commits without upgrading action versions or changing gates.
- Remove stale production proxy instructions from agent guidance, align operator authorization and verify tracked documentation links and anchors.
- Include owner/reviewer replies and explicit deleted-line context when reconciling prior AI findings; preserve independent scanner and review gates.
- Correct deployment documentation that treated unauthorized PR #239 as approved
  implementation or historical host reports as verified current production facts.
- Require explicit production secret/hosts, omit development origin defaults,
  secure session/CSRF cookies, and overwrite untrusted forwarded protocol/host headers.

### Changed

- Isolate deployment policy in `app.json`; remove unreachable cross-application branches while preserving transaction and recovery safeguards.
- Use one canonical production guide and retain local Docker instructions separately.
- Consolidate production instructions in `deploy/production/README.md`; focus `deploy/README.md` on local Docker and link other guides to the canonical instructions.
- Pin every external production deployment action, including checkout, to an immutable commit SHA.
- Serialize production releases and stage each CI attempt privately; activate only after the approved host-owned ingress cutover.
- Move shared coordination to Infrastructure #4 and record Agent 5 ownership,
  the refreshed Agent 3 audit and proposed v2 contract without implying approval.
- Consolidate the launch handoff into coordination checkpoints and distinguish
  architecture, PR merge, and production authorization.
- Deploy reviewed SHA-tagged images with private environment files and same-origin
  frontend requests; document shared-host setup, recovery, and live acceptance.

### Removed

- Move PR-specific audit and coordination documents into issue #240, preserving their history outside the permanent deployment guides.
- Remove obsolete shared-proxy/Notoli-override source files; retain historical versions in Git and preserve the local hot-reload stack.
- Remove shared Nginx/certificate lifecycle and mutable production image selection from the app deployment workflow.
- Remove host-wide Docker pruning and separate TLS uploads from MacroMapper deployment.

## 2026-10-10

### Fixed

- Ignore the entire local Codex ticket-body and TLS certificate folders so
  VS Code can apply its ignored-resource color to the folders and their contents.
- Clean up failed and temporary meal-adjustment proposals consistently and retain
  existing confidence and provider information when AI follow-up fields are absent.
- Remove the meal-adjustment service's serializer import cycle while keeping
  response serialization inside the proposal cleanup boundary.
- Validate every saved meal component field and nested value before reusing a
  snapshot, rebuilding incomplete or malformed legacy snapshots from saved versions.
- Store component source access dates as ISO strings so dated sources can be
  included in saved meal snapshots.
- Reuse the complete reachable food component graph for catalog estimates and meal
  snapshots, with shared nutrient calculations and queries batched by tree level.

### Changed

- Organize frontend nutrition and meal-item logic into focused domain modules,
  separate presentation metadata, and preserve existing calculations and editing
  safeguards while migrating all consumers to the new paths.
- Move the local HTTPS certificate helper into `scripts/` and update its
  documentation references.
- Move frontend design documentation, mockups, and application screenshots into
  `frontend/docs/`, update their links, and exclude them from Docker build contexts.
- Move GitHub setup and recovery documentation into `.github/` alongside the
  workflow guide, and update documentation links.

### Removed

- Remove unused YAML dependencies and the unused catalog-match wrapper from
  the backend.
- Remove the unused ASGI server entry point; backend deployment uses Gunicorn
  with WSGI.
- Remove the unused Conda environment export helper, its command reference,
  acknowledgment, and third-party license notice; maintain backend environment
  and dependency definitions manually.
- Remove unused frontend test helpers, the retired catalog-to-proposal adapter,
  and the legacy Create React App `browserslist` configuration.
- Remove the unused frontend environment example; Docker development supplies
  frontend configuration through the development Compose file.
- Remove the optional GitHub Project setup script and document manual Project
  creation, linking, and recovery with GitHub CLI and the GitHub UI.

## 2026-10-09

### Fixed

- Handle incomplete nutrition and portion data safely, clamp negative meal input,
  and preserve decimal quantity entry and deterministic calorie chart ordering.
- Reduce repeated food component and catalog-version queries and reuse complete
  saved meal component snapshots while preserving catalog filtering and pagination.
- Save notification PATCH requests consistently while preserving existing read
  timestamps and handling empty notification bulk operations.
- Normalize login email input and return clear authentication errors for duplicate
  registrations and malformed password-reset identifiers.
- Share API error extraction and safely handle non-JSON responses in the diary
  and notification controls, including field validation errors.
- Clear stale username and email values when a new authentication response omits
  profile information, and share error formatting across authentication pages.

## 2026-09-22

### Fixed

- Keep the compact Map it with AI dialog from flashing the full meal builder
  while its backdrop-close animation finishes.
- Keep the existing Add from the Catalog results and scroll viewport in place
  while switching between All, My Foods, and Shared.

### Changed

- Upgrade the frontend lint toolchain to ESLint 10 and preserve React and JSX
  accessibility coverage with ESLint 10-compatible plugins.
- Use consistent title capitalization for the Daily Summary and Meal Log headings.
- Center saved-meal calories, confidence, and provenance beside the complete
  Food & Servings context, with consistent heading capitalization.
- Standardize interface corners around compact, surface, prominent, and pill
  radius tokens, with sharper cards, controls, menus, and dialogs throughout.

## 2026-09-20

### Added

- Add an in-context Retry action for failed catalog loads, searches, and
  pagination requests while preserving the exact failed request.

### Fixed

- Keep pagination, scope changes, sorting, filter removal, and retries tied to
  the last applied catalog request instead of silently applying draft criteria.
- Keep catalog filter alignment and wrapping styles inside Material UI's supported
  styling API instead of forwarding them to the browser DOM.

### Changed

- Reorganize Add from Catalog result cards around the food name first, with
  provider and serving context beneath it while provenance and confidence stay
  inside optional estimate details beneath the nutrition summary.
- Standardize estimate metadata in catalog and Meal Item details as provider,
  provenance, then confidence, using title-cased labels throughout.
- Paginate the food catalog in 20-item pages with a compact in-list Show more
  action that preserves the active search and filters, plus a dedicated scrollbar
  gutter that keeps result cards clear of the scroll track.
- Replace the catalog's always-visible technical filters with quick food-type
  choices, a compact advanced Filters panel, and relevance, recency, or name
  sorting.
- Add a user-specific Recently logged catalog sort and rename the name sort to
  Alphabetically.
- Separate catalog scope from food type so All, My Foods, and Shared can combine
  with Common, Branded, or Restaurant filters.
- Identify My Food and Shared catalog results with restrained inline metadata
  beside the serving information.

## 2026-09-05

### Added

- Add the author's personal motivation to the README.
- Add a captioned six-image tour of the daily nutrition and AI meal-estimation
  experiences to the README.

## 2026-08-31

### Fixed

- Complete the Material UI 9 layout migration across the frontend so meal-log
  actions, navigation, editor controls, nutrition summaries, charts, and dialogs
  retain their intended alignment and wrapping.
- Replace deprecated Material UI TextField prop APIs with slot props.
- Keep the meal-diary date navigation compact by rendering its left-side
  return-to-today action only after navigating away from today.
- Restore centered authentication layouts and keep the meal-diary date controls
  compact and correctly positioned after the Material UI 9 upgrade.

### Changed

- Open the Meal Diary directly for signed-in users and remove the redundant
  Home destination.

## 2026-08-30

### Added

- Add combinable catalog scope, provider, provenance, and source-aware search
  filters to Map Your Meal, with visible active filters and add confirmation.

### Fixed

- Preserve personal-food provenance, validated meal dates, and intentionally
  removed recipe components throughout AI-adjusted meal drafts.
- Preserve reviewed meal dates and notes even when an AI follow-up produces no
  applicable food changes, and keep top-level catalog component serialization
  bulk-loaded.
- Preserve pinned food-version portion options when reopening saved meals.
- Ignore stale catalog responses when a newer food search has started.
- Allow AI adjustments to reuse archived food versions already pinned to the
  existing meal being edited.

### Changed

- Make AI Adjustments available while editing existing diary entries. AI
  changes remain a reviewable modal draft until the user saves the meal.
- Use one complete Map Your Meal draft for AI review, manual mapping, and
  existing-meal edits. All three paths now expose the same catalog, nutrition,
  portion, and nested-component controls, while existing meals still update in
  place.

## 2026-08-29

### Added

- Rotate the Map it with AI input placeholder across 100 examples covering
  everyday meals, restaurants, cuisines, quantities, drinks, substitutions,
  leftovers, and uncertain descriptions.

### Fixed

- Keep broad catalog searches responsive by rendering at most the first 25
  matches.

### Changed

- Load the 20 most recently created visible foods when Map Your Meal opens,
  while keeping broader catalog searches explicitly limited in the interface.
- Rename the Add meal modal to Map Your Meal.
- Rename the related backend meal-adjustment serializer and field to Map Your Meal.
- Generate blank meal names from the selected foods when a meal is saved, with
  sequential `Meal-00`, `Meal-01`, and `Meal-02` names when the LLM is unavailable.
- Use Add meal as the single meal-building surface. Estimate meal first gathers a
  description and creates an initial estimate, then transitions to Add meal in the
  same dialog; Add manually opens Add meal directly.
- Make AI Adjustments available for both estimated and manually assembled meals
  in the unified Add meal builder, with generalized adjustment naming throughout
  the current interface.
- Hide catalog foods after they are added to a meal and prevent duplicate
  additions until the existing item is removed.
- Extract meal-item editing into one shared component for all Add meal items,
  including the same responsive layout, nutrition editing,
  count/unit controls, details menu, removal, and recursive component breakdown.
- Consolidate meal nutrition definitions, calculations, item adapters, builder
  tree operations, macro split charts, and calorie-contribution charts into
  shared modules used by Add meal and the diary dashboard.
- Render each diary meal's Macro Balance with the shared macro-calorie component
  and use the same title, typography, number formatting, legend alignment, and
  bordered container across the meal log, Add meal builder, and daily dashboard.
- Place the meal-log food table and Macro Balance container in the same aligned
  grid row and move Foods & servings into the table header to remove the
  redundant label above them.
- Include nutrient values and nested details in catalog component payloads and
  saved component snapshots, and hydrate legacy snapshots so composite foods and
  their components no longer show blank nutrition.
- Show catalog provenance, confidence, and company/provider metadata as compact
  tags above each food result.
- Add an AI-style estimate-details action to catalog foods for reviewing their
  metadata and supporting source links.

### Removed

- Remove personal-food creation from Map Your Meal; existing personal foods
  remain available through catalog search.

## 2026-08-24

### Added

- Included each user's original Adjust with AI follow-up request in the saved
  meal Context, while retaining AI result messages separately in revision history.

### Changed

- Redesigned manual meal entry as a responsive meal-building workflow that
  mirrors estimate review with editable meal details, catalog nutrition and
  provenance, portion-aware item controls, live meal totals and
  macro/component charts, personal-food creation, and protected unsaved drafts.
- Refreshed the concise meal title whenever Adjust with AI successfully changes
  an estimate, so additions and removals are reflected before diary acceptance.
- Vertically centered the Macro Balance visualization when the neighboring
  Calories by meal chart grows taller.
- Rebalanced the Daily Summary charts around a balanced macro-calorie panel with
  a larger full-card donut layout and a wider Calories by meal chart with
  two-line space for longer meal titles, compact vertically centered labels,
  thicker stacked bars, and whole-number macro-split values.

## 2026-08-23

### Added

- Added conversational AI follow-ups to meal-estimate review so users can add
  forgotten foods or request clear removals and serving corrections while
  preserving the current editable draft, provenance, and revision history.

### Fixed

- Preserved concise AI-generated meal titles for mixed catalog and estimated
  foods, using a brief company-and-food naming format instead of diary prose.
- Rolled up known daily nutrient values even when another saved food lacks that
  nutrient, and stopped rendering unknown daily values as zero.
- Resolved meal descriptions by complete food clause so partial fuzzy catalog
  matches cannot discard defining terms or be combined with unrelated AI
  fallback foods; unresolved clauses now retain shared provider context.
- Prevented conversational descriptions such as fries from two different
  restaurants from bypassing existing catalog foods and creating duplicate AI
  estimates.
- Added a server-side publication boundary for provider-derived shared foods so
  only allowlisted, normalized, source-validated catalog fields can be made
  globally visible; unsafe or instruction-like metadata is rejected atomically.
- Kept meal review usable after an AI follow-up request fails by preserving the
  draft and request, showing a retryable error, and always unlocking the dialog.

### Changed

- Redesigned the meal diary as a Quick Logbook with date and nutrition
  summaries at the top, macro calorie-split and calories-by-meal charts, compact
  color-coded daily nutrient cards, parallel estimate/manual entry paths, and
  responsive meal ledger cards with food counts, daily calorie share, wider per-food
  macro-calorie, confidence, and provenance breakdowns, saved estimate confidence,
  serving context, per-meal macro donuts, and uniformly unshaded, outlined secondary
  nutrient totals without shortcut or method columns.
- Added structured AI food-intent extraction for descriptions the deterministic
  catalog path cannot fully resolve. Each provider-aware intent now searches the
  visible catalog before nutrition estimation, and AI follow-up additions use
  the same catalog-reuse step.
- Updated the shared MacroMapper logo asset to use the approved transparent,
  tightly cropped artwork across the application shell and install icons.

## 2026-08-22

### Added

- Added typo-tolerant multi-food catalog resolution that extracts quantities,
  prefers complete composites, groups duplicate identities, and sends only
  unmatched foods to GPT.
- Added deduplicated shared Food Items for initial AI estimates so later users
  can reuse the same sourced base definition without another model request.
- Added immutable generated, user-reviewed, and accepted proposal revisions,
  plus food-version lineage and retained AI provider/model metadata.
- Added a top-level calorie editor for composite foods that proportionally
  scales component quantities and all resulting macros in one adjustment.
- Made estimated calories, protein, carbohydrates, and fat editable through a
  per-item pencil control, with live parent, meal-total, and chart recalculation.
- Added consistently abbreviated portion-option dropdowns that pair a concise
  natural serving with appropriate weight or volume conversions for every
  GPT-estimated item.

### Fixed

- Prevented a partial catalog hit from dropping other requested foods or
  silently resetting their requested counts to one.
- Normalized GPT nutrient totals back to their declared base serving so a
  multi-serving estimate cannot multiply calories and macros twice.
- Required AI-generated composite foods to split identifiable ingredients into
  separate components instead of grouping multiple toppings into one row.
- Snapped AI-estimated component weights and liquid volumes to readable gram
  and fluid-ounce quantities instead of exposing conversion precision noise.
- Defaulted beverages to natural containers such as cans, glasses, bottles,
  and shakes while retaining standardized volume conversions in the dropdown.
- Preserved known macro totals when another component lacks that nutrient so
  carbohydrates and fats no longer disappear from meal breakdown charts.
- Removed redundant measured-serving labels such as `16 fl oz` from unit
  dropdowns when the equivalent standardized `fl oz` option is available.
- Reflowed meal-estimate food controls into a consistent responsive layout so
  quantity and unit/portion stay grouped while edit actions remain uncluttered.
- Rolled composite meal nutrition up from component values even when a parent
  food version contains stale or zero direct nutrient columns.
- Rounded GPT-estimated quantities, confidence scores, servings, and nutrients
  to their storage precision when saving an estimate to the diary.
- Rejected non-finite proposal numbers and replaced raw backend exception text
  with stable user-safe API errors.
- Generated nested catalog proposal keys from their full tree positions so
  reused composites remain uniquely editable.
- Removed the invalid root-level Docker Dependabot scan and documented that
  Docker dependency checks run from the backend and frontend directories.

### Changed

- Kept unchanged AI definitions shared while saving substantive nutrient or
  component edits as private user-modified versions derived from the shared
  base, with explicit adjusted-by-user attribution in the review UI.
- Reworked meal-estimate foods into aligned database-style rows with wrapping
  titles, compact count/unit controls, responsive mobile spacing, and secondary
  actions in overflow menus.
- Switched the default GPT meal-estimation model from GPT-5.5 to GPT-5.6
  Luna for substantially lower per-request cost.
- Defaulted nested meal components to grams for solids and fluid ounces for
  liquids while preserving natural portions for top-level foods.
- Replaced the original contour-map app mark with the selected compass-and-fork
  artwork across navigation, authentication, and installable app surfaces.
- Expanded meal-estimate review with a meal-level calorie summary, macro chart,
  and per-component protein, carbohydrate, and fat values that recalculate as
  servings and ingredients change.
- Added grams and calorie-share percentages to the meal summary chart legends
  so macro and component contributions can be compared at a glance.
- Centered the macro donut and legend as a bounded group so wide layouts keep
  the chart labels visually connected.
- Kept macro legend labels close to their values and collapsed estimated meal
  components by default for faster top-level scanning.
- Enlarged the macro donut responsively so it fills its summary card more
  evenly without stretching the legend.
- Simplified the meal-estimate review guidance to emphasize checking and
  adjusting nutrition values before saving.
- Separated calories from fat in the semantic nutrition palette by assigning
  calories to Midnight ink and carbohydrates to the higher-contrast dark
  Mineral token across cards, legends, and charts.
- Thickened component-calorie bars and stacked each row by its protein,
  carbohydrate, and fat calorie contribution while preserving total calorie
  length.
- Reserved consistent pencil/delete action space across estimated-food rows and
  tightened the spacing between those controls so nutrient cards stay aligned.

## 2026-08-16

### Added

- Added owner-scoped, catalog-first GPT meal proposals with structured OpenAI
  web research, persisted sources/confidence/provider metadata, editable
  component review, and acceptance into durable private diary snapshots.
- Added a responsive estimate-review interface with explicit official,
  catalog-estimate, and AI-estimate labels; source links; quantity and ingredient
  editing; catalog additions; and non-medical product language.
- Added a centralized Material UI Field Atlas theme, semantic nutrition and
  activity color tokens, responsive contour treatments, accessible focus
  states, reduced-motion safeguards, and updated visual regression assertions.
- Added an owner-scoped meal diary API with dated create, edit, delete, and
  daily-total endpoints backed by durable saved food, component, and nutrient
  values.
- Added a responsive meal diary interface with catalog search, personal-food
  creation, editable quantities and components, composite ingredient detail,
  launch-nutrient totals, and delete confirmation.
- Added backend authorization and historical-value regression coverage plus frontend
  create, edit, delete, and daily-total tests.

### Fixed

- Made native AI `REQUEST_CHANGES` verdicts fail their corresponding required
  reviewer checks, including repeated blocking verdicts, while approvals and
  non-blocking comments continue to pass.
- Kept meal-estimate source URLs and numeric values server-validated while
  removing unsupported `uri` and decimal-regex constructs from the OpenAI
  Structured Outputs schema.
- Preserved complete nutrient totals and component detail when independent
  composite-food branches reuse the same descendant definition.
- Rejected malformed meal-list dates and allowed metadata-only meal PATCH
  requests without replacing saved meal items.
- Made the nullable nutrient-column migration safely reversible while retaining
  seeded nutrient definitions and saved nutrient values.
- Allowed existing meals to retain and resize archived personal foods through
  their pinned historical versions without making those foods newly selectable.

### Changed

- Replaced the inherited dark, pale-yellow, amber, and gray placeholder styling
  across the application shell, authentication screens, dashboard, menus,
  notifications, forms, feedback states, manifest, and application mark with
  the warm paper, ink, forest, persimmon, and mineral-blue Field Atlas identity.
- Updated frontend guidance with the Field Atlas palette, typography, spacing,
  elevation, semantic data color, and accessibility rules.
- Upgraded the frontend to React Router 8.3 and raised the declared React
  compatibility floor to 19.2.8, removed obsolete v7 test-router flags, and
  added browser-routing regression coverage.
- Added the protected `/diary` route and Meal diary navigation destination,
  and documented the implemented diary workflow across the product overview
  and component guides.
- Extended the Field Atlas design system across the meal diary, meal editor,
  nutrition totals, empty states, and route-aware navigation treatments.
- Improved Django admin navigation with linked related records, inline meal
  contents, nutrition summaries, search, filters, and grouped detail forms.
- Renamed saved meal records to Meal Items throughout the backend and admin
  while preserving their historically stable nutrition values.
- Simplified catalog and meal nutrition storage to explicit nullable nutrient
  columns, preserving unknown-versus-zero semantics without database nutrient
  definition or amount tables.

## 2026-08-14

### Added

- Added Django-native Food Item catalog models and authenticated APIs for
  versioned nutrient definitions, composite foods, source references, shared
  catalog lookup, and private personal-food management.
- Added an intentional MacroMapper dashboard that explains the product's
  privacy, review, and tracking principles while clearly identifying the
  account capabilities available today.
- Added Vite and Vitest frontend tooling with explicit development, test,
  production-build, and Docker configuration.

### Fixed

- Prevented Django admin users from mutating historical Food Item definitions,
  nutrient definitions, related nutrient/source/component rows, the managed
  current-version pointer, or an existing Food Item's privacy classification.
- Corrected the GitHub setup cross-reference and separated the local console
  email sender from the verified-domain Resend production example.
- Prevented RoboCop from treating neutral CodeQL summaries for intentionally
  path-scoped language omissions as security coverage gaps when the authoritative
  scope and aggregate gates succeed and a default-branch baseline exists.

### Changed

- Made MacroMapper the sole application identity across runtime configuration,
  deployment guidance, user-agent metadata, navigation, test fixtures, and
  repository documentation.
- Standardized production routing on
  `https://macromapper.judeandrewalaba.com` and deployment on
  `/opt/apps/macromapper` for the documented non-root deploy user.
- Reshaped the root README to match Notoli's concise product-overview format
  and routed setup, component, deployment, and automation details to their
  dedicated documentation.
- Adopted FullStackTemplate's explicit CodeQL scope outputs, default-branch
  baseline interpretation, regression coverage, and documented policy.
- Rebranded the application, local routing, container and image names,
  environment variables, CI automation, tests, and documentation from the
  starter terminology to MacroMapper.
- Defined MacroMapper as a personal nutrition and activity tracker, documented
  the initial product roadmap, and aligned application-facing descriptions and
  documentation heading style with that direction.
- Migrated the frontend to React Router 7's `react-router` package and changed
  the client API configuration contract to `VITE_API_BASE_URL`.
- Raised the supported frontend runtime to Node.js 24.15 or newer and kept the
  production image on Node.js 26.
- Kept generated dependency lockfile payloads out of AI reviewer prompts so
  large lockfile migrations do not crowd out source, build, and security review.

### Removed

- Removed the reusable application initializer and the remaining starter,
  generated-repository, Lorem Ipsum, and fake-profile placeholders.
- Removed Create React App, its Jest runtime, the `react-router-dom`
  compatibility package, and the unused `web-vitals` dependency.

## 2026-08-12

### Added

- Added primary-source web search and bounded tracked-repository usage evidence
  to Obi-Wan's Dependabot semver-major reviews.

### Fixed

- Preserved every normalized major-upgrade field when publishing GitHub reviews
  so upstream rationale and repository exposure are no longer dropped.

### Changed

- Reframed Obi-Wan's major-upgrade brief around why the update appeared, why
  upstream required a major version, exact repository exposure, material
  benefits, sources, and a concrete recommendation while retaining his calm
  mentor voice.
- Condensed the major-upgrade brief to five items: dependency, why the upgrade
  matters, repository impact, recommendation, and sources.

## 2026-08-02

### Fixed

- Made Dependabot semver-major upgrade briefs collect the first release in the
  new major line and fail visibly when Obi-Wan omits the upstream change,
  repository impact, or recommendation required for an actionable review.

## 2026-07-27

### Added

- Added an advisory Obi-Wan major-upgrade brief for Dependabot semver-major
  updates, including external GitHub Release notes where available and
  concisely reporting upstream changes, repository impact, and a
  recommendation without adding a merge gate.
- Added required Dependabot-secret setup for the three AI reviewers so trusted
  dependency pull requests run the same reviewer gates as other repository PRs.
- Added a Notoli-derived GitHub repository setup guide covering merge methods,
  auto-merge, Actions permissions, fork approvals, security controls, alert
  labels, the `SECURITY_ALERTS_TOKEN` secret, and the complete main ruleset.
- Added and documented a Notoli-derived main-branch ruleset that requires
  pull requests, resolved review threads, and the independent CI/security
  check set while blocking force pushes and deletion.
- Added a Docker hot-reload development Compose workflow with React and Django
  source mounts.
- Bound development Docker ports to localhost and made documented `.env` and
  port overrides authoritative.

### Fixed

- Made the upstream major-upgrade collector executable under mocked registry
  and GitHub-release responses, including npm's string and object repository
  metadata forms and degraded lookup paths.
- Emitted a stable top-level `Auto Merge` check on every pull request so the
  required ruleset context no longer mismatches the nested Dependabot
  auto-merge workflow check.
- Removed the stale standalone `CodeQL` required-check context that blocked
  scope-empty pull requests while retaining the real CodeQL scope and analyzer
  checks.

### Changed

- Restored the three AI reviewer child checks and `Auto Merge` as required
  main-branch gates, matching Notoli's review policy while retaining the
  template's compatible CodeQL check set.
- Matched MacroMapper's live repository settings to Notoli while keeping
  a read-only default Actions permission, disabling default pull-request
  approvals by Actions, and omitting the standalone `CodeQL` context that the
  scope-aware template workflow does not emit for scope-empty pull requests.
- Added explicit least-privilege guidance for workflow permissions and documented
  the intentional ruleset difference from Notoli.
- Added `Tests / Automation Tests (Node)` to the required main-branch checks in
  MacroMapper and Notoli.
- Restored Notoli's yellow-and-gray theme across authentication, the
  application header, navigation drawer, profile and notification surfaces,
  and the protected placeholder page.
- Removed the persistent translucent selection overlay from the drawer's Home
  item.

### Removed

- Removed the shared multi-application local-ingress scripts and configuration;
  MacroMapper now uses its own application proxy like Notoli.

## 2026-07-26

### Added

- Added a shared local TLS ingress that routes Notoli, MacroMapper, and
  MacroMapper by `.localhost` hostname while one container owns ports
  80 and 443.
- Added first-class `macromapper.localhost` support for Django, Nginx, Docker, local password-reset links, and browser access.
- Added a PowerShell helper that generates a local TLS certificate with `mkcert` or OpenSSL.
- Added the MacroMapper React and Material UI application shell.
- Added a protected Material UI component showcase covering common actions,
  forms, feedback, data display, loading, empty, and confirmation states.
- Added Django REST Framework authentication with registration, email-first JWT login, refresh tokens, forgot-password, and password-reset support.
- Added responsive authentication pages, shared snackbar feedback, session renewal, and logout behavior.
- Added frontend, backend, and repository-automation test coverage.
- Added Docker, Nginx, GHCR, SSH deployment, Dependabot, CodeQL, lint, test, vulnerability, malware, AI review, and security-alert workflows based on Notoli.
- Added the Modified MIT License (Non-Commercial Use Only).
- Added a working generic Workspace → Collection → Item example with CRUD,
  inline editing, drag-and-drop ordering, mobile gestures, collaborator
  sharing, authorization boundaries, and persisted activity notifications.
- Added scripts to initialize generated repositories and create a linked GitHub
  Project with reusable planning fields.
- Added first-run documentation for CI secrets, three AI reviewer Apps,
  security alert aggregation, branch rules, Cloudflare, DigitalOcean, GHCR,
  Resend, and production deployment.

### Fixed

- Prevented port-free `macromapper.localhost` authentication requests
  from falling through to Notoli's backend when all three local applications
  are running.
- Made workspace, collection, and item creator metadata immutable so API
  clients cannot reassign `created_by` or grant access outside the workspace
  collaboration boundary.
- Preserved Dependabot source URLs through alert compaction and added regression
  coverage for generated security-issue links.
- Prevented Dependabot automation from merging pull requests while GitHub
  reports an unstable merge state.
- Pinned third-party and credential-handling GitHub Actions to immutable commit
  SHAs.
- Required each AI reviewer's GitHub App to explain an oversized diff under its
  own identity before failing the check without publishing a verdict.
- Corrected the GitHub Project initializer to copy and verify Notoli's exact
  custom fields, option sets, views, filters, grouping, sorting, and supported
  workflows instead of creating an approximate Project manually.
- Fixed the npm malware gate so an initial frontend lockfile can be reviewed when the base branch has no lockfile.
- Fixed dependency-review reporting for large initial lockfiles by keeping detailed package JSON in the check logs and annotations.
- Removed the Dependabot-only auto-merge job from required status checks so normal pull requests are not blocked by its intentional skip.
- Replaced the inherited Create React App toolchain that introduced high and critical transitive dependency vulnerabilities.

### Changed

- Reduced the authenticated frontend to a reusable header, navigation drawer,
  notifications, profile/logout controls, and one placeholder Material UI
  Paper.
- Replaced Vite, Vitest, and Biome with Notoli's Create React App,
  react-scripts, Jest, ESLint, and Prettier conventions.
- Decoupled persisted notifications from the removed sample domain while
  preserving recipient-scoped read and clear APIs.
- Standardized all three AI reviewers on one shared 512 KiB Git diff budget and
  bounded each review's output-token reservation.
- Changed Project setup to link the copied Project to the target repository and
  set `SECURITY_ALERTS_PROJECT_ID` automatically.
- Changed local setup documentation and environment templates to use `macromapper.localhost`.
- Adapted application names, domains, image names, environment names, workflow prompts, and deployment paths from Notoli to MacroMapper.
- Limited npm malware advisory queries to the changed package versions instead of downloading the full npm malware catalog.
- Modernized the frontend build, test, and lint toolchain to Vite, Vitest, and Biome while retaining React, Material UI, and the existing authentication behavior.
- Configured the frontend container to proxy authentication, API, and admin requests to Django for direct-container and same-origin operation.
- Documented the exact Python 3.12 and Node.js 25 versions required for
  non-Docker development.
- Adapted Notoli's application-specific boards, lists, and notes into the
  reusable Workspace, Collection, and Item domain.

### Removed

- Removed the Workspace, Collection, and Item backend, starter data, sharing,
  ordering, mobile gestures, component showcase, and related frontend routes,
  services, documentation, and tests.
