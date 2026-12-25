"""Observador independiente NexoAndes U3 (se ejecuta en el equipo del operador, no en EC2).

Registra, con hora UTC, muestras HTTP de /api/check por el endpoint del ALB y el estado
del proveedor consultado con AWS CLI de solo lectura: capacidad ASG, salud de destinos,
actividades del controlador, alarmas, métricas CloudWatch e inventario EC2 en ambas
regiones. No ejecuta acciones de escritura, no lee el token y no modifica capacidad.

Uso (Git Bash):
  python u3/scripts/observer.py watch    --endpoint http://<alb>.elb.amazonaws.com --label demanda-01 --minutes 60
  python u3/scripts/observer.py snapshot --endpoint http://<alb>.elb.amazonaws.com --label base-01
  python u3/scripts/observer.py summarize u3/local/observations/<carpeta>

Durante watch, escribe una nota y Enter para marcarla con UTC (por ejemplo
"load_started trial_id=..."). Ctrl+C detiene la observación y genera summary.json.
Los resultados quedan en u3/local/observations/ (ignorado por Git). Contienen ARNs con
ID de cuenta: sanear antes de incorporarlos a la ficha.
"""
import argparse
import csv
import datetime as dt
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ASG = "na-u3-c50-a008-aws-asg"
ALARM_UNHEALTHY = "na-u3-c50-a008-unhealthy-target"
REGIONS = ("us-east-1", "us-west-2")
HTTP_FIELDS = ("functional", "app_version", "build", "package_version", "student", "course", "x", "response_utc", "phase")


def utc(moment=None):
    moment = moment or dt.datetime.now(dt.timezone.utc)
    return moment.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def parse_utc(text):
    return dt.datetime.fromisoformat(text.replace("Z", "+00:00"))


def tg_dimension(tg_arn):
    return tg_arn.split(":", 5)[5] if tg_arn else None


def lb_dimension(lb_arn):
    return lb_arn.split(":loadbalancer/", 1)[1] if lb_arn and ":loadbalancer/" in lb_arn else None


# ---------------------------------------------------------------- HTTP

def default_fetch(url, timeout):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    request = urllib.request.Request(url, headers={"Cache-Control": "no-store", "User-Agent": "nexoandes-u3-observer"})
    try:
        with opener.open(request, timeout=timeout) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def parse_check_body(raw):
    try:
        body = json.loads(raw)
    except (ValueError, TypeError):
        return {"body_parse_error": True}
    if not isinstance(body, dict):
        return {"body_parse_error": True}
    identity = body.get("identity") if isinstance(body.get("identity"), dict) else {}
    result = {k: body.get(k) for k in HTTP_FIELDS if k in body}
    # accountId se omite deliberadamente: la evidencia conserva IDs de recurso, no la cuenta.
    result.update(instance_id=identity.get("instanceId"), availability_zone=identity.get("availabilityZone"),
                  private_ip=identity.get("privateIp"))
    if "error" in body:
        result["error_body"] = str(body["error"])[:200]
    if "health" in body:
        result["health"] = body["health"]
    return result


def http_sample(endpoint, path, timeout, seq, fetch=default_fetch, clock=time.monotonic):
    sent = utc()
    start = clock()
    record = {"seq": seq, "sent_utc": sent, "path": path}
    try:
        status, raw = fetch(endpoint.rstrip("/") + path, timeout)
        record.update(status=status, **parse_check_body(raw))
    except Exception as exc:  # timeout, DNS, reset: se conservan como fallos de transporte
        record.update(status=None, transport_error=type(exc).__name__ + ": " + str(exc)[:160])
    record["latency_ms"] = round((clock() - start) * 1000, 1)
    record["received_utc"] = utc()
    return record


# ---------------------------------------------------------------- AWS CLI (solo lectura)

class AwsCli:
    READ_ONLY = ("describe-", "get-", "list-")

    def __init__(self, profile=None, region="us-east-1", runner=subprocess.run):
        self.profile, self.region, self.runner = profile, region, runner
        self.binary = shutil.which("aws") or "aws"

    def __call__(self, service, operation, args=(), region=None):
        if not operation.startswith(self.READ_ONLY):
            raise ValueError("Observer is read-only: " + operation)
        command = [self.binary, service, operation, *args, "--output", "json", "--no-cli-pager", "--region", region or self.region]
        if self.profile:
            command += ["--profile", self.profile]
        result = self.runner(command, capture_output=True, text=True, timeout=45)
        if result.returncode:
            raise RuntimeError(f"{service}:{operation} failed: {(result.stderr or '').strip()[:300]}")
        return json.loads(result.stdout or "{}")


def aws_snapshot(aws, asg_name, include_inventory=True):
    """Una consulta independiente del estado del proveedor. Errores se registran, no se ocultan."""
    snap = {"queried_utc": utc(), "errors": {}}
    try:
        groups = aws("autoscaling", "describe-auto-scaling-groups", ["--auto-scaling-group-names", asg_name])["AutoScalingGroups"]
        if groups:
            g = groups[0]
            snap["asg"] = {"desired": g["DesiredCapacity"], "min": g["MinSize"], "max": g["MaxSize"],
                           "health_check_type": g.get("HealthCheckType"), "grace_seconds": g.get("HealthCheckGracePeriod"),
                           "default_instance_warmup": g.get("DefaultInstanceWarmup"),
                           "target_group_arns": g.get("TargetGroupARNs", []),
                           "instances": [{"id": i["InstanceId"], "lifecycle": i["LifecycleState"], "health": i["HealthStatus"],
                                          "az": i.get("AvailabilityZone"), "lt_version": (i.get("LaunchTemplate") or {}).get("Version")}
                                         for i in g.get("Instances", [])]}
        else:
            snap["asg"] = None
    except Exception as exc:
        snap["errors"]["asg"] = str(exc)
    tg_arns = (snap.get("asg") or {}).get("target_group_arns") or []
    if tg_arns:
        try:
            health = aws("elbv2", "describe-target-health", ["--target-group-arn", tg_arns[0]])["TargetHealthDescriptions"]
            snap["targets"] = [{"id": t["Target"]["Id"], "state": t["TargetHealth"]["State"],
                                "reason": t["TargetHealth"].get("Reason"), "description": t["TargetHealth"].get("Description")} for t in health]
        except Exception as exc:
            snap["errors"]["targets"] = str(exc)
    try:
        acts = aws("autoscaling", "describe-scaling-activities", ["--auto-scaling-group-name", asg_name, "--max-items", "20"])["Activities"]
        snap["activities"] = [{"id": a["ActivityId"], "start": a.get("StartTime"), "end": a.get("EndTime"), "status": a.get("StatusCode"),
                               "progress": a.get("Progress"), "description": a.get("Description"), "cause": a.get("Cause")} for a in acts]
    except Exception as exc:
        snap["errors"]["activities"] = str(exc)
    try:
        alarms = []
        for prefix in ("TargetTracking-" + asg_name, ALARM_UNHEALTHY):
            alarms += aws("cloudwatch", "describe-alarms", ["--alarm-name-prefix", prefix])["MetricAlarms"]
        snap["alarms"] = [{"name": a["AlarmName"], "state": a["StateValue"], "updated": a.get("StateUpdatedTimestamp"),
                           "reason": a.get("StateReason"), "metric": a.get("MetricName"), "period": a.get("Period"),
                           "evaluation_periods": a.get("EvaluationPeriods"), "datapoints_to_alarm": a.get("DatapointsToAlarm"),
                           "threshold": a.get("Threshold"), "comparison": a.get("ComparisonOperator"),
                           "actions": len(a.get("AlarmActions", []))} for a in alarms]
    except Exception as exc:
        snap["errors"]["alarms"] = str(exc)
    if not include_inventory:
        return snap
    inventory = []
    for region in REGIONS:
        try:
            reservations = aws("ec2", "describe-instances", region=region)["Reservations"]
            inventory += [{"id": i["InstanceId"], "state": i["State"]["Name"], "region": region, "type": i.get("InstanceType")}
                          for r in reservations for i in r["Instances"] if i["State"]["Name"] != "terminated"]
        except Exception as exc:
            snap["errors"]["inventory_" + region] = str(exc)
    snap["inventory"] = inventory
    snap["inventory_count_nonterminated"] = len(inventory)
    return snap


def metric_queries(asg_name, tg_arn=None, lb_arn=None, instance_ids=()):
    def q(qid, ns, name, dims, stat):
        return {"Id": qid, "ReturnData": True, "MetricStat": {"Metric": {"Namespace": ns, "MetricName": name,
                "Dimensions": [{"Name": k, "Value": v} for k, v in dims]}, "Period": 60, "Stat": stat}}
    asg = [("AutoScalingGroupName", asg_name)]
    queries = [q("cpu_asg", "AWS/EC2", "CPUUtilization", asg, "Average"),
               q("desired", "AWS/AutoScaling", "GroupDesiredCapacity", asg, "Average"),
               q("inservice", "AWS/AutoScaling", "GroupInServiceInstances", asg, "Average"),
               q("pending", "AWS/AutoScaling", "GroupPendingInstances", asg, "Average")]
    tg, lb = tg_dimension(tg_arn), lb_dimension(lb_arn)
    if tg and lb:
        dims = [("LoadBalancer", lb), ("TargetGroup", tg)]
        queries += [q("healthy", "AWS/ApplicationELB", "HealthyHostCount", dims, "Maximum"),
                    q("unhealthy", "AWS/ApplicationELB", "UnHealthyHostCount", dims, "Maximum"),
                    q("requests", "AWS/ApplicationELB", "RequestCount", dims, "Sum"),
                    q("target_5xx", "AWS/ApplicationELB", "HTTPCode_Target_5XX_Count", dims, "Sum")]
    for n, iid in enumerate(sorted(instance_ids)[:5]):
        queries.append(q(f"cpu_i{n}", "AWS/EC2", "CPUUtilization", [("InstanceId", iid)], "Average"))
    return queries


def metrics_snapshot(aws, queries, minutes=20):
    end = dt.datetime.now(dt.timezone.utc).replace(second=0, microsecond=0) + dt.timedelta(minutes=1)
    start = end - dt.timedelta(minutes=minutes)
    snap = {"queried_utc": utc(), "window_start": utc(start), "window_end": utc(end), "period_seconds": 60,
            "note": "Solo datapoints publicados; ausencia no equivale a cero.", "series": {}}
    labels = {q["Id"]: (q["MetricStat"]["Metric"]["MetricName"], q["MetricStat"]["Metric"]["Dimensions"]) for q in queries}
    try:
        result = aws("cloudwatch", "get-metric-data", ["--metric-data-queries", json.dumps(queries),
                                                       "--start-time", utc(start), "--end-time", utc(end), "--scan-by", "TimestampAscending"])
        for series in result.get("MetricDataResults", []):
            name, dims = labels.get(series["Id"], (series.get("Label"), []))
            snap["series"][series["Id"]] = {"metric": name, "dimensions": dims, "status": series.get("StatusCode"),
                                            "points": [[t, v] for t, v in zip(series.get("Timestamps", []), series.get("Values", []))]}
    except Exception as exc:
        snap["error"] = str(exc)
    return snap


def load_balancer_arn(aws, tg_arn):
    if not tg_arn:
        return None
    groups = aws("elbv2", "describe-target-groups", ["--target-group-arns", tg_arn])["TargetGroups"]
    arns = groups[0].get("LoadBalancerArns", []) if groups else []
    return arns[0] if arns else None


# ---------------------------------------------------------------- resumen (sin juicios de éxito)

def summarize_http(records, gap_tolerance):
    summary = {"samples": len(records), "by_status": {}, "transport_errors": 0, "backends": {}, "versions": {}, "builds": {},
               "functional_false": 0, "gaps_over_tolerance": [], "max_gap_seconds": 0.0, "non_200_streaks": []}
    if not records:
        return summary
    previous, streak = None, None
    for r in records:
        key = str(r.get("status"))
        summary["by_status"][key] = summary["by_status"].get(key, 0) + 1
        if r.get("status") is None:
            summary["transport_errors"] += 1
        if r.get("instance_id"):
            summary["backends"][r["instance_id"]] = summary["backends"].get(r["instance_id"], 0) + 1
        for field, bucket in (("app_version", "versions"), ("build", "builds")):
            if r.get(field):
                summary[bucket][r[field]] = summary[bucket].get(r[field], 0) + 1
        if r.get("functional") is False:
            summary["functional_false"] += 1
        sent = parse_utc(r["sent_utc"])
        if previous is not None:
            gap = (sent - previous).total_seconds()
            summary["max_gap_seconds"] = max(summary["max_gap_seconds"], round(gap, 3))
            if gap > gap_tolerance:
                summary["gaps_over_tolerance"].append({"after_utc": utc(previous), "seconds": round(gap, 3)})
        previous = sent
        if r.get("status") != 200:
            if streak is None:
                streak = {"first_utc": r["sent_utc"], "last_utc": r["sent_utc"], "count": 0, "statuses": {}}
            streak["last_utc"] = r["sent_utc"]
            streak["count"] += 1
            streak["statuses"][key] = streak["statuses"].get(key, 0) + 1
        elif streak is not None:
            summary["non_200_streaks"].append(streak)
            streak = None
    if streak is not None:
        summary["non_200_streaks"].append(streak)
    summary["first_utc"], summary["last_utc"] = records[0]["sent_utc"], records[-1]["sent_utc"]
    non200 = [r for r in records if r.get("status") != 200]
    summary["first_non_200_utc"] = non200[0]["sent_utc"] if non200 else None
    summary["last_non_200_utc"] = non200[-1]["sent_utc"] if non200 else None
    return summary


def summarize_aws(snapshots):
    timeline, last = [], {}
    activities, alarm_changes, max_inventory, errors = {}, [], 0, 0
    for s in snapshots:
        asg = s.get("asg") or {}
        state = {"desired": asg.get("desired"),
                 "inservice_healthy": sorted(i["id"] for i in asg.get("instances", []) if i["lifecycle"] == "InService" and i["health"] == "Healthy"),
                 "members": sorted(f'{i["id"]}:{i["lifecycle"]}:{i["health"]}' for i in asg.get("instances", [])),
                 "targets": sorted(f'{t["id"]}:{t["state"]}' for t in s.get("targets", []))}
        if state != last:
            timeline.append({"utc": s["queried_utc"], **state})
            last = state
        for a in s.get("activities", []):
            activities[a["id"]] = a
        for alarm in s.get("alarms", []):
            alarm_changes.append((alarm["name"], alarm["state"], alarm.get("updated")))
        max_inventory = max(max_inventory, s.get("inventory_count_nonterminated", 0))
        errors += len(s.get("errors", {}))
    unique_alarm = sorted({(n, st, up) for n, st, up in alarm_changes}, key=lambda x: str(x[2]))
    return {"snapshots": len(snapshots), "query_errors": errors, "state_changes": timeline,
            "activities": sorted(activities.values(), key=lambda a: str(a.get("start"))),
            "alarm_states_seen": [{"name": n, "state": st, "updated": up} for n, st, up in unique_alarm],
            "max_inventory_nonterminated": max_inventory}


def read_jsonl(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def summarize_dir(folder, gap_tolerance=None):
    folder = Path(folder)
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8")) if (folder / "meta.json").exists() else {}
    tolerance = gap_tolerance or meta.get("gap_tolerance_seconds", 15)
    summary = {"generated_utc": utc(), "meta": meta,
               "http": summarize_http(read_jsonl(folder / "http.jsonl"), tolerance),
               "aws": summarize_aws(read_jsonl(folder / "aws.jsonl")),
               "notes": read_jsonl(folder / "notes.jsonl"),
               "interpretation": "Hechos registrados; la aceptación se evalúa contra el plan E02 aprobado, no automáticamente."}
    (folder / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return summary


# ---------------------------------------------------------------- ejecución

def git_commit():
    try:
        return subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10).stdout.strip() or None
    except Exception:
        return None


def make_folder(label):
    safe = "".join(c for c in label if c.isalnum() or c in "-_")[:40] or "obs"
    folder = ROOT / "u3/local/observations" / f"{safe}-{dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
    folder.mkdir(parents=True, exist_ok=False)
    return folder


HTTP_CSV = ["sent_utc", "received_utc", "seq", "status", "latency_ms", "transport_error", "instance_id",
            "availability_zone", "functional", "app_version", "build", "package_version"]
CAPACITY_CSV = ["queried_utc", "desired", "min", "max", "inservice_healthy", "members", "targets_healthy", "targets",
                "latest_activity_start", "latest_activity_status", "latest_activity_description", "alarms", "inventory_nonterminated", "errors"]


def capacity_row(snap):
    """Fila CSV legible (anexo continuo, estilo watch capacity). Fuente: aws_snapshot."""
    asg = snap.get("asg") or {}
    members = asg.get("instances", [])
    targets = snap.get("targets", [])
    acts = sorted(snap.get("activities", []), key=lambda a: str(a.get("start")))
    last = acts[-1] if acts else {}
    return {"queried_utc": snap.get("queried_utc"), "desired": asg.get("desired"), "min": asg.get("min"), "max": asg.get("max"),
            "inservice_healthy": sum(1 for i in members if i["lifecycle"] == "InService" and i["health"] == "Healthy"),
            "members": " ".join(f'{i["id"]}:{i["lifecycle"]}:{i["health"]}' for i in members),
            "targets_healthy": sum(1 for t in targets if t["state"] == "healthy"),
            "targets": " ".join(f'{t["id"]}:{t["state"]}' + (f'({t["reason"]})' if t.get("reason") else "") for t in targets),
            "latest_activity_start": last.get("start"), "latest_activity_status": last.get("status"),
            "latest_activity_description": last.get("description"),
            "alarms": " ".join(f'{a["name"]}={a["state"]}' for a in snap.get("alarms", [])),
            "inventory_nonterminated": snap.get("inventory_count_nonterminated"),
            "errors": ";".join(sorted(snap.get("errors", {})))}


class CsvWriter:
    def __init__(self, path, fields):
        self.stream = path.open("a", encoding="utf-8", newline="")
        self.writer = csv.DictWriter(self.stream, fieldnames=fields, extrasaction="ignore")
        self.writer.writeheader()
        self.lock = threading.Lock()

    def write(self, record):
        with self.lock:
            self.writer.writerow(record)
            self.stream.flush()

    def close(self):
        self.stream.close()


class Writer:
    def __init__(self, path):
        self.stream = path.open("a", encoding="utf-8")
        self.lock = threading.Lock()

    def write(self, record):
        with self.lock:
            self.stream.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
            self.stream.flush()

    def close(self):
        self.stream.close()


def watch(args):
    aws = AwsCli(args.profile, args.region)
    folder = make_folder(args.label)
    meta = {"label": args.label, "started_utc": utc(), "endpoint": args.endpoint, "path": "/api/check", "asg": args.asg,
            "region": args.region, "http_interval_seconds": args.http_interval, "http_timeout_seconds": args.timeout,
            "aws_interval_seconds": args.aws_interval, "metrics_interval_seconds": args.metrics_interval,
            "gap_tolerance_seconds": args.gap_tolerance, "planned_minutes": args.minutes, "commit": git_commit(),
            "observer": "operator workstation, independent from EC2 instances", "python": sys.version.split()[0]}
    (folder / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    writers = {name: Writer(folder / f"{name}.jsonl") for name in ("http", "aws", "metrics", "notes")}
    # CSV continuos legibles (watch_portal / watch_capacity) como anexo de trazabilidad.
    writers["portal_csv"] = CsvWriter(folder / "watch_portal.csv", HTTP_CSV)
    writers["capacity_csv"] = CsvWriter(folder / "watch_capacity.csv", CAPACITY_CSV)
    stop = threading.Event()
    shared = {"tg": None, "lb": None, "ids": []}

    def http_loop():
        seq, start = 0, time.monotonic()
        while not stop.is_set():
            sample = http_sample(args.endpoint, "/api/check", args.timeout, seq)
            writers["http"].write(sample)
            writers["portal_csv"].write(sample)
            seq += 1
            stop.wait(max(0, start + seq * args.http_interval - time.monotonic()))

    def aws_loop():
        n, start = 0, time.monotonic()
        while not stop.is_set():
            # Inventario de ambas regiones cada 60 s; ASG, destinos, actividades y alarmas en cada ciclo.
            snap = aws_snapshot(aws, args.asg, include_inventory=(n % max(1, round(60 / args.aws_interval)) == 0))
            asg = snap.get("asg") or {}
            shared["ids"] = [i["id"] for i in asg.get("instances", [])]
            if asg.get("target_group_arns") and not shared["tg"]:
                shared["tg"] = asg["target_group_arns"][0]
                try:
                    shared["lb"] = load_balancer_arn(aws, shared["tg"])
                except Exception as exc:
                    snap["errors"]["load_balancer"] = str(exc)
            writers["aws"].write(snap)
            writers["capacity_csv"].write(capacity_row(snap))
            n += 1
            stop.wait(max(0, start + n * args.aws_interval - time.monotonic()))

    def metrics_loop():
        stop.wait(5)
        n, start = 0, time.monotonic()
        while not stop.is_set():
            writers["metrics"].write(metrics_snapshot(aws, metric_queries(args.asg, shared["tg"], shared["lb"], shared["ids"])))
            n += 1
            stop.wait(max(0, start + n * args.metrics_interval - time.monotonic()))

    threads = [threading.Thread(target=f, daemon=True) for f in (http_loop, aws_loop, metrics_loop)]
    for t in threads:
        t.start()
    deadline = time.monotonic() + args.minutes * 60
    print(f"Observando -> {folder}\nNota + Enter para marcar con UTC. Escribe FIN + Enter (o Ctrl+C dos veces) para terminar.\n"
          f"Para copiar texto en Git Bash selecciónalo con el mouse: Ctrl+C NO copia. Fin automático en {args.minutes} min.", flush=True)
    user_stop = threading.Event()
    writers["notes"].write({"utc": utc(), "note": "observer_started"})

    def notes_loop():
        while not stop.is_set():
            try:
                line = sys.stdin.readline()
            except Exception:
                return
            if not line:
                return
            if line.strip():
                writers["notes"].write({"utc": utc(), "note": line.strip()})
                print(f"  marcado {utc()}: {line.strip()}", flush=True)
                if line.strip().upper() == "FIN":
                    user_stop.set()
                    return

    threading.Thread(target=notes_loop, daemon=True).start()
    last_interrupt = 0.0
    while time.monotonic() < deadline and not user_stop.is_set():
        try:
            time.sleep(1)
        except KeyboardInterrupt:
            now = time.monotonic()
            if now - last_interrupt < 5:
                break
            last_interrupt = now
            writers["notes"].write({"utc": utc(), "note": "ctrl_c_ignored_once"})
            print("\n  Ctrl+C detectado: la observación SIGUE. Para terminar, Ctrl+C otra vez antes de 5 s o escribe FIN.", flush=True)
    writers["notes"].write({"utc": utc(), "note": "observer_stopping"})
    stop.set()
    for t in threads:
        t.join(timeout=60)
    for w in writers.values():
        w.close()
    summary = summarize_dir(folder)
    print(json.dumps({"folder": str(folder), "http": {k: summary["http"][k] for k in ("samples", "by_status", "transport_errors", "max_gap_seconds", "backends")},
                      "aws_state_changes": len(summary["aws"]["state_changes"]), "activities": len(summary["aws"]["activities"])}, indent=2))


def snapshot(args):
    aws = AwsCli(args.profile, args.region)
    folder = make_folder(args.label)
    snap = aws_snapshot(aws, args.asg)
    tg = ((snap.get("asg") or {}).get("target_group_arns") or [None])[0]
    lb = None
    try:
        lb = load_balancer_arn(aws, tg)
    except Exception as exc:
        snap["errors"]["load_balancer"] = str(exc)
    ids = [i["id"] for i in (snap.get("asg") or {}).get("instances", [])]
    result = {"label": args.label, "commit": git_commit(), "aws": snap,
              "metrics": metrics_snapshot(aws, metric_queries(args.asg, tg, lb, ids)),
              "http": [http_sample(args.endpoint, "/api/check", args.timeout, n) for n in range(args.samples)] if args.endpoint else []}
    (folder / "snapshot.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    asg = snap.get("asg") or {}
    print(json.dumps({"folder": str(folder), "desired": asg.get("desired"), "instances": asg.get("instances"),
                      "targets": snap.get("targets"), "inventory_nonterminated": snap["inventory_count_nonterminated"],
                      "http": [(h.get("status"), h.get("instance_id"), h.get("functional"), h.get("build")) for h in result["http"]],
                      "errors": snap["errors"]}, indent=2, default=str))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("watch", "snapshot"):
        p = sub.add_parser(name)
        p.add_argument("--endpoint", required=(name == "watch"), help="http://<alb>.elb.amazonaws.com")
        p.add_argument("--label", required=True)
        p.add_argument("--asg", default=DEFAULT_ASG)
        p.add_argument("--region", default="us-east-1")
        p.add_argument("--profile", default=os.environ.get("AWS_PROFILE", "nexoandes-u2"))
        p.add_argument("--timeout", type=float, default=4.0)
        if name == "watch":
            # Cadencia alineada con la referencia docente (watch-portal 2 s, watch-capacity 10 s).
            p.add_argument("--http-interval", type=float, default=2.0)
            p.add_argument("--aws-interval", type=float, default=10.0)
            p.add_argument("--metrics-interval", type=float, default=60.0)
            p.add_argument("--gap-tolerance", type=float, default=10.0)
            p.add_argument("--minutes", type=float, default=60.0)
        else:
            p.add_argument("--samples", type=int, default=6)
    p = sub.add_parser("summarize")
    p.add_argument("folder")
    args = parser.parse_args(argv)
    if args.command == "watch":
        watch(args)
    elif args.command == "snapshot":
        snapshot(args)
    else:
        print(json.dumps(summarize_dir(args.folder)["http"], indent=2))


if __name__ == "__main__":
    main()
