import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from envlatch import check, compare
from envlatch.core import InputError


class RequiresTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.optional = ("SMTP_HOST", "SMTP_PORT", "SMTP_FROM")
        self.requires = {"SMTP_HOST": ["SMTP_PORT", "SMTP_FROM"]}
        self.template = self.write("template.env", "SMTP_HOST=sample\nSMTP_PORT=\nSMTP_FROM=\n")

    def write(self, name, text):
        path = self.root / name
        path.write_text(text, encoding="utf-8")
        return path

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "envlatch", *args],
            cwd=self.root,
            capture_output=True,
            encoding="utf-8",
            check=False,
        )

    def test_required_keys_follow_winning_values_and_source_locations(self):
        base = self.write("base.env", "SMTP_HOST=sample-private-host\nSMTP_PORT=587\n")
        overlay = self.write("overlay.env", "# comment\nSMTP_PORT='  '\n")
        report = check(
            self.template, [base, overlay], optional_keys=self.optional, requires=self.requires
        )
        self.assertEqual(report.checked_keys, 2)
        self.assertEqual(
            [(issue.key, issue.code, issue.path, issue.line) for issue in report.issues],
            [
                ("SMTP_FROM", "missing_key", str(overlay), None),
                ("SMTP_PORT", "empty_value", str(overlay), 2),
            ],
        )
        for issue in report.issues:
            self.assertIn("'SMTP_HOST' is set", issue.message)
        self.assertNotIn("sample-private-host", repr(report))

        blank = self.write("blank.env", "SMTP_HOST='   '\n")
        report = check(
            self.template, [base, blank], optional_keys=self.optional, requires=self.requires
        )
        self.assertTrue(report.valid)
        self.assertEqual(report.checked_keys, 0)

        empty = self.write("empty.env", "")
        report = check(self.template, empty, optional_keys=self.optional, requires=self.requires)
        self.assertTrue(report.valid)
        self.assertEqual(report.checked_keys, 0)

    def test_multiple_triggers_and_always_required_keys_do_not_duplicate_errors(self):
        base = self.write("base.env", "SMTP_HOST=false\nSMTP_FROM=0\n")
        requires = {"SMTP_HOST": ["SMTP_PORT", "SMTP_PORT"], "SMTP_FROM": ("SMTP_PORT",)}
        for optional, message in (
            (self.optional, "Required key 'SMTP_PORT' is missing because 'SMTP_FROM' is set."),
            (("SMTP_HOST", "SMTP_FROM"), "Required key 'SMTP_PORT' is missing."),
        ):
            with self.subTest(optional=optional):
                report = check(self.template, base, optional_keys=optional, requires=requires)
                self.assertEqual(report.checked_keys, 1)
                self.assertEqual([issue.message for issue in report.issues], [message])

    def test_unknown_names_are_checked_even_for_inactive_rules(self):
        base = self.write("base.env", "SMTP_HOST_TYPO=sample\n")
        report = check(
            self.template,
            base,
            optional_keys=self.optional,
            allow_extra=["SMTP_HOST_TYPO"],
            requires={
                "SMTP_HOST_TYPO": ["SMTP_PORT"],
                "SMTP_HOST": ["SMTP_PORT_TYPO", "SMTP_HOST_TYPO"],
            },
        )
        self.assertEqual(
            [(issue.key, issue.code, issue.path) for issue in report.issues],
            [
                ("SMTP_HOST_TYPO", "unknown_requires_key", str(self.template)),
                ("SMTP_PORT_TYPO", "unknown_requires_key", str(self.template)),
            ],
        )

    def test_bad_api_rules_are_rejected_without_echoing_input(self):
        base = self.write("base.env", "")
        for rules in (
            [],
            {"private-invalid-name": ["SMTP_PORT"]},
            {"SMTP_HOST": "private-invalid-name"},
            {"SMTP_HOST": {}},
            {"SMTP_HOST": []},
            {"SMTP_HOST": ["private-invalid-name"]},
        ):
            with self.subTest(rules=rules):
                with self.assertRaises(InputError) as error:
                    check(self.template, base, requires=rules)
                self.assertNotIn("private-invalid-name", str(error.exception))

    def test_compare_checks_independent_environments(self):
        local = self.write("local.env", "SMTP_HOST=\n")
        prod = self.write("prod.env", "SMTP_HOST=sample-private-host\n")
        report = compare(
            self.template,
            {"local": local, "prod": [local, prod]},
            optional_keys=self.optional,
            requires={"SMTP_HOST": ["SMTP_PORT"]},
        )
        self.assertEqual(
            [
                (issue.environment, issue.key)
                for issue in report.issues
                if issue.severity == "error"
            ],
            [("prod", "SMTP_PORT")],
        )
        self.assertNotIn("sample-private-host", repr(report))

    def test_both_cli_commands_read_rules_from_config(self):
        self.write("local.env", "")
        self.write("prod.env", "SMTP_HOST=sample-private-host\nSMTP_FROM=\n")
        shared = {
            "template": self.template.name,
            "optional": self.optional,
            "requires": self.requires,
            "format": "json",
        }
        cases = (
            ((), {"env": ["prod.env"]}),
            (("compare",), {"environments": {"local": ["local.env"], "prod": ["prod.env"]}}),
        )
        for command, files in cases:
            with self.subTest(command=command):
                self.write("settings.json", json.dumps({**shared, **files}))
                result = self.cli(*command, "--config", "settings.json")
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertNotIn("sample-private-host", result.stdout + result.stderr)
                report = json.loads(result.stdout)
                self.assertEqual(report["schema_version"], 1)
                errors = [issue for issue in report["issues"] if issue["severity"] == "error"]
                self.assertEqual(
                    [(issue["key"], issue["code"]) for issue in errors],
                    [("SMTP_FROM", "empty_value"), ("SMTP_PORT", "missing_key")],
                )
                if command:
                    self.assertTrue(all(issue["environment"] == "prod" for issue in errors))
                else:
                    self.assertEqual(report["checked_keys"], 2)

                for rules in (None, {"SMTP_HOST": ["private-invalid-name"]}):
                    self.write("settings.json", json.dumps({**shared, **files, "requires": rules}))
                    result = self.cli(*command, "--config", "settings.json")
                    self.assertEqual(result.returncode, 2)
                    self.assertNotIn("private-invalid-name", result.stdout + result.stderr)
