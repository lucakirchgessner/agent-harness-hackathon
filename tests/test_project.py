"""Tests for project files: create from a data folder, show, edit, recognise a copied folder.

Run:  .venv/bin/python -m unittest tests.test_project -v

No model, no OpenCode, no network. Every class works in its own temporary usecases/, runs/
and knowledge/ folder (HARNESS_USECASES_DIR, HARNESS_RUNS_DIR, HARNESS_KNOWLEDGE_DIR).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class Project(unittest.TestCase):
    """Base: an isolated workspace and a helper to call the CLI."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.base = Path(cls.tmp.name).resolve()
        cls.usecases, cls.runs = cls.base / "usecases", cls.base / "runs"
        cls.usecases.mkdir()
        cls.env = {**os.environ, "HARNESS_USECASES_DIR": str(cls.usecases), "HARNESS_RUNS_DIR": str(cls.runs),
                   "HARNESS_KNOWLEDGE_DIR": str(cls.base / "knowledge")}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def h(self, *args):
        p = subprocess.run([sys.executable, str(ROOT / "harness.py"), *args], capture_output=True, text=True,
                           env=self.env, cwd=ROOT)
        return p.returncode, p.stdout + p.stderr

    def ok(self, *args) -> str:
        code, out = self.h(*args)
        self.assertEqual(code, 0, out)
        return out

    def show(self, project_id: str) -> dict:
        return json.loads(self.ok("project", "show", project_id, "--json"))

    def run_dir(self) -> Path:
        return self.runs / (self.runs / ".current").read_text().strip()

    def small_folder(self, name: str) -> Path:
        folder = self.base / name
        folder.mkdir()
        (folder / "customers.csv").write_text("customer_id,name,city\nC1,Alpha GmbH,Ulm\nC2,Beta AG,Bonn\n")
        (folder / "orders.csv").write_text("order_id,customer_id,amount\nO1,C1,100\nO2,C2,250\nO3,C9,75\n")
        return folder


class InitFromDataFolder(Project):
    def test_task_table_relations_and_conflicts_are_detected(self):
        out = self.ok("project", "init", "--data", "data/UC1_sales_kpis", "--name", "sales_test")
        self.assertIn("3 from table uc1_tasks", out)
        self.assertIn("uc1_deliveries_invoices.order_id -> uc1_orders.order_id", out)
        self.assertIn("uc1_orders.dealer_id -> uc1_dealers.dealer_id", out)
        self.assertIn("uc1_kpi_glossary by term", out)

        config = self.show("sales_test")
        self.assertEqual(config["tasks_table"], "uc1_tasks")
        self.assertEqual(list(config["tasks"]), ["T1-1", "T1-2", "T1-3"])
        self.assertEqual(config["rules"], {"always": [], "never": []})
        self.assertEqual(config["decision_points"], [])
        self.assertTrue((self.usecases / "sales_test.yaml").read_text().startswith("# Project file"))

        out = self.ok("mission", "draft", "sales_test")
        for expected in ("- T1-1:", "- T1-3:", "orphan", "sales_test.market.definition"):
            self.assertIn(expected, out)

        listed = json.loads(self.ok("project", "list", "--json"))
        self.assertIn(("sales_test", 3, 0), [(p["id"], p["tasks"], p["decision_points"]) for p in listed])

    def test_refusals(self):
        self.ok("project", "init", "--data", "data/UC2_service_reports", "--name", "reports_test")
        code, out = self.h("project", "init", "--data", "data/UC2_service_reports", "--name", "reports_test")
        self.assertEqual(code, 2)
        self.assertIn("already exists", out)
        code, out = self.h("project", "init", "--data", "data/UC2_service_reports", "--name", "another_name")
        self.assertEqual(code, 2)
        self.assertIn("already points at this folder", out)
        empty = self.base / "empty"
        empty.mkdir()
        code, out = self.h("project", "init", "--data", str(empty))
        self.assertEqual(code, 2)
        self.assertIn("No CSV files", out)
        self.assertEqual(self.h("project", "init", "--data", str(self.base / "missing"))[0], 2)
        self.ok("project", "init", "--data", "data/UC2_service_reports", "--name", "reports_test", "--force")


class FolderWithoutTaskTable(Project):
    def test_project_is_used_for_free_requests(self):
        folder = self.small_folder("Shop Data")
        out = self.ok("project", "init", "--data", str(folder))
        self.assertIn("project id: shop_data", out)
        self.assertIn("tasks       : none found", out)
        self.assertIn("orders.customer_id -> customers.customer_id", out)

        out = self.ok("mission", "draft", "--data", str(folder), "--prompt", "How many orders are there?")
        self.assertNotIn("generic profiling only", out)
        self.assertIn("orphan", out, "the relation written by project init is checked")
        snapshot = (self.run_dir() / "usecase.yaml").read_text()
        self.assertIn("matched_by: path", snapshot)
        self.assertNotIn("generic: true", snapshot)
        self.assertEqual(json.loads((self.run_dir() / "mission.json").read_text())["usecase"], "shop_data")


class EditProjectFile(Project):
    def test_set_goal_rules_and_decision_points(self):
        folder = self.small_folder("shop")
        self.ok("project", "init", "--data", str(folder))

        self.assertIn("ok: goal set", self.ok("project", "set", "shop", "--field", "goal", "--text", "Answer questions about shop orders."))
        self.ok("project", "set", "shop", "--field", "rules.always", "--text", "State the currency of every amount.\\n- Name the table used.")
        self.ok("project", "set", "shop", "--field", "rules.never", "--text", "Name a customer in an answer.")
        config = self.show("shop")
        self.assertEqual(config["goal"], "Answer questions about shop orders.")
        self.assertEqual(config["rules"]["always"], ["State the currency of every amount.", "Name the table used."])
        self.assertEqual(config["rules"]["never"], ["Name a customer in an answer."])

        point = {"key": "shop.amount.currency", "question": "Which currency are the amounts in?", "options": ["EUR", "USD"]}
        self.assertIn("added (ask the human)", self.ok("project", "set", "shop", "--decision-point", json.dumps(point)))
        self.assertEqual(self.show("shop")["decision_points"], [{**point, "blocking": True}])
        out = self.ok("mission", "draft", "--data", str(folder), "--prompt", "What is the total amount?")
        line = next(l for l in out.splitlines() if l.startswith("- [shop.amount.currency]"))
        self.assertIn("OPEN", line)

        assumed = {**point, "blocking": False, "default": "EUR"}
        self.assertIn("replaced (assume the default)", self.ok("project", "set", "shop", "--decision-point", json.dumps(assumed)))
        out = self.ok("mission", "draft", "--data", str(folder), "--prompt", "What is the total amount?")
        line = next(l for l in out.splitlines() if l.startswith("- [shop.amount.currency]"))
        self.assertIn("ASSUMPTION", line)

        self.assertIn("removed", self.ok("project", "set", "shop", "--remove-decision-point", "shop.amount.currency"))
        self.assertEqual(self.show("shop")["decision_points"], [])
        self.assertEqual(self.h("project", "set", "shop", "--remove-decision-point", "shop.amount.currency")[0], 2)

        self.ok("project", "set", "shop", "--field", "rules.always", "--text", "")
        self.assertEqual(self.show("shop")["rules"]["always"], [])
        self.assertIn("Rules:", self.ok("project", "show", "shop"))

    def test_invalid_changes_are_refused_and_the_file_stays_intact(self):
        folder = self.small_folder("store")
        self.ok("project", "init", "--data", str(folder))
        before = (self.usecases / "store.yaml").read_text()
        bad = [
            ["--decision-point", json.dumps({"key": "Not A Key", "question": "?"})],
            ["--decision-point", json.dumps({"key": "other.amount.currency", "question": "Which currency?"})],
            ["--decision-point", json.dumps({"key": "store.amount.currency", "question": "Which currency?", "blocking": False})],
            ["--decision-point", json.dumps({"key": "store.amount.currency"})],
            ["--decision-point", "{not json"],
            ["--field", "goal", "--text", ""],
            ["--field", "no_such_field", "--text", "x"],
            ["--field", "risk.forbidden_phrases", "--text", "(unclosed"],
            [],
        ]
        for args in bad:
            code, out = self.h("project", "set", "store", *args)
            self.assertEqual(code, 2, f"{args}: {out}")
            self.assertIn("ERROR", out)
        self.assertEqual((self.usecases / "store.yaml").read_text(), before)
        self.assertEqual(self.h("project", "show", "no_such_project")[0], 2)


class CopiedDataFolder(Project):
    def test_a_copy_of_a_projects_data_gets_that_project(self):
        for path in (ROOT / "usecases").glob("*.yaml"):
            shutil.copy(path, self.usecases / path.name)
        copy = self.base / "somewhere" / "my_reports"
        shutil.copytree(ROOT / "data" / "UC2_service_reports", copy)

        self.ok("mission", "draft", "--data", str(copy), "--prompt", "How many reports are there?")
        snapshot = (self.run_dir() / "usecase.yaml").read_text()
        self.assertIn("matched_by: file names", snapshot)
        self.assertIn(f"data_dir: {copy}", snapshot)
        self.assertEqual(json.loads((self.run_dir() / "mission.json").read_text())["usecase"], "uc2")

        self.ok("mission", "draft", "--data", "data/UC2_service_reports", "--prompt", "How many reports are there?")
        self.assertIn("matched_by: path", (self.run_dir() / "usecase.yaml").read_text())

        (copy / "extra.csv").write_text("a,b\n1,2\n")           # no longer the same set of files
        out = self.ok("mission", "draft", "--data", str(copy), "--prompt", "How many reports are there?")
        self.assertIn("generic profiling only", out)


if __name__ == "__main__":
    unittest.main()
