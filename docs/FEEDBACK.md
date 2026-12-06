# Application feedback

## Public submissions

Authenticated users choose **Send feedback** above **Settings** in the drawer. FullStack Template, MacroMapper, and Notoli use the same centered dialog on desktop and phone, with each app’s fonts and colors. The form links to the app’s GitHub Feedback Board (or the issue list for a custom repository) before the user chooses **Post Feedback**. It sends the selected type, original description, destination and draft UUID to `/api/feedback/public/`. The backend adds its configured public release version and derives only a browser family, major version and device category from the incoming user agent. It omits the page, identity and application records.

Run the feedback migrations and configure `DJANGO_FEEDBACK_REPOSITORY` to the public owner/repository and `DJANGO_FEEDBACK_APP_VERSION` to the running release. Create the `user-feedback` label first. Install the Clerk Kent GitHub App and approve Issues write access on the target repository. Inject `CLERK_KENT_APP_ID` and `CLERK_KENT_PRIVATE_KEY` into the backend secret environment. The publisher mints a token scoped to that repository and Issues write. Enable `DJANGO_FEEDBACK_PUBLIC_ENABLED=1` on the backend after provisioning. The signed-in drawer reads the destination from `/api/feedback/public/config/` at runtime and shows Send feedback when Django returns a repository.

GitHub stores the report. Local receipts contain an account-scoped request identifier, keyed content digest, destination and resulting issue number. Identical retries return the existing issue. A definitive rejection can be retried. After an ambiguous network write, the publisher searches for its server-generated marker and only resumes a confirmed issue. If the marker remains absent after checking the bot's recent issues directly, an operator may reset that receipt's publish_started field after independently confirming publication failed. A failed or delayed classification leaves the original issue accessible.

## Production release

Set the repository Actions variable `CLERK_KENT_APP_ID` and store the original multiline PEM as `CLERK_KENT_PRIVATE_KEY`. Set `DJANGO_FEEDBACK_PUBLIC_ENABLED=1` when the installation and label are ready. The existing production release passes the signing credential into its private backend bundle when public publishing is enabled. The frontend discovers availability from the authenticated backend; its image contains no signing material. The footer identifies the deployed source SHA unless the repository variable `DJANGO_FEEDBACK_APP_VERSION` supplies a public release name.

## Automatic triage

Set `FEEDBACK_TRIAGE_ENABLED=1` and supply the per-app `CLERK_KENT_OPENAI_API_KEY` alongside the GitHub App credentials. Production supervises one Django worker on the host. The web process returns the GitHub issue number and link as soon as publication succeeds. The task queue stores the receipt ID. The worker retrieves the report from GitHub and checks its bot author, source label and submission marker before classifying it. Clerk Kent needs Issues read access to the search repositories and Issues write access on the source and selected parent.

For local development, run Django and the worker directly on the host with the same backend environment and SQLite database. Both processes read `backend/.env`. The local Compose profiles keep their SQLite journals inside the container. From the repository root, migrate once and start the host worker in a second terminal.

```sh
uv run --locked --project backend python backend/manage.py migrate
uv run --locked --project backend python backend/manage.py db_worker --queue-name feedback --worker-id feedback --no-reload
```

A submission can survive an interrupted GitHub response. The worker searches for the original publication marker, and transient failures are retried with increasing delays. Production automatically releases interrupted jobs when restarting its single worker. To recover after a forced local termination, first stop that worker, then run `uv run --locked --project backend python backend/manage.py shell -c "from apps.feedback.tasks import recover_worker; recover_worker('feedback')"` before starting it again. To request another pass for published issue 123, call `retry_issue(123)` from `apps.feedback.tasks` in the Django shell.

The worker sends a bounded report and at most twelve public issue excerpts to the Responses API. Clerk Kent searches only open issues in Notoli, MacroMapper, FullStackTemplate, Infrastructure and Agent Hub. Override the list with comma-separated repository names under the same owner in `FEEDBACK_SEARCH_REPOS`. The optional `FEEDBACK_TRIAGE_MODEL` variable overrides the reviewer-family model. Native fields are filled when absent. A bot-authored receipt on the issue preserves the classification for retries. Clerk Kent assigns the best-fit Type, Priority (P0–P3), Domain and Size from the report. If an eligible open ticket covers the same work, Clerk Kent links the report to it as a native sub-issue after checking its current state. Otherwise the classified report stands on its own. Both outcomes keep the `user-feedback` label and finish triage.

## Historical private submissions

Authenticated clients post JSON to `/api/feedback/` with a UUID `submission_id`, a `kind` of `bug`, `feature` or `general`, a required description of up to 2,000 characters, and an optional page category. Only the fixed page categories in the model are valid. Send the category instead of a URL. The server supplies the user, time, version and initial status.

A new submission returns 201. Retrying an identical submission for the same account returns 200. Changing its content while reusing the UUID returns 409. Keep the UUID with the draft through ambiguous network failures. A changed draft needs a fresh UUID. The intake limits each account to ten requests per hour using the Django cache. A shared cache is needed for a limit shared across worker processes. The endpoint has no list or detail view.

In Django admin, staff with feedback permissions can filter by type and status, read submissions, and mark them reviewed or resolved. Original text and captured metadata are read-only. Grant feedback access only to the support staff who need it. File attachments are deferred pending private upload storage, validation and access controls. Intake sends no screenshots, logs or application records.

## Approve a handoff

Set `DJANGO_FEEDBACK_REPOSITORY` to the intended GitHub owner/repository. Route diary and manual logging behavior to MacroMapper. Describe the interaction with a synthetic meal. Keep nutrition history, estimates, and the original diary entry private. The intake works independently of this setting.

Give the designated reviewer the Django permissions to view feedback and to add and view reviewed handoffs. In **Reviewed handoffs**, select the submission and write a fresh summary, affected area, impact, safe reproduction steps and optional user-reported priority. Use synthetic examples. Omit identifying details, private content and credentials. Check the displayed repository and approve the exact text. The saved handoff records its reviewer, timestamp and destination. One original can have one approved handoff. Copy only the **Approved text** field for publication. The original stays available privately.
