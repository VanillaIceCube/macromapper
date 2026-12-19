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
| [FoodVersionEvidence and NutritionSource](apps/foods/models.py) | Each evidence record describes how one set of nutrition values was obtained, which nutrients were verified, and any AI attribution. Each citation records the facts retrieved from one source for that check. |
| [MealProposal and MealProposalRevision](apps/estimates/models.py) | The private proposal tracks its owner, estimation details, current revision and acceptance. Each revision stores a title, date, category, notes and meal items. |
| [MealEntry and MealItem](apps/meals/models.py) | An entry groups foods by owner and date and records whether they were logged as a meal or snack. Each item keeps the portion and nutrient totals as logged. Its recorded evidence identifies both the nutrition check and the exact food version. |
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

Use a JWT access token for food, diary and proposal requests. Send only the listed write fields. Unknown fields, read-only fields and obsolete filters fail validation, including fields inside ingredients and sources.

- `GET /api/food-items/` returns active public foods and the current user's private foods. Search by name, producer or source with `search`. Combine `visibility=private|public`, `origin=generic|branded|restaurant|homemade`, a partial `producer` and comma-separated `holistic_provenance` values. Use `ordering`, `offset` and `limit` for browsing.
- `GET /api/food-items/?mine=true` narrows those results to foods the signed-in user owns or has contributed a version to. A public contribution stays public. Logging a food alone does not add it to My Foods.
- `GET /api/food-items/{id}/` returns the current version, structured serving options, nutrients, provenance, citations and nested `ingredients`.
- `POST /api/food-items/` requires a name, explicit `visibility` and a `definition`. Branded and restaurant foods require a producer. Public homemade foods may credit a producer. The service never inserts the account name.
  The response includes `in_my_foods`. An identical public version can be reused without creating a contribution for the requester. If a different version remains preferred in the catalog, the response also includes `submitted_version`. For a new meal item, use the ID and serving details from `submitted_version` when present, otherwise use `current_version`.
  Each row of `definition.ingredients` specifies `servings`, `position` and either `food_item_id` or a complete `new_food` with its own explicit visibility and definition. Send the catalog row's `food_version_id` to reject a changed definition. On creation, up to ten levels of new foods can be submitted together, counting the root. Each recipe pins the submitted versions of its new ingredients. Any error rolls back the entire request. PATCH accepts only existing ingredients.
- `PATCH /api/food-items/{id}/` updates an owned private food. Supplying a complete `definition` adds an immutable version. Visibility cannot change here.
- `DELETE /api/food-items/{id}/` archives an owned private food while preserving versions used by the diary.

Public foods are visible to signed-in MacroMapper users. Choose `public` explicitly before publication. Only homemade foods may be created with `private` visibility. An omitted choice fails validation. Public recipes require public ingredients. Existing private foods remain private and other accounts cannot retrieve them.

Each recipe ingredient supplies `food_item_id`, `servings` and a distinct `position`. The server pins the exact ingredient version. Calories use kcal, sodium and cholesterol use mg, and other nutrients use g. Zero means a known zero. A null or absent nutrient is unknown.

This example creates a public branded food. Manual entries use `user_entered` for either visibility and start unverified.

```json
{
  "name": "Example toast",
  "visibility": "public",
  "origin": "branded",
  "producer": "Example Bakery",
  "product_code": "00123",
  "definition": {
    "serving_quantity": "1",
    "serving_unit": "item",
    "serving_label": "one slice",
    "holistic_provenance": "user_entered",
    "confidence_score": null,
    "nutrients": { "calories": "80", "fiber": "0" },
    "sources": [],
    "ingredients": []
  }
}
```

<a id="-meal-diary-api"></a>

### Meal diary API

All diary operations are scoped to the authenticated owner.

- `GET /api/meal-entries/?entry_date=YYYY-MM-DD` lists entries. `GET /api/meal-entries/daily/?entry_date=YYYY-MM-DD` returns `entry_date`, `is_complete`, `meal_entries` and `totals` for that day.
- `PUT /api/meal-entries/daily/completion/` takes `{"entry_date":"2026-08-16","is_complete":true}` and returns the saved date and flag. Send `false` to reopen. Only the owner can mark a day complete. Empty and low-calorie days are allowed. All days start open. Saving or deleting a meal or Snacks reopens its day, including both dates on a move. Completion never locks entries or changes totals.
- `GET` and `PATCH` on `/api/meal-entries/{id}/` read or update one entry.
- `DELETE /api/meal-entries/{id}/?expected_updated_at={timestamp}` removes a meal or the day's Snacks. URL-encode the exact `updated_at` from the entry the user confirmed. A missing or invalid timestamp returns HTTP 400. If the entry changed, HTTP 409 leaves it intact. Refresh the diary and get a new confirmation before deleting.
- `POST /api/meal-entries/` takes `entry_date`, optional `title` and `notes`, and a list of `meal_items`. Each item needs a visible `food_item_id`, positive `servings` and a unique `position`. New entries use current versions. For quantity edits, send the original `food_version_id` at the same position to preserve the pinned version and meal-specific adjustments.
- `POST /api/meal-entries/drafts/` and `PUT /api/meal-entries/{id}/draft/` save the editor's full `meal_items` tree with `entry_date`, `title` and optional `notes`. Each food has a stable `key`, `name`, `food_item_id`, `food_version_id`, serving fields, `portion_key`, `nutrients` and nested `ingredients`. Existing archived versions are valid only if the meal already uses them. Attribution is restored from server records.
- `POST /api/meal-entries/{id}/adjustments/` takes `change_request` and the current draft. The response includes `applied`, `change_summary` and a temporary `proposal`. Save the reviewed draft to change the diary.

Entries return `category` as `meal` or `snack`. Direct and draft creation default to `meal`. Edits that omit `category` preserve the saved choice. Daily totals include both categories. Each owner has at most one `snack` entry per date. Later creates and accepted proposals append foods and notes to that entry, preserving its ID, title and previously logged portions. Editing the existing entry replaces its submitted foods. Moving another entry to Snacks on an occupied date merges it into the destination, including its proposal links. Use the returned entry ID for subsequent edits. Each meal or daily Snacks entry supports up to 50 top-level foods.

Send the original `updated_at` as `expected_updated_at` when updating a draft. When a draft adds foods to a different Snacks entry, send its `updated_at` as `expected_snacks_updated_at` alongside the complete reviewed `notes`. Use an empty string to clear the note or a null timestamp if the day had no Snacks entry. Omitting this timestamp appends any new notes. The combined snack note is limited to 2,000 characters. A stale timestamp returns HTTP 409 and rolls back the entire save. Refresh the diary and review changes before resubmitting.

If the title is omitted or blank on REST creation, snacks default to `Snacks`. Meals get a title such as `Meal-00`. Numbering starts at the owner's meal count for that date and skips titles in use. Saving an entry never calls AI to generate its title.

Each saved item includes consumed nutrient amounts and its `ingredient_snapshot`. Saved meals and Snacks report provenance and confidence on individual foods only. Accepted proposals retain their estimation method, provider, confidence and revision history.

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
edited nutrient value back to its public food version and source URL.

- `GET /api/meal-proposals/`
- `GET /api/meal-proposals/{id}/`
- `POST /api/meal-proposals/` with `original_description` and `entry_date`
  - Returns descriptions fully resolved by the fast deterministic catalog path
    without calling the model. When that path leaves anything unresolved,
    OpenAI first extracts separate structured food intents containing producer,
    quantity, aliases, and product-defining terms without web search.
  - Resolves each extracted intent independently against visible public and
    private catalog foods. Producer constraints and product-defining terms
    prevent a generic or partial match from selecting a different menu item.
    Only intents still unmatched are sent to OpenAI with web search for a full
    nutrition estimate.
  - Materializes the normalized AI result and its ingredients as deduplicated,
    immediately active, read-only public foods only after a server-side
    publication boundary reconstructs allowlisted fields, validates numeric and
    source data, normalizes catalog text, and rejects control, markup, URL-like,
    instruction-like, or personal-metadata payloads. The private proposal
    references those exact versions. Its description, date, owner and review
    state stay private.
- `PATCH /api/meal-proposals/{id}/` with edited `title`, `entry_date`, `category`, `notes` and/or
  `meal_items`
- `POST /api/meal-proposals/{id}/follow-up/` with `change_request`, the current
  `title`, `notes`, `entry_date`, and current `meal_items`
  - Sends the original description and current reviewed draft to the estimation
    provider, then applies validated additions and corrections to the targeted items.
  - Preserves existing foods and local review edits, rejects duplicate
    additions, and requires the provider to make a disclosed best-effort
    assumption when a target or portion is ambiguous.
  - Resolves AI-extracted additions against the visible catalog before
    materializing genuinely new public foods with their sources and provenance,
    then records a separate immutable `ai_follow_up` proposal revision.
- `POST /api/meal-proposals/adjustments/` with a `change_request`, the current
  builder `title`, `entry_date`, optional `notes`, and editable `meal_items`
  - Creates a draft from manually assembled foods, then applies the requested
    constrained AI adjustment when possible.
- `DELETE /api/meal-proposals/{id}/` for unaccepted drafts
- `POST /api/meal-proposals/{id}/accept/` with an empty body or `expected_snacks_updated_at` for reviewed daily snack notes. With that field, acceptance uses the proposal's reviewed notes verbatim and keeps estimation context in the proposal history.
  - Creates a dated meal snapshot and locks the proposal. Edited portions
    report `user_modified_estimate` with no verification or confidence score.
    The original evidence record remains linked for attribution.

Estimation can reuse a visible catalog match without a provider call. Research for unmatched items uses the existing deadline and worker limits. The provider flow keeps `store=false`. A failed follow-up preserves the draft. [Provider and publication tests](apps/estimates/tests/test_catalog_publication.py)

### Proposal history

`MealProposal` stores the private `original_description` and the estimation method (`catalog` or `ai`). The service, model and response are recorded separately as `estimation_provider`, `estimation_model` and `estimation_response_id`.

`current_revision` points to the numbered `MealProposalRevision` that supplies `title`, `entry_date`, `category`, `notes` and `meal_items`. A new estimate starts as `meal`. Editing the category in review or a follow-up carries it through acceptance. Revisions record `revision_type`, `change_request` and `change_summary`. Sort by `revision_number` to read the history. An empty builder draft is valid. A user review, applied AI follow-up or acceptance appends a revision and advances the pointer atomically.

Acceptance sets `accepted_at` and links the new `meal_entry_id`. The API derives `status` from the timestamp. Deleting the entry clears the link and leaves the proposal locked. [Proposal review tests](apps/estimates/tests/test_proposal_review.py)

Migration `0009` preserves unknown dates and detects conflicting acceptance records. Migration `0011` checks the order of existing revisions and links the current content. Migration `0013` converts saved draft trees and source data without calling an AI service, publishing a food or changing the meal's nutrition. Conflicting keys stop migration for review. [Migration tests](apps/estimates/tests/test_proposal_migrations.py)

<a id="-food-identity-and-portions"></a>

## 🥗 Nutrition rules

<a id="-canonical-food-identity"></a>

### Canonical food identity

Each row has a primary key. Signatures help match new submissions to existing records at three levels.

- `FoodItem.signature` matches a public product by normalized name, producer, origin and optional product code. Branded and restaurant classifications can describe the same commercial product. Homemade bylines stay separate from commercial producers. Existing collisions keep their IDs and require review before publication. [Identity rules](apps/foods/identity.py) · [Matching examples](apps/foods/tests/test_canonical_identity.py)
- `FoodItemVersion.signature` matches the serving, nutrients and pinned ingredients within a food. For recipes it also records which verified totals override ingredient sums. Changing that calculation creates a new version.
- `FoodVersionEvidence.signature` matches an evidence record within a version. New confidence, verification, regional evidence, AI responses or citations can support the same definition. Each evidence record cites a URL at most once.

The original evidence record (`is_original`) preserves attribution. The preferred evidence record (`is_preferred`) supplies the catalog's provenance, verification and confidence. A new check becomes preferred only when it has stronger evidence. The same check can hold both flags. Food migration `0016` renames the preference flag and keeps its uniqueness constraint per version. The catalog shows each cited URL once. Existing meals keep their recorded evidence and nutrition. [Publication and version-selection tests](apps/foods/tests/test_version_publication.py)

Food migration `0012` drops old copy links and the metadata saved for reversing earlier migrations. Reversing `0012` recreates empty fields. It cannot restore their values.

Food migration `0013` renames the ingredient model and its fields in place. Existing recipe links, quantities and positions stay intact. The catalog exposes `ingredients` in `position` order. Version and evidence signatures retain their original byte format so a rename alone cannot create duplicates.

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

| How the values were obtained | `holistic_provenance` | Visibility |
| --- | --- | --- |
| A user supplies exact values, directly or through MCP | `user_entered` | Public, or private for homemade foods |
| An external client estimates the values | `external_ai_estimate` | Explicitly public |
| MacroMapper estimates the values, including requests through MCP | `internal_ai_estimate` | Public |
| A first-party record supplies the data | `official` | Catalog evidence only |
| A user changes a meal's nutrition or ingredients | `user_modified_estimate` | Private to that meal |

Food migration `0021` updates existing evidence and nested proposal revisions in place. Previous community submissions with client model or provider metadata become external AI estimates. The rest become user entries because the previous format did not record whether an anonymous estimate used AI. Food identity, signatures, evidence links and logged nutrition stay fixed.

Food migration `0020` adds `client_reported_provider` and `client_reported_model` to each evidence record. Only [MCP food creation](apps/mcp/README.md#client-estimates) accepts these public labels. Both REST and MCP return the original labels for the version. MacroMapper's own provider and model fields remain server-controlled. Client attribution affects the evidence signature only when supplied. It leaves existing signatures, verification, confidence and AI spending unchanged.

Each `FoodVersionEvidence` record describes one estimate or check. Its `holistic_provenance` records the origin of the full set of values. An AI estimate remains an AI estimate even if an official source confirms every nutrient. The required `nutrient_provenance` records coverage and supporting links per nutrient. The app fills it in for manual entries, including zero values. Migration `0014` marks missing historical evidence as unverified. The API exposes both provenance fields by their model names.

Use `version.evidence_records` to read all checks for a food version. Each check can cite several sources. Each `NutritionSource` links to one evidence record through `food_version_evidence`. The `publisher` identifies who published the page. New citations require `retrieved_facts` with `retrieved` set to true and at least one recognized, finite, nonnegative nutrient amount. Zero counts. AI estimates can still be saved when no citation qualifies. A retrieved fact alone does not verify a nutrient. A later check can cite the same URL without replacing earlier evidence.

Food migration `0015` renames the source model, its fields and the `FoodIngredient.recipe` link in place. Sources use `publisher` and `retrieved_facts`. Food migration `0018` updates stored verification labels.

Zero is a known value. Null means unknown. A leaf needs at least one finite, nonnegative nutrient before publication. Verification applies to each nutrient independently. A retrieved first-party source must match the product, brand, region, serving and reported value. Verified parent fields take precedence over inferred ingredient totals. Confidence is tracked separately. [Evidence calculation](apps/foods/evidence.py)

| Evidence status | What clients can show |
| --- | --- |
| `official_verified` | All populated parent nutrients have matching official evidence. |
| `source_backed_ai_ingredients` | Parent values have official evidence. Some ingredients are inferred. |
| `partially_source_backed` | Only the identified fields have matching evidence. |
| `internal_ai_estimate` | MacroMapper estimated the nutrients and no parent fields are verified. |
| `unverified` | Values have a recorded origin but no verified source. |
| `user_modified_estimate` | The user changed the definition. Original sources provide its history. |
| `legacy_unverified` | The saved record predates evidence tracking. |

<a id="-snapshot-and-adjustment-invariants"></a>

### Saved meals and adjustments

`MealProposal`, `MealProposalRevision` and `MealEntry` use `title` for the whole meal. Estimates migration `0008` and meals migration `0012` rename the columns in place. The API uses `title` for the meal and `name` for an individual food or ingredient.

Use `entry.meal_items` for the saved rows returned as `meal_items` in the API. Each `MealItem` links to one `FoodVersionEvidence` through `food_version_evidence`. That record identifies the exact `FoodItemVersion`. A later check can support the same numbers without changing which evidence a meal used. The version defines one serving, while the item records how many servings were eaten and the resulting totals.

The diary returns `position` for each item. It reads `serving_quantity`, `serving_unit` and `serving_label` from the pinned version. It reads `name` and `producer` from the linked food, so renames appear in older meals. Reversing meal migration `0009` can repopulate those fields from linked records but cannot recover earlier names.

Changing nutrition or ingredients sets `MealItem.is_user_modified` for the affected portion. Changing only how many servings were eaten scales the totals. Neither operation creates a food, version or evidence record. [Meal draft tests](apps/meals/tests/test_meal_drafts.py)

Each `MealIngredient` belongs to one meal item. Its `food_version_evidence` points to the nutrition check used for that ingredient. A top-level ingredient has no `parent`. Nested ingredients point to another row in the same meal item. The serving count is per serving of the parent. For example, a double burger logged without cheese has a bun row and a patty row with two servings. The catalog recipe still includes cheese.

The diary reads unchanged nutrient values from the recorded version or its ingredients. `nutrient_overrides` keeps only differences per serving. A missing key inherits the calculated value, zero records a known amount and `null` records an unknown amount. Meal migration `0010` moves saved ingredient trees into rows. The `ingredient_snapshot` property rebuilds the tree from those rows. The API returns `ingredient_snapshot` with nested `ingredients`. Proposal revisions keep their own draft data. [Ingredient tests](apps/meals/tests/test_ingredient_graph.py)

Migration `0010` accepts omitted citation facts only when the recorded facts are empty. If an older diary marked a source official while the catalog classification was unknown, `MealIngredient.evidence_overrides` keeps that flag private to the logged ingredient. It also preserves the original unverified label on older adjusted portions. Migration `0017` adds this nullable column to databases that already ran the earlier version of `0010`.

Migration `0010` stops and identifies the meal item for review if an ingredient's evidence or serving count is ambiguous. Meal migration `0011` renames the item's evidence link and uses `portion_key` for the portion choice on both models. The diary, editor and proposal API all use `portion_key`. [Migration tests](apps/meals/tests/test_migrations.py)

An adjustment to a saved meal returns a draft for review and cleans up its temporary proposal. A successful builder adjustment retains its proposal. Only saving the reviewed draft changes the diary. [Adjustment lifecycle tests](apps/estimates/tests/test_adjustment_lifecycle.py)

## ✉️ Email

Local development writes messages to the console. For Resend, set `DJANGO_EMAIL_BACKEND=anymail.backends.resend.EmailBackend`, supply `DJANGO_EMAIL_HOST_KEY` privately, and use a verified sender in `DJANGO_DEFAULT_FROM_EMAIL`. For SMTP, use `django.core.mail.backends.smtp.EmailBackend` and the SMTP settings above. [Email configuration tests](config/tests/test_email_configuration.py) · [Production inputs](../deploy/README.md#production-configuration)

Resend uses a 10-second timeout by default. A timeout can follow provider acceptance, so sending has no automatic retry. Password recovery gives the same public response for known and unknown accounts and logs a fixed error without provider data, recipients or reset tokens. [Delivery tests](config/tests/test_email_delivery.py) · [Account tests](apps/authentication/tests/)

## 🔌 MCP integration

REST views and MCP tools share actor-scoped services for public and private foods, diary entries, estimate proposals and recipient notifications. These services recheck ownership and commit writes. Serializers validate request fields. The MCP guide lists scopes, retry behavior and which actions require app approval. [Food services](apps/foods/services.py) · [Diary services](apps/meals/services.py) · [Estimate services](apps/estimates/services.py) · [Notification services](apps/notifications/services.py) · [MCP tools](apps/mcp/README.md#application-tools)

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
