"""Comprueba el resultado REAL de templatefile/base64gzip con console local.

Precondición: init -backend=false para los módulos locales. No se utiliza -plan,
no hay providers ni recursos y no se escribe un plan o payload renderizado.
"""
import argparse
import base64
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

# También funciona con Python portátil/embebido, que puede omitir el directorio del script.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from check_local_safety import ROOT, check
from validate_config import validate


def verify(terraform):
    check()
    env = dict(os.environ, CHECKPOINT_DISABLE="1", TF_INPUT="false", AWS_EC2_METADATA_DISABLED="true")
    # Console sin -plan evalúa solo esta composición pura; no conecta backends remotos.
    result = subprocess.run(
        [str(Path(terraform).resolve()), f"-chdir={ROOT}", "console", "-var-file=examples/offline.tfvars.example", "-no-color"],
        input="jsonencode({config = local.portal_config, bootstrap = module.portal.bootstrap})\n",
        text=True, encoding="utf-8", capture_output=True, check=True, timeout=30, env=env,
    )
    output = json.loads(json.loads(result.stdout.strip()))
    config = validate(output["config"])
    bootstrap = output["bootstrap"]
    compressed = base64.b64decode(bootstrap["user_data_base64gzip"], validate=True)
    assert compressed[:2] == b"\x1f\x8b", "No es gzip directo: posible doble base64"
    rendered = gzip.decompress(compressed)
    template = (ROOT / "templates/user_data_u3.sh.tpl").read_text(encoding="utf-8")
    assert template.count("${portal_config_b64}") == 1
    actual_b64 = rendered.decode("utf-8").split("<<'CONFIG_B64'\n", 1)[1].split("\nCONFIG_B64", 1)[0].strip()
    assert json.loads(base64.b64decode(actual_b64, validate=True)) == config
    expected = template.replace("${portal_config_b64}", actual_b64).encode("utf-8")
    assert rendered == expected, "El renderizado alteró contenido fuera de la única interpolación"
    assert b"${portal_config_b64}" not in rendered
    assert len(rendered) > 16384, "Este artefacto requiere compresión"
    assert 0 < len(compressed) < 16384
    assert len(compressed) == bootstrap["compressed_bytes"]
    assert hashlib.sha256(rendered).hexdigest() == bootstrap["rendered_sha256"]
    report = {"synthetic_only": True, "rendered_bytes": len(rendered), "gzip_bytes": len(compressed),
              "base64_characters": len(bootstrap["user_data_base64gzip"]), "limit_bytes": 16384,
              "gzip_roundtrip": "PASS", "single_interpolation": "PASS", "config_schema": "PASS",
              "bootstrap_executed": False, "cloud_operations": False}
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--terraform", required=True, help="Ruta del CLI instalado, no descargar")
    verify(parser.parse_args().terraform)
