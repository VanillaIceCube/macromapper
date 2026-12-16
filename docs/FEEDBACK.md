# Application feedback

## Public submissions

Signed-in users choose **Send feedback** above **Settings** in the drawer. The dialog links to the app’s GitHub Feedback Board, or to the issue list for a custom repository. **Post feedback** creates a public issue through Clerk Kent and returns its link. After posting, choose **View issue** in the 12-second confirmation. Reopen **Send feedback** to see **View last issue** for the most recent successful post until the page reloads or you change accounts. If posting fails, the draft stays open.

The form sends the type, original description and destination to `/api/feedback/public/`. Django adds the release version, browser family and major version, and device category. The issue omits the current page, account details and app records. MCP submissions say “Submitted via MCP” in place of the browser and device.

GitHub stores the report. Django returns the issue number and URL without saving a public receipt or scheduling a job. Each submit creates a new request. If the response is lost, check GitHub before posting again to avoid a duplicate.

## Production release

Run the feedback migrations, create the `user-feedback` label and install Clerk Kent with Issues write access on the public destination. The production manifest sets `DJANGO_FEEDBACK_REPOSITORY`. The release uses the source commit as the version unless `DJANGO_FEEDBACK_APP_VERSION` supplies a public release name.

Public posting defaults to off. Configure the Actions variables `DJANGO_PUBLIC_FEEDBACK_ENABLED=true` and `CLERK_KENT_APP_ID`, and the multiline PEM secret `CLERK_KENT_PRIVATE_KEY`. The release converts `true` to `1` for Django and uses `0` otherwise. It checks the credentials before stopping the running app. The drawer reads `/api/feedback/public/config/` at runtime.

## Automatic triage

[Enable issue triage](SETUP.md#agent-switches) independently of public posting. The [project workflow](../.github/workflows/triage-project.yml) passes the new issue to [Agent Hub](https://github.com/VanillaIceCube/agent-hub/blob/main/docs/SETUP.md#github-issue-intake) with this repository’s `CLERK_KENT_OPENAI_API_KEY` and `OPENAI_REVIEWERS_PROJECT_ID`. Agent Hub handles classification and relationships for GitHub, app and MCP reports. Django returns the issue URL as soon as publication is confirmed. Only GitHub Actions needs the triage key.

Before upgrading an existing installation, [retire the old feedback service](https://github.com/VanillaIceCube/infrastructure/blob/main/deploy/README.md#retire-the-feedback-service). Migration 0006 removes the public receipt and job tables. Existing GitHub issues and private feedback stay intact. For a missed triage event, [run Agent Hub on the existing issue](https://github.com/VanillaIceCube/agent-hub/blob/main/docs/SETUP.md#recovery-and-integrations).

## Historical private submissions

The former `POST /api/feedback/` route returns 404. Before rolling out this change, check request logs for callers of that exact path. Never forward a private report to the public endpoint. Public posting requires the author's explicit choice.

Staff with feedback permissions can still review existing private reports in Django admin and mark them reviewed or resolved. The original text and captured metadata remain read-only.

## Approve a handoff

Set `DJANGO_FEEDBACK_REPOSITORY` to the intended GitHub owner/repository. Route diary and manual logging behavior to MacroMapper. Describe the interaction with a synthetic meal. Keep nutrition history, estimates, and the original diary entry private.

Give the designated reviewer the Django permissions to view feedback and to add and view reviewed handoffs. In **Reviewed handoffs**, select the submission and write a fresh summary, affected area, impact, safe reproduction steps and optional user-reported priority. Use synthetic examples. Omit identifying details, private content and credentials. Check the displayed repository and approve the exact text. The saved handoff records its reviewer, timestamp and destination. One original can have one approved handoff. Copy only the **Approved text** field for publication. The original stays available privately.
