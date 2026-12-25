"""Preflight específico de esta base pura. No ejecuta Terraform ni bootstrap.

No es un parser HCL ni un aislamiento de red. Al introducir infraestructura real
debe reemplazarse por revisión/guard de providers y mocks, sin debilitar U2.
"""
from pathlib import Path
import hashlib
import re

ROOT = Path(__file__).resolve().parents[1]
HASHES = {
    "README_U3.md": "b4fef50214f218c2c6acd728e1d1bbc2afd2f624ccac23b66ab9074c8404dd6e",
    "user_data_u3.sh.tpl": "afff06ef9956693922e8b3ea052be8a99bb3b6cdc8dbcde83f90b1259bf4b1e6",
    "README_ET.md": "df37803138e8c3ecc1d6f42600b00ba66ae7bfb789ea0c595c403508eebcb802",
    "user_data_et.sh.tpl": "b3582fa67759a7b1d5a751e62f562d39d402a3bc8790bffe69b8cb9938574e84",
}


def check():
    for name, digest in HASHES.items():
        assert hashlib.sha256((ROOT / "templates" / name).read_bytes()).hexdigest() == digest, name
    # AWS se audita separadamente con parser HCL y mocks obligatorios.
    for path in list(ROOT.glob("*.tf")) + list((ROOT / "modules/portal").glob("*.tf")):
        assert ".terraform" not in path.parts, "No leer módulos externos inicializados"
        text = path.read_text(encoding="utf-8")
        assert not re.search(r'(?m)^\s*(resource|data|provider|backend|import|provisioner|required_providers)\b', text), path
        for source in re.findall(r'(?m)^\s*source\s*=\s*"([^"]+)"', text):
            assert source.startswith(("./", "../")), path
            (path.parent / source).resolve().relative_to(ROOT)
    tests = list((ROOT / "tests").glob("*.tftest.hcl"))
    assert tests, "Faltan tests"
    commands = []
    for path in tests:
        text = path.read_text(encoding="utf-8")
        runs = re.findall(r'(?m)^run\s+"', text)
        cmds = re.findall(r'(?m)^\s*command\s*=\s*(\w+)', text)
        assert len(runs) == len(cmds) and set(cmds) == {"plan"}, path
        assert not re.search(r'(?m)^\s*(provider|mock_provider|override_provider)\b', text), path
        commands.extend(cmds)
    print(f"PASS local safety: {len(commands)} expression-only test runs; no cloud blocks; teacher SHA-256 OK")


if __name__ == "__main__":
    check()
