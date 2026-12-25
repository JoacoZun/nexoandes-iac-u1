"""Workflow MANUAL futuro. Importar este módulo no ejecuta cloud.

Los tests inyectan funciones AWS falsas; nunca invocan live(). No genera tokens,
no crea IAM, no modifica desired manualmente ni llama StartInstanceRefresh: si el release
versionado elige instance_refresh, lo inicia el provider al cambiar el Launch Template y este
script solo lo observa hasta su estado terminal.
"""
import argparse
import hashlib
import datetime as dt
import json
import os
from pathlib import Path
import re
import subprocess
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "u3/local/pipeline"
CONFIG_KEYS = {"x", "course", "app_version", "deployment", "capacity", "health", "cpu_policy", "portal_limits", "coordination_bucket", "state_bucket_name", "instance_profile_name", "asg_service_linked_role_arn"}


class GateError(ValueError):
    """Mensaje deliberadamente libre de credenciales/datos sensibles."""


def require(condition, message):
    if not condition:
        raise GateError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def read_config(raw):
    config = json.loads(raw)
    require(set(config) == CONFIG_KEYS, "Deployment JSON has missing/extra fields; no secrets permitted")
    nested = {
        "deployment": {"account_id", "region", "availability_zones", "ami_id", "instance_type", "root_device_name", "root_volume_gib", "allowed_http_cidrs"},
        "capacity": {"minimum", "initial", "maximum", "replacement_reserve", "warmup_seconds"},
        "health": {"grace_seconds", "deregistration_seconds"},
        "cpu_policy": {"target_percent", "detailed_monitoring"},
        "portal_limits": {"max_load_seconds", "max_cpu_percent", "max_workers"},
    }
    require(all(type(config[k]) is dict and set(config[k]) == keys for k, keys in nested.items()), "Nested unknown fields/secrets forbidden")
    require(not re.search(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|-----BEGIN .*PRIVATE KEY", raw), "Credential-like value forbidden")
    require(config["x"] == 8 and config["course"] == "c50", "This workflow is bound to X=8/a008/c50")
    for key in ("state_bucket_name", "coordination_bucket"):
        require(re.fullmatch(r"[a-z0-9][a-z0-9-]{1,61}[a-z0-9]", config[key]) is not None, "Invalid bucket name")
    require(config["state_bucket_name"] != config["coordination_bucket"], "Coordination is not state")
    dep = config["deployment"]
    require(re.fullmatch(r"[0-9]{12}", dep["account_id"]) is not None, "Account must be explicitly verified")
    require(dep["region"] in ("us-east-1", "us-west-2"), "Unsupported region")
    require(re.fullmatch(r"arn:aws:iam::" + dep["account_id"] + r":role/aws-service-role/autoscaling[.]amazonaws[.]com/AWSServiceRoleForAutoScaling(?:_[A-Za-z0-9+=,.@_-]+)?", config["asg_service_linked_role_arn"]) is not None, "Existing ASG service-linked role required")
    cap = config["capacity"]
    require(all(type(cap[k]) is int for k in ("minimum", "initial", "maximum", "replacement_reserve", "warmup_seconds")), "Integer capacities required")
    require(1 <= cap["minimum"] <= cap["initial"] < cap["maximum"], "Growth margin required")
    require(1 <= cap["replacement_reserve"] <= 3 and cap["maximum"] + cap["replacement_reserve"] <= 6, "Invalid reservation")
    return config


def aws_json(service, operation, args=(), region=None):
    command = ["aws", service, operation, *args, "--output", "json", "--no-cli-pager"]
    if region:
        command += ["--region", region]
    result = subprocess.run(command, capture_output=True, text=True, timeout=60)
    if result.returncode:
        if WORK.is_dir():
            with (WORK / "aws-errors.log").open("a", encoding="utf-8") as stream:
                stream.write(f"{service}:{operation}\n{result.stderr}\n")
        raise GateError(f"AWS command denied/failed: {service}:{operation}; no mutation fallback")
    return json.loads(result.stdout or "{}")


def check_bucket(config, bucket, aws):
    dep = config["deployment"]
    args = ["--bucket", bucket, "--expected-bucket-owner", dep["account_id"]]
    aws("s3api", "head-bucket", args, dep["region"])
    location = aws("s3api", "get-bucket-location", args, dep["region"]).get("LocationConstraint") or "us-east-1"
    require(location == dep["region"], "Bucket region mismatch")
    block = aws("s3api", "get-public-access-block", args, dep["region"])["PublicAccessBlockConfiguration"]
    require(all(block.get(k) is True for k in ("BlockPublicAcls", "IgnorePublicAcls", "BlockPublicPolicy", "RestrictPublicBuckets")), "Bucket public access is not fully blocked")
    encryption = aws("s3api", "get-bucket-encryption", args, dep["region"])["ServerSideEncryptionConfiguration"]["Rules"]
    require(any(r.get("ApplyServerSideEncryptionByDefault", {}).get("SSEAlgorithm") == "AES256" for r in encryption), "AES256 encryption required by this workflow")


def preflight(config, stage, aws=aws_json):
    require(stage in ("dependencies", "portal"), "Invalid stage")
    dep, cap = config["deployment"], config["capacity"]
    require(aws("sts", "get-caller-identity", region=dep["region"])["Account"] == dep["account_id"], "Wrong AWS account")
    zones = aws("ec2", "describe-availability-zones", ["--zone-names", *dep["availability_zones"]], dep["region"])["AvailabilityZones"]
    require(len(zones) == 2 and len({z["ZoneName"] for z in zones}) == 2 and all(z.get("State") == "available" and z.get("RegionName") == dep["region"] and z.get("ZoneType") == "availability-zone" for z in zones), "Two distinct available regional AZs required")
    images = aws("ec2", "describe-images", ["--image-ids", dep["ami_id"]], dep["region"])["Images"]
    require(len(images) == 1, "AMI missing")
    image = images[0]
    require(image.get("State") == "available" and image.get("Architecture") == "x86_64" and image.get("RootDeviceType") == "ebs", "AMI must be available x86_64 EBS")
    name = image.get("Name", "").lower()
    require("ubuntu" in name and ("24.04" in name or "noble" in name), "Ubuntu 24.04 image required; verify provenance with teacher")
    require(image.get("RootDeviceName") == dep["root_device_name"], "Root device mismatch")
    roots = [m["Ebs"] for m in image.get("BlockDeviceMappings", []) if m.get("DeviceName") == dep["root_device_name"] and "Ebs" in m]
    require(len(roots) == 1 and dep["root_volume_gib"] >= roots[0].get("VolumeSize", 0), "Root volume smaller than image")
    types = aws("ec2", "describe-instance-types", ["--instance-types", dep["instance_type"]], dep["region"])["InstanceTypes"]
    require(len(types) == 1 and "x86_64" in types[0].get("ProcessorInfo", {}).get("SupportedArchitectures", []), "Instance type incompatible with x86_64 image")
    profile = aws("iam", "get-instance-profile", ["--instance-profile-name", config["instance_profile_name"]], dep["region"])["InstanceProfile"]
    require(profile["Arn"].split(":")[4] == dep["account_id"] and len(profile.get("Roles", [])) == 1, "Existing instance profile not verified")
    role_name = config["asg_service_linked_role_arn"].rsplit("/", 1)[1]
    service_role = aws("iam", "get-role", ["--role-name", role_name], dep["region"])["Role"]
    require(service_role["Arn"] == config["asg_service_linked_role_arn"], "ASG service-linked role not found; never create a new role as fallback")
    elb_role = aws("iam", "get-role", ["--role-name", "AWSServiceRoleForElasticLoadBalancing"], dep["region"])["Role"]
    require(elb_role["Arn"] == f"arn:aws:iam::{dep['account_id']}:role/aws-service-role/elasticloadbalancing.amazonaws.com/AWSServiceRoleForElasticLoadBalancing", "Existing ELB service-linked role required; do not let first load balancer implicitly create IAM")
    own_name = f"na-u3-{config['course']}-a{config['x']:03d}-aws-asg"
    instances, own_ids = [], set()
    for region in ("us-east-1", "us-west-2"):
        groups = aws("autoscaling", "describe-auto-scaling-groups", region=region)["AutoScalingGroups"]
        for group in groups:
            # Grupo propio: nombre base o generación azul/verde declarada (`-<gen>`, ver release.json).
            if region == dep["region"] and re.fullmatch(re.escape(own_name) + r"(-[a-z0-9]{1,8})?", group["AutoScalingGroupName"]):
                own_ids.update(i["InstanceId"] for i in group.get("Instances", []))
            else:
                require(group["DesiredCapacity"] == 0, "Another ASG has positive desired capacity")
        reservations = aws("ec2", "describe-instances", region=region)["Reservations"]
        instances.extend(i for r in reservations for i in r["Instances"] if i["State"]["Name"] != "terminated")
    other = sum(i["InstanceId"] not in own_ids for i in instances)
    require(other + cap["maximum"] + cap["replacement_reserve"] <= 6, "Other EC2 + maximum + reserve exceeds six")
    require(len(instances) + cap["replacement_reserve"] <= 6, "Current inventory + reserve exceeds six")
    check_bucket(config, config["state_bucket_name"], aws)
    if stage == "portal":
        check_bucket(config, config["coordination_bucket"], aws)
        key = f"na-u3-{config['course']}-a{config['x']:03d}/control/operator.json"
        head = aws("s3api", "head-object", ["--bucket", config["coordination_bucket"], "--key", key, "--expected-bucket-owner", dep["account_id"]], dep["region"])
        require(head.get("ContentLength", 0) >= 44 and head.get("ServerSideEncryption") == "AES256", "Private operator object must exist and be encrypted; token content never read")
    return {"other_ec2_count": other, "total_nonterminated": len(instances), "own_asg": own_name}


RELEASE_FILE = ROOT / "u3/aws/release.json"


def load_release(config, path=None):
    """Cambio evaluado versionado (no secreto). Sobrescribe solo campos funcionales del secreto."""
    path = RELEASE_FILE if path is None else path
    if not path.exists():
        return None
    release = json.loads(path.read_text(encoding="utf-8"))
    require(set(release) == {"requirement", "release", "app_version", "cpu_policy", "portal_limits"}, "Unexpected release fields")
    rel = release["release"]
    require(set(rel) == {"portal_package", "replacement", "asg_generation"}, "Unexpected release.release fields")
    require(rel["portal_package"] in ("u3", "et") and rel["replacement"] in ("none", "instance_refresh", "blue_green"), "Unknown package or replacement")
    require(re.fullmatch(r"[a-z0-9]{0,8}", rel["asg_generation"]) is not None, "Invalid ASG generation")
    require(rel["replacement"] != "blue_green" or rel["asg_generation"] != "", "Blue/green requires a new ASG generation")
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,39}", release["app_version"]) is not None, "Invalid app_version")
    require(set(release["cpu_policy"]) == {"target_percent"} and type(release["cpu_policy"]["target_percent"]) is int and 1 <= release["cpu_policy"]["target_percent"] <= 99, "Invalid CPU target")
    limits = release["portal_limits"]
    require(set(limits) == {"max_load_seconds", "max_cpu_percent", "max_workers"} and all(type(v) is int for v in limits.values()), "Invalid portal limits")
    ceiling = (600, 90) if rel["portal_package"] == "et" else (300, 70)
    require(5 <= limits["max_load_seconds"] <= ceiling[0] and 10 <= limits["max_cpu_percent"] <= ceiling[1] and 1 <= limits["max_workers"] <= 2, "Portal limits exceed teacher package ceilings")
    config["release"] = rel
    config["app_version"] = release["app_version"]
    config["cpu_policy"] = {**config["cpu_policy"], "target_percent": release["cpu_policy"]["target_percent"]}
    config["portal_limits"] = dict(limits)
    return release



ALB_INGRESS_ADDRESS = "module.infrastructure.aws_vpc_security_group_ingress_rule.alb_http["


def inspect_plan(plan, stage, release_replacement="none"):
    require(not plan.get("errored", False), "Plan errored")
    alb_ingress_creates = sum(1 for c in plan.get("resource_changes", [])
                              if c.get("address", "").startswith(ALB_INGRESS_ADDRESS) and c["change"]["actions"] == ["create"])
    for change in plan.get("resource_changes", []):
        kind, actions = change["type"], change["change"]["actions"]
        require(kind.startswith("aws_") and not kind.startswith("aws_iam_") and kind not in ("aws_s3_object", "aws_s3_bucket_object", "aws_instance"), "Disallowed resource")
        require(kind != "aws_s3_bucket", "aws_s3_bucket is not manageable in Learner Lab (SCP denies GetBucketObjectLockConfiguration); bucket is created by the approved apply")
        if "delete" in actions:
            # Única excepción: rotación de la IP pública del operador. La regla de entrada HTTP
            # del ALB se indexa por CIDR; cambiar la IP elimina la regla anterior y crea otra.
            # Se exige que el mismo plan cree al menos una regla de reemplazo (sin quedar abierto ni sin acceso).
            rotation = (kind == "aws_vpc_security_group_ingress_rule" and actions == ["delete"]
                        and change["address"].startswith(ALB_INGRESS_ADDRESS) and alb_ingress_creates > 0)
            # Contingencia azul/verde declarada en release.json: el ASG se crea antes de retirar el
            # anterior (create_before_destroy) y su policy se recrea sobre el grupo nuevo.
            blue_green = (stage == "portal" and release_replacement == "blue_green" and (
                (kind == "aws_autoscaling_group" and actions == ["create", "delete"] and change["address"] == "module.infrastructure.aws_autoscaling_group.portal[0]") or
                (kind == "aws_autoscaling_policy" and actions in (["delete", "create"], ["create", "delete"]) and change["address"] == "module.infrastructure.aws_autoscaling_policy.cpu[0]") or
                # Generación anterior apartada (deposed) por un apply azul/verde interrumpido: Terraform
                # la retira después de crear el grupo nuevo (create_before_destroy).
                (kind == "aws_autoscaling_group" and actions == ["delete"] and change.get("deposed") and change["address"] == "module.infrastructure.aws_autoscaling_group.portal[0]")))
            require(rotation or blue_green, "This deployment workflow refuses deletes/replacements; separate reviewed maintenance required")
        if stage == "dependencies":
            require(kind not in ("aws_autoscaling_group", "aws_autoscaling_policy"), "Dependencies cannot create or retire an ASG")


def inspect_cleanup_plan(plan):
    """Limpieza U3: solo eliminaciones de recursos del módulo U3; nunca crea ni modifica."""
    require(not plan.get("errored", False), "Plan errored")
    deletes = 0
    for change in plan.get("resource_changes", []):
        kind, actions, address = change["type"], change["change"]["actions"], change["address"]
        require(address.startswith("module.infrastructure."), "Cleanup may only retire U3 module resources")
        require(kind.startswith("aws_") and not kind.startswith("aws_iam_"), "Disallowed resource in cleanup")
        require(actions in (["delete"], ["no-op"]), "Cleanup plan must contain deletions only")
        deletes += actions == ["delete"]
    require(deletes > 0, "Nothing to retire")
    return deletes


PURPOSE_TAG = "trial-control-not-tfstate"
TAG_VALUE = re.compile(r"[\w .:/=+\-@]{0,256}")


def retire_coordination_bucket(config, bucket_state, prefix, runner=subprocess.run):
    """Tras destruir la infraestructura: archiva registros del Portal (sin operator.json) en el
    backend privado y elimina el bucket de coordinación creado por el pipeline.
    Verifica propietario y etiqueta de propósito antes de borrar; nunca toca el backend."""
    dep = config["deployment"]
    coord, region, account = config["coordination_bucket"], dep["region"], dep["account_id"]
    require(coord != bucket_state, "Never delete the Terraform backend")
    tail = ["--region", region, "--no-cli-pager"]

    def call(*args):
        result = runner(["aws", *args, *tail], capture_output=True, text=True, timeout=600)
        if result.returncode and WORK.is_dir():
            with (WORK / "aws-errors.log").open("a", encoding="utf-8") as stream:
                stream.write(f"{args[0]}:{args[1]}\n{result.stderr}\n")
        return result

    head = call("s3api", "head-bucket", "--bucket", coord, "--expected-bucket-owner", account)
    if head.returncode:
        require("404" in (head.stderr or "") or "Not Found" in (head.stderr or ""), "Coordination bucket not owned/readable; stop")
        return {"bucket": coord, "action": "already_absent", "utc_epoch": int(time.time())}
    tags = call("s3api", "get-bucket-tagging", "--bucket", coord, "--expected-bucket-owner", account, "--output", "json")
    require(tags.returncode == 0 and f'"{PURPOSE_TAG}"' in tags.stdout, "Coordination bucket purpose tag missing; refuse deletion")
    archive = call("s3", "sync", f"s3://{coord}/", f"s3://{bucket_state}/{prefix}/coordination-archive/", "--exclude", "*operator.json", "--sse", "AES256")
    require(archive.returncode == 0, "Could not archive Portal records; bucket kept")
    require(call("s3", "rm", f"s3://{coord}/", "--recursive").returncode == 0, "Could not empty coordination bucket")
    require(call("s3api", "delete-bucket", "--bucket", coord, "--expected-bucket-owner", account).returncode == 0, "Could not delete coordination bucket")
    return {"bucket": coord, "action": "archived_without_token_and_deleted", "archive": f"s3://{bucket_state}/{prefix}/coordination-archive/", "utc_epoch": int(time.time())}


def ensure_coordination_bucket(config, runner=subprocess.run):
    """Crea el bucket de coordinación tras la aprobación, si no existe.

    El SCP de Learner Lab deniega s3:GetBucketObjectLockConfiguration, que el recurso Terraform
    aws_s3_bucket lee siempre. Esta función solo usa HeadBucket/CreateBucket/PutBucketTagging;
    no elude la denegación ni lee Object Lock. Terraform aplica después bloqueo público,
    propiedad, cifrado y política. Un bucket existente ajeno o ilegible detiene el despliegue.
    """
    dep = config["deployment"]
    bucket, region = config["coordination_bucket"], dep["region"]
    tail = ["--region", region, "--output", "json", "--no-cli-pager"]

    def call(*args):
        result = runner(["aws", "s3api", *args, *tail], capture_output=True, text=True, timeout=60)
        if result.returncode and WORK.is_dir():
            with (WORK / "aws-errors.log").open("a", encoding="utf-8") as stream:
                stream.write(f"s3api:{args[0]}\n{result.stderr}\n")
        return result

    # Valores de etiqueta S3: solo letras, dígitos, espacios y + - = . _ : / @ (sin paréntesis).
    tags = {"TagSet": [{"Key": "Name", "Value": "na-u3-c50-a008-coordination"}, {"Key": "purpose", "Value": PURPOSE_TAG},
                       {"Key": "fase", "Value": "U3"}, {"Key": "managed_by", "Value": "u3-deploy pipeline CLI + Terraform controls"}]}

    def tag():
        result = call("put-bucket-tagging", "--bucket", bucket, "--expected-bucket-owner", dep["account_id"], "--tagging", json.dumps(tags))
        require(result.returncode == 0, "Coordination bucket tagging failed")

    head = call("head-bucket", "--bucket", bucket, "--expected-bucket-owner", dep["account_id"])
    if head.returncode == 0:
        # Bucket propio ya existente: aceptar solo si es nuestro (etiqueta de propósito) o si quedó sin
        # etiquetas por un intento anterior de este pipeline (p. ej. run con TagValue inválido).
        current = call("get-bucket-tagging", "--bucket", bucket, "--expected-bucket-owner", dep["account_id"])
        if current.returncode == 0:
            require(f'"{PURPOSE_TAG}"' in (current.stdout or ""), "Existing coordination bucket has foreign tags; stop")
            return {"bucket": bucket, "action": "existing", "utc_epoch": int(time.time())}
        require("NoSuchTagSet" in (current.stderr or ""), "Coordination bucket tags unreadable; stop")
        tag()
        return {"bucket": bucket, "action": "existing_untagged_now_tagged", "utc_epoch": int(time.time())}
    require("404" in (head.stderr or "") or "Not Found" in (head.stderr or ""), "Coordination bucket exists but is not owned or readable; stop")
    create = ["create-bucket", "--bucket", bucket, "--object-ownership", "BucketOwnerEnforced"]
    if region != "us-east-1":
        create += ["--create-bucket-configuration", f"LocationConstraint={region}"]
    require(call(*create).returncode == 0, "Coordination bucket creation denied/failed; no fallback")
    tag()
    return {"bucket": bucket, "action": "created", "utc_epoch": int(time.time())}


def verify_service(config, outputs, aws=aws_json, fetch=None, http=True):
    """Baseline only, never starts load or fault. All destinations must be healthy.

    http=False: el runner de GitHub no pertenece a los CIDR autorizados del ALB, por lo
    que el pipeline verifica solo por APIs AWS. La comprobación funcional HTTP de
    /api/check la realiza el observador independiente desde un origen autorizado.
    """
    dep = config["deployment"]
    ids = outputs["ids"]["value"]
    group = aws("autoscaling", "describe-auto-scaling-groups", ["--auto-scaling-group-names", ids["asg_name"]], dep["region"])["AutoScalingGroups"][0]
    members = {i["InstanceId"] for i in group["Instances"] if i["LifecycleState"] == "InService" and i["HealthStatus"] == "Healthy"}
    require(config["capacity"]["minimum"] <= group["DesiredCapacity"] <= config["capacity"]["maximum"] and len(members) == group["DesiredCapacity"], "ASG not stable")
    targets = aws("elbv2", "describe-target-health", ["--target-group-arn", ids["target_group_arn"]], dep["region"])["TargetHealthDescriptions"]
    healthy = {t["Target"]["Id"] for t in targets if t["TargetHealth"]["State"] == "healthy"}
    require(members.issubset(healthy), "ASG members not all healthy in TG")
    expected_version = ids.get("launch_template_version")
    if expected_version is not None:
        versions = {i["InstanceId"]: str(i.get("LaunchTemplate", {}).get("Version")) for i in group["Instances"] if i["InstanceId"] in members}
        require(all(v == str(expected_version) for v in versions.values()), "Healthy members are not all on the applied launch template version")
    url = outputs["endpoint"]["value"]["url"]
    require(re.fullmatch(r"http://[a-zA-Z0-9.-]+\.elb\.amazonaws\.com", url) is not None, "Unexpected ALB endpoint")
    if not http:
        return {"baseline": "AWS API only: ASG InService/Healthy members and all healthy in TG; HTTP /api/check delegated to independent observer from authorized origin; not continuity or either experiment",
                "utc_epoch": int(time.time()), "desired": group["DesiredCapacity"], "healthy_members": sorted(members), "http_checked": False}
    if fetch is None:
        def fetch(endpoint):
            with urllib.request.urlopen(endpoint + "/api/check", timeout=5) as response:
                require(response.status == 200, "HTTP not 200")
                return json.load(response)
    body = fetch(url)
    package = config.get("release", {}).get("portal_package", "u3")
    phase, package_version = {"u3": ("U3", "0.1.2"), "et": ("ET", "1.0.0")}[package]
    require(body.get("functional") is True and body.get("phase") == phase and body.get("student") == "a008" and body.get("course") == "c50" and body.get("x") == 8, "Portal function/identity mismatch")
    require(body.get("provider") == "AWS" and body.get("package_version") == package_version, "Wrong provider or teacher package")
    require(body.get("build") == config["build_ref"] and body.get("app_version") == config["app_version"], "Portal build/version mismatch")
    require(body.get("identity", {}).get("instanceId") in members, "Response is not from healthy ASG member")
    require(body["identity"].get("accountId") == dep["account_id"] and body["identity"].get("region") == dep["region"], "Backend account/region mismatch")
    return {"baseline": "HTTP/function/identity passed for sampled backend; not continuity or either experiment", "utc_epoch": int(time.time()), "healthy_members": sorted(members), "response": body}


def verify_service_api(config, outputs, aws=aws_json):
    return verify_service(config, outputs, aws, http=False)


def wait_for_service(config, outputs, check=verify_service_api, sleep=time.sleep, clock=time.monotonic):
    deadline, attempts = clock() + 600, []
    while True:
        try:
            report = check(config, outputs)
            report["startup_attempts"] = attempts
            return report
        except Exception as exc:
            attempts.append({"utc_epoch": int(time.time()), "error": str(exc) if isinstance(exc, GateError) else type(exc).__name__})
            # Preserve every failed sample, including when the eventual baseline passes.
            (WORK / "startup-attempts.json").write_bytes(canonical(attempts))
            require(clock() < deadline, "Baseline failed for 10 minutes; inspect attempts and bootstrap, no automatic repair fallback")
            sleep(5)


def parse_utc(value):
    return dt.datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone(dt.timezone.utc)


def launch_template_rollout(plan):
    """True si el plan aprobado cambia el Launch Template de un ASG existente (inicia refresh)."""
    actions = {c["address"]: c["change"]["actions"] for c in plan.get("resource_changes", [])}
    return (actions.get("module.infrastructure.aws_launch_template.portal") == ["update"]
            and actions.get("module.infrastructure.aws_autoscaling_group.portal[0]") == ["update"])


TERMINAL_REFRESH = {"Successful", "Failed", "Cancelled", "RollbackSuccessful", "RollbackFailed", "Baseline"}


def wait_for_instance_refresh(config, asg_name, started_after, aws=aws_json, sleep=time.sleep, clock=time.monotonic, limit=2700):
    """Sigue el Instance Refresh iniciado por el provider hasta un estado terminal.

    Terraform/provider no esperan el refresh: el pipeline lo observa (sin iniciar, cancelar ni
    duplicar operaciones). Cada muestra se conserva aunque el resultado final sea exitoso.
    """
    region, samples, deadline = config["deployment"]["region"], [], clock() + limit
    while True:
        refreshes = aws("autoscaling", "describe-instance-refreshes", ["--auto-scaling-group-name", asg_name, "--max-records", "5"], region).get("InstanceRefreshes", [])
        mine = [r for r in refreshes if r.get("StartTime") and parse_utc(r["StartTime"]) >= parse_utc(started_after)]
        current = max(mine, key=lambda r: parse_utc(r["StartTime"])) if mine else None
        sample = {"utc_epoch": int(time.time()), "refresh": None if current is None else {k: current.get(k) for k in ("InstanceRefreshId", "Status", "StatusReason", "PercentageComplete", "InstancesToUpdate", "StartTime", "EndTime")}}
        samples.append(sample)
        (WORK / "instance-refresh.json").write_bytes(canonical(samples))
        if current is not None and current.get("Status") in TERMINAL_REFRESH:
            require(current["Status"] == "Successful", f"Instance Refresh ended as {current['Status']}; apply contingency, do not repeat blindly")
            return {"instance_refresh_id": current["InstanceRefreshId"], "status": current["Status"], "start": current.get("StartTime"), "end": current.get("EndTime"), "samples": len(samples)}
        require(clock() < deadline, "Instance Refresh not terminal within 45 minutes; keep observing and apply contingency")
        if current is None:
            require(len(samples) < 12, "No Instance Refresh started after apply; launch template unchanged or StartInstanceRefresh denied")
        sleep(20)


def post_plan_summary(exit_code, commit, run):
    require(exit_code in (0, 2), "Unexpected post-plan exit code")
    return {"commit": commit, "run": run, "utc_epoch": int(time.time()), "exit_code": exit_code,
            "interpretation": "no differences" if exit_code == 0 else "differences detected; review post-plan.log and explain before any apply"}


def live(phase):
    # Fail before CLI or filesystem mutations if someone invokes this locally by accident.
    require(os.environ.get("U3_ENABLE_AUTHORIZED_DEPLOYMENT") == "true" and os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch", "Only explicitly authorized manual workflow may execute deployment")
    require(os.environ.get("GITHUB_RUN_ATTEMPT") == "1", "No reapply via rerun; prepare a new plan and approval")
    require(os.environ.get("U3_PERMISSIONS_CONFIRMED") == "true" and os.environ.get("U3_BUDGET_SESSION_CONFIRMED") == "true", "Permissions, quotas, budget and session must be confirmed")
    require(os.environ.get("GITHUB_REF") in ("refs/heads/feat/nexoandes-u3", "refs/heads/main"), "Unapproved workflow branch")
    for name in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN"):
        require(bool(os.environ.get(name)), "Temporary AWS credentials missing")
    stage, commit, run = os.environ["U3_STAGE"], os.environ["GITHUB_SHA"], os.environ["GITHUB_RUN_ID"]
    require(stage in ("dependencies", "portal", "cleanup"), "Invalid stage")
    require(re.fullmatch(r"[0-9a-f]{40}", commit) is not None and run.isdigit(), "Invalid execution identity")
    reference = os.environ["U3_TEACHER_REFERENCE"]
    require(re.fullmatch(r"[A-Za-z0-9._:/ -]{4,120}", reference) is not None, "Teacher authorization reference required")
    config = read_config(os.environ["U3_DEPLOYMENT_JSON"])
    release = load_release(config)
    input_hash = digest(canonical(config))
    # cleanup reutiliza las variables de la etapa portal y produce un plan -destroy revisado.
    config.update(stage="portal" if stage == "cleanup" else stage, build_ref=commit)
    os.umask(0o077)
    WORK.mkdir(parents=True, exist_ok=True)
    prefix = f"u3/c50/a008/plans/{run}/{commit}"
    bucket, region, account = config["state_bucket_name"], config["deployment"]["region"], config["deployment"]["account_id"]
    plan_path, vars_path, manifest_path = WORK / "review.tfplan", WORK / "deployment.tfvars.json", WORK / "manifest.json"

    def transfer(operation, name, file):
        args = ["--bucket", bucket, "--key", prefix + "/" + name, "--expected-bucket-owner", account]
        if operation == "put-object":
            args += ["--body", str(file), "--server-side-encryption", "AES256"]
        else:
            args += [str(file)]
        aws_json("s3api", operation, args, region)

    def tf(arguments, log_name, allowed=(0,)):
        proc = subprocess.run(["terraform", "-chdir=u3/aws", *arguments], cwd=ROOT, capture_output=True, timeout=1800)
        (WORK / log_name).write_bytes(proc.stdout + b"\n" + proc.stderr)
        require(proc.returncode in allowed, f"Terraform failed at {log_name}; inspect protected diagnostics")
        return proc

    if phase == "archive":
        for file in WORK.iterdir():
            if file.is_file() and file.suffix in (".log", ".json", ".txt"):
                transfer("put-object", "diagnostics/" + file.name, file)
        print("Protected diagnostics archived; no public artifacts.")
        return
    if phase == "apply":
        for name, file in (("review.tfplan", plan_path), ("deployment.tfvars.json", vars_path), ("manifest.json", manifest_path)):
            transfer("get-object", name, file)
        expected = os.environ["U3_EXPECTED_MANIFEST_SHA"]
        require(re.fullmatch(r"[0-9a-f]{64}", expected) is not None and digest(manifest_path.read_bytes()) == expected, "Approved manifest mismatch")
        manifest = json.loads(manifest_path.read_bytes())
        require(manifest["commit"] == commit and manifest["run"] == run and manifest["stage"] == stage and manifest["input_sha256"] == input_hash and manifest["teacher_reference"] == reference, "Approved plan context mismatch")
        require(0 <= time.time() - manifest["created"] <= 2700, "Plan older than 45 minutes; create a new run")
        require(digest(plan_path.read_bytes()) == manifest["plan_sha256"] and digest(vars_path.read_bytes()) == manifest["vars_sha256"], "Approved plan/input hashes mismatch")
        config = json.loads(vars_path.read_bytes())
    inventory = preflight(config, "dependencies" if stage == "cleanup" else stage)
    if phase == "apply":
        require(inventory["other_ec2_count"] == config["other_ec2_count"], "Inventory changed since plan; rebuild and reapprove")
    else:
        config["other_ec2_count"] = inventory["other_ec2_count"]
        config["authorization"] = {"teacher_reference": reference, "permissions_verified": True, "inventory_verified": True, "operator_token_prepared": stage == "portal"}
        vars_path.write_bytes(canonical(config))
    backend = WORK / "backend.hcl"
    backend.write_text(f'bucket = "{bucket}"\nregion = "{region}"\nkey = "u3/c50/a008/aws/terraform.tfstate"\nencrypt = true\nuse_lockfile = true\n')
    tf(["init", "-input=false", "-lockfile=readonly", f"-backend-config={backend}"], "init.log")
    if phase == "plan":
        destroy = ["-destroy"] if stage == "cleanup" else []
        tf(["plan", *destroy, "-input=false", "-lock-timeout=120s", "-no-color", f"-var-file={vars_path}", f"-out={plan_path}"], "plan.log")
        plan = json.loads(tf(["show", "-json", str(plan_path)], "plan.json").stdout)
        if stage == "cleanup":
            inspect_cleanup_plan(plan)
        else:
            inspect_plan(plan, stage, (release or {}).get("release", {}).get("replacement", "none"))
        manifest = {"commit": commit, "run": run, "stage": stage, "teacher_reference": reference, "input_sha256": input_hash, "created": int(time.time()), "plan_sha256": digest(plan_path.read_bytes()), "vars_sha256": digest(vars_path.read_bytes())}
        manifest_path.write_bytes(canonical(manifest))
        for name, file in (("review.tfplan", plan_path), ("deployment.tfvars.json", vars_path), ("manifest.json", manifest_path)):
            transfer("put-object", name, file)
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as stream:
            stream.write(f"manifest_sha={digest(manifest_path.read_bytes())}\n")
        counts = {a: sum(a in r["change"]["actions"] for r in plan.get("resource_changes", [])) for a in ("create", "update", "delete")}
        print("Protected plan prepared; review private review text before approving:", counts)
        # Human-readable plan available in private S3; never uploaded to public artifacts/logs.
        tf(["show", "-no-color", str(plan_path)], "review.txt")
        transfer("put-object", "review.txt", WORK / "review.txt")
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
                stream.write(f"### U3 {stage} awaiting required reviewer\n- Commit: `{commit}`\n- Private review: `s3://{bucket}/{prefix}/review.txt`\n- Plan SHA-256: `{manifest['plan_sha256']}`\n- Counts: {counts}\n- Review this exact object before approval. Plan expires 45 minutes after creation.\n")
    elif stage == "cleanup":
        tf(["apply", "-input=false", "-lock-timeout=120s", "-no-color", str(plan_path)], "apply.log")
        remaining = [line for line in tf(["state", "list"], "state-after.txt").stdout.decode().splitlines() if line.strip()]
        require(not remaining, "Resources remain in U3 state after cleanup; inspect before retrying")
        retired = retire_coordination_bucket(config, bucket, prefix)
        summary = {"commit": commit, "run": run, "utc_epoch": int(time.time()), "state_resources_after": 0, "coordination": retired,
                   "note": "Backend bucket and other units untouched; verify inventory independently in both regions"}
        (WORK / "cleanup-summary.json").write_bytes(canonical(summary))
        for name in ("apply.log", "state-after.txt", "cleanup-summary.json"):
            transfer("put-object", name, WORK / name)
        print("Authorized U3 cleanup completed: state empty, coordination archived without token and deleted.")
    else:
        (WORK / "coordination-bucket.json").write_bytes(canonical(ensure_coordination_bucket(config)))
        approved_plan = json.loads(tf(["show", "-json", str(plan_path)], "approved-plan.json").stdout)
        apply_started = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        tf(["apply", "-input=false", "-lock-timeout=120s", "-no-color", str(plan_path)], "apply.log")
        outputs = json.loads(tf(["output", "-json"], "outputs.json").stdout)
        rollout = stage == "portal" and config.get("release", {}).get("replacement") == "instance_refresh" and launch_template_rollout(approved_plan)
        if rollout:
            refresh = wait_for_instance_refresh(config, outputs["ids"]["value"]["asg_name"], apply_started)
            (WORK / "instance-refresh-summary.json").write_bytes(canonical(refresh))
            for name in ("instance-refresh.json", "instance-refresh-summary.json"):
                transfer("put-object", name, WORK / name)
        if stage == "portal":
            baseline = wait_for_service(config, outputs)
            (WORK / "baseline.json").write_bytes(canonical(baseline))
            transfer("put-object", "baseline.json", WORK / "baseline.json")
        else:
            check_bucket(config, config["coordination_bucket"], aws_json)
        # desired_capacity ignored narrowly in HCL, legitimate scaling is not reverted.
        # Exit 2 (diferencias) no oculta ni falla el apply ya realizado: se registra para interpretarlo en E07.
        post = tf(["plan", "-input=false", "-detailed-exitcode", "-lock-timeout=120s", "-no-color", f"-var-file={vars_path}"], "post-plan.log", allowed=(0, 2))
        (WORK / "post-plan-summary.json").write_bytes(canonical(post_plan_summary(post.returncode, commit, run)))
        for name in ("apply.log", "post-plan.log", "post-plan-summary.json"):
            transfer("put-object", name, WORK / name)
        if post.returncode == 2 and os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
                stream.write("### Post-apply plan shows differences\nReview private post-plan.log before any further apply; do not apply blindly.\n")
        print("Authorized apply and independent baseline/coherence completed; no load or fault experiment executed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("plan", "apply", "archive"))
    args = parser.parse_args()
    try:
        live(args.phase)
    except Exception as exc:
        # Never echo credential/config/HTTP body/provider stderr in GitHub logs.
        print(f"ERROR {args.phase}: {str(exc) if isinstance(exc, GateError) else type(exc).__name__}. Deployment stopped; protected diagnostics may be unavailable if AWS credentials expired.")
        raise SystemExit(1)
