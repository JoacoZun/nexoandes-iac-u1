"""Mutaciones temporales para comprobar rechazo seguro, nunca ejecutan Terraform."""
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from check_aws_safety import audit
from check_workflows import check


class GuardTests(unittest.TestCase):
    def test_current_aws_and_workflows(self):
        audit("u3/aws")
        check()

    def test_no_provider_credentials_iam_or_apply_tests(self):
        mutations = [
            ("aws/tests/root.tftest.hcl", 'mock_provider "aws"', 'provider "aws"'),
            ("aws/tests/root.tftest.hcl", 'command = plan', 'command = apply'),
            ("aws/modules/infrastructure/coordination.tf", 'resource "aws_s3_bucket_policy"', 'resource "aws_s3_object"'),
            ("aws/modules/infrastructure/coordination.tf", 'resource "aws_s3_bucket_policy"', 'resource "aws_s3_bucket"'),
            ("aws/modules/infrastructure/compute.tf", 'ignore_changes = [desired_capacity]', 'ignore_changes = all'),
        ]
        for file, old, new in mutations:
            with self.subTest(file=file, replacement=new), tempfile.TemporaryDirectory() as temp:
                base = Path(temp) / "u3"
                shutil.copytree(ROOT, base, ignore=shutil.ignore_patterns(".terraform", "local", "__pycache__"))
                path = base / file
                content = path.read_text(encoding="utf-8")
                # terraform fmt aligns '=', preserve a robust replacement for test commands.
                if old == 'command = plan':
                    import re
                    changed, count = re.subn(r'command\s*=\s*plan', 'command = apply', content, count=1)
                    self.assertEqual(count, 1)
                else:
                    self.assertIn(old, content)
                    changed = content.replace(old, new, 1)
                path.write_text(changed, encoding="utf-8")
                with self.assertRaises((ValueError, KeyError, TypeError)):
                    audit("u3/aws", base=base)


if __name__ == "__main__":
    unittest.main()
