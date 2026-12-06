"""Read-only GitHub protection gate for the manual U3 deploy workflow.

Repositorio individual: el único revisor posible es el propio estudiante, que también
lanza el workflow. Exigir prevent_self_review=true bloquearía toda aprobación, por lo
que se exige un revisor requerido y se registra si la auto-revisión está permitida.
La aprobación sigue siendo una decisión manual explícita y queda en el historial
de la ejecución (quién lanzó y quién aprobó).
"""
import json
import os
import urllib.request


def verify(environment):
    reviewers = [r for r in environment.get("protection_rules", []) if r.get("type") == "required_reviewers"]
    if not reviewers or not all(r.get("reviewers") for r in reviewers):
        raise ValueError("Required reviewers must be configured on nexoandes-u3-approved; stop")
    self_review_allowed = not all(r.get("prevent_self_review") is True for r in reviewers)
    return {"required_reviewers": True, "self_review_allowed": self_review_allowed}


if __name__ == "__main__":
    repo = os.environ["GITHUB_REPOSITORY"]
    token = os.environ["GH_TOKEN"]
    request = urllib.request.Request(
        "https://api.github.com/repos/" + repo + "/environments/nexoandes-u3-approved",
        headers={"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"},
    )
    # 403/404 or unreadable rules fail closed. No creation of an unprotected environment.
    with urllib.request.urlopen(request, timeout=20) as response:
        result = verify(json.load(response))
    note = "individual repository: approver may be the actor; approval remains an explicit manual gate" if result["self_review_allowed"] else "self-review prevented"
    print(f"PASS required-reviewer protection exists ({note}); this is not the approval itself")
