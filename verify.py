"""Integration checks. Requires openpyxl, Node.js and .NET 8 SDK or MANIFEST_EXE."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent


class PortfolioTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)

    def run_cli(self, *args, expected=0):
        result = subprocess.run(args, cwd=self.directory, capture_output=True)
        self.assertEqual(result.returncode, expected, result.stderr + result.stdout)
        return result.stdout

    def test_catalog(self):
        catalog = ROOT / "catalog"
        self.run_cli(sys.executable, catalog / "build.py", catalog / "products.csv",
                     catalog / "specs.csv", "result.xlsx")
        workbook = load_workbook(self.directory / "result.xlsx")
        self.addCleanup(workbook.close)
        self.assertEqual(list(workbook["Каталог"].values)[1:], [
            ("001", "Чашка Амур", "Объём", "300 мл"),
            ("001", "Чашка Амур", "Цвет", "Мох"),
            ("002", "Блюдо Ладога", "Диаметр", "24 см")])
        self.assertEqual({(r[0], r[2]) for r in list(workbook["На проверку"].values)[1:]},
                         {("002", "Несколько значений"), ("003", "Нет характеристик"), ("004", "Нет товара")})

    def test_stock(self):
        cli = [sys.executable, ROOT / "stock/stock.py"]
        self.run_cli(*cli, "move", "delivery", "cup", "20")
        for _ in range(2):
            self.run_cli(*cli, "move", "sale", "cup", "-4")
        self.run_cli(*cli, "move", "sale", "cup", "-5", expected=1)
        self.run_cli(*cli, "move", "other", "cup", "-17", expected=1)
        self.assertEqual(self.run_cli(*cli, "balances").strip(), b"cup\t16")

    def test_manifest(self):
        if os.getenv("MANIFEST_EXE"):
            cli = [os.environ["MANIFEST_EXE"]]
        else:
            self.run_cli("dotnet", "build", ROOT / "manifest/manifest.csproj", "-o", "bin")
            cli = ["dotnet", self.directory / "bin/manifest.dll"]
        before, after = (self.directory / name for name in ("before", "after"))
        for folder in (before, after):
            folder.mkdir()
            (folder / "a").write_bytes(b"old")
        self.run_cli(*cli, before, after)
        (after / "a").write_bytes(b"new")
        (after / "b").touch()
        (before / "c").touch()
        self.assertEqual(self.run_cli(*cli, before, after, expected=1).splitlines(),
                         [b"modified\ta", b"added\tb", b"removed\tc"])
        self.run_cli(*cli, before, "missing", expected=2)

    def test_quote(self):
        self.run_cli("node", "-e", """
            const quote = require(process.argv[1]);
            const assert = require('node:assert/strict');
            assert.equal(quote('cup', 29).total, 24650);
            assert.deepEqual(quote('cup', 30), {unit:765, discount:10, total:22950});
            assert.equal(quote('plate', 500).total, 540000);
            for (const n of [0, 501, 2.5, NaN]) assert.equal(quote('cup', n), null);
            assert.equal(quote('unknown', 1), null);
        """, ROOT / "workshop/quote.js")


if __name__ == "__main__":
    unittest.main(verbosity=2)
