# 🔌 MacroMapper MCP

MacroMapper exposes catalog, diary and meal-proposal tools through an account-bound OAuth connection.

## 🧭 Structure

| Folder | Responsibility |
| --- | --- |
| [`framework/`](framework/) | OAuth, transport and ASGI lifecycle shared across the three apps. |
| [`tools/`](tools/) | This app’s registry, tools and permissions. |
| [`chatgpt/`](chatgpt/) | Connection manifests, branding and artwork. |

- [Shared framework](#framework)
- [Application tools](#application-tools)
- [ChatGPT connection and branding](#chatgpt)
- [Checks](#-checks)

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

Set `DJANGO_FRONTEND_BASE_URL` to the browser origin and start Vite with `VITE_MCP_ENABLED=1`. In production this app enables both profiles. Register the public OAuth client with its exact HTTPS callback before testing a real connection. [Client setup](#chatgpt) · [Deployment and readiness](../../../deploy/README.md#production-mcp)

<a id="application-tools"></a>

## 🧰 Application tools

MacroMapper owns the tool registry and permissions. The registry dispatches into the app’s existing services. [Tool registry](tools/server.py) · [Permissions](tools/permissions.py)

For food identity, portions and evidence statuses returned by tools, use the [backend nutrition rules](../../README.md#-nutrition-rules).

The REST API and these tools call the same actor-scoped catalog, diary, proposal
and notification operations directly. The MCP boundary validates serializer
inputs with an actor context, keeps OAuth, automatic duplicate protection and live state checks, and formats
bounded results; it does not construct REST requests or invoke viewsets.

Existing grants remain valid after a tool update. Refresh discovery to see registry changes. Legacy pending confirmations without an execution receipt expire after five minutes. [Receipt migration](tools/migrations/0002_direct_execution_receipts.py)

### Tool files

The following paths are relative to [`tools/`](tools/).

- `server.py`: a fresh registry, typed tool signatures, execution workers and sanitized transport errors.
- `permissions.py`: local scopes, live OAuth principal checks and actor locking.
- `operations.py`: closed mutation catalog, strict validation, writable-field discovery and domain dispatch.
- `queries.py`: actor-scoped reads, catalog snapshots and adaptive detail pages.
- `services.py`: authenticated read/mutation boundary, automatic request reservation, duplicate recovery and atomic outcome persistence.
- `results.py`: bounded JSON formatting and truthful success receipts.
- `schemas.py`, `models.py`, `migrations/`: typed wire contracts and MacroMapper-only preparations, execution receipts and actor locks.
- `tests/`: domain access, discovery/errors, app approval/execution/replay, paid operations, result limits and HTTP contracts.

The domain APIs live consistently in `foods/services.py`, `meals/services.py`,
`estimates/services.py` and `notifications/services.py`. MCP `operations.py` owns tool validation
and metadata, while those domain services own business changes for both transports.
The services boundary performs real invocation work; no compatibility dispatch modules or re-export facade are retained.

### Access and permissions

The resource is `https://macromapper.judeandrewalaba.com/mcp`; the issuer is the
same origin. The app registry is `apps.mcp.tools.server.create_server`.
OAuth uses existing MacroMapper accounts and separate MCP tokens. Every operation
rechecks the active token, scopes and current user's ownership; caller-supplied
user IDs cannot select another account. REST JWTs cannot call MCP.

- `macromapper:read` is required and the only default grant. It reads accessible
  foods and the account's meals, totals, proposals and notifications.
- `macromapper:write` delegates creation, edits and permanent deletion to the
  client, with the same validation and ownership rules as the application.
- `macromapper:estimate` separately permits paid AI estimates. It also requires
  read/write access and a user-requested paid action; read access alone cannot spend
  provider credits. Tests mock providers and do not make paid requests.

Additions, field/item-collection edits, read flags and paid AI execute directly
under their granted scopes with durable UUID receipts/reservations. This delegates
edit authority and, with estimate scope, provider spending to the connected client;
a compromised client can misuse that authority. Only explicit archive/deletion
actions must be prepared, reviewed
in the trusted MacroMapper app, and then confirmed. The approval page requires
the matching account's REST JWT; MCP bearers and session cookies cannot approve,
even if they possess a preview ticket. The user explicitly approves the exact
server-bound action, target, changes, current records/catalog, client and expiry.
The signed five-minute ticket binds that complete preview to the verified app
user. A compromised MCP client with write/estimate scopes cannot set approval.
The old same-bearer `confirmed=True` handshake did not provide this trust
separation. This verifies a separate app-user decision; it does not prove physical
human presence or defend against compromised app credentials. Host consent/safety
controls still apply. Read remains the only default scope; refresh cannot escalate
grants. Revoke unwanted clients from Connected Apps.

Preparations bind the exact token checksum, account, client, action, target,
payload and catalog/target snapshot for five minutes, with at most ten pending
actions per account. Approval and consumption each recheck live authorization,
ownership and state under actor/record locks. Cancellation, expiry or changed
state prevents execution. Private payloads are removed on consumption/cancellation,
expiry checks and subsequent preparation cleanup; durable terminal UUIDs and
receipts remain. Paid calls reserve once before provider I/O without database
writer locks across the wait. Publication and receipt commit atomically after
another live authorization/state check. These safeguards remain mandatory;
approval does not waive CI or independent security findings. Catalog access
retains existing visibility/ownership rules. Goals/activity and account credential
management remain outside the registry.

### Available capabilities

The registry exposes 16 tools covering 19 closed mutation actions. Use
`food_item_id` for catalog food references in meal items and composite components.
Call `operation_schema(action)` before a change to get allowed fields, required
values, bounds, scopes, `execution_tool`, `requires_confirmation` and the compatibility
`confirmation_required_for_fields` array (now empty). Use `execute_change` directly
for nonpaid edits and `execute_paid_change` for paid work.
When approval is required, prepare the exact action for separate app approval.
Host consent and safety controls still apply.
Meal-item descriptors separate string product identity metadata from the bounded
`natural_servings` array (at most 12 food-specific gram definitions) and
`portion_options` array (at most 20 selectable conversions), matching the
application's writable serializers.

| Area | Read tools | Direct routine changes | Separate app approval |
| --- | --- | --- | --- |
| Foods | `search_foods`, `get_food` | Create/update personal foods | Archive |
| Meals | `meal_diary`, `get_meal`, `nutrition_totals` | Create named meals/drafts; edit fields or replace items through `meal.update`/`meal.draft_update` | Delete |
| Proposals | `list_proposals` (summaries), `get_proposal` (current-item pages) | Edit fields/items; accept a reviewed proposal into a new meal | Delete |
| Paid estimation | Read proposals before acceptance | All four estimate/follow-up/adjustment actions, with separate estimate scope | None by default; optional preparation remains available |
| Notifications | `list_notifications`, `get_notification` | Read/unread flags; mark all current entries read | Delete one or clear the prepared selection; later arrivals are excluded |

`execute_change(request_id, action, changes, target_id?)` accepts only this closed
non-removal allowlist. Unknown/read-only fields and ownership changes fail validation.
Meal creation and draft saving require explicit names, so the direct path cannot
implicitly call paid AI for naming. `proposal.accept` creates a new diary meal;
it does not replace an existing meal. Ordinary item collection edits are not deletion
of the meal/proposal itself. Only `food.archive`, `meal.delete`, `proposal.delete`,
`notification.delete` and `notification.clear_all` require app approval. Unknown
actions fail closed until their execution policy is explicitly reviewed.

`prepare_change(request_id, action, changes, target_id?)` handles the 15 nonpaid
actions with read/write access, including optional stronger protection for a routine
action. A UUID already prepared must complete that approval flow; calling either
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

Meal drafts validate the same catalog authorization and component rules as
saving. Every draft item must reference a visible catalog food/version pair. For
a manual food, first execute `food.create`, then use its returned food/version
IDs in `meal.draft_create` or `meal.draft_update`. This preserves personal-food
ownership and provenance; a source URL or `user_entered` label alone does not
create a catalog food. Draft creation saves the diary directly without an AI call.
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
partial item array. `get_meal(meal_id, item_limit=20, item_offset=0)` preserves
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

The existing `/connections/authorize` page displays each requested permission;
`/connections`, also in the profile menu, lists and revokes the signed-in user's
connections. Consent uses the normal REST login, an account-bound signed ticket
and explicit Allow/Cancel. OAuth credentials do not replace the website session.

Deployment does not itself register clients, add a plugin or grant access.
For separately authorized ChatGPT registration, the current
[OpenAI redirect contract](https://developers.openai.com/plugins/build/auth#redirect-url)
uses `https://chatgpt.com/connector_platform_oauth_redirect` when issuer
identification is supported. This framework advertises
`authorization_response_iss_parameter_supported=true` and includes the matching
issuer in OAuth responses. The operator can register the public client explicitly:

```sh
python manage.py createapplication public authorization-code --client-id macromapper-chatgpt \
  --name 'MacroMapper for ChatGPT' \
  --redirect-uris 'https://chatgpt.com/connector_platform_oauth_redirect'
```

If the client's management page supplies a different exact URI, review it before
changing the allowlist; do not guess older callback paths or add wildcards. The
owner signs in using their ordinary MacroMapper account and reviews consent.
Keep distinct client IDs when appropriate, S256 PKCE, one exact resource parameter
and `token_endpoint_auth_method=none`. Verify the client in Django admin after registration. Duplicate IDs can leave an existing registration unchanged even if the command exits successfully. No dynamic client registration or loopback callback support
is claimed. Live sign-in/tool acceptance remains separate from offline tests;
registering a client does not install a plugin or issue a user grant.

### Connect and choose permissions

The client ID is `macromapper-chatgpt`, with token authentication method `none`
and S256 PKCE. This package requests `macromapper:read` only and advertises read
access. It cannot perform writes or paid estimates with that grant.

To intentionally build a broader variant, add `macromapper:write` to
`baseScopes` in `mcp.json` for requested ordinary mutations. Paid estimates also
require `macromapper:estimate`; both paths require per-action app approval. Review and
update the listing capabilities and descriptions to match that variant before
building, then obtain a new consent grant for its requested scopes. Existing
grants cannot silently gain new scopes.

Follow the [app MCP guide](#-consent-and-client-setup)
for client registration, the exact callback, consent, tool coverage, and
verification. Deployment does not register the client or install a plugin.
No existing installed plugin or registered app identity is assumed here.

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
