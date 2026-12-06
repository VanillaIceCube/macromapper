# Application feedback

## Public submissions

Signed-in users choose **Send feedback** above **Settings** in the drawer. The dialog links to the app’s GitHub Feedback Board, or to the issue list for a custom repository. **Post Feedback** creates a public issue through Clerk Kent and returns its link.

The form sends the type, original description, destination and draft UUID to `/api/feedback/public/`. Django adds the release version, browser family and major version, and device category. The issue omits the current page, account details and app records. MCP submissions say “Submitted via MCP” in place of the browser and device.

GitHub stores the report. Django keeps a receipt with the account, submission ID, keyed content digest, repository and issue number. Retry an unchanged draft with the same ID. Editing the draft requires a new ID. Once GitHub confirms an issue number, the link stays available even if restoring Backlog or classifying the report fails.

## Production release

Run the feedback migrations, create the `user-feedback` label and install Clerk Kent with Issues write access on the public destination. The production manifest sets `DJANGO_FEEDBACK_REPOSITORY`. The release uses the source commit as the version unless `DJANGO_FEEDBACK_APP_VERSION` supplies a public release name.

Both switches default to off. Configure them separately in the repository’s Actions settings.

| Feature | Repository variable | Required credentials |
| --- | --- | --- |
| Public posting | `DJANGO_FEEDBACK_PUBLIC_ENABLED=1` | `CLERK_KENT_APP_ID` variable and `CLERK_KENT_PRIVATE_KEY` secret containing the multiline PEM |
| Background triage | `FEEDBACK_TRIAGE_ENABLED=1` | The same GitHub App credentials plus this app’s `CLERK_KENT_OPENAI_API_KEY` secret |

The release checks for missing credentials before stopping the running app. You can pause new submissions while the worker finishes queued reports. The drawer reads `/api/feedback/public/config/` at runtime. Django hides the entry and rejects public submissions when posting is disabled or the destination or signing credentials are missing.

## Automatic triage

The Django task receives the receipt ID and reads the report from GitHub. It verifies Clerk Kent’s authorship, the `user-feedback` label and the submission marker. Clerk Kent needs Issues read access across the search repositories and Issues write access on the source and selected parent.

1. Search open issues in Notoli, MacroMapper, FullStack Template, Infrastructure and Agent Hub. Set `FEEDBACK_SEARCH_REPOS` to a comma-separated list of repository names under the same owner to change the search scope.
2. Send the report and up to twelve public issue excerpts to the Responses API. The model proposes a title, summary, Type, Priority, Domain, Size and an optional parent. `FEEDBACK_TRIAGE_MODEL` overrides the default model.
3. Save the decision in a hidden Markdown comment in the issue body for retries. Preserve manual edits and existing field values.
4. Link the report only if the parent is still open and eligible. Once GitHub confirms the link, add an italicized “Child of” link below the submission details. Standalone reports get no extra line. Clerk Kent posts no separate triage comment.

### Run and recover the worker

Production runs [one supervised worker on the host](../deploy/README.md#production-feedback-worker). For local triage, run Django and the worker on the host with the same `backend/.env` and SQLite database. The local Compose profiles keep SQLite journals inside the container. From the repository root, migrate once and start the worker in a second terminal.

```sh
uv run --locked --project backend python backend/manage.py migrate
uv run --locked --project backend python backend/manage.py db_worker --queue-name feedback --worker-id feedback --no-reload
```

- **Lost GitHub response.** The publisher and worker look for the original submission marker, including on recently closed issues. This lookup prevents a duplicate post. Only reset `publish_started` after independently confirming that GitHub never created the issue.
- **Interrupted worker.** Production releases interrupted jobs on restart. After a forced local termination, stop the worker and run `recover_worker("feedback")` from `apps.feedback.tasks` in the Django shell before restarting it.
- **Failed triage.** The worker retries with increasing delays. To retry a published issue immediately, call `retry_issue(123)` from `apps.feedback.tasks` in the Django shell using that issue’s number.

## Historical private submissions

The separate private endpoint still accepts authenticated submissions. It never posts to GitHub. Send JSON to `/api/feedback/` with a UUID `submission_id`, a `kind` of `bug`, `feature` or `general`, a required description of up to 2,000 characters, and an optional page category. Only the fixed page categories in the model are valid. Send the category instead of a URL. The server supplies the user, time, version and initial status.

A new submission returns 201. Retrying an identical submission for the same account returns 200. Changing its content while reusing the UUID returns 409. Keep the UUID with the draft through ambiguous network failures. A changed draft needs a fresh UUID. The intake limits each account to ten requests per hour using the Django cache. A shared cache is needed for a limit shared across worker processes. The endpoint has no list or detail view.

In Django admin, staff with feedback permissions can filter by type and status, read submissions, and mark them reviewed or resolved. Original text and captured metadata are read-only. Grant feedback access only to the support staff who need it. File attachments are deferred pending private upload storage, validation and access controls. Intake sends no screenshots, logs or application records.

## Approve a handoff

Set `DJANGO_FEEDBACK_REPOSITORY` to the intended GitHub owner/repository. Route diary and manual logging behavior to MacroMapper. Describe the interaction with a synthetic meal. Keep nutrition history, estimates, and the original diary entry private. The intake works independently of this setting.

Give the designated reviewer the Django permissions to view feedback and to add and view reviewed handoffs. In **Reviewed handoffs**, select the submission and write a fresh summary, affected area, impact, safe reproduction steps and optional user-reported priority. Use synthetic examples. Omit identifying details, private content and credentials. Check the displayed repository and approve the exact text. The saved handoff records its reviewer, timestamp and destination. One original can have one approved handoff. Copy only the **Approved text** field for publication. The original stays available privately.
