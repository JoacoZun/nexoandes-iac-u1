"""Pruebas sintéticas: solo stdlib. Nunca importa ni ejecuta el servicio docente."""
import ast
import base64
import gzip
import json
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from check_local_safety import check
from validate_config import validate


def fixture():
    return json.loads((ROOT / "examples/portal_config.synthetic.json").read_text(encoding="utf-8"))


class ContractTests(unittest.TestCase):
    def test_local_safety(self):
        check()

    def test_schema_and_identity(self):
        self.assertEqual(validate(fixture())["student"], "a008")

    def test_missing_field_rejected(self):
        config = fixture()
        del config["coord_bucket"]
        with self.assertRaises(ValueError):
            validate(config)

    def test_secret_and_unknown_fields_rejected(self):
        for key in ("token", "aws_secret_access_key", "password", "extra"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate({**fixture(), key: "synthetic-not-a-secret"})

    def test_boundaries_and_types(self):
        invalid = {"x": [0, 255, True, 8.5], "instance_limit": [5, 7, True],
                   "replacement_reserve": [0, 4], "max_load_seconds": [4, 301],
                   "max_cpu_percent": [9, 71], "max_workers": [0, 3]}
        for key, values in invalid.items():
            for value in values:
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    validate({**fixture(), key: value})

    def test_identity_and_context_mismatch(self):
        for key, value in (("student", "a009"), ("course", "c99"), ("aws_region", "us-west-2"),
                           ("account_id", "111111111111"), ("coord_prefix", "u2/control")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate({**fixture(), key: value})

    def test_valid_maxima_remain_synthetic(self):
        config = {**fixture(), "max_load_seconds": 300, "max_cpu_percent": 70,
                  "max_workers": 2, "replacement_reserve": 3}
        validate(config)
        self.assertEqual(config["account_id"], "000000000000")

    def test_injection_like_strings_rejected(self):
        for key in ("build", "asg_name", "coord_bucket", "app_version"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate({**fixture(), key: "\"; unexpected shell text"})

    def test_fixture_compatible_with_teacher_pure_validator(self):
        template = (ROOT / "templates/user_data_u3.sh.tpl").read_text(encoding="utf-8")
        source = template.split("<<'PORTAL_PY'\n", 1)[1].split("\nPORTAL_PY", 1)[0]
        parsed = ast.parse(source)  # Sintaxis de TODO el Python embebido, sin ejecutarlo.
        selected = [n for n in parsed.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))
                    and n.name in {"Refused", "integer", "validate_config"}]
        self.assertEqual(len(selected), 3)
        # Solo funciones puras de validación firmadas por el hash del preflight.
        check()
        namespace = {"re": re, "ALLOWED_REGIONS": ("us-east-1", "us-west-2")}
        exec(compile(ast.Module(body=selected, type_ignores=[]), "teacher_pure_validation", "exec"), namespace)
        self.assertEqual(namespace["validate_config"](fixture()), fixture())

    def test_single_interpolation_and_python_gzip(self):
        template = (ROOT / "templates/user_data_u3.sh.tpl").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r"\$\{([^}]+)\}", template), ["portal_config_b64"])
        payload = base64.b64encode(json.dumps(fixture(), separators=(",", ":")).encode()).decode()
        rendered = template.replace("${portal_config_b64}", payload).encode()
        compressed = gzip.compress(rendered, mtime=0)
        self.assertGreater(len(rendered), 16384)
        self.assertLess(len(compressed), 16384)
        self.assertEqual(gzip.decompress(base64.b64decode(base64.b64encode(compressed))), rendered)


if __name__ == "__main__":
    unittest.main()
