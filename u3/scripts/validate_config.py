"""Validador stdlib del subconjunto cerrado del esquema local; nunca consulta AWS.

No sustituye un motor JSON Schema general: soporta exactamente las restricciones
usadas en portal_config.schema.json y comprueba relaciones entre campos.
"""
import argparse
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def validate(config):
    schema = json.loads((ROOT / "portal_config.schema.json").read_text(encoding="utf-8"))
    if type(config) is not dict:
        raise ValueError("La configuración debe ser un objeto")
    if set(config) != set(schema["required"]):
        raise ValueError("Propiedades ausentes o desconocidas; no admitir tokens ni credenciales")
    for key, rules in schema["properties"].items():
        value = config[key]
        if rules["type"] == "integer" and type(value) is not int:
            raise ValueError(key + ": entero requerido, no bool ni fracción")
        if rules["type"] == "string" and type(value) is not str:
            raise ValueError(key + ": texto requerido")
        if "pattern" in rules and not re.fullmatch(rules["pattern"], value):
            raise ValueError(key + ": formato inválido")
        if "enum" in rules and value not in rules["enum"]:
            raise ValueError(key + ": valor no permitido")
        if "minimum" in rules and value < rules["minimum"]:
            raise ValueError(key + ": inferior al mínimo")
        if "maximum" in rules and value > rules["maximum"]:
            raise ValueError(key + ": superior al máximo")
    if config["student"] != f"a{config['x']:03d}":
        raise ValueError("student debe derivarse de X")
    if not config["coord_prefix"].startswith(f"na-u3-{config['course']}-{config['student']}/"):
        raise ValueError("El prefijo común debe corresponder a curso y estudiante")
    arn = config["target_group_arn"].split(":")
    if arn[3:5] != [config["aws_region"], config["account_id"]]:
        raise ValueError("ARN TG, región y cuenta deben coincidir")
    return config


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    args = parser.parse_args()
    validate(json.loads(args.config.read_text(encoding="utf-8")))
    print("PASS configuration schema and cross-field constraints (local only)")
