# Working in MacroMapper

## Scope and ownership

Notoli and MacroMapper are sister apps in JudeVerse. Both are implementations of FullStackTemplate. Notoli owns boards, lists, and collaboration. MacroMapper owns food, meal estimates, and the nutrition diary. Each app owns its product data, credentials, authorization, and app-specific MCP tools.

- **FullStackTemplate** owns the reusable React/Django foundation and the canonical Python MCP framework.
- **Infrastructure** owns shared hosting, ingress, release tooling, CI gates, and scanners.
- **AgentHub** (`agent-hub`) owns shared AI reviewers, prompts, review actions, and security alert triage.

In this repository, keep food identity, meal estimates, nutrition history, and diary behavior in MacroMapper. Compare shared account, frontend, and MCP changes with Notoli and the template.

## Working agreements

### Human-first engineering

Write code that a human maintainer can read, debug, and own. A reviewer should be able to follow a request from its entry point to its result and understand what happens on failure.

- Use the framework’s familiar patterns, descriptive names, and explicit control flow. Give a complicated condition a name or break it into steps when that makes the decision easier to follow.
- Keep a behavior near the code that uses it. Add a helper, class, file, or dependency when it solves a concrete problem in this change. A single-use wrapper that only forwards arguments makes the reader follow an extra call.
- Write comments for decisions the code cannot explain, such as why an operation must happen before a transaction commits. Remove narration that repeats what the next line does.

### Simplify the change

- Solve the requested problem at its source. Build for the inputs and callers the project supports today. Leave speculative options, extension points, and unrelated cleanup out of the diff.
- Keep one implementation of each business rule. Before consolidating paths, trace their callers, permissions, side effects, and failure behavior. Preserve meaningful differences between the sister apps.
- Remove dead code, unused imports, stale configuration, and obsolete fallbacks that the change exposes. Check references, including registrations and configuration-driven callers, before deleting. Flag uncertain deletions for human review.
- Validate inputs where they enter the system. Handle failures where recovery is possible and make unexpected failures visible. Preserve authorization, data integrity, concurrency controls, and error details callers rely on.

### Cross-repository parity

- Compare the proposed change with the corresponding implementation or convention in JudeVerse. Use [FullStackTemplate](https://github.com/VanillaIceCube/fullstack-template) for shared app foundations, [Infrastructure](https://github.com/VanillaIceCube/infrastructure) for CI and releases, and [AgentHub](https://github.com/VanillaIceCube/agent-hub) for reviewers and triage. Compare both sister apps, [Notoli](https://github.com/VanillaIceCube/notoli) and [MacroMapper](https://github.com/VanillaIceCube/macromapper), when they implement the same behavior.
- **Flag a core change** when it alters a shared contract, default, or convention. Tell the owner what is changing, which repo owns it, and which repos need the same update for parity. Call out any intentional exception and its reason. Keep the current task within its agreed scope and wait for explicit direction before opening rollout tickets or changing other repositories.

### Review and verification

- Test observable behavior with realistic inputs and focused assertions. Mock external boundaries where needed. Preserve meaningful coverage when simplifying tests.
- Read the final diff as the next maintainer. Trace the normal path and a failure path. Look for duplicated rules, unnecessary branches, and layers you can remove while preserving behavior.
- Follow the boundaries in [ARCHITECTURE.md](ARCHITECTURE.md). When a requested change moves ownership, changes which components depend on each other, or alters a documented flow, identify affected consumers and update the architecture and implementation in the same PR. Surface consequential design decisions for owner review.
- Keep the owning guide current. For changes affecting users, contributors, or operators, update [CHANGELOG.md](CHANGELOG.md) in the same PR and describe the effect on the reader. Use the existing date or add one newest-first, with nonempty Added, Fixed, Changed, and Removed groups in that order.

## Repository constraints

- Keep manual food and diary operations available without an AI key. Preserve editable drafts, nutrition sources, confidence, and historical snapshots. Keep frontend domain logic independent of React.
- Keep paid estimation behind the app’s scopes and durable reservation. Preserve one-use approvals for removals, request receipts, and atomic publication. Mock provider calls in tests. [MCP contract](backend/apps/mcp/README.md)
- Preserve app-owned credentials, the exact trusted proxy, and independent deployment. Local and production meal estimation use separate credentials from the GitHub reviewers.
- Start shared MCP framework changes in FullStackTemplate and verify adoption in each affected app. Use the [shared rollout policy](.github/_README.md#-shared-engineering-ownership-and-rollout).
- Change shared release code in Infrastructure, then synchronize the pinned revision in `deploy/production/app.json`. Promote an exact reviewed source through the existing owner-authorized release process. Keep host operations separate. Use disposable infrastructure for tests.

## Where to work

- Changing food identity, portions, or saved nutrition? Start with the backend guides to [catalog identity](backend/README.md#-canonical-food-identity) and [nutrition evidence](backend/README.md#-nutrition-evidence).
- Changing REST APIs, authentication, email, or persistence? Read the [backend guide](backend/README.md). For connector behavior and permissions, use the [MCP guide](backend/apps/mcp/README.md).
- Changing a page, browser session, or build input? Use the [frontend guide](frontend/README.md). Frontend build inputs are public.
- For local Docker use the [development guide](deploy/README.md). For release configuration use the [app release guide](deploy/production/README.md).
- For reviewer credentials and repository settings use [GitHub setup](.github/_README.md). For check names, CI behavior, and troubleshooting use the [workflow guide](.github/workflows/README.md).

## Ticket workflow

- Read the [ticket structure](.github/_README.md#ticket-structure), the existing issue, its relationships, and its Development links. Reuse the ticket and working branch when they cover the task. Preserve the owner’s scope.
- Move the issue to **In progress** when implementation starts. Once its branch exists on GitHub, link that branch under **Development** and update the link if work moves. Keep draft work **In progress**.
- Reference the implementing PR from the ticket and verify **In review** when the PR is ready. Use `Refs #123` in PRs to `main`. Avoid closing keywords and Development links that would auto-close the ticket on merge.
- When a decision is made or implementation pivots, update the ticket then. Record what changed and why. Distinguish proposals from agreed decisions and preserve the reason an earlier approach was superseded.
- Keep the issue body usable as a handoff. Revise the goal, scope, remaining work, acceptance criteria, and verification steps wherever the decision affects them. If only the implementation changes, preserve the agreed outcome. Record blockers and update affected fields, relationships, branch, and PR links. Track each repository’s adoption independently.
- **Done requires production.** After the merge to `main`, keep the ticket open and note that it is awaiting release. Verify that the owner-authorized `env-prod` deployment succeeded and included the change. Record the deployed revision and release evidence on the ticket, verify its full acceptance criteria, then mark it **Done**.

## Verification

- After an authorized production deployment, the DigitalOcean Docker Agent can help verify what is running. Compare the observed application image digest with the release record and check the readiness evidence relevant to the ticket. Record what was observed alongside the deployed revision and the acceptance checks.
- From the repo root, `uv run --locked --project backend python backend/manage.py test backend` runs full Django test discovery. For backend changes, run the relevant tests and Ruff checks in the [backend guide](backend/README.md). Exercise both MCP profiles for connector changes.
- For frontend changes, run the relevant Vitest tests, lint, formatting, and production build from `frontend/`. [Frontend checks](frontend/README.md)
- For release changes, run `python deploy/production/build_bundle.py --check-parity` and `python -m unittest discover -s deploy/tests -v` against disposable Docker resources. Verify affected consumers before closing shared rollout work.
