"""Observador U3: funciones puras con clientes falsos; nunca AWS ni red reales."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import observer

TG = "arn:aws:elasticloadbalancing:us-east-1:000000000000:targetgroup/na-u3-c50-a008-aws-tg/0123456789abcdef"
LB = "arn:aws:elasticloadbalancing:us-east-1:000000000000:loadbalancer/app/na-u3-c50-a008-aws-alb/fedcba9876543210"


def body(instance="i-00000000000000001", functional=True):
    return json.dumps({"functional": functional, "app_version": "v1", "build": "b" * 40, "package_version": "0.1.2",
                       "identity": {"instanceId": instance, "availabilityZone": "us-east-1a", "privateIp": "10.8.10.5",
                                    "accountId": "123456789012", "region": "us-east-1"}}).encode()


class ObserverTests(unittest.TestCase):
    def test_http_200_keeps_identity_but_not_account(self):
        record = observer.http_sample("http://synthetic", "/api/check", 1, 0, fetch=lambda u, t: (200, body()))
        self.assertEqual((record["status"], record["instance_id"], record["functional"]), (200, "i-00000000000000001", True))
        self.assertNotIn("123456789012", json.dumps(record))

    def test_503_and_transport_errors_are_recorded(self):
        record = observer.http_sample("http://synthetic", "/api/check", 1, 1, fetch=lambda u, t: (503, body(functional=False)))
        self.assertEqual((record["status"], record["functional"]), (503, False))
        def boom(url, timeout):
            raise TimeoutError("synthetic timeout")
        failed = observer.http_sample("http://synthetic", "/api/check", 1, 2, fetch=boom)
        self.assertIsNone(failed["status"])
        self.assertIn("TimeoutError", failed["transport_error"])

    def test_summary_reports_gaps_streaks_and_backends(self):
        times = ["2026-12-07T15:00:00.000Z", "2026-12-07T15:00:05.000Z", "2026-12-07T15:00:30.000Z", "2026-12-07T15:00:35.000Z"]
        statuses = [200, 503, 503, 200]
        records = [{"sent_utc": t, "status": s, "instance_id": f"i-{n % 2}", "functional": s == 200} for n, (t, s) in enumerate(zip(times, statuses))]
        summary = observer.summarize_http(records, 15)
        self.assertEqual(summary["by_status"], {"200": 2, "503": 2})
        self.assertEqual(len(summary["gaps_over_tolerance"]), 1)
        self.assertEqual(summary["non_200_streaks"][0]["count"], 2)
        self.assertEqual(set(summary["backends"]), {"i-0", "i-1"})
        self.assertEqual(summary["functional_false"], 2)

    def test_dimensions_from_arns(self):
        self.assertEqual(observer.tg_dimension(TG), "targetgroup/na-u3-c50-a008-aws-tg/0123456789abcdef")
        self.assertEqual(observer.lb_dimension(LB), "app/na-u3-c50-a008-aws-alb/fedcba9876543210")
        ids = {q["Id"] for q in observer.metric_queries("asg", TG, LB, ["i-2", "i-1"])}
        self.assertTrue({"cpu_asg", "desired", "healthy", "unhealthy", "requests", "target_5xx", "cpu_i0", "cpu_i1"} <= ids)

    def test_cli_wrapper_is_read_only(self):
        calls = []
        class Result:
            returncode, stdout, stderr = 0, "{}", ""
        cli = observer.AwsCli("p", "us-east-1", runner=lambda c, **k: calls.append(c) or Result())
        cli("autoscaling", "describe-auto-scaling-groups")
        for operation in ("set-desired-capacity", "terminate-instance-in-auto-scaling-group", "put-object"):
            with self.assertRaises(ValueError):
                cli("autoscaling", operation)
        self.assertEqual(len(calls), 1)

    def test_aws_summary_tracks_state_changes_and_activities(self):
        def snap(t, desired, ids, act):
            return {"queried_utc": t, "errors": {}, "inventory_count_nonterminated": len(ids),
                    "asg": {"desired": desired, "instances": [{"id": i, "lifecycle": "InService", "health": "Healthy"} for i in ids]},
                    "targets": [{"id": i, "state": "healthy"} for i in ids], "activities": act, "alarms": []}
        a1 = {"id": "a1", "start": "2026-12-07T15:05:00Z", "status": "Successful", "cause": "alarm TargetTracking"}
        result = observer.summarize_aws([snap("t0", 2, ["i-1", "i-2"], []), snap("t1", 2, ["i-1", "i-2"], []), snap("t2", 3, ["i-1", "i-2", "i-3"], [a1])])
        self.assertEqual(len(result["state_changes"]), 2)
        self.assertEqual(result["activities"][0]["id"], "a1")
        self.assertEqual(result["max_inventory_nonterminated"], 3)

    def test_capacity_csv_row_and_writer(self):
        snap = {"queried_utc": "2026-12-07T15:00:00Z", "errors": {}, "inventory_count_nonterminated": 3,
                "asg": {"desired": 3, "min": 2, "max": 3, "instances": [{"id": "i-1", "lifecycle": "InService", "health": "Healthy"},
                                                                        {"id": "i-3", "lifecycle": "Pending", "health": "Healthy"}]},
                "targets": [{"id": "i-1", "state": "healthy"}, {"id": "i-3", "state": "initial", "reason": "Elb.RegistrationInProgress"}],
                "activities": [{"start": "2026-12-07T14:59:00Z", "status": "InProgress", "description": "Launching a new EC2 instance: i-3"}],
                "alarms": [{"name": "TargetTracking-x-AlarmHigh", "state": "ALARM"}]}
        row = observer.capacity_row(snap)
        self.assertEqual((row["desired"], row["inservice_healthy"], row["targets_healthy"]), (3, 1, 1))
        self.assertIn("Elb.RegistrationInProgress", row["targets"])
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "watch_capacity.csv"
            w = observer.CsvWriter(path, observer.CAPACITY_CSV)
            w.write(row)
            w.close()
            lines = path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            self.assertTrue(lines[0].startswith("queried_utc,desired"))

    def test_summarize_dir_writes_summary(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "meta.json").write_text(json.dumps({"gap_tolerance_seconds": 15}))
            (folder / "http.jsonl").write_text(json.dumps({"sent_utc": "2026-12-07T15:00:00.000Z", "status": 200}) + "\n")
            summary = observer.summarize_dir(folder)
            self.assertTrue((folder / "summary.json").exists())
            self.assertEqual(summary["http"]["samples"], 1)


if __name__ == "__main__":
    unittest.main()
