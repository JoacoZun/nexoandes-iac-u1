"""Fail-closed guard for U3 AWS root (derived from U2 guard). Does not execute Terraform or cloud code."""
from pathlib import Path
import argparse
import hashlib

import hcl2

try:
    from hcl2.utils import SerializationOptions
except ImportError:
    SerializationOptions = None

BASE = Path(__file__).resolve().parents[1]
ROOTS = {"u3/aws": "aws"}
VERSIONS = {"aws": "6.42.0"}
ALLOWED_RESOURCES = {
    "aws_vpc", "aws_subnet", "aws_internet_gateway", "aws_route_table", "aws_route", "aws_route_table_association",
    "aws_security_group", "aws_vpc_security_group_ingress_rule", "aws_vpc_security_group_egress_rule",
    "aws_lb", "aws_lb_target_group", "aws_lb_listener", "aws_launch_template", "aws_autoscaling_group", "aws_autoscaling_policy",
    "aws_s3_bucket_public_access_block", "aws_s3_bucket_ownership_controls", "aws_s3_bucket_server_side_encryption_configuration", "aws_s3_bucket_policy",
    "aws_cloudwatch_metric_alarm", "aws_cloudwatch_dashboard",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def scalar(value):
    return value[0] if isinstance(value, list) and len(value) == 1 else value


def load(path):
    def clean(value):
        if isinstance(value, dict):
            return {key: clean(child) for key, child in value.items() if key not in ("__is_block__", "__comments__")}
        if isinstance(value, list):
            return [clean(child) for child in value]
        return value
    with path.open(encoding="utf-8") as stream:
        if SerializationOptions is not None:
            return clean(hcl2.load(stream, serialization_options=SerializationOptions(strip_string_quotes=True)))
        return clean(hcl2.load(stream))


def local_source(source, parent, base=BASE):
    require(isinstance(source, str) and source.startswith(("./", "../")), "External/dynamic module source forbidden")
    target = (parent / source).resolve()
    require(target.is_relative_to(base.resolve()), "Module escapes U3")
    return target


def check_tests(doc, provider):
    require(set(doc).issubset({"variables", "run", "mock_provider", "override_resource"}), "Unsupported test entry point")
    require(not any(k in doc for k in ("provider", "override_module", "test")), "Real provider, module override or test settings forbidden")
    mocks = doc.get("mock_provider", [])
    if provider is None:
        require(not mocks, "Pure root must not acquire a provider")
    else:
        require(len(mocks) == 1 and set(mocks[0]) == {provider}, "Exactly one unaliased expected mock provider required")
        require("alias" not in mocks[0][provider] and "source" not in mocks[0][provider], "Mock alias/external source forbidden")
        require(scalar(mocks[0][provider].get("override_during")) == "plan", "Mocks must override plan")
    runs = []
    for block in doc.get("run", []):
        for name, body in block.items():
            require(set(body).issubset({"command", "assert", "module", "variables", "expect_failures"}), "Unexpected run settings")
            require(scalar(body.get("command")) in ("plan", "${plan}"), "Tests must be plan-only")
            require(not any(k in body for k in ("providers", "override_module")), "Run provider/module overrides forbidden")
            runs.append((name, body))
    return runs


def walk_config(folder, provider, visited, base=BASE):
    if folder in visited:
        return
    visited.add(folder)
    paths = list(folder.glob("*.tf"))
    require(paths and not list(folder.glob("*.tf.json")), "Missing HCL or unsupported JSON configuration")
    for path in paths:
        doc = load(path)
        require(set(doc).issubset({"terraform", "variable", "locals", "output", "provider", "resource", "module"}), f"Unsupported HCL block: {path}")
        require(not any(k in doc for k in ("data", "import", "removed")), f"Data/import/removed forbidden: {path}")
        def inspect(value):
            if isinstance(value, dict):
                require("provisioner" not in value, f"Provisioner forbidden: {path}")
                for child in value.values():
                    inspect(child)
            elif isinstance(value, list):
                for child in value:
                    inspect(child)
        inspect(doc)
        for block in doc.get("resource", []):
            require(set(block).issubset(ALLOWED_RESOURCES), f"Resource outside approved U3 scope: {path}")
            require(provider is not None and all(kind.startswith(provider + "_") for kind in block), f"Unexpected resource: {path}")
            require(not any(kind.startswith("aws_iam_") or kind in ("aws_s3_object", "aws_s3_bucket_object", "aws_instance") for kind in block), f"IAM creation, token object or standalone EC2 forbidden: {path}")
            for kind, resources in block.items():
                if kind == "aws_autoscaling_group":
                    for body in resources.values():
                        # Instance Refresh solo como bloque dinámico gobernado por var.release.replacement
                        # (estrategia heredada de U2 para el cambio et): Rolling, 100 % mínimo, auto-rollback.
                        require("instance_refresh" not in body, "Static Instance Refresh forbidden; use the release-gated dynamic block")
                        for dynamic in body.get("dynamic", []):
                            for name, spec in dynamic.items():
                                if name != "instance_refresh":
                                    continue
                                require('var.release.replacement == "instance_refresh"' in str(spec.get("for_each")), "Instance Refresh must be gated by the versioned release")
                                content = spec["content"][0]
                                prefs = content["preferences"][0]
                                require(scalar(content.get("strategy")) == "Rolling", "Rolling strategy required")
                                require(prefs.get("min_healthy_percentage") == 100 and prefs.get("auto_rollback") is True and prefs.get("skip_matching") is True, "Refresh must keep 100 % healthy, skip matching and auto-rollback")
                        require("service_linked_role_arn" not in body, "Do not pass the ASG service-linked role explicitly (avoids iam:PassRole); default existing role is verified by preflight")
                        require(scalar(body.get("health_check_type")) == "ELB", "ELB health required")
                        require(len(body.get("lifecycle", [])) == 1, "Narrow desired lifecycle required")
                        require(set(body["lifecycle"][0]).issubset({"ignore_changes", "create_before_destroy", "precondition"}), "Unexpected ASG lifecycle settings")
                        require(body["lifecycle"][0].get("create_before_destroy", True) is True, "ASG generations must be created before the previous one is retired")
                        ignored = body["lifecycle"][0].get("ignore_changes", [])
                        require(ignored == ["${desired_capacity}"] or ignored == ["desired_capacity"], "Ignore only desired_capacity")
        for block in doc.get("provider", []):
            require(provider is not None and set(block) == {provider}, f"Unexpected provider: {path}")
            require("alias" not in block[provider], f"Unmocked provider alias: {path}")
            require(set(block[provider]).issubset({"region", "allowed_account_ids"}), "Custom endpoints/credential overrides forbidden")
        for terraform in doc.get("terraform", []):
            require("cloud" not in terraform, "Remote execution forbidden")
            for backend in terraform.get("backend", []):
                require(path == (base / "aws/versions.tf").resolve() and backend == {"s3": {}}, "Only an empty partial S3 backend in AWS root is allowed")
            for requirements in terraform.get("required_providers", []):
                require(provider is not None and set(requirements) == {provider}, "Unexpected provider dependency")
                specification = scalar(requirements[provider])
                require(scalar(specification.get("source")) == "hashicorp/" + provider, "Unexpected provider source")
                require(scalar(specification.get("version")).replace(" ", "") == "=" + VERSIONS[provider], "Provider version must match fixed U3 selection")
                require("configuration_aliases" not in specification, "Provider aliases forbidden")
        for block in doc.get("module", []):
            for body in block.values():
                require("providers" not in body, "Module provider remapping forbidden")
                walk_config(local_source(scalar(body.get("source")), folder, base), provider, visited, base)


def audit(root_name, base=BASE):
    require(root_name in ROOTS, "Only u3/aws may be tested")
    folder = base / "aws"
    folder = folder.resolve()
    provider = ROOTS[root_name]
    visited = set()
    walk_config(folder, provider, visited, base)
    require(not list(folder.glob("*.tftest.hcl")) and not list(folder.glob("*.tftest.json")), "Root-level test entry points forbidden")
    require(not list((folder / "tests").glob("*.tftest.json")), "JSON test entry points forbidden")
    files = sorted((folder / "tests").glob("*.tftest.hcl"))
    require(len(files) == (1 if provider is None else 2), "Unexpected test file count")
    count = 0
    for path in files:
        for name, body in check_tests(load(path), provider):
            for module in body.get("module", []):
                walk_config(local_source(scalar(module["source"]), folder, base), provider, visited, base)
            count += 1
    require(count == 11, "Expected eleven audited AWS runs")
    for name, expected in (("user_data_u3.sh.tpl", "afff06ef9956693922e8b3ea052be8a99bb3b6cdc8dbcde83f90b1259bf4b1e6"),
                           ("user_data_et.sh.tpl", "b3582fa67759a7b1d5a751e62f562d39d402a3bc8790bffe69b8cb9938574e84")):
        require(hashlib.sha256((base / "templates" / name).read_bytes()).hexdigest() == expected, "Official template changed: " + name)
    if provider:
        lock = load(folder / ".terraform.lock.hcl")
        expected = "registry.terraform.io/hashicorp/" + provider
        require(len(lock.get("provider", [])) == 1 and expected in lock["provider"][0], "Missing/unexpected provider lock")
        require(scalar(lock["provider"][0][expected].get("version")) == VERSIONS[provider], "Unexpected locked version")
    print(f"PASS {root_name}: local modules, eleven mock plan-only runs, expected mocks, template and lock")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", choices=ROOTS)
    audit(parser.parse_args().root)
