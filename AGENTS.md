# 🥗 Working in MacroMapper

## 🧭 Scope and ownership

Mera Mera no Mi Chest, Notoli, and MacroMapper are JudeVerse applications built on FullStackTemplate. Notoli owns boards, lists, and collaboration. MacroMapper owns food, meal estimates, and the nutrition diary. Each app owns its product data, credentials, authorization, and app-specific MCP tools.

- **FullStackTemplate** owns the reusable React/Django foundation and the canonical Python MCP framework.
- **Infrastructure** owns shared hosting, ingress, release tooling, CI gates, scanners and JudeVerse project membership.
- **AgentHub** (`agent-hub`) owns the AI reviewers, prompts, review actions, issue classification and security alert triage.

In this repository, keep food identity, meal estimates, nutrition history, and diary behavior in MacroMapper. Compare shared account, frontend, and MCP changes with Notoli, Mera Mera no Mi Chest, and the template.

## 🤝 Working agreements

### Human-first engineering

Write code that a human maintainer can read, debug, and own. A reviewer should be able to follow a request from its entry point to its result and understand what happens on failure.

- Use the framework’s familiar patterns, descriptive names, and explicit control flow. Give a complicated condition a name or break it into steps when that makes the decision easier to follow.
- Keep a behavior near the code that uses it. Add a helper, class, file, or dependency when it solves a concrete problem in this change. A single-use wrapper that only forwards arguments makes the reader follow an extra call.
- Write comments for decisions the code cannot explain, such as why an operation must happen before a transaction commits. Remove narration that repeats what the next line does.

### Simplify the change

- Solve the requested problem at its source. Build for the inputs and callers the project supports today. Leave speculative options, extension points, and unrelated cleanup out of the diff.
- When you change a path, interface, or configuration, update its callers, tests, and documentation together. Let outdated callers fail clearly. Do not keep old entry points, aliases, or fallback behavior to make them work.
- Keep one implementation of each business rule. Before consolidating paths, trace their callers, permissions, side effects, and failure behavior. Preserve meaningful differences between the sister apps.
- Trace environment variables through examples, builds, deployment, and runtime readers. Reuse the existing setting and its default for the same decision. Have the UI read backend-owned feature availability from the API. Verify that documented overrides take effect and keep separate switches only when operators need independent control.
- Remove dead code, unused imports, stale configuration, and obsolete fallbacks that the change exposes. Check references, including registrations and configuration-driven callers, before deleting. Flag uncertain deletions for human review.
- Validate inputs where they enter the system. Handle failures where recovery is possible and make unexpected failures visible. Preserve authorization, data integrity, concurrency controls, and error details callers rely on.

### Cross-repository parity

- Compare the proposed change with the corresponding implementation or convention in JudeVerse. Use [FullStackTemplate](https://github.com/VanillaIceCube/fullstack-template) for shared app foundations, [Infrastructure](https://github.com/VanillaIceCube/infrastructure) for CI and releases, and [AgentHub](https://github.com/VanillaIceCube/agent-hub) for reviewers and triage. Compare implementations in [Notoli](https://github.com/VanillaIceCube/notoli), [MacroMapper](https://github.com/VanillaIceCube/macromapper), and [Mera Mera no Mi Chest](https://github.com/VanillaIceCube/mera-mera-no-mi-chest) when they share the behavior.
- **Flag a core change** when it alters a shared contract, default, or convention. Tell the owner what is changing, which repo owns it, and which repos need the same update for parity. Call out any intentional exception and its reason. Keep the current task within its agreed scope and wait for explicit direction before opening rollout tickets or changing other repositories.

### Library Documentation

Before implementing new behavior, check Context7 for the framework or library that owns it. Before adding a file, check both the framework convention and the existing module that might already own the change.

- Check the project's installed dependency version first.
- Consult the official documentation for that version if Context7 is unavailable or its results do not cover the installed version.
- In the backend, prefer Django’s built-in APIs and extension points. Define background jobs with Django Tasks and use a worker appropriate to the deployment.
- In the web frontend, prefer idiomatic React components, hooks and state, and use Material UI components, theme tokens and supported styling APIs. Check the installed React and Material UI versions in Context7 before introducing a new pattern or abstraction.
- For React Native work, check the installed React Native version in Context7 and use its platform components and APIs.
- Avoid deprecated APIs and unnecessary compatibility wrappers.
- Do not upgrade dependencies solely to match documentation examples.
- Keep Context7 queries focused on public APIs. Exclude secrets and proprietary code.

### Review and verification

- Test observable behavior with realistic inputs and focused assertions. Mock external boundaries where needed. Preserve meaningful coverage when simplifying tests.
- Read the final diff as the next maintainer. Trace the normal path and a failure path. Look for duplicated rules, unnecessary branches, and layers you can remove while preserving behavior.
- Follow the boundaries in [ARCHITECTURE.md](docs/ARCHITECTURE.md). When a requested change moves ownership, changes which components depend on each other, or alters a documented flow, identify affected consumers and update the architecture and implementation in the same PR. Surface consequential design decisions for owner review.
- Before editing docs, check what the repository already covers. Update the owning guide when a change makes it inaccurate or when readers need new information to understand or act on the change. Link to existing guidance where it covers the detail. Cut filler and repetition.
- For changes affecting users, contributors, or operators, update [CHANGELOG.md](CHANGELOG.md) in the same PR and describe the effect on the reader. Use the existing date or add one newest-first, with nonempty Added, Fixed, Changed, and Removed groups in that order.

### Commit attribution

Check the active session's system-provided agent identity before adding Codex attribution. In commit and squash commit messages you write, add `Co-authored-by: Codex <codex@openai.com>` exactly once, and only if that identity confirms you are OpenAI Codex and you helped make the changes. Put the trailer in the final block after a blank line and preserve other trailers.

## 📌 Repository constraints

- Keep manual food and diary operations available without an AI key. Preserve editable drafts, nutrition sources, confidence, and historical snapshots. Keep frontend domain logic independent of React.
- Keep paid estimation behind the app’s scopes and durable reservation. Preserve one-use approvals for removals, request receipts, and atomic publication. Mock provider calls in tests. [MCP contract](backend/apps/mcp/README.md)
- Preserve app-owned credentials, the exact trusted proxy, and independent deployment. Local and production meal estimation use separate credentials from the GitHub reviewers.
- Start shared MCP framework changes in FullStackTemplate and verify adoption in each affected app. Use the [shared rollout policy](docs/MAINTENANCE.md#scope-and-ownership).
- Change shared release code in Infrastructure, then synchronize the shared files and verify them against Infrastructure's `main`. Promote an exact reviewed source through the existing owner-authorized release process. Keep host operations separate. Use disposable infrastructure for tests.

## 📁 Where to work

- Changing food identity, portions, or saved nutrition? Read the [backend nutrition rules](backend/README.md#-nutrition-rules).
- Changing REST APIs, authentication, email, or persistence? Read the [backend guide](backend/README.md). For connector behavior and permissions, use the [MCP guide](backend/apps/mcp/README.md).
- Changing a page, browser session, or build input? Use the [frontend guide](frontend/README.md). Frontend build inputs are public.
- For local Docker and production releases, use the [deployment guide](deploy/README.md).
- Keep triggers, permissions, credentials and job order in workflows. Give each reusable operation an action with its private helpers. Reserve `.github/scripts/` for shared utilities and standalone commands.
- Give each workflow a matching `.github/tests/<name>.test.js`. Keep test data in `.github/tests/fixtures/`. If you add local scripts or actions, follow the [grouped layout](docs/ARCHITECTURE.md#repository-root-and-github).
- For reviewer credentials and repository settings use [GitHub setup](docs/SETUP.md). For check names, CI behavior, and troubleshooting use the [workflow guide](docs/WORKFLOWS.md).

## 🎟️ Ticket workflow

Use the existing ticket when it covers the task. Keep its description, fields, and links current as decisions are made or the implementation changes. Follow the [ticket guide](docs/TICKETS.md) for status changes and closure.

## 🧪 Verification

- After an authorized production deployment, the DigitalOcean Docker Agent can help verify what is running. Compare the observed application image digest with the release record and check the readiness evidence relevant to the ticket. Record what was observed alongside the deployed revision and the acceptance checks.
- From the repo root, `uv run --locked --project backend python backend/manage.py test backend` runs full Django test discovery. For backend changes, run the relevant tests and Ruff checks in the [backend guide](backend/README.md). Exercise both MCP profiles for connector changes.
- For frontend changes, run the relevant Vitest tests, lint, formatting, and production build from `frontend/`. [Frontend checks](frontend/README.md)
- For release changes, run `python deploy/production/build_bundle.py --check-parity` and `python -m unittest discover -s deploy/tests -v` against disposable Docker resources. Verify affected consumers before closing shared rollout work.
- Use Playwright MCP to reproduce UI issues and verify affected flows in local MacroMapper. [Playwright MCP setup](docs/SETUP.md#playwright-mcp)
