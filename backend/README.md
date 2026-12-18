# 🐍 MacroMapper backend

Django serves MacroMapper’s food catalog, meal proposals and private diary.

## 🧭 Structure

Start at the project URL configuration to trace a request to its Django app. The architecture guide lists folder owners and test locations. [Root routes](config/urls.py) · [Backend layout](../docs/ARCHITECTURE.md#backend)

| To change | Start here |
| --- | --- |
| Account registration, login or password recovery | [Authentication](apps/authentication/) |
| Per-account settings | [Settings](apps/settings/) serves authenticated `GET` and `PATCH /api/settings/`. An empty object represents the current preferences. |
| Recipient notifications | [Notifications](apps/notifications/) |
| Public feedback publishing, private historical reports and staff review | [Feedback app](apps/feedback/) · [Setup and review](../docs/FEEDBACK.md) |
| Runtime settings and mail | [Django settings](config/settings.py) |
| Catalog, meal estimates or diary entries | [Foods](apps/foods/), [estimates](apps/estimates/) and [meals](apps/meals/) |

### What each model stores

| Models | Responsibility |
| --- | --- |
| [User](apps/authentication/models.py) and [Settings](apps/settings/models.py) | User identifies the account. Settings provides its preferences record on first use, even while the preferences object is empty. |
| [FoodItem and FoodItemVersion](apps/foods/models.py) | A food holds identity, visibility and the current version. Each version fixes a serving and its nutrients. |
| [FoodIngredient](apps/foods/models.py) | Each row links a `recipe` version to the exact `ingredient` version it uses. `position` sets the display order and `servings` sets the amount per serving of the recipe. |
| [FoodVersionEvidence and NutritionSource](apps/foods/models.py) | Each observation records how one set of nutrition values was obtained, which nutrients were verified, and any AI attribution. Each citation records the facts retrieved from one source for that observation. |
| [MealProposal and MealProposalRevision](apps/estimates/models.py) | The private proposal tracks its owner, estimation details, current revision and acceptance. Each revision stores a title, date, notes and meal items. |
| [MealEntry and MealItem](apps/meals/models.py) | An entry groups foods by owner and date. Each item keeps the portion and nutrient totals as logged. Its recorded evidence identifies both the nutrition check and the exact food version. |
| [MealIngredient](apps/meals/models.py) | Each row records an ingredient in one private meal item. It keeps the ingredient’s exact evidence, parent, position, serving count, portion choice and any nutrient edits. |
| [AIBudget and AIUsage](apps/estimates/models.py) | The budget sets `monthly_limit_usd` and `reasoning_effort`. Each request records `uses_shared_budget` and `web_search_count`. Deleting an account or changing a limit preserves earlier charges. |
| [Notification](apps/notifications/models.py) | The recipient can filter by read status. The timestamp records when the notification was first read and clears when marked unread. |
| [Feedback and ReviewedHandoff](apps/feedback/models.py) | Feedback holds the private report. The handoff preserves the exact redacted text approved for sharing. |
| [ActorLock, Confirmation and Execution](apps/mcp/tools/models.py) | The lock serializes writes per account. A confirmation holds a temporary approval request. The execution receipt prevents a retry from repeating the action after approval expires. |

## 💻 Local development

Install [uv 0.13.8](https://docs.astral.sh/uv/getting-started/installation/). It manages
Python 3.12 and the local `backend/.venv/`; Conda is no longer required. From the
repository root:

```powershell
uv sync --locked --project backend
uv run --locked --project backend python backend/manage.py migrate
uv run --locked --project backend uvicorn config.asgi:application --app-dir backend --port 8000 --reload --no-proxy-headers
```

Uvicorn serves REST in both modes. Set `DJANGO_MCP_ENABLED=1` to enable MCP as well. For Docker hot reload, follow the [deployment guide](../deploy/README.md).

## ⚙️ Configuration

Local runs load `backend/.env` and use `backend/db.sqlite3` unless `DJANGO_SQLITE_PATH` overrides it. WhiteNoise serves static files. [Django settings](config/settings.py)

| Setting | Purpose |
| --- | --- |
| `DJANGO_SECRET_KEY`, `DJANGO_DEBUG` | A stable local key keeps sessions valid across restarts. Production requires a nonblank secret with `DJANGO_DEBUG=0`. |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated accepted hosts. |
| `DJANGO_CORS_ALLOWED_ORIGINS`, `DJANGO_CSRF_TRUSTED_ORIGINS` | Explicit frontend origins, including the port during development. |
| `DJANGO_FRONTEND_BASE_URL` | Browser redirects and password-reset links. |
| `DJANGO_EMAIL_BACKEND`, `DJANGO_DEFAULT_FROM_EMAIL` | Delivery backend and sender. |
| `DJANGO_EMAIL_HOST`, `DJANGO_EMAIL_PORT`, `DJANGO_EMAIL_USE_TLS` | SMTP configuration when using an SMTP backend. |
| `DJANGO_EMAIL_HOST_USER`, `DJANGO_EMAIL_HOST_KEY`, `DJANGO_EMAIL_TIMEOUT` | Delivery credentials and timeout; keep credentials out of source control. |

<a id="meal-estimate-settings"></a>

Catalog and manual diary workflows need no AI key. All paid meal requests use
one server-side `MACROMAPPER_OPENAI_API_KEY`. Mock the provider locally.
`OPENAI_MEAL_ESTIMATION_MODEL` supplies the server default when a budget has
no explicit model. See [application credentials](../docs/SETUP.md#application-credentials).

`OPENAI_MEAL_ESTIMATION_TIMEOUT` is a shared wall-clock budget for intent
extraction and estimation, default/max 110 seconds. SDK retries are disabled;
two bounded worker slots prevent timed-out calls from creating an unbounded queue.
Late results cannot publish records. Provider waits occur outside database
transactions; publication, proposal and revision writes commit together afterward.
A missing/unavailable provider returns a safe 503 while preserving the draft.
Blank-name meal saves fall back to a sequential name if generation fails.

### Monthly AI spending

In Django admin, open **Estimates → AI budgets**. The shared pool starts at $5 per calendar month. **Add AI budget** moves future calls to an independent budget for the selected account. Set $0 to pause AI. Delete an individual budget to return that user to the shared pool. Previous charges stay in their original pool, even if a limit is removed and re-added.

Open **Estimates → Monthly AI spending** and filter by month to see the shared pool total and each user's shared, individual and combined costs. This report is read-only. Accounting begins with the migration. Earlier bills cannot be reconstructed from proposals.

**Server default** follows `OPENAI_MEAL_ESTIMATION_MODEL` (GPT-5.6 Luna unless overridden). Choose a specific model for a budget to override the server on its next request. **Model default** omits the reasoning parameter. **None** explicitly disables reasoning. All [supported models](https://developers.openai.com/api/docs/models) allow Low, Medium, High and Extra high.

| Model | None | Max |
| --- | --- | --- |
| GPT-6 Luna, GPT-6.1 Terra, GPT-5.6 Luna | Yes | Yes |
| GPT-6.2 Sol, GPT-6.3 Astra | No | Yes |
| GPT-5.4 mini | Yes | No |

Admin rejects unsupported combinations. Before changing the server default, check budgets that inherit it. An incompatible reasoning choice prevents paid requests until corrected.

One meal can make several requests for intent, estimation and source research. Before each paid call, REST and MCP [check recorded spending](apps/estimates/spending.py) for the current UTC month. **Paused** means the limit is $0. **Exhausted** means recorded spending has reached or exceeded a positive limit. Both block new calls with HTTP 429 or an MCP tool error. Manual logging and catalog matches remain available.

Any positive balance allows a call. A final request or several overlapping requests can exceed the limit. MacroMapper records each returned cost in full. Pending requests, timeouts and missing usage count as unconfirmed requests and do not reduce the available balance. Definite rejections are discarded. The month resets at midnight UTC on the first.

Estimates use [standard OpenAI prices](https://developers.openai.com/api/docs/pricing) for input, cached input, cache writes, output and web searches. Update rates and tests before enabling another model. The report rounds for display and excludes unrelated project charges. MacroMapper leaves output length and tool calls to OpenAI.

## 🗺️ API routes

<a id="-authentication-api"></a>

### Authentication API

MacroMapper uses the template’s five account endpoints under `/auth/` for registration, login, token refresh and password recovery. Protected requests send `Authorization: Bearer <accessToken>`. [Local routes](apps/authentication/urls.py) · [Request and response fields](https://github.com/VanillaIceCube/fullstack-template/blob/main/backend/README.md#-authentication-api)

<a id="-food-catalog-api"></a>

### Food catalog API

All food and nutrient endpoints require a JWT access token.

- `GET /api/foods/`
  - Returns active public foods plus private foods owned by the current user.
  - Accepts `?search=` for case-insensitive name, producer, and source lookup.
  - Filters combine with search: `visibility=private|public`, a partial `producer`,
    one or more comma-separated `provenance` values, and
    `origin=generic|branded|restaurant|homemade`.
  - Accepts bounded `limit` and supported `ordering` parameters so catalog
    browsing does not require loading the full visible catalog.
- `GET /api/foods/{id}/`
  - Returns the current serving quantity/unit and human-readable serving label,
    provenance, confidence, nutrients, sources,
    and exact component-version references.
- `POST /api/foods/`
  - Send visibility "public" only when the contributor confirms sharing with signed-in users. A public entry uses community provenance and cannot include private components. A homemade recipe can have an optional producer byline. No account name is inferred.
  - Only homemade foods accept an explicit "private" choice. Omitted visibility keeps legacy requests private regardless of origin. PATCH cannot publish existing foods.
- `PATCH /api/foods/{id}/`
  - Updates owned identity fields and creates a new immutable definition when
    `definition` is supplied.
- `DELETE /api/foods/{id}/`
  - Archives an owned personal food without erasing its definitions.
Public foods cannot be edited through PATCH. Other users’ private foods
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
  "origin": "branded",
  "producer": "Example Bakery",
  "product_code": "00123",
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
    review. Nutrition and ingredient edits stay on the private meal item.
- `PUT /api/meals/{id}/draft/` with the complete reviewed meal item tree
  - Updates the existing meal in place. Both adjusted and unchanged items retain
    their original catalog versions.
- `POST /api/meals/{id}/adjustments/` with an `adjustment`, the current meal
  details, and editable items
  - Applies the existing constrained AI-adjustment flow to a temporary draft
    and returns it for review without changing the saved meal. The edited meal
    is persisted only when the client subsequently saves it.
- `GET /api/meals/daily/?date=YYYY-MM-DD`
  - Returns the day's meals and summed saved nutrient values.

Saved meals include the accepted proposal’s estimation method and provider in the read-only
`estimate_source` field, alongside its nullable `confidence_score`. A directly
logged meal has a null `estimate_source`. Each food has its own provenance,
confidence, provider and source links.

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
  - Creates a dated meal snapshot and locks the proposal. Edited portions
    report `user_modified_estimate` with no verification or confidence score.
    The original observation remains linked for attribution.

Estimation can reuse a visible catalog match without a provider call. Research for unmatched items uses the existing deadline and worker limits. The provider flow keeps `store=false`. A failed follow-up preserves the draft. [Provider and publication tests](apps/estimates/tests/test_catalog_publication.py)

### Proposal history

`MealProposal.estimation_method` is `catalog` for catalog matches and `ai` for AI estimates or applied AI changes. `estimation_provider` identifies the service. Migration `0010` renames `generator` and converts `openai` to `ai` without changing provider attribution. The API still returns `generator` with `catalog` or `openai` for existing clients.

The proposal keeps the initial input in `original_description`, exposed as `description` in the API. Its `current_revision` points to the numbered `MealProposalRevision` that supplies `title`, `entry_date`, `notes` and `meal_items`. Accessing `proposal.meal_items` reads the revision’s JSON. An initial builder draft can have an empty list. Saving a review, applying an AI follow-up and accepting the proposal append revisions and advance the pointer in the same transaction. A date or notes change saved without an applicable AI food edit counts as a user review.

`revision_type` records why a revision exists. `created_by` can distinguish an automatically generated proposal from one the owner assembled. The API keeps `name`, `items`, `kind`, `follow_up` and `message`. It calculates `parent_revision_id` from the preceding revision in numerical order.

Only acceptance creates a diary entry from the proposal. It records `accepted_at` and links the `meal_entry`. The API derives `status` from that timestamp. Removing the diary entry clears the link and leaves the proposal locked. Manual meals can be logged directly. [Proposal review tests](apps/estimates/tests/test_proposal_review.py)

Estimates migration `0009` keeps earlier revision dates unknown. It stops for review if a stored status contradicts the acceptance record. Proposal metadata uses `estimation_provider`, `estimation_model` and `estimation_response_id` like food evidence. The API retains `provider_name`, `provider_model`, `provider_response_id` and `accepted_meal_id`. Migration `0011` links each proposal to its latest matching revision or appends a snapshot when its current content differs or has no history. It stops for review if the old parent links disagree with revision order. [Migration tests](apps/estimates/tests/test_proposal_migrations.py)

<a id="-domain-contracts"></a>
<a id="-food-identity-and-portions"></a>

## 🥗 Nutrition rules

<a id="-canonical-food-identity"></a>

### Canonical food identity

Each row has a primary key. Signatures help match new submissions to existing records at three levels.

- `FoodItem.signature` matches a public product by normalized name, producer, origin and optional product code. Branded and restaurant classifications can describe the same commercial product. Homemade bylines stay separate from commercial producers. Existing collisions keep their IDs and require review before publication. [Identity rules](apps/foods/identity.py) · [Matching examples](apps/foods/tests/test_canonical_identity.py)
- `FoodItemVersion.signature` matches the serving, nutrients and pinned ingredients within a food. For recipes it also records which verified totals override ingredient sums. Changing that calculation creates a new version.
- `FoodVersionEvidence.signature` matches an observation within a version. New confidence, verification, regional evidence, AI responses or citations can support the same definition. Each observation cites a URL at most once.

The original observation (`is_original`) preserves attribution. The preferred observation (`is_preferred`) supplies the catalog's provenance, verification and confidence. A new check becomes preferred only when it has stronger evidence. The same check can hold both flags. Food migration `0016` renames the preference flag and keeps its uniqueness constraint per version. The catalog shows each cited URL once. Existing meals keep their recorded observation and nutrition. [Publication and version-selection tests](apps/foods/tests/test_version_publication.py)

Food migration `0012` drops old copy links and the metadata saved for reversing earlier migrations. Reversing `0012` recreates empty fields. It cannot restore their values.

Food migration `0013` renames the ingredient model and its fields in place. Existing recipe links, quantities and positions stay intact. The catalog API continues to use `components` and `order` so saved drafts and clients can keep using the same format.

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

Each `FoodVersionEvidence` record describes one estimate or check. Its `holistic_provenance` records the origin of the full set of values. An AI estimate remains an AI estimate even if an official source confirms every nutrient. The required `nutrient_provenance` records coverage and supporting links per nutrient. The app fills it in for manual entries, including zero values. Migration `0014` marks missing historical evidence as unverified. Clients still receive `provenance` and `evidence`.

Use `version.evidence_records` to read all checks for a food version. Each check can cite several sources. Each `NutritionSource` links to one observation through `food_version_evidence`. The `publisher` identifies who published the page. New citations require `retrieved_facts` with `retrieved` set to true and at least one recognized, finite, nonnegative nutrient amount. Zero counts. AI estimates can still be saved when no citation qualifies. A retrieved fact alone does not verify a nutrient. A later check can cite the same URL without replacing earlier evidence.

Food migration `0015` renames the source model, its fields and the `FoodIngredient.recipe` link in place. The API still uses `provider` and `evidence` for source data. Existing meal snapshots and draft payloads keep their original format.

Zero is a known value. Null means unknown. A leaf needs at least one finite, nonnegative nutrient before publication. Verification applies to each nutrient independently. A retrieved first-party source must match the product, brand, region, serving and reported value. Verified parent fields take precedence over inferred ingredient totals. Confidence is tracked separately. [Evidence calculation](apps/foods/evidence.py)

| Evidence status | What clients can show |
| --- | --- |
| `official_verified` | All populated parent nutrients have matching official evidence. |
| `source_backed_ai_components` | Parent values have official evidence. Some ingredients are inferred. |
| `partially_source_backed` | Only the identified fields have matching evidence. |
| `ai_estimate` | The estimate has no verified parent fields. |
| `unverified` | Values have a recorded origin but no verified source. |
| `user_modified_estimate` | The user changed the definition. Original sources provide its history. |
| `legacy_unverified` | The saved record predates evidence tracking. |

<a id="-snapshot-and-adjustment-invariants"></a>

### Saved meals and adjustments

`MealProposal`, `MealProposalRevision` and `MealEntry` use `title` for the whole meal. Estimates migration `0008` and meals migration `0012` rename the columns in place. The API keeps the `name` key for meal titles. Each food still has its own `FoodItem.name`.

Use `entry.meal_items` for the saved rows returned as `items` in the API. Each `MealItem` links to one `FoodVersionEvidence` through `food_version_evidence`. That record identifies the exact `FoodItemVersion`. A later check can support the same numbers without changing which evidence a meal used. The version defines one serving, while the item records how many servings were eaten and the resulting totals.

Meal migration `0009` renames `order` to `position` and removes five copied fields. The API keeps `order` and reads `serving_quantity`, `serving_unit` and `serving_label` from the pinned version. It reads `food_name` and `producer` from the linked food, so renames appear in older meals. Reversing the migration can repopulate those fields from linked records but cannot recover earlier names.

Changing nutrition or ingredients sets `MealItem.is_user_modified` for the affected portion. Changing only how many servings were eaten scales the totals. Neither operation creates a food, version or evidence record. [Meal draft tests](apps/meals/tests/test_meal_drafts.py)

Each `MealIngredient` belongs to one meal item. Its `food_version_evidence` points to the nutrition check used for that ingredient. A top-level ingredient has no `parent`. Nested ingredients point to another row in the same meal item. The serving count is per serving of the parent. For example, a double burger logged without cheese has a bun row and a patty row with two servings. The catalog recipe still includes cheese.

The diary reads unchanged nutrient values from the recorded version or its ingredients. `nutrient_overrides` keeps only differences per serving. A missing key inherits the calculated value, zero records a known amount and `null` records an unknown amount. Meal migration `0010` moves saved ingredient trees into rows. The `ingredient_snapshot` property rebuilds the tree from those rows. The API returns it as `component_snapshot`. Proposal revisions keep their own draft data. [Ingredient tests](apps/meals/tests/test_component_graph.py)

Migration `0010` stops and identifies the meal item for review if an ingredient's evidence or serving count is ambiguous. Meal migration `0011` renames the item's evidence link and uses `portion_key` for the portion choice on both models. The API and draft data keep `selected_portion_key`. [Migration tests](apps/meals/tests/test_migrations.py)

An adjustment to a saved meal returns a draft for review and cleans up its temporary proposal. A successful builder adjustment retains its proposal. Only saving the reviewed draft changes the diary. [Adjustment lifecycle tests](apps/estimates/tests/test_adjustment_lifecycle.py)

## ✉️ Email

Local development writes messages to the console. For Resend, set `DJANGO_EMAIL_BACKEND=anymail.backends.resend.EmailBackend`, supply `DJANGO_EMAIL_HOST_KEY` privately, and use a verified sender in `DJANGO_DEFAULT_FROM_EMAIL`. For SMTP, use `django.core.mail.backends.smtp.EmailBackend` and the SMTP settings above. [Email configuration tests](config/tests/test_email_configuration.py) · [Production inputs](../deploy/README.md#production-configuration)

Resend uses a 10-second timeout by default. A timeout can follow provider acceptance, so sending has no automatic retry. Password recovery gives the same public response for known and unknown accounts and logs a fixed error without provider data, recipients or reset tokens. [Delivery tests](config/tests/test_email_delivery.py) · [Account tests](apps/authentication/tests/)

## 🔌 MCP integration

REST views and MCP tools share actor-scoped services for catalog and personal foods, diary entries, estimate proposals and recipient notifications. These services recheck ownership and commit writes. Serializers validate request fields. The MCP guide lists scopes, retry behavior and which actions require app approval. [Food services](apps/foods/services.py) · [Diary services](apps/meals/services.py) · [Estimate services](apps/estimates/services.py) · [Notification services](apps/notifications/services.py) · [MCP tools](apps/mcp/README.md#application-tools)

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
