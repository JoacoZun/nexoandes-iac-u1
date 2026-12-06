"""Guards estáticos HCL/YAML específicos de U3; no ejecuta cloud ni workflows."""
from pathlib import Path
import re
import yaml

ROOT = Path(__file__).resolve().parents[2]


def check():
    directory = ROOT / ".github/workflows"
    deploy_text = (directory / "u3-deploy.yml").read_text(encoding="utf-8")
    ci_text = (directory / "u3-ci.yml").read_text(encoding="utf-8")
    deploy = yaml.load(deploy_text, Loader=yaml.BaseLoader)
    ci = yaml.load(ci_text, Loader=yaml.BaseLoader)
    assert set(deploy["on"]) == {"workflow_dispatch"}, "No push/PR deploy"
    assert set(ci["on"]) == {"workflow_call", "push", "pull_request"}
    assert deploy["concurrency"]["cancel-in-progress"] == "false"
    assert deploy["concurrency"]["group"] == "nexoandes-u3-c50-a008-state"
    assert deploy["jobs"]["apply"]["environment"] == "nexoandes-u3-approved"
    assert deploy["jobs"]["apply"]["needs"] == "plan"
    assert deploy["jobs"]["plan"]["needs"] == "protection"
    assert deploy["jobs"]["protection"]["needs"] == "controls"
    assert deploy["jobs"]["controls"]["uses"] == "./.github/workflows/u3-ci.yml"
    assert "check_environment.py" in deploy_text and "U3_EXPECTED_MANIFEST_SHA" in deploy_text
    for workflow in (deploy, ci):
        assert workflow["permissions"] == {"contents": "read"}
        for job in workflow["jobs"].values():
            assert all(v == "read" for v in job.get("permissions", {}).values())
            for step in job.get("steps", []):
                if "uses" in step:
                    assert re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+@[0-9a-f]{40}", step["uses"]), "Pin all external actions"
    assert "secrets." not in ci_text and "id-token" not in deploy_text + ci_text
    assert "deployment.py" not in ci_text and "--allow-network" not in ci_text
    assert "run_offline_linux.sh" in ci_text and "check_aws_safety.py" in ci_text
    assert "fase1" not in deploy_text and "u2/" not in deploy_text
    assert "StartInstanceRefresh" not in deploy_text and "terraform destroy" not in deploy_text
    print("PASS U3 workflow guards: manual protected deploy; pinned actions; read-only GitHub permissions; no credentials in CI")


if __name__ == "__main__":
    check()
