"""Acciones autenticadas del Portal U3 por el endpoint del ALB, equivalentes a los botones.

El ALB reparte cada solicitud entre instancias; el Portal rechaza (sin ejecutar nada) la orden que
llega a una instancia distinta de `expected_instance`. Este script repite la MISMA orden confirmada
hasta que llega a la instancia elegida, con un máximo de intentos, y registra cada intento (UTC,
HTTP, respuesta) en u3/local/observations/portal-actions.jsonl. Nunca muestra ni registra el token.

Uso (Git Bash):
  py -3 u3/scripts/portal_action.py status
  py -3 u3/scripts/portal_action.py load  --instance i-... [--seconds 300 --cpu 70 --workers 2]
  py -3 u3/scripts/portal_action.py stop  --trial <trial_id>
  py -3 u3/scripts/portal_action.py fault --instance i-...       (exige --grace-confirmed)
  py -3 u3/scripts/portal_action.py close --trial <trial_id>
"""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
ENDPOINT = "http://na-u3-c50-a008-aws-alb-1924410065.us-east-1.elb.amazonaws.com"
LOG = ROOT / "u3/local/observations/portal-actions.jsonl"


def utc():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def token():
    data = json.loads(Path(os.path.expanduser("~/.nexoandes-u3/operator.json")).read_text(encoding="utf-8"))
    value = data.get("token")
    if not isinstance(value, str) or len(value) < 32:
        raise SystemExit("Token local inválido")
    return value


def request(endpoint, path, body=None, secret=None, timeout=10):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    headers = {"Cache-Control": "no-store"}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers.update({"Content-Type": "application/json", "X-Operator-Token": secret})
    req = urllib.request.Request(endpoint.rstrip("/") + path, data=data, headers=headers, method="POST" if body is not None else "GET")
    try:
        with opener.open(req, timeout=timeout) as response:
            return response.status, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read() or b"{}")
        except ValueError:
            return exc.code, {}


def log(record):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")


def is_other_backend(result):
    return "otro backend" in str(result.get("error", ""))


def confirmed(endpoint, path, body, attempts, pause, sender=request):
    secret = token()
    for n in range(1, attempts + 1):
        sent = utc()
        status, result = sender(endpoint, path, body, secret)
        record = {"sent_utc": sent, "received_utc": utc(), "path": path, "attempt": n, "status": status,
                  "body": {k: v for k, v in body.items()}, "response": result}
        log(record)
        print(f"{sent} intento {n}: HTTP {status} -> {json.dumps(result, ensure_ascii=False)[:300]}", flush=True)
        if not (status == 409 and is_other_backend(result)):
            return status, result
        time.sleep(pause)
    return status, result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--endpoint", default=ENDPOINT)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    load = sub.add_parser("load")
    load.add_argument("--instance", required=True)
    load.add_argument("--seconds", type=int, default=300)
    load.add_argument("--cpu", type=int, default=70)
    load.add_argument("--workers", type=int, default=2)
    stop = sub.add_parser("stop")
    stop.add_argument("--trial", required=True)
    fault = sub.add_parser("fault")
    fault.add_argument("--instance", required=True)
    fault.add_argument("--grace-confirmed", action="store_true")
    close = sub.add_parser("close")
    close.add_argument("--trial", required=True)
    for s in (load, fault):
        s.add_argument("--attempts", type=int, default=12)
        s.add_argument("--pause", type=float, default=1.0)
    a = p.parse_args(argv)
    if a.cmd == "status":
        status, result = request(a.endpoint, "/api/status")
        print(json.dumps({"http": status, "instance": result.get("identity", {}).get("instanceId"), "package_version": result.get("package_version"),
                          "build": result.get("build"), "trial": result.get("trial"), "coordination_error": result.get("coordination_error"),
                          "snapshot_error": result.get("snapshot_error")}, indent=2, ensure_ascii=False))
        return
    if a.cmd == "load":
        body = {"expected_instance": a.instance, "preflight_confirmed": True, "seconds": a.seconds, "cpu_percent": a.cpu, "workers": a.workers}
        confirmed(a.endpoint, "/api/load", body, a.attempts, a.pause)
    elif a.cmd == "fault":
        if not a.grace_confirmed:
            raise SystemExit("Confirme con registros del ASG que la instancia superó la gracia desde InService (--grace-confirmed)")
        body = {"expected_instance": a.instance, "confirmation": "FALLA " + a.instance, "preflight_confirmed": True, "grace_confirmed": True}
        confirmed(a.endpoint, "/api/fault", body, a.attempts, a.pause)
    elif a.cmd == "stop":
        confirmed(a.endpoint, "/api/stop", {"trial_id": a.trial}, 1, 0)
    elif a.cmd == "close":
        confirmed(a.endpoint, "/api/close", {"trial_id": a.trial, "confirmation": "CIERRE VERIFICADO"}, 1, 0)


if __name__ == "__main__":
    main()
