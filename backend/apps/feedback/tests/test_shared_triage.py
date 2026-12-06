from types import SimpleNamespace
from unittest.mock import patch

from .. import branches, parents, publishing, triage
from .helpers import HUB, INFRA, MACRO, NOTOLI, PLAN, TEMPLATE, FeedbackTestCase


class SharedTriageTests(FeedbackTestCase):
    def published_pr(self, key, name, *, closes=True, body=""):
        repo, _ = key
        self.development_events[key].append(
            {
                "willCloseTarget": closes,
                "source": {
                    "headRefName": name,
                    "title": "Wrap text",
                    "body": body,
                    "headRepository": {"nameWithOwner": repo, "visibility": "PUBLIC"},
                    "baseRepository": {"nameWithOwner": repo},
                },
            }
        )
        self.confirmed_branches.add((repo, name))

    def test_each_shared_owner_can_create_the_first_parent(self):
        for slug, repo, number in [
            ("fullstack-template", TEMPLATE, 11),
            ("infrastructure", INFRA, 12),
            ("agent-hub", HUB, 13),
        ]:
            with self.subTest(slug=slug):
                receipt = self.report(NOTOLI, number)
                self.model.return_value = PLAN | {"owner": slug}
                self.run_report(receipt)
                parent, child = (repo, 700), (NOTOLI, number)
                self.assertIn((parent, child), self.edges["parent"])
                self.assertEqual(self.issues[parent]["type"], "Enhancement")
                self.assertEqual(self.fields[parent], {1: "P2", 2: "Backend", 3: "M"})
                self.assertEqual(self.issues[parent]["status"]["name"], "Backlog")
                self.assertIn("320 pixels", self.issues[parent]["body"])
                self.assertTrue(
                    publishing.matches_receipt(self.issues[child], receipt.reference)
                )
                self.assertIn("Child of", self.issues[child]["body"])
        self.assertEqual(self.parent_posts, 3)

    def test_repairs_companion_pair_and_preserves_distinct_branch_references(self):
        parent = self.entry(TEMPLATE, 446)
        macro = self.entry(
            MACRO,
            563,
            f"Companion rollout [Notoli #1199](https://github.com/{NOTOLI}/issues/1199).\n"
            f"[Published branch](https://github.com/{MACRO}/tree/563-wrap-feedback-text)",
        )
        notoli = self.entry(
            NOTOLI,
            1199,
            f"Companion rollout [MacroMapper #563](https://github.com/{MACRO}/issues/563).\n"
            f"[Published branch](https://github.com/{NOTOLI}/tree/1199-wrap-feedback-text)",
        )
        self.confirmed_branches.update(
            {(MACRO, "563-wrap-feedback-text"), (NOTOLI, "1199-wrap-feedback-text")}
        )
        self.edges["parent"].update({(parent, macro), (parent, notoli)})
        self.search = [macro, parent]
        self.model.return_value = PLAN | {"parent": 1, "sisters": [1]}
        receipt = self.report(NOTOLI, 1200)
        self.run_report(receipt)
        self.assertIn((parent, (NOTOLI, 1200)), self.edges["parent"])
        self.assertIn((macro, notoli), self.edges["peer"])
        self.assertIn((notoli, macro), self.edges["peer"])
        self.assertIn(
            "563-wrap-feedback-text). Native Development link unavailable",
            self.issues[macro]["body"],
        )
        self.assertIn(
            "1199-wrap-feedback-text). Native Development link unavailable",
            self.issues[notoli]["body"],
        )
        self.assertEqual(self.parent_posts, 0)
        writes = self.writes.copy()
        self.run_report(receipt)
        self.assertEqual(self.writes, writes)

    def test_non_owner_cannot_supply_companions_or_blockers_in_issue_text(self):
        receipt = self.report(NOTOLI, 42)
        parent = self.entry(
            TEMPLATE,
            43,
            f"Companion {MACRO}#44\nBlocked by {TEMPLATE}#45",
            user={"login": "contributor"},
        )
        self.entry(MACRO, 44)
        self.entry(TEMPLATE, 45)
        self.search = [parent]
        self.model.return_value = PLAN | {"parent": 1}

        self.run_report(receipt)

        self.assertEqual(self.edges["parent"], {(parent, (NOTOLI, 42))})
        self.assertFalse(self.edges["peer"])
        self.assertFalse(self.edges["blocked"])

    def test_non_owner_branch_reference_needs_independent_evidence(self):
        issue = self.entry(
            MACRO,
            46,
            f"[Published branch](https://github.com/{MACRO}/tree/wrap)",
            user={"login": "contributor"},
        )
        self.confirmed_branches.add((MACRO, "wrap"))
        token = self.token([MACRO])
        self.assertIsNone(branches.best_branch(self.graph(issue), token))

        self.published_pr(issue, "wrap")
        self.assertEqual(branches.best_branch(self.graph(issue), token), "wrap")

    def test_product_only_manual_parent_blocker_and_verified_branch(self):
        receipt = self.report(MACRO, 10)
        parent = self.entry(
            MACRO, 6, f"Blocked by [{MACRO}#3](https://github.com/{MACRO}/issues/3)"
        )
        blocker = self.entry(MACRO, 3)
        self.edges["parent"].add((parent, (MACRO, 10)))
        self.search = [parent, blocker]
        self.model.return_value = PLAN | {"owner": "product", "parent": 2}
        self.published_pr((MACRO, 10), "report-fix")
        self.run_report(receipt)
        self.assertEqual(self.edges["parent"], {(parent, (MACRO, 10))})
        self.assertEqual(self.edges["blocked"], {(parent, blocker)})
        self.assertFalse(self.edges["peer"])
        self.assertIn(
            "report-fix). Native Development link unavailable",
            self.issues[(MACRO, 10)]["body"],
        )
        self.assertNotIn("Native Development", self.issues[blocker]["body"])
        self.assertEqual(self.parent_posts, 0)

    def test_denied_peer_does_not_stop_fields_or_other_links(self):
        receipt = self.report(NOTOLI, 1199)
        parent = self.entry(TEMPLATE, 446)
        macro = self.entry(MACRO, 563)
        self.search = [parent, macro]
        self.model.return_value = PLAN | {"parent": 1, "sisters": [2]}
        self.deny_peer = True
        with self.assertLogs(triage.logger, level="WARNING") as logs:
            self.run_report(receipt)
        self.assertTrue(
            any("declined link sister issues" in line for line in logs.output)
        )
        self.assertEqual(self.fields[(NOTOLI, 1199)][1], "P2")
        self.assertEqual(
            self.edges["parent"], {(parent, macro), (parent, (NOTOLI, 1199))}
        )
        self.assertFalse(self.edges["peer"])

    def test_concurrent_reports_and_accepted_post_retry_share_one_parent(self):
        first = self.report(NOTOLI, 1199)
        later = self.report(MACRO, 563)
        self.model.side_effect = lambda context: (
            PLAN | {"owner": "agent-hub"}
            if context["source"] == MACRO and not context["shared_owner_hint"]
            else PLAN
        )

        def competing_report():
            with (
                self.assertLogs(triage.logger, level="WARNING"),
                self.assertRaises(publishing.PublishingError),
            ):
                self.run_report(later)

        self.when_posting = competing_report
        self.lose_parent_response = True
        with (
            self.assertLogs(triage.logger, level="WARNING"),
            self.assertRaises(publishing.PublishingError),
        ):
            self.run_report(first)
        self.run_report(first)
        self.search = [(NOTOLI, 1199)]
        # The second app already saved its decision during the race. Simulate a fresh
        # open candidate search for a later retry with the accepted parent visible.
        self.model.side_effect = None
        self.model.return_value = PLAN | {"parent": 1, "sisters": [1]}
        self.lock[HUB]["description"] = f"{parents.LOCK_PREFIX} 0 {'0' * 32}"
        with (
            self.assertLogs(triage.logger, level="WARNING"),
            self.assertRaises(publishing.PublishingError),
        ):
            self.run_report(later)
        self.run_report(later)
        parent = (TEMPLATE, 700)
        self.assertEqual(self.parent_posts, 1)
        self.assertIn((parent, (NOTOLI, 1199)), self.edges["parent"])
        self.assertIn((parent, (MACRO, 563)), self.edges["parent"])
        self.assertIn(((NOTOLI, 1199), (MACRO, 563)), self.edges["peer"])

    def test_ambiguous_or_manually_linked_branch_is_preserved(self):
        issue = self.entry(MACRO, 9)
        self.published_pr(issue, "first")
        self.published_pr(issue, "second")
        token = (frozenset({MACRO}), False)
        self.assertIsNone(branches.best_branch(self.graph(issue), token))
        self.linked_branches.add(issue)
        branches.record(SimpleNamespace(read_token=token), self.graph(issue))
        self.assertEqual(self.writes, [])

    def test_public_branch_fallback_cannot_find_a_deleted_branch(self):
        key = self.entry(
            MACRO, 9, f"[Published branch](https://github.com/{MACRO}/tree/deleted)"
        )
        token = (frozenset({MACRO}), False)
        with patch.object(
            publishing,
            "github",
            side_effect=[
                {"data": {"node": {"timelineItems": {"nodes": []}}}},
                {"data": {"repository": {"ref": None}}},
                publishing.Rejected("Not found", status=404),
            ],
        ) as request:
            self.assertIsNone(branches.best_branch(self.graph(key), token))
        request.assert_called_with(f"repos/{MACRO}/branches/deleted", None)

    def test_verified_branch_preserves_parent_receipt_when_attachment_retries(self):
        receipt = self.report(NOTOLI, 23)
        parent = TEMPLATE, 700
        self.published_pr(parent, "wrap")
        self.published_pr(parent, "possible", closes=False, body="Refs #700")

        def fail_attachment(path, token, data=None, method=None):
            if path == "graphql" and "FeedbackAttach" in data["query"]:
                raise publishing.PublishingError("Timeout")
            return self.github_request(path, token, data, method)

        self.github.side_effect = fail_attachment
        with (
            self.assertLogs(triage.logger),
            self.assertRaises(publishing.PublishingError),
        ):
            self.run_report(receipt)
        body = self.issues[parent]["body"]
        self.assertIn("/tree/wrap)", body)
        self.assertNotIn("/tree/possible)", body)
        self.assertTrue(body.endswith(parents.marker(receipt.reference)))

        self.github.side_effect = self.github_request
        self.run_report(receipt)
        self.assertEqual(self.parent_posts, 1)
        self.assertEqual(self.edges["parent"], {(parent, (NOTOLI, 23))})
        self.assertEqual(self.issues[parent]["body"], body)

    def test_unavailable_parent_read_does_not_start_a_second_parent(self):
        receipt = self.report(NOTOLI, 27)
        parent = self.entry(TEMPLATE, 446)
        self.search = [parent]
        self.model.return_value = PLAN | {"parent": 1}

        def fail_parent_read(path, token, data=None, method=None):
            if (
                path == "graphql"
                and "FeedbackEvidence" in data["query"]
                and data["variables"]["n"] == 446
            ):
                raise publishing.PublishingError("Timeout")
            return self.github_request(path, token, data, method)

        self.github.side_effect = fail_parent_read
        with (
            self.assertLogs(triage.logger),
            self.assertRaises(publishing.PublishingError),
        ):
            self.run_report(receipt)
        self.assertEqual(self.parent_posts, 0)
        self.assertEqual(self.fields[(NOTOLI, 27)][1], "P2")
        self.github.side_effect = self.github_request
        self.run_report(receipt)
        self.assertEqual(self.edges["parent"], {(parent, (NOTOLI, 27))})
        self.assertEqual(self.model.call_count, 1)

    def test_product_only_report_cannot_expand_to_another_app(self):
        receipt = self.report(MACRO, 29)
        local = self.entry(MACRO, 30, f"Companion {NOTOLI}#31\nBlocked by {NOTOLI}#31")
        other = self.entry(NOTOLI, 31)
        self.search = [local, other]
        self.model.return_value = PLAN | {
            "owner": "product",
            "parent": 1,
            "sisters": [2],
        }
        self.run_report(receipt)
        self.assertEqual(self.edges["parent"], {(local, (MACRO, 29))})
        self.assertFalse(self.edges["peer"])
        self.assertFalse(self.edges["blocked"])
        self.assertFalse(
            any(
                call.kwargs["write"] and NOTOLI in call.args[0]
                for call in self.tokens.call_args_list
            )
        )

    def test_shared_parent_does_not_make_unrelated_children_sisters(self):
        receipt = self.report(MACRO, 32)
        parent = self.entry(
            TEMPLATE,
            33,
            f"Not a companion of {NOTOLI}#34\n```\nBlocks {NOTOLI}#34\n```",
        )
        child = self.entry(NOTOLI, 34)
        self.edges["parent"].add((parent, child))
        self.search = [parent]
        self.model.side_effect = [PLAN | {"parent": 1}, PLAN]
        self.run_report(receipt)
        self.assertIn((parent, (MACRO, 32)), self.edges["parent"])
        self.assertFalse(self.edges["peer"])
        self.assertFalse(self.edges["blocked"])

    def test_denied_coordinator_cannot_fall_back_to_a_different_lock(self):
        receipt = self.report(NOTOLI, 35)

        def without_hub_write(repos, *, write):
            if write and HUB in repos:
                raise publishing.Rejected("Denied", status=403)
            return self.token(repos, write=write)

        self.tokens.side_effect = without_hub_write
        with self.assertLogs(triage.logger):
            self.run_report(receipt)
        self.assertFalse(self.lock)
        self.assertEqual(self.parent_posts, 0)
        self.assertEqual(self.fields[(NOTOLI, 35)][1], "P2")

    def test_lock_cleanup_failure_does_not_discard_a_confirmed_parent(self):
        receipt = self.report(NOTOLI, 36)

        def fail_cleanup(path, token, data=None, method=None):
            if path == "graphql" and "FeedbackReleaseParentLock" in data["query"]:
                raise publishing.PublishingError("Timeout")
            return self.github_request(path, token, data, method)

        self.github.side_effect = fail_cleanup
        with (
            self.assertLogs(triage.logger),
            self.assertRaises(publishing.PublishingError),
        ):
            self.run_report(receipt)
        parent = TEMPLATE, 700
        self.assertEqual(self.edges["parent"], {(parent, (NOTOLI, 36))})
        self.assertEqual(self.fields[parent][1], "P2")
        self.run_report(receipt)
        self.assertEqual(self.parent_posts, 1)

    def test_strongest_app_match_wins_over_the_first_sister_in_search_order(self):
        receipt = self.report(NOTOLI, 37)
        first, best = self.entry(MACRO, 38), self.entry(NOTOLI, 39)
        umbrella, specific = self.entry(TEMPLATE, 40), self.entry(TEMPLATE, 41)
        self.edges["parent"].update({(umbrella, first), (specific, best)})
        self.search = [first, best]
        self.model.return_value = PLAN | {"parent": 2, "sisters": [1, 2]}
        self.run_report(receipt)
        self.assertIn((specific, (NOTOLI, 37)), self.edges["parent"])
        self.assertIn((umbrella, first), self.edges["parent"])
        self.assertEqual(self.parent_posts, 0)
