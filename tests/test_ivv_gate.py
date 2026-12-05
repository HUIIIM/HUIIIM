import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from ivv_gate import Comment, parse_assessors, to_comment, verdict_state

SHA = "bedda4df97878a21519f467e7b38f12b8960a21f"
ASSESSORS = parse_assessors(None)  # default: github-actions[bot]
BOT = "github-actions[bot]"


def verdict(sha7: str, ruling: str, author: str = BOT, **kw: object) -> Comment:
    body = f"### 独立评估 · SOTA v1.0 · {sha7}\n判定：{ruling}\n\n| 条款 | 结论 |\n"
    return Comment(body=body, author=author, **kw)  # type: ignore[arg-type]


def state(comments: list[Comment], ref: str = "claude/x", assessors: frozenset[str] = ASSESSORS) -> str:
    return verdict_state(ref, SHA, comments, assessors)[0]


class Gate(unittest.TestCase):
    def test_other_branches_pass(self):
        self.assertEqual(state([], ref="docs/x"), "success")

    def test_no_verdict_is_pending(self):
        self.assertEqual(state([Comment("LGTM", BOT)]), "pending")

    def test_pass_for_head(self):
        self.assertEqual(state([verdict("bedda4d", "PASS")]), "success")

    def test_na_counts_as_pass(self):
        self.assertEqual(state([verdict("bedda4d", "N/A（本 PR 不涉及任何条款）")]), "success")

    def test_fail_for_head(self):
        self.assertEqual(state([verdict("bedda4d", "FAIL（MUST 未过 2 条）")]), "failure")

    def test_verdict_for_old_head_does_not_count(self):
        self.assertEqual(state([verdict("865fce8", "PASS")]), "pending")

    def test_latest_verdict_wins(self):
        self.assertEqual(state([verdict("bedda4d", "FAIL（1）"), verdict("bedda4d", "PASS")]), "success")

    def test_ascii_colon_accepted(self):
        c = verdict("bedda4d", "PASS")
        self.assertEqual(state([Comment(c.body.replace("：", ":"), BOT)]), "success")

    def test_heading_mid_text_is_ignored(self):
        self.assertEqual(state([Comment("see ### 独立评估 · SOTA v1.0 · bedda4d 判定：PASS", BOT)]), "pending")


class Independence(unittest.TestCase):
    """IVV.md rule 1: the author never grades itself (#28 review)."""

    def test_author_pass_stays_pending(self):
        # Every authoring session here comments as the repository owner.
        self.assertEqual(state([verdict("bedda4d", "PASS", author="HUIIIM")]), "pending")

    def test_author_pass_cannot_override_assessor_fail(self):
        comments = [verdict("bedda4d", "FAIL（1）"), verdict("bedda4d", "PASS", author="HUIIIM")]
        self.assertEqual(state(comments), "failure")

    def test_assessor_app_slug_counts(self):
        self.assertEqual(state([verdict("bedda4d", "PASS", author="someone", app="ivv-assessor")],
                               assessors=parse_assessors("ivv-assessor")), "success")

    def test_edited_verdict_counts(self):
        # Verdicts arrive as a placeholder comment edited in place (#38); the
        # gate no longer sees edits, only identity and the bound head sha.
        raw = {"body": verdict("bedda4d", "PASS").body, "user": {"login": BOT},
               "created_at": "2026-11-09T02:03:47Z", "updated_at": "2026-11-09T02:04:40Z"}
        self.assertEqual(state([to_comment(raw)]), "success")

    def test_edited_verdict_retargeted_to_other_head_fails_closed(self):
        self.assertEqual(state([verdict("865fce8", "PASS")]), "pending")

    def test_edited_non_assessor_still_ignored(self):
        raw = {"body": verdict("bedda4d", "PASS").body, "user": {"login": "HUIIIM"},
               "created_at": "2026-11-09T02:03:47Z", "updated_at": "2026-11-09T02:04:40Z"}
        self.assertEqual(state([to_comment(raw)]), "pending")

    def test_parse_assessors(self):
        self.assertEqual(parse_assessors(" a , b ,,"), frozenset({"a", "b"}))
        self.assertEqual(parse_assessors(""), frozenset({BOT}))

    def test_to_comment_reads_identity(self):
        raw = {"body": "x", "user": {"login": "HUIIIM"}, "performed_via_github_app": None}
        c = to_comment(raw)
        self.assertEqual((c.author, c.app), ("HUIIIM", ""))


if __name__ == "__main__":
    unittest.main()
