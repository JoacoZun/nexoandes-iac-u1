"""Genera u3/local/u3_deployment.json (contenido del secreto U3_DEPLOYMENT_JSON).

Solo lectura en AWS: describe-images (AMI Canonical Ubuntu 24.04), get-public-access-block y
get-bucket-encryption del backend. Lee identidad e IP del último preflight local.
El archivo queda en u3/local/ (ignorado por Git). La salida en pantalla no muestra la cuenta.

Uso (Git Bash):  py -3 u3/scripts/make_deployment_json.py [--profile nexoandes-u2]
"""
import argparse
import json
from pathlib import Path
import secrets
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[2]
CANONICAL = "099720109477"
STATE_BUCKET_PREFIX = "nexoandes-tfstate-"


def aws(profile, *args):
    command = [shutil.which("aws") or "aws", *args, "--output", "json", "--region", "us-east-1", "--profile", profile]
    result = subprocess.run(command, capture_output=True, text=True, timeout=60)
    if result.returncode:
        raise SystemExit(f"FALLO {' '.join(args[:2])}: {result.stderr.strip()[:300]}")
    return json.loads(result.stdout or "{}")


def latest_preflight():
    folders = sorted((ROOT / "u3/local/preflight").glob("*Z"))
    if not folders:
        raise SystemExit("Ejecuta primero u3/scripts/preflight_readonly.sh")
    return folders[-1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", default="nexoandes-u2")
    args = parser.parse_args()
    pre = latest_preflight()
    account = json.loads((pre / "identity.json").read_text())["Account"]
    ip = (pre / "operator-ip.txt").read_text().strip()
    buckets = json.loads((pre / "buckets.json").read_text())
    state = [b for b in buckets if b.startswith(STATE_BUCKET_PREFIX)]
    if len(state) != 1:
        raise SystemExit(f"Se esperaba un bucket backend {STATE_BUCKET_PREFIX}*: {state}")
    state_bucket = state[0]

    images = aws(args.profile, "ec2", "describe-images", "--owners", CANONICAL, "--filters",
                 "Name=name,Values=ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*",
                 "Name=state,Values=available", "Name=architecture,Values=x86_64")["Images"]
    if not images:
        raise SystemExit("No se encontró AMI Canonical Ubuntu 24.04 x86_64 en us-east-1")
    image = max(images, key=lambda i: i["CreationDate"])
    root = [m["Ebs"]["VolumeSize"] for m in image["BlockDeviceMappings"] if m.get("DeviceName") == image["RootDeviceName"]]

    pab = aws(args.profile, "s3api", "get-public-access-block", "--bucket", state_bucket)["PublicAccessBlockConfiguration"]
    enc = aws(args.profile, "s3api", "get-bucket-encryption", "--bucket", state_bucket)["ServerSideEncryptionConfiguration"]["Rules"]
    pab_ok = all(pab.get(k) is True for k in ("BlockPublicAcls", "IgnorePublicAcls", "BlockPublicPolicy", "RestrictPublicBuckets"))
    aes_ok = any(r.get("ApplyServerSideEncryptionByDefault", {}).get("SSEAlgorithm") == "AES256" for r in enc)

    config = {
        "x": 8, "course": "c50", "app_version": "v1",
        "deployment": {"account_id": account, "region": "us-east-1", "availability_zones": ["us-east-1a", "us-east-1b"],
                       "ami_id": image["ImageId"], "instance_type": "t3.micro", "root_device_name": image["RootDeviceName"],
                       "root_volume_gib": max(8, root[0] if root else 8), "allowed_http_cidrs": [ip + "/32"]},
        "capacity": {"minimum": 2, "initial": 2, "maximum": 3, "replacement_reserve": 2, "warmup_seconds": 300},
        "health": {"grace_seconds": 420, "deregistration_seconds": 30},
        "cpu_policy": {"target_percent": 25, "detailed_monitoring": True},
        "portal_limits": {"max_load_seconds": 300, "max_cpu_percent": 70, "max_workers": 2},
        "coordination_bucket": "na-u3-c50-a008-control-" + secrets.token_hex(3),
        "state_bucket_name": state_bucket,
        "instance_profile_name": "LabInstanceProfile",
        "asg_service_linked_role_arn": f"arn:aws:iam::{account}:role/aws-service-role/autoscaling.amazonaws.com/AWSServiceRoleForAutoScaling",
    }
    out = ROOT / "u3/local/u3_deployment.json"
    if out.exists():
        previous = json.loads(out.read_text())
        config["coordination_bucket"] = previous.get("coordination_bucket", config["coordination_bucket"])  # nombre estable
    out.write_text(json.dumps(config, separators=(",", ":")), encoding="utf-8")
    print(json.dumps({"archivo": str(out), "ami": image["ImageId"], "ami_name": image["Name"], "root": image["RootDeviceName"],
                      "root_gib": config["deployment"]["root_volume_gib"], "state_bucket": state_bucket,
                      "state_bucket_public_access_blocked": pab_ok, "state_bucket_aes256": aes_ok,
                      "coordination_bucket": config["coordination_bucket"], "http_cidr": "<tu IP>/32"}, indent=2))
    if not (pab_ok and aes_ok):
        print("ATENCIÓN: el backend no cumple bloqueo público/AES256 exigidos por el pipeline. Avisar antes de seguir.")


if __name__ == "__main__":
    main()
