"""Inventario independiente de cierre U3 (E08). SOLO LECTURA.

Comprueba, en us-east-1 y us-west-2, todas las categorías de recursos que U3 pudo crear
(EC2, volúmenes, interfaces, IP elásticas, ASG, Launch Templates, ALB, Target Groups, VPC y
componentes de red, security groups, alarmas incluidas las de target tracking, paneles y el
bucket de coordinación), además del estado final de Terraform y la evidencia saneada del
backend y de su bloqueo. Guarda el detalle en u3/local/final-inventory/<UTC>/ y muestra un
resumen sin ID de cuenta.

Uso (Git Bash):  py -3 u3/scripts/final_inventory.py --label antes-cleanup|final [--profile nexoandes-u2]
"""
import argparse
import datetime as dt
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[2]
REGIONS = ("us-east-1", "us-west-2")
PREFIX = "na-u3-c50-a008"
STATE_KEY = "u3/c50/a008/aws/terraform.tfstate"
READ_ONLY = ("describe-", "get-", "list-", "head-")


class Aws:
    def __init__(self, profile):
        self.profile, self.binary, self.errors = profile, shutil.which("aws") or "aws", []

    def __call__(self, service, operation, *args, region="us-east-1", allow_missing=False):
        if not operation.startswith(READ_ONLY):
            raise ValueError("final_inventory is read-only: " + operation)
        command = [self.binary, service, operation, *args, "--output", "json", "--no-cli-pager", "--region", region, "--profile", self.profile]
        result = subprocess.run(command, capture_output=True, text=True, timeout=90)
        if result.returncode:
            missing = any(m in result.stderr for m in ("404", "Not Found", "NoSuchKey", "NoSuchBucket"))
            if allow_missing and missing:
                return None
            self.errors.append({"call": f"{service}:{operation}:{region}", "error": result.stderr.strip()[:300]})
            return {"__error__": True}
        return json.loads(result.stdout or "{}")


def names(items, key):
    return sorted(i.get(key) for i in items or [])


def ours(value):
    return isinstance(value, str) and value.startswith(PREFIX)


def region_inventory(aws, region):
    r = {}
    res = aws("ec2", "describe-instances", region=region).get("Reservations", [])
    inst = [i for x in res for i in x.get("Instances", []) if i["State"]["Name"] != "terminated"]
    r["ec2_nonterminated"] = [{"id": i["InstanceId"], "state": i["State"]["Name"],
                               "name": next((t["Value"] for t in i.get("Tags", []) if t["Key"] == "Name"), None)} for i in inst]
    r["ebs_volumes"] = [{"id": v["VolumeId"], "state": v["State"]} for v in aws("ec2", "describe-volumes", region=region).get("Volumes", [])]
    r["asg"] = [{"name": g["AutoScalingGroupName"], "desired": g["DesiredCapacity"]}
                for g in aws("autoscaling", "describe-auto-scaling-groups", region=region).get("AutoScalingGroups", [])]
    r["launch_templates_u3"] = [n for n in names(aws("ec2", "describe-launch-templates", region=region).get("LaunchTemplates", []), "LaunchTemplateName") if ours(n)]
    r["load_balancers_u3"] = [n for n in names(aws("elbv2", "describe-load-balancers", region=region).get("LoadBalancers", []), "LoadBalancerName") if ours(n)]
    r["target_groups_u3"] = [n for n in names(aws("elbv2", "describe-target-groups", region=region).get("TargetGroups", []), "TargetGroupName") if ours(n)]
    vpcs = aws("ec2", "describe-vpcs", "--filters", "Name=tag:fase,Values=U3", region=region).get("Vpcs", [])
    vpc_ids = [v["VpcId"] for v in vpcs]
    r["vpcs_u3"] = vpc_ids
    if vpc_ids:
        flt = ["--filters", "Name=vpc-id,Values=" + ",".join(vpc_ids)]
        r["subnets_u3"] = names(aws("ec2", "describe-subnets", *flt, region=region).get("Subnets", []), "SubnetId")
        r["route_tables_u3"] = names(aws("ec2", "describe-route-tables", *flt, region=region).get("RouteTables", []), "RouteTableId")
        r["security_groups_u3"] = names(aws("ec2", "describe-security-groups", *flt, region=region).get("SecurityGroups", []), "GroupName")
        r["network_interfaces_u3"] = names(aws("ec2", "describe-network-interfaces", *flt, region=region).get("NetworkInterfaces", []), "NetworkInterfaceId")
        r["internet_gateways_u3"] = names(aws("ec2", "describe-internet-gateways", "--filters", "Name=attachment.vpc-id,Values=" + ",".join(vpc_ids), region=region).get("InternetGateways", []), "InternetGatewayId")
    else:
        r.update(subnets_u3=[], route_tables_u3=[], security_groups_u3=[], network_interfaces_u3=[], internet_gateways_u3=[])
    # IP públicas: las de nodos del ALB U3 las administra AWS (solicitante amazon-elb) y se liberan con el ALB.
    u3_enis = set(r["network_interfaces_u3"])
    r["elastic_ips"] = [{"allocation": a.get("AllocationId"), "associated": bool(a.get("AssociationId")),
                         "eni": a.get("NetworkInterfaceId"), "service_managed": a.get("ServiceManaged"),
                         "owner": "U3 (ALB, administrada por AWS)" if a.get("NetworkInterfaceId") in u3_enis else "ajena a U3",
                         "name": next((t["Value"] for t in a.get("Tags", []) if t["Key"] == "Name"), None)}
                        for a in aws("ec2", "describe-addresses", region=region).get("Addresses", [])]
    alarms = aws("cloudwatch", "describe-alarms", "--alarm-name-prefix", PREFIX, region=region).get("MetricAlarms", [])
    alarms += aws("cloudwatch", "describe-alarms", "--alarm-name-prefix", "TargetTracking-" + PREFIX, region=region).get("MetricAlarms", [])
    r["alarms_u3"] = names(alarms, "AlarmName")
    return r


def backend_evidence(aws, deployment):
    bucket, coord = deployment["state_bucket_name"], deployment["coordination_bucket"]
    pab = aws("s3api", "get-public-access-block", "--bucket", bucket).get("PublicAccessBlockConfiguration", {})
    enc = aws("s3api", "get-bucket-encryption", "--bucket", bucket).get("ServerSideEncryptionConfiguration", {}).get("Rules", [])
    ver = aws("s3api", "get-bucket-versioning", "--bucket", bucket)
    state = aws("s3api", "head-object", "--bucket", bucket, "--key", STATE_KEY, allow_missing=True)
    lock = aws("s3api", "head-object", "--bucket", bucket, "--key", STATE_KEY + ".tflock", allow_missing=True)
    resources = None
    if state and "__error__" not in state:
        tmp = ROOT / "u3/local/final-inventory/.state-tmp.json"
        result = subprocess.run([aws.binary, "s3", "cp", f"s3://{bucket}/{STATE_KEY}", str(tmp), "--profile", aws.profile, "--no-cli-pager"], capture_output=True, text=True, timeout=90)
        if result.returncode == 0:
            # Solo se cuentan recursos; el contenido del state no se guarda ni se muestra.
            blocks = json.loads(tmp.read_text(encoding="utf-8")).get("resources", [])
            resources = {"resource_blocks": len(blocks), "resource_instances": sum(len(b.get("instances", [])) for b in blocks)}
        tmp.unlink(missing_ok=True)
    coord_head = aws("s3api", "head-bucket", "--bucket", coord, allow_missing=True)
    return {"backend_bucket": bucket, "state_key": STATE_KEY,
            "public_access_blocked": all(pab.get(k) is True for k in ("BlockPublicAcls", "IgnorePublicAcls", "BlockPublicPolicy", "RestrictPublicBuckets")),
            "encryption": [r.get("ApplyServerSideEncryptionByDefault", {}).get("SSEAlgorithm") for r in enc],
            "versioning": ver.get("Status", "Disabled"),
            "locking": "S3 native lockfile (use_lockfile = true)",
            "state_object_present": bool(state and "__error__" not in state),
            "state_resources_count": resources,
            "lock_object_present": bool(lock and "__error__" not in lock),
            "coordination_bucket": coord,
            "coordination_bucket_present": bool(coord_head is not None and "__error__" not in coord_head)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", required=True)
    parser.add_argument("--profile", default="nexoandes-u2")
    args = parser.parse_args()
    deployment = json.loads((ROOT / "u3/local/u3_deployment.json").read_text(encoding="utf-8"))
    aws = Aws(args.profile)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "u3/local/final-inventory" / f"{args.label}-{stamp}"
    out.mkdir(parents=True, exist_ok=False)
    # Los paneles CloudWatch son globales: una sola consulta, no por región.
    dashboards = names(aws("cloudwatch", "list-dashboards", "--dashboard-name-prefix", PREFIX).get("DashboardEntries", []), "DashboardName")
    report = {"label": args.label, "queried_utc": stamp, "regions": {r: region_inventory(aws, r) for r in REGIONS}, "global": {"dashboards_u3": dashboards},
              "backend": backend_evidence(aws, deployment), "query_errors": aws.errors}
    (out / "inventory.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    rows = []
    for region, data in report["regions"].items():
        for key, value in data.items():
            rows.append((region, key, len(value)))
    print(f"Inventario {args.label} {stamp} -> {out}")
    print(f"{'región':<10} {'categoría':<24} cantidad")
    for region, key, count in rows:
        print(f"{region:<10} {key:<24} {count}")
    print(f"{'global':<10} {'dashboards_u3':<24} {len(dashboards)}")
    for region, data in report["regions"].items():
        for eip in data["elastic_ips"]:
            print(f"IP elástica {region}: {eip['allocation']} asociada={eip['associated']} propietario={eip['owner']}")
    b = report["backend"]
    print("\nBackend:", json.dumps({k: v for k, v in b.items() if k not in ("backend_bucket",)}, ensure_ascii=False))
    print("Errores de consulta:", len(aws.errors), "(ver inventory.json)" if aws.errors else "")
    print("\nNota: EC2/volúmenes/ASG se listan para toda la cuenta (incluye ajenos); el resto filtra recursos U3.")


if __name__ == "__main__":
    main()
