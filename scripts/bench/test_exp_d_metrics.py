"""Contract checks for the two unrelated deadlines used in Exp-D."""
import unittest

from exp_d_metrics import foreground_metrics, mixed_summary


class DeadlineTests(unittest.TestCase):
    def setUp(self):
        self.events = [dict(invocation_id="i", execution="step", ability_task="PlanRoute", event="action." + phase)
                       for phase in ("started", "terminal")]
        self.row = dict(task="PlanRoute", task_class=2, invocation="i", submitted_ns=10, deadline_ns=50,
                        job=123, finished_ns=60, terminal=3, reaped=True)

    def test_mixed_call_rate_is_not_the_legacy_miss_fraction(self):
        src = dict(total_calls=3, deadline_misses=2, ai_dhr=2/3)
        summary = mixed_summary(src)
        self.assertNotIn("ai_dhr", summary)
        self.assertEqual(summary["mixed_call_hit_rate"], 1/3)
        self.assertEqual(summary["mixed_call_miss_rate"], 2/3)
        self.assertIsNone(mixed_summary(dict(total_calls=0, deadline_misses=0))["mixed_call_hit_rate"])

    def test_terminal_and_deadline_are_both_required(self):
        for terminal, end, hits in [(3, 60, 1), (3, 61, 0), (4, 59, 0), (5, 60, 0), (6, 11, 0)]:
            row = dict(self.row, terminal=terminal, finished_ns=end)
            ans = foreground_metrics([row], self.events)
            self.assertEqual(ans["ai"]["hits"], hits)
            self.assertEqual(ans["ai"]["submitted"], 1)
            self.assertIsNone(ans["hc"]["deadline_hit_rate"])

    def test_admission_failure_has_no_job(self):
        denial = dict(task="PlanRoute", task_class=2, invocation="i", admission_errno=122)
        ans = foreground_metrics([denial], self.events)
        self.assertEqual(len(ans["rejected_before_submission"]), 1)
        self.assertEqual(ans["ai"]["submitted"], 0)
        self.assertIsNone(ans["ai"]["deadline_hit_rate"])

    def test_incomplete_or_ambiguous_evidence_is_invalid(self):
        for rows in ([], [self.row, self.row], [dict(self.row, terminal=2)], [dict(self.row, reaped=False)],
                     [dict(self.row, task_class=0)], [dict(self.row, finished_ns=5)]):
            with self.assertRaises(ValueError):
                foreground_metrics(rows, self.events)
        with self.assertRaises(ValueError):
            foreground_metrics([self.row], self.events[:1])


if __name__ == "__main__":
    unittest.main()
