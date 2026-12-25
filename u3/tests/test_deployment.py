"""Solo funciones puras y clientes falsos; nunca live ni AWS reales."""
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import deployment
from check_environment import verify


def fixture():
    return json.loads((ROOT / "examples/aws.synthetic.json").read_text(encoding="utf-8"))


class FakeAWS:
    def __init__(self):
        self.calls = []
        self.other = 0
        self.other_asg = False
        self.token_present = True
        self.healthy = True
        self.group_instances = []
        self.group_name = "na-u3-c50-a008-aws-asg"
        self.instance_lt_version = "2"
        self.refreshes = []

    def __call__(self, service, operation, args=(), region=None):
        self.calls.append((service, operation))
        if service == "sts":
            return {"Account": "000000000000"}
        if operation == "describe-availability-zones":
            return {"AvailabilityZones": [{"ZoneName": zone, "State": "available", "RegionName": region, "ZoneType": "availability-zone"} for zone in ["us-east-1a", "us-east-1b"]]}
        if operation == "describe-images":
            return {"Images": [{"State": "available", "Architecture": "x86_64", "RootDeviceType": "ebs", "Name": "ubuntu-noble-24.04-amd64-synthetic", "RootDeviceName": "/dev/sda1", "BlockDeviceMappings": [{"DeviceName": "/dev/sda1", "Ebs": {"VolumeSize": 8}}]}]}
        if operation == "get-instance-profile":
            return {"InstanceProfile": {"Arn": "arn:aws:iam::000000000000:instance-profile/synthetic", "Roles": [{"RoleName": "synthetic"}]}}
        if operation == "get-role":
            if "AWSServiceRoleForElasticLoadBalancing" in args:
                return {"Role": {"Arn": "arn:aws:iam::000000000000:role/aws-service-role/elasticloadbalancing.amazonaws.com/AWSServiceRoleForElasticLoadBalancing"}}
            return {"Role": {"Arn": "arn:aws:iam::000000000000:role/aws-service-role/autoscaling.amazonaws.com/AWSServiceRoleForAutoScaling"}}
        if operation == "describe-instance-types":
            return {"InstanceTypes": [{"ProcessorInfo": {"SupportedArchitectures": ["x86_64"]}}]}
        if operation == "describe-auto-scaling-groups":
            groups = []
            if self.group_instances and region == "us-east-1":
                groups.append({"AutoScalingGroupName": self.group_name, "DesiredCapacity": len(self.group_instances), "Instances": [{"InstanceId": i, "LifecycleState": "InService", "HealthStatus": "Healthy", "LaunchTemplate": {"Version": self.instance_lt_version}} for i in self.group_instances]})
            if self.other_asg:
                groups.append({"AutoScalingGroupName": "synthetic-other", "DesiredCapacity": 1})
            return {"AutoScalingGroups": groups}
        if operation == "describe-instances":
            others = [{"InstanceId": f"i-{i:017d}", "State": {"Name": "stopped"}} for i in range(self.other)] if region == "us-east-1" else []
            own = [{"InstanceId": i, "State": {"Name": "running"}} for i in self.group_instances] if region == "us-east-1" else []
            return {"Reservations": [{"Instances": others + own}]}
        if operation == "get-bucket-location":
            return {"LocationConstraint": None}
        if operation == "get-public-access-block":
            return {"PublicAccessBlockConfiguration": dict.fromkeys(["BlockPublicAcls", "IgnorePublicAcls", "BlockPublicPolicy", "RestrictPublicBuckets"], True)}
        if operation == "get-bucket-encryption":
            return {"ServerSideEncryptionConfiguration": {"Rules": [{"ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}]}}
        if operation == "head-object":
            if not self.token_present:
                raise deployment.GateError("Synthetic missing operator object")
            return {"ContentLength": 80, "ServerSideEncryption": "AES256"}
        if operation == "head-bucket":
            return {}
        if operation == "describe-target-health":
            return {"TargetHealthDescriptions": [{"Target": {"Id": i}, "TargetHealth": {"State": "healthy" if self.healthy else "unhealthy"}} for i in self.group_instances]}
        if operation == "describe-instance-refreshes":
            return {"InstanceRefreshes": self.refreshes.pop(0) if len(self.refreshes) > 1 else (self.refreshes[0] if self.refreshes else [])}
        raise AssertionError("Unexpected fake call: " + service + ":" + operation)


class DeploymentTests(unittest.TestCase):
    def test_config_closed_no_secret_fields(self):
        config = fixture()
        deployment.read_config(json.dumps(config))
        for secret in ("token", "aws_secret_access_key"):
            bad = copy.deepcopy(config)
            bad["deployment"][secret] = "synthetic-not-real"
            with self.assertRaises(ValueError):
                deployment.read_config(json.dumps(bad))

    def test_no_live_invocation_outside_manual_job(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(deployment, "aws_json") as aws:
            with self.assertRaises(deployment.GateError):
                deployment.live("apply")
            aws.assert_not_called()

    def test_dependencies_do_not_read_operator_object(self):
        aws = FakeAWS()
        inventory = deployment.preflight(fixture(), "dependencies", aws)
        self.assertEqual(inventory["other_ec2_count"], 0)
        self.assertNotIn(("s3api", "head-object"), aws.calls)

    def test_blue_green_generation_counts_as_own_group(self):
        for name, own in (("na-u3-c50-a008-aws-asg-et", True), ("na-u3-c50-a008-aws-asg-et2", True), ("na-u3-c50-a008-aws-asg", True),
                          ("na-u3-c50-a008-aws-asgx", False), ("na-u3-c50-a009-aws-asg-et", False), ("na-u3-c50-a008-aws-asg-ET", False)):
            aws = FakeAWS()
            aws.group_instances, aws.group_name = ["i-00000000000000011", "i-00000000000000012"], name
            if own:
                self.assertEqual(deployment.preflight(fixture(), "dependencies", aws)["other_ec2_count"], 0)
            else:
                with self.assertRaises(deployment.GateError):
                    deployment.preflight(fixture(), "dependencies", aws)

    def test_portal_requires_encrypted_operator_metadata_without_getting_token(self):
        aws = FakeAWS()
        deployment.preflight(fixture(), "portal", aws)
        self.assertIn(("s3api", "head-object"), aws.calls)
        self.assertNotIn(("s3api", "get-object"), aws.calls)
        aws.token_present = False
        with self.assertRaises(deployment.GateError):
            deployment.preflight(fixture(), "portal", aws)

    def test_stopped_ec2_and_other_asg_block_capacity(self):
        for other, other_asg in ((2, False), (0, True)):
            aws = FakeAWS()
            aws.other, aws.other_asg = other, other_asg
            with self.subTest(other=other, asg=other_asg), self.assertRaises(deployment.GateError):
                deployment.preflight(fixture(), "portal", aws)

    def test_permitted_single_other_ec2_is_counted(self):
        aws = FakeAWS()
        aws.other = 1
        self.assertEqual(deployment.preflight(fixture(), "portal", aws)["other_ec2_count"], 1)

    def test_no_destructive_or_iam_plan(self):
        for kind, actions in (("aws_autoscaling_group", ["delete", "create"]), ("aws_iam_role", ["create"]), ("aws_s3_object", ["create"])):
            with self.subTest(kind=kind), self.assertRaises(deployment.GateError):
                deployment.inspect_plan({"resource_changes": [{"type": kind, "change": {"actions": actions}}]}, "portal")
        with self.assertRaises(deployment.GateError):
            deployment.inspect_plan({"resource_changes": [{"type": "aws_autoscaling_group", "change": {"actions": ["create"]}}]}, "dependencies")

    def test_reviewer_gate_requires_reviewers_and_allows_individual_self_review(self):
        for environment in ({}, {"protection_rules": [{"type": "required_reviewers", "reviewers": [], "prevent_self_review": False}]}, {"protection_rules": [{"type": "branch_policy"}]}):
            with self.assertRaises(ValueError):
                verify(environment)
        individual = verify({"protection_rules": [{"type": "required_reviewers", "reviewers": [1], "prevent_self_review": False}]})
        self.assertTrue(individual["required_reviewers"] and individual["self_review_allowed"])
        self.assertFalse(verify({"protection_rules": [{"type": "required_reviewers", "reviewers": [1], "prevent_self_review": True}]})["self_review_allowed"])

    def test_pipeline_baseline_is_api_only_and_never_fetches_http(self):
        aws = FakeAWS()
        aws.group_instances = ["i-00000000000000011", "i-00000000000000012"]
        outputs = {"ids": {"value": {"asg_name": "na-u3-c50-a008-aws-asg", "target_group_arn": "synthetic-tg"}}, "endpoint": {"value": {"url": "http://synthetic.us-east-1.elb.amazonaws.com"}}}
        def forbidden(_):
            raise AssertionError("runner must not call the restricted ALB")
        report = deployment.verify_service({**fixture(), "build_ref": "synthetic-build"}, outputs, aws, forbidden, http=False)
        self.assertFalse(report["http_checked"])
        self.assertEqual(report["healthy_members"], sorted(aws.group_instances))
        aws.healthy = False
        with self.assertRaises(deployment.GateError):
            deployment.verify_service(fixture(), outputs, aws, forbidden, http=False)
        self.assertIs(deployment.wait_for_service.__defaults__[0], deployment.verify_service_api)

    def test_coordination_bucket_created_only_when_missing_and_never_reads_object_lock(self):
        class R:
            def __init__(self, code, err="", out="{}"):
                self.returncode, self.stderr, self.stdout = code, err, out
        ours = R(0, out='{"TagSet": [{"Key": "purpose", "Value": "trial-control-not-tfstate"}]}')
        untagged = R(254, "An error occurred (NoSuchTagSet) when calling the GetBucketTagging operation")
        missing = R(254, "An error occurred (404) when calling the HeadBucket operation: Not Found")
        cases = ((R(0), ours, ["head-bucket", "get-bucket-tagging"], "existing"),
                 (R(0), untagged, ["head-bucket", "get-bucket-tagging", "put-bucket-tagging"], "existing_untagged_now_tagged"),
                 (missing, None, ["head-bucket", "create-bucket", "put-bucket-tagging"], "created"))
        for head, tagging, expected_calls, action in cases:
            calls, sent = [], []
            def runner(command, **kwargs):
                calls.append(command[2])
                if command[2] == "put-bucket-tagging":
                    sent.append(json.loads(command[command.index("--tagging") + 1]))
                return {"head-bucket": head, "get-bucket-tagging": tagging}.get(command[2]) or R(0)
            result = deployment.ensure_coordination_bucket(fixture(), runner)
            self.assertEqual((calls, result["action"]), (expected_calls, action))
            self.assertNotIn("get-object-lock-configuration", calls)
            for tagset in sent:
                for item in tagset["TagSet"]:
                    self.assertIsNotNone(deployment.TAG_VALUE.fullmatch(item["Value"]), item["Value"])
                    self.assertNotRegex(item["Value"], r"[()]")
        foreign = R(0, out='{"TagSet": [{"Key": "purpose", "Value": "other"}]}')
        for runner in (lambda c, **k: R(254, "An error occurred (403) Forbidden"),
                       lambda c, **k: R(0) if c[2] == "head-bucket" else foreign):
            with self.assertRaises(deployment.GateError):
                deployment.ensure_coordination_bucket(fixture(), runner)

    def test_plan_rejects_s3_bucket_resource(self):
        plan = {"resource_changes": [{"type": "aws_s3_bucket", "change": {"actions": ["create"]}}]}
        with self.assertRaises(deployment.GateError):
            deployment.inspect_plan(plan, "dependencies")

    def test_cleanup_plan_only_retires_u3_module(self):
        ok = {"resource_changes": [{"type": "aws_lb", "address": "module.infrastructure.aws_lb.portal", "change": {"actions": ["delete"]}}]}
        self.assertEqual(deployment.inspect_cleanup_plan(ok), 1)
        for bad in ({"resource_changes": [{"type": "aws_lb", "address": "module.infrastructure.aws_lb.portal", "change": {"actions": ["create"]}}]},
                    {"resource_changes": [{"type": "aws_lb", "address": "aws_lb.other", "change": {"actions": ["delete"]}}]},
                    {"resource_changes": []}):
            with self.assertRaises(deployment.GateError):
                deployment.inspect_cleanup_plan(bad)

    def test_retire_coordination_bucket_archives_without_token_and_never_touches_backend(self):
        class R:
            def __init__(self, code=0, out="", err=""):
                self.returncode, self.stdout, self.stderr = code, out, err
        calls = []
        def runner(command, **kwargs):
            calls.append(command[1:3])
            if command[2] == "get-bucket-tagging":
                return R(out='{"TagSet":[{"Key":"purpose","Value":"trial-control-not-tfstate"}]}')
            return R()
        config = fixture()
        result = deployment.retire_coordination_bucket(config, config["state_bucket_name"], "u3/c50/a008/plans/1/x", runner)
        self.assertEqual(result["action"], "archived_without_token_and_deleted")
        self.assertEqual([c[1] for c in calls], ["head-bucket", "get-bucket-tagging", "sync", "rm", "delete-bucket"])
        with self.assertRaises(deployment.GateError):
            deployment.retire_coordination_bucket(config, config["coordination_bucket"], "p", runner)
        untagged = lambda c, **k: R(out='{"TagSet":[]}') if c[2] == "get-bucket-tagging" else R()
        with self.assertRaises(deployment.GateError):
            deployment.retire_coordination_bucket(config, config["state_bucket_name"], "p", untagged)

    def test_plan_allows_only_operator_ip_rotation_delete(self):
        old = {"type": "aws_vpc_security_group_ingress_rule", "address": 'module.infrastructure.aws_vpc_security_group_ingress_rule.alb_http["198.51.100.1/32"]', "change": {"actions": ["delete"]}}
        new = {"type": "aws_vpc_security_group_ingress_rule", "address": 'module.infrastructure.aws_vpc_security_group_ingress_rule.alb_http["198.51.100.2/32"]', "change": {"actions": ["create"]}}
        deployment.inspect_plan({"resource_changes": [old, new]}, "portal")
        for bad in ([old],
                    [{**old, "address": "module.infrastructure.aws_vpc_security_group_ingress_rule.portal_http"}, new],
                    [{"type": "aws_lb", "address": "module.infrastructure.aws_lb.portal", "change": {"actions": ["delete"]}}, new],
                    [{**old, "change": {"actions": ["delete", "create"]}}, new]):
            with self.assertRaises(deployment.GateError):
                deployment.inspect_plan({"resource_changes": bad}, "portal")

    def test_post_plan_differences_are_recorded_not_hidden(self):
        self.assertEqual(deployment.post_plan_summary(0, "a" * 40, "1")["interpretation"], "no differences")
        self.assertIn("review", deployment.post_plan_summary(2, "a" * 40, "1")["interpretation"])
        with self.assertRaises(deployment.GateError):
            deployment.post_plan_summary(1, "a" * 40, "1")

    def test_startup_retry_preserves_failures(self):
        attempts = []
        def check(config, outputs):
            attempts.append(1)
            if len(attempts) == 1:
                raise deployment.GateError("Synthetic startup pending")
            return {"baseline": "synthetic"}
        with tempfile.TemporaryDirectory() as temp, patch.object(deployment, "WORK", Path(temp)):
            report = deployment.wait_for_service({}, {}, check=check, sleep=lambda _: None, clock=lambda: 0)
            self.assertEqual(len(report["startup_attempts"]), 1)
            self.assertTrue((Path(temp) / "startup-attempts.json").exists())

    def test_independent_baseline_rejects_bad_build_and_unhealthy(self):
        aws = FakeAWS()
        aws.group_instances = ["i-00000000000000011", "i-00000000000000012"]
        config = {**fixture(), "build_ref": "synthetic-build"}
        outputs = {"ids": {"value": {"asg_name": "na-u3-c50-a008-aws-asg", "target_group_arn": "synthetic-tg"}}, "endpoint": {"value": {"url": "http://synthetic.us-east-1.elb.amazonaws.com"}}}
        body = {"functional": True, "phase": "U3", "provider": "AWS", "package_version": "0.1.2", "student": "a008", "course": "c50", "x": 8, "build": "synthetic-build", "app_version": "v1", "identity": {"instanceId": aws.group_instances[0], "accountId": "000000000000", "region": "us-east-1"}}
        self.assertIn("baseline", deployment.verify_service(config, outputs, aws, lambda _: body))
        for good_health, good_build in ((False, True), (True, False)):
            aws.healthy = good_health
            with self.assertRaises(deployment.GateError):
                deployment.verify_service(config, outputs, aws, lambda _: {**body, "build": "synthetic-build" if good_build else "wrong"})

    def test_versioned_release_overrides_only_functional_fields(self):
        config = fixture()
        release = json.loads((ROOT / "aws/release.json").read_text(encoding="utf-8"))
        self.assertEqual(release["release"], {"portal_package": "et", "replacement": "blue_green", "asg_generation": "et2"})
        deployment.load_release(config)
        self.assertEqual((config["app_version"], config["cpu_policy"]["target_percent"], config["portal_limits"]["max_cpu_percent"]), ("et", 40, 90))
        self.assertEqual(config["capacity"], fixture()["capacity"])
        with tempfile.TemporaryDirectory() as temp:
            bad = Path(temp) / "release.json"
            for mutate in (lambda r: r["release"].update(replacement="manual"),
                           lambda r: r["release"].update(asg_generation=""),
                           lambda r: r["portal_limits"].update(max_cpu_percent=95),
                           lambda r: r.update(token="x")):
                data = copy.deepcopy(release)
                mutate(data)
                bad.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaises(deployment.GateError):
                    deployment.load_release(fixture(), bad)

    def test_blue_green_replacement_allowed_only_when_declared(self):
        asg = {"type": "aws_autoscaling_group", "address": "module.infrastructure.aws_autoscaling_group.portal[0]", "change": {"actions": ["create", "delete"]}}
        policy = {"type": "aws_autoscaling_policy", "address": "module.infrastructure.aws_autoscaling_policy.cpu[0]", "change": {"actions": ["delete", "create"]}}
        deployment.inspect_plan({"resource_changes": [asg, policy]}, "portal", "blue_green")
        deposed = {**asg, "deposed": "0a1b2c3d", "change": {"actions": ["delete"]}}
        deployment.inspect_plan({"resource_changes": [asg, deposed, policy]}, "portal", "blue_green")
        for bad in ({**deposed, "deposed": None}, {**deposed, "type": "aws_lb", "address": "module.infrastructure.aws_lb.portal"}):
            with self.assertRaises(deployment.GateError):
                deployment.inspect_plan({"resource_changes": [asg, bad]}, "portal", "blue_green")
        with self.assertRaises(deployment.GateError):
            deployment.inspect_plan({"resource_changes": [deposed]}, "portal", "instance_refresh")
        for replacement, changes in (("instance_refresh", [asg]), ("blue_green", [{**asg, "change": {"actions": ["delete", "create"]}}]),
                                     ("blue_green", [{"type": "aws_lb", "address": "module.infrastructure.aws_lb.portal", "change": {"actions": ["delete", "create"]}}])):
            with self.assertRaises(deployment.GateError):
                deployment.inspect_plan({"resource_changes": changes}, "portal", replacement)

    def test_launch_template_rollout_detection(self):
        lt = {"address": "module.infrastructure.aws_launch_template.portal", "change": {"actions": ["update"]}}
        asg = {"address": "module.infrastructure.aws_autoscaling_group.portal[0]", "change": {"actions": ["update"]}}
        self.assertTrue(deployment.launch_template_rollout({"resource_changes": [lt, asg]}))
        self.assertFalse(deployment.launch_template_rollout({"resource_changes": [asg]}))
        self.assertFalse(deployment.launch_template_rollout({"resource_changes": [lt, {**asg, "change": {"actions": ["create"]}}]}))

    def test_instance_refresh_is_observed_until_terminal_and_failures_kept(self):
        aws = FakeAWS()
        start = "2026-12-20T18:00:00Z"
        old = {"InstanceRefreshId": "old", "Status": "Successful", "StartTime": "2026-12-11T15:00:00+00:00"}
        running = {"InstanceRefreshId": "r-1", "Status": "InProgress", "PercentageComplete": 50, "StartTime": "2026-12-20T18:00:05+00:00"}
        aws.refreshes = [[running, old], [{**running, "Status": "Successful", "PercentageComplete": 100, "EndTime": "2026-12-20T18:20:00+00:00"}, old]]
        with tempfile.TemporaryDirectory() as temp, patch.object(deployment, "WORK", Path(temp)):
            result = deployment.wait_for_instance_refresh(fixture(), "na-u3-c50-a008-aws-asg", start, aws, sleep=lambda _: None, clock=lambda: 0)
            self.assertEqual((result["instance_refresh_id"], result["status"], result["samples"]), ("r-1", "Successful", 2))
            self.assertEqual(len(json.loads((Path(temp) / "instance-refresh.json").read_text())), 2)
            aws.refreshes = [[{**running, "Status": "RollbackSuccessful"}]]
            with self.assertRaises(deployment.GateError):
                deployment.wait_for_instance_refresh(fixture(), "na-u3-c50-a008-aws-asg", start, aws, sleep=lambda _: None, clock=lambda: 0)
            aws.refreshes = [[old]]
            with self.assertRaises(deployment.GateError):
                deployment.wait_for_instance_refresh(fixture(), "na-u3-c50-a008-aws-asg", start, aws, sleep=lambda _: None, clock=lambda: 0)

    def test_et_baseline_requires_et_package_and_applied_template_version(self):
        aws = FakeAWS()
        aws.group_instances = ["i-00000000000000011", "i-00000000000000012"]
        config = {**fixture(), "build_ref": "synthetic-build", "app_version": "et", "release": {"portal_package": "et", "replacement": "instance_refresh", "asg_generation": ""}}
        outputs = {"ids": {"value": {"asg_name": "na-u3-c50-a008-aws-asg", "target_group_arn": "synthetic-tg", "launch_template_version": 2}}, "endpoint": {"value": {"url": "http://synthetic.us-east-1.elb.amazonaws.com"}}}
        body = {"functional": True, "phase": "ET", "provider": "AWS", "package_version": "1.0.0", "student": "a008", "course": "c50", "x": 8, "build": "synthetic-build", "app_version": "et", "identity": {"instanceId": aws.group_instances[0], "accountId": "000000000000", "region": "us-east-1"}}
        self.assertIn("baseline", deployment.verify_service(config, outputs, aws, lambda _: body))
        with self.assertRaises(deployment.GateError):
            deployment.verify_service(config, outputs, aws, lambda _: {**body, "phase": "U3", "package_version": "0.1.2"})
        aws.instance_lt_version = "1"
        with self.assertRaises(deployment.GateError):
            deployment.verify_service_api(config, outputs, aws)


if __name__ == "__main__":
    unittest.main()
