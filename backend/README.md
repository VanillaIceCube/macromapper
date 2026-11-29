# 🐍 MacroMapper backend

Django serves MacroMapper’s food catalog, meal proposals and private diary.

## 🧭 Structure

Start at the project URL configuration to trace a request to its Django app. The architecture guide lists folder owners and test locations. [Root routes](config/urls.py) · [Backend layout](../docs/ARCHITECTURE.md#backend)

| To change | Start here |
| --- | --- |
| Account registration, login or password recovery | [Authentication](apps/authentication/) |
| Recipient notifications | [Notifications](apps/notifications/) |
| Runtime settings and mail | [Django settings](config/settings.py) |
| Catalog, meal estimates or diary entries | [Foods](apps/foods/), [estimates](apps/estimates/) and [meals](apps/meals/) |

## 💻 Local development

Install [uv 0.13.8](https://docs.astral.sh/uv/getting-started/installation/). It manages
Python 3.12 and the local `backend/.venv/`; Conda is no longer required. From the
repository root:

```powershell
uv sync --locked --project backend
uv run --locked --project backend python backend/manage.py migrate
uv run --locked --project backend python backend/manage.py runserver 8000
```

For Docker hot reload, follow the [deployment guide](../deploy/README.md).

## ⚙️ Configuration

Production (`DJANGO_DEBUG=0`) requires an explicit nonblank `DJANGO_SECRET_KEY`.
Static files use Django's default storage and the retained WhiteNoise middleware.

Local runs load ignored `backend/.env`. The database defaults to
`backend/db.sqlite3`; set `DJANGO_SQLITE_PATH` to use another local database.
Use `config/settings.py` for current defaults.

| Setting | Purpose |
| --- | --- |
| `DJANGO_SECRET_KEY`, `DJANGO_DEBUG` | Stable local signing key and debug mode; use a private key and disable debug in production. |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated accepted hosts. |
| `DJANGO_CORS_ALLOWED_ORIGINS`, `DJANGO_CSRF_TRUSTED_ORIGINS` | Explicit frontend origins, including the port during development. |
| `DJANGO_FRONTEND_BASE_URL` | Browser redirects and password-reset links. |
| `DJANGO_EMAIL_BACKEND`, `DJANGO_DEFAULT_FROM_EMAIL` | Delivery backend and sender. |
| `DJANGO_EMAIL_HOST`, `DJANGO_EMAIL_PORT`, `DJANGO_EMAIL_USE_TLS` | SMTP configuration when using an SMTP backend. |
| `DJANGO_EMAIL_HOST_USER`, `DJANGO_EMAIL_HOST_KEY`, `DJANGO_EMAIL_TIMEOUT` | Delivery credentials and timeout; keep credentials out of source control. |

Catalog and manual diary workflows need no AI key. Local estimates use a separate
`MACROMAPPER_OPENAI_API_KEY` from the `MacroMapper Development` project; never
reuse reviewer or production credentials. `OPENAI_MEAL_ESTIMATION_MODEL` selects
the model. See [local estimation setup](../deploy/README.md#-local-estimation-key).

`OPENAI_MEAL_ESTIMATION_TIMEOUT` is a shared wall-clock budget for intent
extraction and estimation, default/max 110 seconds. SDK retries are disabled;
two bounded worker slots prevent timed-out calls from creating an unbounded queue.
Late results cannot publish records. Provider waits occur outside database
transactions; publication, proposal and revision writes commit together afterward.
A missing/unavailable provider returns a safe 503 while preserving the draft.
Blank-name meal saves fall back to a sequential name if generation fails.

## 🗺️ API routes

<a id="-authentication-api"></a>

### Authentication API

Registration, login and reset preserve passwords exactly, including leading and
trailing spaces. Request serializers reject malformed credential/link types with
HTTP 400; email addresses are trimmed and normalized. Registration returns an
explicit client error for duplicate identities and rolls back account creation,
required onboarding and session creation together if any step fails. Recovery
responses remain generic for valid email-shaped input.

- `POST /auth/register/`
  - Body: `email`, `password`, and optional `username`
  - Returns: `access`, `refresh`, `username`, `email`, and a success message
- `POST /auth/login/`
  - Body: `email`, `password`
  - Returns: `access`, `refresh`, `username`, and `email`
- `POST /auth/refresh/`
  - Body: `refresh`
  - Returns a new access token
- `POST /auth/forgot-password/`
  - Body: `email`
  - Always returns a generic success response for valid email-shaped input
- `POST /auth/reset-password/`
  - Body: `uid`, `token`, `password`

REST views and MCP tools use the same actor-scoped operations: catalog queries
and personal writes in `apps/foods/services.py`, diary queries/writes in
`apps/meals/services.py`, proposal operations and reviewed draft saving in
`apps/estimates/services.py`, and recipient activity operations in
`apps/notifications/services.py`. These entrypoints recheck ownership and own
transactions; serializers validate boundary fields and delegate their writes.
Shared business behavior uses the owning app's `services` module. Proposal
follow-ups and ingredient edits live in `apps/estimates/services.py`.
MCP executes additions, ordinary edits (including item replacements) and paid AI
directly under their scopes; only archive/deletion requires separate JWT-authenticated app approval
before consuming the exact action with current OAuth authorization. Automatic
request-UUID protection, provider-wait guards and bounded receipts remain; MCP
does not construct REST requests or invoke viewsets.

<a id="-food-catalog-api"></a>

### Food catalog API

All food and nutrient endpoints require a JWT access token.

- `GET /api/foods/`
  - Returns active shared foods plus personal foods owned by the current user.
  - Accepts `?search=` for case-insensitive name, provider, and source lookup.
  - Filters combine with search: `scope=personal|shared`, a partial `provider`,
    one or more comma-separated `provenance` values, and
    `origin_type=generic|branded|restaurant`.
  - Accepts bounded `limit` and supported `ordering` parameters so catalog
    browsing does not require loading the full visible catalog.
- `GET /api/foods/{id}/`
  - Returns the current serving quantity/unit and human-readable serving label,
    provenance, confidence, nutrients, sources,
    and exact component-version references.
- `POST /api/foods/`
  - Creates a private personal Food Item and its first definition.
- `PATCH /api/foods/{id}/`
  - Updates owned identity fields and creates a new immutable definition when
    `definition` is supplied.
- `DELETE /api/foods/{id}/`
  - Archives an owned personal food without erasing its definitions.
Shared foods are read-only through the user API. Other users' personal foods
resolve as not found. Use `food_item_id` for each component's catalog reference.
Composite definitions store quantities as a decimal count
of each child's serving and pin the exact child version, so later catalog edits
do not rewrite a composite.

Nutrient columns use canonical units and apply to the definition's declared
serving: calories (`kcal`); protein, carbohydrates, fat, fiber, and sugar (`g`);
and sodium and cholesterol (`mg`). A null column means unavailable, while an
explicit zero means a known zero. Additional nutrients can be introduced with
nullable schema migrations so existing catalog versions remain unknown rather
than being rewritten as zero.

Create and update requests supply a nested `definition` object:

```json
{
  "name": "Example toast",
  "origin_type": "branded",
  "provider_name": "Example Bakery",
  "definition": {
    "serving_quantity": "1",
    "serving_unit": "item",
    "serving_label": "one slice",
    "provenance": "user_entered",
    "confidence_score": null,
    "nutrients": {
      "calories": "80",
      "fiber": "0"
    },
    "sources": [],
    "components": []
  }
}
```

<a id="-meal-diary-api"></a>

### Meal diary API

All meal endpoints require a JWT access token and expose only the authenticated
user's entries.

- `GET /api/meals/?date=YYYY-MM-DD`
- `GET /api/meals/{id}/`
- `POST /api/meals/`
- `PATCH /api/meals/{id}/`
- `DELETE /api/meals/{id}/`
- `POST /api/meals/drafts/` with the complete reviewed meal item tree
  - Creates a meal from the same editable draft used by manual mapping and AI
    review, materializing private food versions only where nutrition or
    components changed.
- `PUT /api/meals/{id}/draft/` with the complete reviewed meal item tree
  - Updates the existing meal in place through the same validation and
    materialization path; unchanged items retain their pinned food versions.
- `POST /api/meals/{id}/adjustments/` with an `adjustment`, the current meal
  details, and editable items
  - Applies the existing constrained AI-adjustment flow to a temporary draft
    and returns it for review without changing the saved meal. The edited meal
    is persisted only when the client subsequently saves it.
- `GET /api/meals/daily/?date=YYYY-MM-DD`
  - Returns the day's meals and summed saved nutrient values.

Create requests provide `entry_date`, optional `name` and `notes`, and
`item_inputs`. A new diary entry or draft with a blank or omitted name gets a
local name such as `Meal-00` or `Meal-01`. The number starts at the owner's meal
count for that date and skips names already in use. Saving a meal never calls
AI to name it. Each item contains a visible `food_item_id`, positive `servings`,
and a unique `order`. Saved items pin and copy the selected Food Item version,
including its nested composite components and nullable nutrient columns.
Editing an existing item submits its returned `food_version_id` as
`food_version` so quantity changes continue to use the original saved values even
if the catalog has since changed.

The draft endpoints accept `entry_date`, `name`, optional `notes`, and `items`
in the meal-proposal review shape. This full tree supports quantity, portion,
nutrition, source, and nested-component edits consistently for manual meals,
AI-reviewed meals, and existing diary entries. Existing archived food versions
remain valid only when they were already pinned by the meal being updated.

<a id="-meal-proposal-api"></a>

### Meal proposal API

All proposal endpoints require a JWT access token and expose only the current
user's proposals.

The [meal editor](../frontend/src/components/meal-editor/MealEditorDialog.jsx) sends
estimates, edits and acceptance through the [meal API client](../frontend/src/services/meals/mealApiClient.js).
The [proposal view](apps/estimates/views.py) and the MCP tools call the same
`accept_reviewed_proposal` [service](apps/estimates/services.py). It locks the
draft, verifies its owner and records the accepted meal and food versions together.
The [proposal review tests](apps/estimates/tests/test_proposal_review.py) follow an
edited nutrient value back to its shared food version and source URL.

- `GET /api/meal-proposals/`
- `GET /api/meal-proposals/{id}/`
- `POST /api/meal-proposals/` with `description` and `entry_date`
  - Returns descriptions fully resolved by the fast deterministic catalog path
    without calling the model. When that path leaves anything unresolved,
    OpenAI first extracts separate structured food intents containing provider,
    quantity, aliases, and product-defining terms without web search.
  - Resolves each extracted intent independently against visible shared and
    personal catalog foods. Provider constraints and product-defining terms
    prevent a generic or partial match from selecting a different menu item.
    Only intents still unmatched are sent to OpenAI with web search for a full
    nutrition estimate.
  - Materializes the normalized AI result and its components as deduplicated,
    immediately active, read-only shared Food Items only after a server-side
    publication boundary reconstructs allowlisted fields, validates numeric and
    source data, normalizes catalog text, and rejects control, markup, URL-like,
    instruction-like, or personal-metadata payloads. The private proposal
    references those exact versions; its description, date, owner, and review
    state are never copied into the shared catalog.
- `PATCH /api/meal-proposals/{id}/` with edited `name`, `entry_date`, and/or
  `items`
- `POST /api/meal-proposals/{id}/follow-up/` with `follow_up`, the current
  `name`, `notes`, `entry_date`, and current `items`
  - Sends the original description and current reviewed draft to the estimation
    provider, then applies validated additions and corrections to the targeted items.
  - Preserves existing foods and local review edits, rejects duplicate
    additions, and requires the provider to make a disclosed best-effort
    assumption when a target or portion is ambiguous.
  - Resolves AI-extracted additions against the visible catalog before
    materializing genuinely new shared foods with their sources and provenance,
    then records a separate immutable `ai_follow_up` proposal revision.
- `POST /api/meal-proposals/adjustments/` with an `adjustment`, the current
  builder `name`, `entry_date`, optional `notes`, and editable `items`
  - Creates a draft from manually assembled foods, then applies the requested
    constrained AI adjustment when possible.
- `DELETE /api/meal-proposals/{id}/` for unaccepted drafts
- `POST /api/meal-proposals/{id}/accept/`
  - Reuses unchanged shared definitions. Nutrient or component edits create a
    private `user_modified_estimate` definition linked to the shared base,
    then create a dated meal snapshot and lock the proposal.

Estimation can reuse a visible catalog match without a provider call. Research for unmatched items uses the existing deadline and worker limits. The provider flow keeps `store=false`. A failed follow-up preserves the draft. [Provider and publication tests](apps/estimates/tests/test_catalog_publication.py)

<a id="-domain-contracts"></a>
<a id="-food-identity-and-portions"></a>

## 🥗 Nutrition rules

<a id="-canonical-food-identity"></a>

### Canonical food identity

A food identifies a product. A version records its serving definition, nutrients, pinned ingredients and evidence. Identity uses the normalized name, provider, market and product identifier or qualifying URL. A generic food can have several portion sizes. A marketed size or SKU can identify a different product. Keep unknown markets and ambiguous matches distinct. [Identity rules](apps/foods/identity.py) · [Matching examples](apps/foods/tests/test_canonical_identity.py)

Reuse a shared version for equivalent definitions. New citations or confidence observations can attach to that version. Changed nutrients, components or verification coverage create a new version. Catalog selection favors verified coverage. Saving a substantive personal edit creates a private version linked to the shared original. [Publication and version-selection tests](apps/foods/tests/test_version_publication.py)

<a id="-canonical-names-and-food-specific-portions"></a>
<a id="-meal-interpretation-and-portions"></a>
<a id="-recipes-and-corrections"></a>
<a id="canonical-names-and-food-specific-portions"></a>
<a id="recipes-and-corrections"></a>

### Meal interpretation and portions

Each ingredient keeps its stable draft key, pinned food version and quantity within its parent. Apply the eaten fraction once at the recipe level. For example, three quarters of a recipe uses `servings = 0.75` on the recipe and leaves the full ingredient quantities and separate side dishes intact. A natural-size change preserves the count using that food version’s gram weights. Switching between grams and ounces preserves consumed weight and nutrition. [Recipe portions](apps/estimates/tests/test_recipe_portions.py) · [Serving choices](apps/foods/tests/test_serving_options.py)

Corrections target existing keys. They can move an ingredient, set an absolute fraction or count, select a portion, or remove a subtree. Conflicting edits and cycles fail together. Editing ingredients invalidates the parent’s verification and recalculates totals. Changing only the consumed fraction preserves per-serving evidence. [Recipe editing](apps/estimates/tests/test_recipe_editing.py) · [Evidence after edits](apps/estimates/tests/test_recipe_evidence.py)

<a id="-compatible-evidence-contract"></a>
<a id="-nutrition-evidence"></a>
<a id="-publication-and-research"></a>
<a id="compatible-evidence-contract"></a>
<a id="publication-and-research"></a>

### Nutrition evidence

Zero is a known value. Null means unknown. A leaf needs at least one finite, nonnegative nutrient before publication. Verification applies to each nutrient independently. A retrieved first-party source must match the product, brand, region, serving and reported value. Verified parent fields take precedence over inferred ingredient totals. Confidence is tracked separately. [Evidence calculation](apps/foods/evidence.py)

| Evidence status | What clients can show |
| --- | --- |
| `official_verified` | All populated parent nutrients have matching official evidence. |
| `source_backed_ai_components` | Parent values have official evidence. Some ingredients are inferred. |
| `partially_source_backed` | Only the identified fields have matching evidence. |
| `ai_estimate` | The estimate has no verified parent fields. |
| `user_modified_estimate` | The user changed the definition. Original sources provide its history. |
| `legacy_unverified` | The saved record predates evidence tracking. |

<a id="-snapshot-and-adjustment-invariants"></a>

### Saved meals and adjustments

Saved meals and proposal revisions pin their food versions and component snapshots. Validate a stored snapshot before reusing it. Rebuild an incomplete legacy snapshot from its pinned versions so later catalog edits cannot change a past meal. [Snapshot regression tests](apps/meals/tests/test_component_graph.py)

An adjustment to a saved meal returns a draft for review and cleans up its temporary proposal. A successful builder adjustment retains its proposal. Only saving the reviewed draft changes the diary. [Adjustment lifecycle tests](apps/estimates/tests/test_adjustment_lifecycle.py)

## ✉️ Email

Local development writes messages to the console. For Resend, set `DJANGO_EMAIL_BACKEND=anymail.backends.resend.EmailBackend`, supply `DJANGO_EMAIL_HOST_KEY` privately, and use a verified sender in `DJANGO_DEFAULT_FROM_EMAIL`. For SMTP, use `django.core.mail.backends.smtp.EmailBackend` and the SMTP settings above. [Email configuration tests](config/tests/test_email_configuration.py) · [Production inputs](../deploy/README.md#production-configuration)

Resend uses a 10-second timeout by default. A timeout can follow provider acceptance, so sending has no automatic retry. Password recovery gives the same public response for known and unknown accounts and logs a fixed error without provider data, recipients or reset tokens. [Delivery tests](config/tests/test_email_delivery.py) · [Account tests](apps/authentication/tests/)

## 🔌 MCP integration

MacroMapper’s MCP registry calls the same actor-scoped catalog, diary and proposal services as the REST API. The MCP guide owns tool permissions, app approval and client registration. [MCP guide](apps/mcp/README.md)

<a id="checks"></a>

## 🧪 Checks

Use Django’s test runner from the repository root with the explicit `backend` label. Keep regression cases with the app or configuration they exercise. [Backend file placement](../docs/ARCHITECTURE.md#backend)

From the repository root:

```powershell
uv run --locked --project backend python backend/manage.py test backend
uv run --locked --project backend ruff check backend
uv run --locked --project backend ruff format backend --check
uv run --locked --project backend python backend/manage.py makemigrations --check --dry-run
```

<a id="-estimates-test-organization"></a>

### Estimate tests

Use `uv run --locked --project backend python backend/manage.py test apps.estimates` for the estimate suite. Append a module or class to run a narrower case. Mock provider calls where the service uses them. CI runs Django from `backend/`. [Estimate tests and fixtures](apps/estimates/tests/)

## 🛠️ Maintenance

Declare dependencies in `pyproject.toml` and commit the resolved `uv.lock`.
`uv add --project backend <package>` updates both; use `uv lock --project backend`
after editing the manifest manually. `project.requires-python` in `pyproject.toml`
is the Python version source for uv and CI; keep the Docker base aligned with it. CI/builds use `uv sync --locked`, which rejects stale
lockfiles. Development tools are in the `dev` dependency group; production images
install runtime dependencies with `--no-dev`. Django uses its default test runner and secure password hashing; focused tests may
override hashing within their own test scope.
See [Docker dependency maintenance](../deploy/README.md#development-dependency-reproducibility).

## 🚀 Production

The app release runs Django checks and migrations against the production database after taking a backup. The deployment guide owns host settings, proxy trust and release acceptance. [Production releases](../deploy/README.md#-production-releases) · [Release checks](../deploy/README.md#release-checks)
