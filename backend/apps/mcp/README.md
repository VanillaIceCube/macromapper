# 🔌 MacroMapper MCP

MacroMapper exposes catalog, diary and meal-proposal tools through an account-bound OAuth connection.

## 🧭 Structure

| Folder | What it owns |
| --- | --- |
| [`framework/`](framework/) | [Shared OAuth and transport](#framework) |
| [`tools/`](tools/) | [Application tools and permissions](#application-tools) |
| [`chatgpt/`](chatgpt/) | [Connection manifests and branding](#chatgpt) |

See the [MCP file-placement guide](../../../docs/ARCHITECTURE.md#mcp) when adding a module and [Checks](#-checks) when testing a change.

<a id="framework"></a>

## 🧱 Shared framework

FullStackTemplate owns the OAuth and transport implementation. This app runs its own copy with its own issuer, accounts, grants and tool registry. Review shared changes in the template first. [Local framework](framework/) · [Canonical framework guide](https://github.com/VanillaIceCube/fullstack-template/blob/main/backend/apps/mcp/README.md#framework)

### Local development

Use an isolated development database. From `backend/`, enable the profile before migrating and start the ASGI server.

```sh
export DJANGO_MCP_ENABLED=1
export DJANGO_MCP_BASE_URL=http://localhost:8000
uv run --locked python manage.py migrate
uv run --locked uvicorn config.asgi:application --port 8000 --no-proxy-headers
```

Set `DJANGO_FRONTEND_BASE_URL` to the browser origin. The frontend reads this backend’s public OAuth resource metadata to discover whether MCP is enabled. The production profile enables MCP. Register the public OAuth client with its exact HTTPS callback before testing a real connection. [Client setup](#chatgpt) · [Deployment and readiness](../../../deploy/README.md#production-mcp)

<a id="application-tools"></a>

## 🧰 Application tools

`get_feedback_board` uses the baseline grant to return the configured public GitHub board. When publishing is disabled, its repository and URL are null. To use `post_feedback`, grant `macromapper:feedback` and confirm the user wants the exact description posted publicly. Pass the discovered repository, kind and description. Each call creates a new issue. If the response is lost, check GitHub before calling again. The tool returns the issue number and URL. Both the form and MCP share a ten-submission hourly limit per account.

The tool registry validates inputs, rechecks the caller’s OAuth grant and calls the same actor-scoped services as the REST API. It returns bounded results and records mutations so a retry can recover the first outcome. [Tool registry](tools/server.py) · [Permissions](tools/permissions.py) · [Backend nutrition rules](../../README.md#-nutrition-rules)

Existing grants remain valid after a tool update. Refresh discovery to see registry changes. Legacy pending confirmations without an execution receipt expire after five minutes. [Receipt migration](tools/migrations/0002_direct_execution_receipts.py)

<a id="tool-files"></a>

For a new mutation, declare its fields in `operations.py` and implement the business rule in the owning Django service. [Mutation definitions](tools/operations.py) · [Backend services](../../README.md#-mcp-integration)

### Access and permissions

The resource is `https://macromapper.judeandrewalaba.com/mcp`; the issuer is the
same origin. The app registry is `apps.mcp.tools.server.create_server`.
OAuth uses existing MacroMapper accounts and separate MCP tokens. Every operation
rechecks the active token, scopes and current user's ownership; caller-supplied
user IDs cannot select another account. REST JWTs cannot call MCP.

- `macromapper:read` is required and the only default grant. It reads accessible
  foods and the account's meals, totals, proposals, notifications, AI budget and AI usage.
- `macromapper:spending-report` allows authorized staff to read spending across accounts.
  It requires the read scope and both Django permissions `estimates.view_aiusage` and
  `estimates.view_aibudget`. Each request rechecks staff status and permissions.
  Connect an administrative client with this optional scope and fresh consent.
  Keep it out of the public client's default scopes.
- `macromapper:settings` permits reading and updating your account settings from a connected client. Existing connections require fresh consent.
- `macromapper:write` delegates creation, edits and permanent deletion to the
  client, with the same validation and ownership rules as the application.
- `macromapper:estimate` separately permits paid AI estimates. It also requires
  read/write access and a user-requested paid action; read access alone cannot spend
  provider credits. Tests mock providers and do not make paid requests.

Ordinary edits and user-requested paid estimates can execute directly with the required scopes. Archiving or deleting a record requires preparation, approval in the signed-in MacroMapper app and confirmation. Approval uses the account’s REST JWT and a signed ticket bound to the exact preview. The MCP bearer and browser session cookie cannot approve a change.

A preparation expires after five minutes. Each account can have ten pending. Approval and confirmation recheck the token, account, client, target, payload and current state under lock. A changed target, cancellation or expiry prevents execution. Cleanup discards the private payload and keeps the request UUID and receipt.

Paid work reserves the request before contacting the provider and releases database locks during the wait. After a final permission and state check, publication and receipt commit together. The registry excludes goals, activity management and account credentials.

### Available capabilities

The registry exposes 23 tools covering 21 closed mutation actions. Use
`food_item_id` for catalog food references in meal items and recipe ingredients.
Call `operation_schema(action)` before a change to get allowed fields, required
values, bounds, scopes, `execution_tool`, and `requires_confirmation`. Use `execute_change` directly
for nonpaid edits and `execute_paid_change` for paid work.
When approval is required, prepare the exact action for separate app approval.
Host consent and safety controls still apply.
Meal-item descriptors separate string product identity metadata from the bounded
`natural_servings` array (at most 12 food-specific gram definitions) and
`portion_options` array (at most 20 selectable conversions), matching the
application's writable serializers.

| Area | Read tools | Direct routine changes | Separate app approval |
| --- | --- | --- | --- |
| Foods | `search_foods`, `get_food` | Create foods and update private foods | Archive |
| Meals | `meal_diary`, `get_meal`, `nutrition_totals` | Set day completion, create titled meals and drafts, edit fields or replace `meal_items` through `meal.update`/`meal.draft_update` | Delete |
| Proposals | `list_proposals` (summaries), `get_proposal` (current-item pages) | Edit fields and `meal_items`, accept a reviewed proposal into a new meal | Delete |
| Paid estimation | Read proposals before acceptance | All four estimate/follow-up/adjustment actions, with separate estimate scope | None by default; optional preparation remains available |
| [AI spending](#ai-spending) | `get_ai_budget`, `get_ai_usage`, admin-only `get_ai_spending_report` | - | - |
| Account settings | `get_settings` | `update_settings` with a request UUID and an empty settings object | - |
| Notifications | `list_notifications`, `get_notification` | Read/unread flags; mark all current entries read | Delete one or clear the prepared selection; later arrivals are excluded |

### Diary completion

`meal_diary` returns `entry_date` and `is_complete` alongside the paginated `data` list, even on an empty day. `nutrition_totals` includes `completion_by_date` for every requested date. Completion never filters the totals.

When the user explicitly asks to finish logging or reopen a day, discover `diary.set_completion` with `operation_schema`. Call `execute_change` with write access, a fresh request UUID and `changes` such as `{"entry_date":"2026-08-16","is_complete":true}`. Omit `target_id`. Use `false` to reopen. Saving or deleting a meal reopens affected days. Replaying a request returns its original receipt. Read `meal_diary` for current status.

### AI spending

These reads use the [monthly usage ledger](../../README.md#monthly-ai-spending) without calling OpenAI or changing budgets. Edit budgets in Django admin. USD values are decimal strings. Spending is estimated from reported usage. Unconfirmed calls count toward requests and stay separate from spending.

- `get_ai_budget()` returns the current `budget_type`, effective `model`, `reasoning_effort`, whether a new estimate can start and the next UTC reset. Personal budgets include `monthly_limit_usd`, recorded spending and remaining balance. Shared users see availability without pool amounts.
- `get_ai_usage(month?)` returns the caller's requests, unconfirmed calls, web searches and spend by model across both funding sources. The account comes from the active token.
- `get_ai_spending_report(month?, limit?, offset?)` returns totals by model, shared and personal spend, and accounts ranked by spend. Pages default to 10 users and allow up to 20. Follow `next_offset` while `has_more` is true. Totals span all pages. Only the current month includes the shared budget and remaining balance.

Use a UTC calendar month such as `2026-12` or omit it for the current month. To compare months, request each separately.

### Food and meal fields

Use the same [food and diary contract](../../README.md#food-catalog-api) for REST and MCP. Fetch the current tool list and `operation_schema` before composing a write.

| Operation | Fields |
| --- | --- |
| `get_food` | `food_item_id` |
| `food.create` | Send research citations in `definition.sources`. Each needs a `title`, a `url` and `retrieved_facts` with `retrieved: true` and at least one nutrient amount in `nutrients`. Include the source's `publisher` and `accessed_on` when known. |
| `meal_diary` and `get_meal` | `entry_date` for a day, `meal_entry_id` for one entry |
| `meal.create` and `meal.update` | `title`, `entry_date`, `notes` and `meal_items`. Each reference uses `food_item_id`, `servings` and `position`. Preserve `food_version_id` when resizing a saved item. |
| Meal drafts and proposal reviews | A `meal_items` tree with `name` on each food, `ingredients`, `portion_key`, `holistic_provenance` and `nutrient_provenance`. Source details use `publisher` and `retrieved_facts`. The server checks the catalog and restores attribution. |
| `proposal.estimate` | `original_description` and `entry_date`. The original description stays fixed during review. |
| Follow-ups and adjustments | Send `change_request` with the draft. Read `change_summary` and `applied` before saving. A temporary adjustment receipt identifies the `source_meal_entry_id`. |

Proposal results include `estimation_method`, `estimation_provider`, `estimation_model`, `estimation_response_id` and the accepted `meal_entry_id` when available. Usage reads report `web_search_count`.

#### Client estimates

| Where the values came from | MCP action | Food provenance |
| --- | --- | --- |
| The user supplied exact nutrition, including a dictated label | `food.create` | Send `user_entered`. Omit client model details. |
| The client estimated the food itself | `food.create` | Send `external_ai_estimate` even if the model is unknown. |
| The user asked MacroMapper to estimate a meal | `proposal.estimate` | MacroMapper assigns `internal_ai_estimate` to new estimates. Catalog matches retain their own provenance. |

When your client estimates a food itself, get permission to share the food and use `food.create` with `visibility` set to `public`. Include either or both of these optional fields in `definition` when known. Omit unknown values and keep private identifiers out of these public labels.

```json
{
  "holistic_provenance": "external_ai_estimate",
  "client_reported_provider": "Example AI",
  "client_reported_model": "Example-1",
  "sources": [{
    "title": "Example cereal nutrition label",
    "publisher": "Example Foods",
    "url": "https://example.com/cereal",
    "retrieved_facts": {"retrieved": true, "nutrients": {"calories": "100"}}
  }]
}
```

This example shows the attribution portion of a definition. Include the serving and nutrition fields as well. Client estimates start unverified and use ordinary food write access without a MacroMapper AI charge. `get_food` returns the original model attribution on `current_version`. Later reports can add evidence for the same nutrition without replacing the original attribution.

### Changes and approval

The food, meal and proposal contract changed together. Refresh the tool list and request the current operation schema before writing. Calls with unlisted arguments are rejected, even when all required arguments are present. Earlier pending approvals cannot execute. Existing request UUIDs remain reserved. Inspect the saved record and any prior result before initiating a fresh action. Never automatically repeat paid work with a new UUID.

`execute_change(request_id, action, changes, target_id?)` accepts only this closed
non-removal allowlist. Unknown/read-only fields and ownership changes fail validation.
Meal creation and draft saving require a nonblank `title`. `proposal.accept` saves the reviewed entry. A snack joins the existing Snacks entry for that date when present. Ordinary item collection edits are not deletion
of the meal/proposal itself. Only `food.archive`, `meal.delete`, `proposal.delete`,
`notification.delete` and `notification.clear_all` require app approval. Unknown
actions fail closed until their execution policy is explicitly reviewed.

`prepare_change(request_id, action, changes, target_id?)` handles the 16 nonpaid
actions. The settings action requires read and settings access. Other actions
require read and write access. Routine actions can request optional app approval. A UUID already prepared must complete that approval flow; calling either
direct tool cannot downgrade it. `prepare_paid_change` optionally prepares paid work
with read/write/estimate access. Their action enums are disjoint. Preparation
creates private state without business changes or provider calls, returning an
opaque `confirmation_id` and approval URL containing only that reference. Open
it in MacroMapper and explicitly Approve or Cancel.

`confirm_change(request_id, confirmation_id)` and `confirm_paid_change` consume
only the matching, unexpired app-approved preparation. They accept no changed
payload or caller approval boolean. Confirmation advertises destructive behavior;
paid confirmation also advertises external interaction. Preparation advertises
a private write, not a destructive action/provider call. `execute_change` is limited
to nonpaid non-removals; `execute_paid_change` runs the four paid actions with
read/write/estimate permission and a durable in-progress reservation before provider
I/O. It never creates a fake approved state. Exact repeats recover the existing action or
receipt without executing the request twice.

The tool caller generates a UUID automatically for each intended operation. It
must not ask the user for an ID. Host consent and safety controls still apply.
Preserve that UUID and the exact arguments if a response is interrupted: the same
call retrieves the stored outcome instead of repeating the action. JSON-RPC IDs
are not idempotency keys;
they can reset between sessions. A reused UUID with changed arguments is rejected.
Receipts belong to the original account and OAuth client. Every replay rechecks
current token validity/resource/scopes; refreshed credentials for that same
account/client can recover an outcome. A completed deletion remains recoverable
after its target is gone.

The response carries `request_id`, `action`, `status`, `applied`, `replayed` and
the bounded `result`. `prepared` and `approved` have `applied: false`; the latter
awaits MCP confirmation. `cancelled` and `expired` cannot execute.
`status: completed` means execution finished; paid no-op
outcomes explicitly have `applied: false`. `in_progress` or `uncertain` has
`applied: null` and must not be interpreted as successful application. Inspect
existing records and reuse the same UUID to recover status. Never automatically
submit paid work under a new UUID to bypass an uncertain outcome.

Paid requests persist their reservation before calling a provider. No database
writer lock spans that wait. Fresh token, owner and catalog/target checks run
before publication; business changes and the successful receipt commit together.
A provider/guard/receipt failure leaves a durable uncertain reservation, and any
publication transaction rolls back. A process interrupted without a recorded
outcome may leave an in-progress reservation; it is never restarted automatically.
Receipts are retained without automatic expiry so old UUIDs cannot silently run
again. They store bounded outcomes/digests, not raw tokens or request payloads;
account deletion removes its receipts. Nonpaid business failures roll back both
the change and reservation.

Meal drafts validate the same catalog authorization and ingredient rules as
saving. Every draft item must reference a visible catalog food/version pair. For
a manual food, first execute `food.create`, then use its returned food/version
IDs in `meal.draft_create` or `meal.draft_update`. Supply `origin`, `producer` and any `product_code` as food identity fields. Manual creation requires explicit `visibility`. Confirm public sharing with the contributor. Only a homemade food can be private. Updating a private food cannot publish it. Draft creation saves the diary directly without calling AI. Set `category` to `snack` on a meal or draft. Additional snack creates append to the existing entry for that owner and date. The response identifies the combined entry. An entry supports 50 foods within the existing request budget. Read all pages before replacing the list. For `meal.draft_update`, send the complete list and the exact `updated_at` value as `expected_updated_at`. After a conflict, re-read the entry before editing. When adding a snack via a draft, omit `expected_snacks_updated_at` to append new notes, or supply the destination timestamp and a complete reviewed note to replace it. Combined snack notes cannot exceed 2,000 characters. New entries default to `meal`. Use `meal.update` to move an existing entry between categories or `proposal.update` to set the category before accepting an estimate. Meal reads return `category`. Read provenance and confidence from each food. Proposal reads retain the estimate's provider and score.
Invalid drafts fail before a request receipt or business change is stored.

Pages contain at most 20 records. Nutrition totals cover at most 31 days, 500 meals
and 2,000 meal items; bulk notification operations cover at most 200 existing entries.
Large or deeply nested data is rejected or explicitly marked truncated. Narrow the
request rather than treating truncated output or missing nutrients as complete.

Successful nonpaid mutations return the ordinary result when it fits. An expanded
result exceeding the existing 2,000-node/64-KiB budget, or requiring trimming,
returns an explicitly truncated success receipt with the saved record ID and
readback guidance. The mutation and automatic execution receipt commit together; business
failures still roll back both. Reusing the same request UUID recovers the cached
receipt; use the read tools or website for expanded details.

`meal_diary` can reduce the requested page size to fit the output budget; follow
the returned `next_offset`, rather than adding the requested limit. An oversized
individual meal becomes a marked summary with an accurate item count and no
partial item array. `get_meal(meal_entry_id, item_limit=20, item_offset=0)` preserves
ordinary small-meal reads and pages complete saved items adaptively; follow
`next_offset` as `item_offset` until `has_more` is false before editing. If even
one item or the meal metadata cannot fit without trimming, the response contains
only an explicit summary directing complete review to the saved meal in
MacroMapper. An oversized-item summary preserves `next_offset` for later items;
review the omitted item in MacroMapper before editing the whole meal. Summary
data is never a complete editable meal. At the existing offset ceiling, a
terminal summary explicitly sets `pagination_limit_reached`; use MacroMapper for
the remaining records. No read calls AI or writes to the diary.

Proposal lists do not duplicate current items or historical revision snapshots.
`get_proposal(proposal_id, item_limit=20, item_offset=0)` returns current items and
provider provenance; follow `next_offset` as `item_offset` until `has_more` is false
before editing or accepting. The server can reduce a page to keep complete items
within its existing output budget. Historical snapshots remain available in the
website. A single oversized item returns an explicitly truncated summary directing
review to the existing proposal in MacroMapper. Never use that summary as complete
editable data or repeat the paid estimate to recover detail. This read path also
recovers proposals created before the fix for [#339](https://github.com/VanillaIceCube/MacroMapper/issues/339).
Sanitized tool failures include a reference correlated with the operation name and
exception category in server logs; meal text, tokens and provider errors are omitted.

Four bounded application tool workers keep paid provider waits separate from
OAuth verification. Requests beyond that capacity fail before reserving an
execution; cancellation retains a worker slot until the operation finishes.
An oversized paid result returns a successful, explicitly truncated receipt
with retained proposal IDs or a bounded temporary-adjustment summary. Temporary
adjustments do not modify the diary. Never repeat a paid call to recover detail.

<a id="chatgpt"></a>

## 💬 ChatGPT connection and branding

This package connects to the app-owned MCP server at
`https://macromapper.judeandrewalaba.com/mcp`. It uses existing MacroMapper
accounts, a predefined public OAuth client, and explicit consent.

<a id="-consent-and-client-setup"></a>

### Consent and client setup

Use the predefined public client `macromapper-chatgpt` with S256 PKCE, token authentication method `none` and the app’s exact `/mcp` resource. Match the HTTPS callback shown in the client’s management page. From `backend/` in the enabled profile, register it using the exact reviewed URI:

```sh
uv run --locked python manage.py createapplication public authorization-code --client-id macromapper-chatgpt \
  --name 'MacroMapper for ChatGPT' \
  --redirect-uris '<exact HTTPS callback>'
```

Verify the saved client and callback in Django admin, including after a duplicate-ID message. For issuer-identifying clients, the expected ChatGPT callback is `https://chatgpt.com/connector_platform_oauth_redirect`. [Redirect contract](https://developers.openai.com/plugins/build/auth#redirect-url)

### Connect and choose permissions

The shipped manifest requests `macromapper:read` and `macromapper:feedback`. To offer edits, add `macromapper:write` to `baseScopes`. Account settings require the optional `macromapper:settings` scope. Paid estimates also require `macromapper:estimate`. Update the listing to describe the added capabilities and obtain fresh consent. Refreshing a token cannot expand its scopes. [Client manifest](chatgpt/mcp.json) · [Actions requiring app approval](#available-capabilities)

Sign in with the MacroMapper account and review each requested permission at `/connections/authorize`. Use **Connected Apps** in the profile menu (`/connections`) to revoke the grant.

<a id="-files"></a>

### Connection files

- [`plugin.json`](chatgpt/plugin.json): MacroMapper listing metadata and presentation.
- [`mcp.json`](chatgpt/mcp.json): HTTPS endpoint, public OAuth settings, and least-privilege scopes.
- [`assets/`](chatgpt/assets/): a square PNG export of the existing frontend MacroMapper mark.

The folder contains source metadata and artwork only. There are no local package
or listing builders. Its `.gitignore` excludes ZIP exports and account-specific
`.app.json` files.

<a id="-verification"></a>
<a id="-local-verification"></a>

<a id="checks"></a>

## 🧪 Checks

From `backend/`, run the ordinary suite and then the enabled MCP profile against an isolated database.

```sh
DJANGO_MCP_ENABLED=0 uv run --locked python manage.py test
DJANGO_MCP_ENABLED=1 DJANGO_MCP_BASE_URL=http://localhost:8000 uv run --locked python manage.py test apps.mcp.framework apps.mcp.tools
```

The framework tests exercise discovery, OAuth and transport. The tool tests cover catalog access, proposals, paid operations and app approval with mocked AI. [Framework tests](framework/tests/) · [Tool tests](tools/tests/)
