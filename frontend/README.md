# 🖥️ MacroMapper frontend

The React frontend uses Vite and Material UI for authentication, navigation and the food catalog and meal diary.

## 🧭 Structure

Start with the entry points below. The architecture guide covers folder ownership, module names, and which source files need a sibling test. [Frontend file placement](../docs/ARCHITECTURE.md#frontend)

| To change | Start here |
| --- | --- |
| Routes and layout | [App](src/App.jsx) |
| Account settings | The drawer opens the shared [Settings dialog](src/components/app-core/SettingsDialog.jsx). [AppSettings](src/components/app/AppSettings.jsx) loads the signed-in user's preferences. |
| Header and notifications | [AppHeader](src/components/app-core/AppHeader.jsx), [NotificationsMenu](src/components/app-core/NotificationsMenu.jsx) |
| Sign-in, registration, and password reset | [AuthForm](src/components/app-core/AuthForm.jsx) and [route pages](src/pages/authentication/) |
| Shared colors, typography, and component styles | [Theme](src/theme.js) |
| Diary and daily totals | [DiaryPage](src/pages/diary/DiaryPage.jsx) and [saved meal cards](src/components/diary/DiaryMealCard.jsx) |
| Macro Balance and calorie comparisons | [Shared arc](src/components/nutrition/MacroBalance.jsx), [macro legend](src/components/nutrition/MacroLegend.jsx), and [stacked calorie bar](src/components/nutrition/MacroCalorieBar.jsx) |
| Meal drafts, estimates, and saving | [MealEditorDialog](src/components/meal-editor/MealEditorDialog.jsx) |
| My Foods and inline food creation | [My Foods](src/pages/foods/MyFoodsPage.jsx), [creation and review form](src/components/foods/FoodCreationForm.jsx) and [draft validation and payload](src/domain/food/foodDraft.js) |
| Food rows in the editor and Meal Log | [Shared food row](src/components/nutrition/MealFoodRow.jsx), [editable portions](src/components/meal-editor/MealItemEditorList.jsx), and [saved meal cards](src/components/diary/DiaryMealCard.jsx) |
| Food search, filters, and pagination | [FoodCatalogPicker](src/components/meal-editor/FoodCatalogPicker.jsx) and [food result cards](src/components/meal-editor/CatalogFoodCard.jsx) |

The navigation drawer opens **My Foods** at `/my-foods`. The same **Create food** form opens inside the catalog panel for manual meals and AI review. Public is preselected. Only Homemade offers Private. The review step shows who can reuse the food and requires an explicit save or publication. Leaving the form keeps its draft while the picker remains open.

**Add ingredient** offers catalog search and **Create ingredient**. The [recipe trail](src/components/foods/FoodTree.jsx) shows one recipe at a time. Select an ingredient card to adjust its servings with the half-serving buttons or type an exact amount. Open a draft from its ingredient count or **Edit ingredient**. Choose a parent in the trail to jump back. **Done** returns one level without publishing anything. The summary shows nutrition for the finished dish.

Each ingredient uses the same small macro bar as a meal item. Bar length compares calories with the largest contribution in the current recipe. The colors show the mix of protein, carbohydrates, and fat for the selected portion.

Return to the main recipe and select **Review foods** to check each new food and its audience. A public food can only use public ingredients. The server saves the whole tree together. Only one serving of the finished dish joins the meal draft, using the submitted version. The meal stays editable until **Save meal**. Cancelling the meal does not undo a food publication.

<a id="-domain-architecture"></a>

### Meal-item and nutrition modules

Pages and components import calculations from the public `index.js` of each domain package. Keep React and presentation labels outside those modules. [Meal-item API](src/domain/meal-item/index.js) · [Nutrition API](src/domain/nutrition/index.js)

## 💻 Local development

Show progress and actionable errors inline with [RequestStatus](src/components/app-core/RequestStatus.jsx). Keep the failed item visible and retry the action the user chose. Use [useSnackbar](src/components/app-core/AppSnackbar.jsx) for brief confirmations after success. Repeating an action restarts the timer. Check the current session before showing an asynchronous result.

Use [AuthField](src/components/app-core/AuthForm.jsx) for sign-in, registration and password recovery. Feedback uses three buttons with a single selected type. Settings and feedback share the `app-dialog` paper styles in the theme. Render the `snackbar` from `useSnackbarState()` inside dialogs that stay open so the Close button remains reachable by keyboard.

The signed-in drawer includes an explicitly public GitHub feedback form when enabled. [FeedbackEntry](src/components/app-core/FeedbackEntry.jsx) passes a theme-aware style object as the fourth argument to `showSnackbar(severity, message, duration, alertSx)` so the confirmation can wrap its issue link without changing other alerts. See the [configuration and staff review guide](../docs/FEEDBACK.md).

Use Node.js 24.15+ within 24.x or Node.js 26.x, matching `package.json`.
From the repository root:

```powershell
Set-Location frontend
npm ci
npm start
```

Vite listens on local port 3000. The Docker profile also sets the application hostname and API origin. [Local Docker setup](../deploy/README.md#-local-development)

## ⚙️ Configuration

`VITE_API_BASE_URL` sets the API origin. An unset value in native development uses `http://localhost:8000`. An explicitly empty value uses the page’s origin. Development Compose sets it at runtime. Production Docker builds compile an empty value into `dist/`. Treat all Vite variables as public.

The browser checks Django’s public OAuth resource metadata to discover MCP. Set `DJANGO_MCP_ENABLED=1` on the backend and restart it to enable live connections and consent routes.

Vite’s `base` sets the router and asset prefix independently of the API origin. Production serves the app at the domain root. Nginx serves deep links through the SPA fallback. A subdirectory deployment also needs matching server and API routes. The API location has a longer read timeout for estimates. [Frontend Nginx routes](docker/nginx.conf)

## 🗺️ Routes and behavior

Route pages load through `React.lazy` and the shared `RouteContent` boundary.
The application shell stays usable while a page loads. Authentication guards
run before protected lazy pages render, and a failed import offers a full-page
reload at the current URL, preserving its query and deployment base. Navigating
to another route clears that route's error state. The build emits separate page
chunks; shared vendor code remains part of the signed-out dependency graph.

- `/login`: email and password login
- `/register`: account creation with an optional username
- `/forgot-password`: password-reset email request
- `/reset-password?uid=...&token=...`: choose a new password
- `/`: protected dated meal diary with daily nutrition totals (also available at `/diary`)
- `/diary`: protected dated meal diary with daily nutrition totals
- Any unknown route resolves to the protected home page

Signed-out users who request a protected route are redirected to `/login`.

The diary offers manual entry and an **Estimate meal** path. Estimation keeps a
fast deterministic catalog path for complete matches. When natural-language
input remains unresolved, AI extracts separate provider-aware food searches;
the app resolves each one against the visible catalog and requests sourced
nutrition estimates only for foods still missing. Product-defining terms keep
partial matches from selecting a different menu item.
During review, an **Adjust with AI** field can add a forgotten food or apply a
clear top-level removal or serving correction without discarding current edits.
New follow-up foods also search the catalog before a public estimate is created.
Ambiguous quantities and targets receive a disclosed best-effort assumption at
lower confidence; failed requests keep the draft and input available for retry.
Users must review the persisted draft before saving: they can rename the meal,
switch between validated unit/portion options, remove ingredients, and add catalog foods.
Natural serving sizes supplied for the specific food (for example, Small,
Medium, and Large apples) remain separate from its canonical name. Switching
between these sizes preserves the count and recalculates consumed nutrition
from their gram equivalents; measurement units such as grams and ounces convert
the displayed amount while preserving the consumed weight. Foods without natural
size definitions keep their declared serving and available weight/volume options.
Selected portions survive proposal review and saved-meal editing alongside the
historical nutrition snapshot.
Edit quantity, serving unit and calories on the food row. The ingredient count
opens a recipe, and the **Meal items** breadcrumb returns to its parent or the
whole meal. Details shows sources and lets you edit a leaf ingredient’s macro
grams for the amount eaten. Use Undo to restore a removed item.

Meal Log shows the portion eaten. The editor shows ingredients for one full recipe. The parent
count records the fraction eaten, and scales the composite total once; it does
not rewrite recipe ingredients or separately added foods. AI hierarchy corrections
replace the displayed tree with the validated response, keeping ingredient
identifiers and quantities rather than adding a second copy at meal level.
The same Map Your Meal editor and full set of nutrition, portion, catalog, and
nested ingredient controls are used for AI-reviewed meals, manual mapping, and
editing existing diary entries. Existing meals save back to the same entry
rather than creating a duplicate.
The desktop editor shows the catalog beside the draft. On phones, **Find food**
and **Your meal** share a draft and a save action. Filter the catalog by visibility,
origin, producer or provenance. Select a food’s name to inspect its nutrition and
sources, or use the plus or check to add or remove it. Portion edits update the
chart and totals. Estimate reviews show the proposal's source and confidence. Saved meals and Snacks show provenance and confidence only on individual foods.
**Internal AI Estimate** identifies MacroMapper's estimates. **External AI Estimate** identifies estimates from another client. **User Entered** covers exact values provided by the user through the web app or MCP. Nutrient verification appears separately. AI estimates create public catalog definitions. Edits to consumed nutrition and ingredients stay private on the meal and its ingredient rows.

The **Day complete** switch sits beside the daily calorie total below the Meal Log. It works on empty days. Saving or deleting a meal or Snacks reopens the day. Moving an entry reopens both dates. The switch reflects the signed-in owner's saved status across the web app and MCP.

The [meal client](src/services/meals/mealApiClient.js) uses `/api/food-items/`, `/api/meal-entries/` and `/api/meal-proposals/`. Daily results contain `entry_date`, `is_complete`, `meal_entries` and `totals`. Meals use `category`, `title` and `meal_items`. The diary displays one saved `snack` entry after the numbered meals. Its menu edits or deletes the whole entry. Remove individual foods in the editor. When an entry changes during delete confirmation, the diary refreshes and requires a fresh confirmation. Each entry holds up to 50 foods. Adding a snack loads that day's notes for review and saves the edited text once, up to 2,000 characters. Draft saves check the original entry timestamp and any reviewed snack destination timestamp. A conflict refreshes the diary and keeps the unsaved draft open. Each food has a `name`. The [editor adapters](src/domain/meal-item/adapters.js) read `ingredient_snapshot` from a saved portion and `ingredients` from recipes and drafts, keeping `food_version_id`, `portion_key`, `holistic_provenance` and `nutrient_provenance`. Sources use `publisher` and `retrieved_facts`. Estimate requests use `original_description`. Adjustments use `change_request` and return `change_summary`. [Complete API](../backend/README.md#meal-diary-api)

<a id="-product-intent"></a>

### Meal review

The diary shows the foods and quantities the user reviewed. Preserve portion choices, source labels and unknown nutrient values when displaying a saved meal. [Food identity and portions](../backend/README.md#canonical-food-identity)

<a id="-nutrition-evidence"></a>

### Nutrition evidence

The meal editor shows sources and verification per nutrient. Show an official parent value and inferred ingredient values separately. Label unavailable values explicitly and preserve failed-research warnings while editing. The backend owns the status values and calculation rules. [Nutrition evidence](../backend/README.md#nutrition-evidence)

## 🔐 Sessions and connections

The session store owns tokens and account identity in `sessionStorage`. Protected requests refresh once. Invalid credentials clear the session, and transient failures keep it available for retry. Guard pending requests and notifications against logout or an account change. [Session store](src/services/authentication/sessionState.js) · [Shared session behavior](https://github.com/VanillaIceCube/fullstack-template/blob/main/frontend/README.md#-sessions-and-connections)

Connection login preserves only validated local return paths. [Consent and tool permissions](../backend/apps/mcp/README.md#framework)

The action-review page loads the preview with the signed-in user's JWT. It renders the preview as text, requires an explicit decision and keeps the signed ticket out of the URL. Open it in a top-level window. [Connection pages](src/pages/connections/Connections.jsx)

### Connections response contract

The client requires a JSON object before following a consent callback or confirming a revocation. Malformed successes and non-JSON errors leave a recoverable error in the UI. [Client and error handling](src/services/connections/connectionsClient.js) · [Response tests](src/services/connections/connectionsClient.test.js)

## 🎨 Style guide

Put shared styling and document defaults in the Material UI theme and `MuiCssBaseline`. For component-specific CSS, import a sibling `Name.module.css` with the component’s basename. Use Material UI props for small spacing adjustments. [Notification menu styles](src/components/app-core/NotificationsMenu.module.css)

Use `--page-background` and `--page-text` for the document, and
`--surface-background` and `--surface-text` for panels and controls. The app theme
defines these colors. Keep sibling JSX sections in the order they appear on
screen so keyboard navigation follows the layout.

### Foundations

- Use Material UI components and responsive `sx` values before adding custom
  layout primitives.
- Use the centralized Material UI theme in `src/theme.js`. Its `MuiCssBaseline`
  overrides publish the existing CSS custom properties, including derived border,
  contour and link-focus colors used by component stylesheets.
  `App` and the shared test renderer install the app theme and `CssBaseline`.
- Keep common MUI typography, input/focus behavior and app-bar chrome in the theme.
  Keep responsive geometry, contextual surfaces and menu frames in their owning
  components; diary and ingredient menus intentionally differ from header overlays.
  `CssBaseline` provides the border-box reset, numeric formatting, contours, and reduced-motion rules. Authentication link styles live beside `AuthForm`.
- Follow the Field Atlas direction: warm paper surfaces, ink structure, restrained
  cartographic details, and factual rather than clinical language.
- Use Bone `#F6F1E7` for the canvas, Midnight ink `#17324D` for text and
  structure, Forest `#2E6B4F` for confirmed states and primary actions,
  Persimmon `#E46B3C` for editable estimates, and Mineral blue `#A9CAD4` for
  neutral data surfaces.
- Use Midnight ink for calories, Forest for protein, the accessible dark
  Mineral token for carbohydrates, Persimmon for fat, and the named nutrient
  tokens for the remaining tracked nutrients. Apply these semantic tokens consistently to cards,
  legends, and charts. Pair every state color with text, an icon, or another
  non-color cue.
- Use `Newsreader` for editorial headings and `Inter` for navigation, controls,
  labels, and body copy. Apply tabular numerals to nutrition data with the
  `numeric-data` class.
- Prefer one-pixel ink borders, 10–14 px radii, and surface shifts to elevation.
  Shadows should remain subtle and limited to floating menus or focus layers.
- Use 44 px minimum interactive targets by default. The mobile Meal Log menu and
  chevron each use a 24 px square. Preserve visible keyboard focus, reduced
  motion behavior, and WCAG 2.2 AA contrast.
- Keep authenticated and public routes visually consistent with the shared
  application shell.

### Product language and layout

Use sentence case and factual `within target`, `above target`, and `below target`
labels. Source badges combine icon and text; unknown values display `Unavailable`.
Keep editorial mapping language around Describe → Review ingredients → Save to diary;
use ordinary language for settings. Compass/route/pin motifs orient and explain
provenance; decorative coordinates must never imply a user's real location.
Desktop rails and optional detail inspectors retain list context. Mobile actions
remain visible above fixed navigation, and secondary destinations use overflow
rather than crowding primary tabs. Charts describe patterns without praise, blame
or medical interpretation.

### Authentication

- Build public authentication pages with `AuthForm`.
- Give every form a visible heading, native submit behavior, and browser
  autocomplete metadata.
- Show API outcomes through the shared application snackbar.
- Avoid exposing whether an email address belongs to an account in
  forgot-password responses.

### Application shell

- Keep `MacroMapper` as the app-header title.
- Preserve the drawer, notification, profile, and logout entry points when
  adding product routes.
- Keep the Home page specific to MacroMapper and clearly distinguish active
  capabilities from roadmap features.
- Add future product routes behind `AuthenticatedRoute` unless they are
  intentionally public.
- Keep contour lines low contrast and away from dense forms, tables, and data
  visualizations.
- Concentrate mapping language around meal creation and provenance; use plain
  language for ordinary settings and account actions.

### Nutrition surfaces

- Keep labels, semantic colors, gradients, and chart decoration in
  `components/nutrition/nutritionPresentation.js`. Share locale-aware number
  formatting through `utils/nutritionFormatting.js`.
- Use `provenance` for the origin of a food estimate and `evidence` for nutrient verification. Keep AI attribution visible when a source verifies some or all of the numbers. [Evidence statuses](../backend/README.md#publication-and-research)
- Present daily totals as bordered data cards with tabular numerals. Use the
  semantic calorie, protein, carbohydrate, and fat tokens; keep secondary
  nutrients on neutral paper surfaces. Calories use Midnight ink as a neutral
  total and must not reuse a macro color.
- Give every saved meal its own row in Calories by meal. Sort by calories, scale bars to the largest meal, and show each meal’s share of the day’s recorded calories.
- In component-calorie comparisons, use thicker horizontal bars whose total
  length represents component calories and whose stacked Forest, dark Mineral,
  and Persimmon segments represent calories from protein, carbohydrates, and
  fat. Fall back to Midnight ink when macro data is incomplete.
- Use Forest to identify saved meals and confirmed catalog actions, Mineral for
  neutral date and search surfaces, and Persimmon for user-entered food
  estimates.
- Call saved records “meal items” in the interface. Reserve component language
  for the optional ingredient breakdown within a composite food.
- Show the active meal or recipe’s calories beside the Meal items breadcrumb. Keep the overall split in Macro Balance and a macro bar under each food. Respect reduced motion when changing recipe levels.

Diary reads ignore obsolete responses after the date changes or the page unmounts.
Network failures release loading, save and estimation controls, retain draft input,
and expose an error for retry; network failures do not automatically retry writes
or paid estimates.

<a id="checks"></a>

## 🧪 Checks

Use the real router and Material UI controls for keyboard, session and startup checks. For nutrition changes, test known and unavailable values, editable portions and composite calorie-only editing. Adapter tests cover individual meal-item conversions. The public API test covers workflows across modules. [Startup test](src/index.test.jsx) · [Meal-item workflow tests](src/domain/meal-item/index.test.js) · [Test placement](../docs/ARCHITECTURE.md#frontend)

Run these from `frontend/`. The production build also runs strict lint. Use `npm run lint:fix` to apply available fixes.

```powershell
npm test
npm run lint:strict
npm run format:check
npm run build
```

The phone calendar dismissal tests also run with `npm test`. To check calendar
dismissal, Meal Log button hit areas, Food tree navigation at desktop and phone widths, and long client IDs on Connected Apps in touch-enabled Chromium, install it once with
`npx playwright install chromium` and run `npm run test:browser`.

## 🛠️ Maintenance

Use `package.json` for supported dependency ranges and `package-lock.json` for installed versions. Keep shared React dependencies aligned across FullStackTemplate and its applications and product-specific packages in their owning app. [Package manifest](package.json) · [Lockfile](package-lock.json)

The flat ESLint configuration uses Vitest globals, matching the configured test
runner.

The Meal Diary date button and the meal editor use the [shared date picker](src/components/app-core/Calendar.jsx). Choosing a day switches the diary immediately. The meal editor keeps the selected date in the draft until the meal is saved. When changing the diary controls, verify the open calendar stays in the viewport after selecting a date and returning to Today.

The Meal Diary calendar opens from the date button between the arrows. On phones,
Today sits below the calendar grid. On larger screens, the Today shortcut
appears beside the arrows when another day is selected.

Keep Material UI and icons on compatible versions and regenerate the lockfile
together. Prefer `sx` and `slotProps`; preserve accessible control labels. Vitest loads sibling `.module.css` files in jsdom. Assert computed styles in the component suite and verify responsive geometry in a browser. Follow the Node range in `package.json`,
and verify clean installs, strict lint, formatting, tests and production builds.
See [Docker dependency maintenance](../deploy/README.md#development-dependency-reproducibility).

<a id="-related-guides"></a>

## 📚 Reference

- [Backend APIs](../backend/README.md).
- [MCP permissions and client setup](../backend/apps/mcp/README.md).
- [Local Docker and production releases](../deploy/README.md).
