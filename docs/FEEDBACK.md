# Application feedback

## Public submissions

Authenticated users choose **Send feedback** above **Settings** in the drawer. FullStack Template, MacroMapper, and Notoli use the same centered dialog on desktop and phone, with each app’s fonts and colors. The form links to the app’s GitHub Feedback Board (or the issue list for a custom repository) before the user chooses **Post Feedback**. It sends the selected type, original description, destination and draft UUID to `/api/feedback/public/`. The backend adds its configured public release version and derives only a browser family, major version and device category from the incoming user agent. It omits the page, identity and application records.

Run the feedback migrations and configure `DJANGO_FEEDBACK_REPOSITORY` to the public owner/repository and `DJANGO_FEEDBACK_APP_VERSION` to the running release. Create the `user-feedback` label first. Install the Clerk Kent GitHub App and approve Issues write access on the target repository. Inject `CLERK_KENT_APP_ID` and `CLERK_KENT_PRIVATE_KEY` into the backend secret environment. The publisher mints a token scoped to that repository and Issues write. Enable `DJANGO_FEEDBACK_PUBLIC_ENABLED=1` on the backend after provisioning. The signed-in drawer reads the destination from `/api/feedback/public/config/` at runtime and shows Send feedback when Django returns a repository.

GitHub stores the report. Local receipts contain an account-scoped request identifier, keyed content digest, destination and resulting issue number. Identical retries return the existing issue. A definitive rejection can be retried. After an ambiguous network write, the publisher searches for its server-generated marker and only resumes a confirmed issue. If the marker remains absent after checking the bot's recent issues directly, an operator may reset that receipt's publish_started field after independently confirming publication failed. A failed or delayed classification leaves the original issue accessible.

## Production release

Set the repository Actions variable `CLERK_KENT_APP_ID` and store the original multiline PEM as `CLERK_KENT_PRIVATE_KEY`. Set `DJANGO_FEEDBACK_PUBLIC_ENABLED=1` when the installation and label are ready. The existing production release passes the signing credential into its private backend bundle when public publishing is enabled. The frontend discovers availability from the authenticated backend; its image contains no signing material. The footer identifies the deployed source SHA unless the repository variable `DJANGO_FEEDBACK_APP_VERSION` supplies a public release name.

## Automatic triage

Set the repository variable `FEEDBACK_TRIAGE_ENABLED=1` and the per-app secret `CLERK_KENT_OPENAI_API_KEY`. The release passes them to the backend. The backend image starts a separate Django worker alongside the web server. For a local backend started outside Docker, run `python manage.py run_feedback_triage` in a second process with the same database and environment.

The submission endpoint returns `issue_number` and `issue_url` as soon as GitHub confirms creation. The database receipt schedules triage without saving a second copy of the report text. The worker reads the issue from GitHub, retries transient failures with increasing delays, and resumes unfinished jobs after restarts. If publication was interrupted, the worker looks up the original submission marker to recover the same issue. To requeue a specific published report, run `python manage.py run_feedback_triage --retry ISSUE_NUMBER`. The worker checks the publishing bot, source label and submission marker before triage. Clerk Kent needs Issues read access to the configured search repositories and Issues write access on the source and selected parent for linking.

The worker sends a bounded report and at most twelve public issue excerpts to the Responses API. Clerk Kent searches only open issues in Notoli, MacroMapper, FullStackTemplate, Infrastructure and Agent Hub. Override the list with comma-separated repository names under the same owner in `FEEDBACK_SEARCH_REPOS`. The optional `FEEDBACK_TRIAGE_MODEL` variable overrides the reviewer-family model. Native fields are filled when absent. A bot-authored receipt on the issue preserves the classification for retries. Clerk Kent assigns the best-fit Type, Priority (P0–P3), Domain and Size from the report. If an eligible open ticket covers the same work, Clerk Kent links the report to it as a native sub-issue after checking its current state. Otherwise the classified report stands on its own. Both outcomes keep the `user-feedback` label and finish triage.

## Historical private submissions

Authenticated clients post JSON to `/api/feedback/` with a UUID `submission_id`, a `kind` of `bug`, `feature` or `general`, a required description of up to 2,000 characters, and an optional page category. Only the fixed page categories in the model are valid. Send the category instead of a URL. The server supplies the user, time, version and initial status.

A new submission returns 201. Retrying an identical submission for the same account returns 200. Changing its content while reusing the UUID returns 409. Keep the UUID with the draft through ambiguous network failures. A changed draft needs a fresh UUID. The intake limits each account to ten requests per hour using the Django cache. A shared cache is needed for a limit shared across worker processes. The endpoint has no list or detail view.

In Django admin, staff with feedback permissions can filter by type and status, read submissions, and mark them reviewed or resolved. Original text and captured metadata are read-only. Grant feedback access only to the support staff who need it. File attachments are deferred pending private upload storage, validation and access controls. Intake sends no screenshots, logs or application records.

## Approve a handoff

Local Compose passes `DJANGO_FEEDBACK_ENABLED` to the frontend build or hot-reload server. Set it in `deploy/.env` and rebuild or restart the frontend when changing the flag.

Set `DJANGO_FEEDBACK_REPOSITORY` to the intended GitHub owner/repository. Route diary and manual logging behavior to MacroMapper. Describe the interaction with a synthetic meal. Keep nutrition history, estimates, and the original diary entry private. The intake works independently of this setting.

Give the designated reviewer the Django permissions to view feedback and to add and view reviewed handoffs. In **Reviewed handoffs**, select the submission and write a fresh summary, affected area, impact, safe reproduction steps and optional user-reported priority. Use synthetic examples. Omit identifying details, private content and credentials. Check the displayed repository and approve the exact text. The saved handoff records its reviewer, timestamp and destination. One original can have one approved handoff. Copy only the **Approved text** field for publication. The original stays available privately.

## Decide where the approved evidence belongs

One designated publisher handles a reference at a time. In an authorized operator environment with access to the approved record and the GitHub CLI, run the read-only check below. The historical handoff command uses the operator’s GitHub credentials. The command sends the approved repository, public reference and optional issue number to GitHub.

```text
python backend/manage.py plan_feedback_handoff <approved-reference>
python backend/manage.py plan_feedback_handoff <approved-reference> --candidate 123
```

1. Search existing approved handoffs and open native issues for the affected behavior, reproduction and acceptance criteria. Inspect related closed issues for prior decisions. A similar title or an independent adoption in another app is insufficient to establish a duplicate.
2. For a unique item, use the approved text and reference to create a native issue in the approved destination. Resolve live fields and assignees. Use Bug for a defect, Feature for a new capability, or Enhancement for a change to existing behavior. Classify Domain by ownership, estimate Size from engineering scope, assign the repository owner and use Backlog. P2 is the ordinary starting priority. User-reported pain informs the reviewer. Preserve owner overrides and the repository’s native automation. [Ticket field guide](TICKETS.md)
3. For a proven duplicate, rerun with `--candidate 123 --verified-duplicate`. Read the current canonical issue and comments directly. Add unique acceptance criteria and one approved evidence comment carrying the reference. Preserve both original histories. If an existing public issue also duplicates the canonical one, record the canonical link and rationale before using native duplicate closure. A merely related or uncertain case stays distinct for human review.
4. Immediately before each mutation, inspect current labels and automation on every affected endpoint. Both `jules` and `codex` protect the item. Leave those endpoints read-only without specific owner authorization. Do not set or remove automation labels.
5. Verify the resulting issue, fields, evidence and receipt by direct readback. An existing reference means inspect and resume only a missing step. After an error, timeout or permission denial, reconcile the issue and comments directly with the publisher before any retry. Search indexes can lag. If the outcome is ambiguous, suspend publication. Keep the original submission until the outcome is resolved.

The command issues only reads. The authorized publisher performs each GitHub change deliberately. Run `python backend/manage.py test apps.feedback` to exercise authenticated intake, admin approval, duplicate and uncertain candidates, protected labels, an existing receipt and a denied GitHub read.
