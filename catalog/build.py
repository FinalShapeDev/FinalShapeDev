"""Сверка двух CSV и выпуск книги для проверки менеджером."""
import argparse
import csv
import sqlite3
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill


def read_table(path, fields):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter=";")
        if reader.fieldnames != fields:
            raise ValueError(f"{path}: ожидаются колонки {fields}")
        for line, row in enumerate(reader, 2):
            if None in row or not all((value or "").strip() for value in row.values()):
                raise ValueError(f"{path}, строка {line}: проверьте число и значения полей")
            yield tuple(row[field].strip() for field in fields)


def write_sheet(book, title, headers, rows):
    sheet = book.create_sheet(title)
    sheet.append(headers)
    for row in rows:
        sheet.append(row)
        for cell in sheet[sheet.max_row]:
            cell.data_type = "s"
    for cell in sheet[1]:
        cell.font = Font(color="FFFFFF", bold=True)
        cell.fill = PatternFill("solid", fgColor="185747")
        sheet.column_dimensions[cell.column_letter].width = 30
    sheet.freeze_panes = "B2"
    sheet.auto_filter.ref = sheet.dimensions


def build(products, specs, output):
    with sqlite3.connect(":memory:") as db:
        db.executescript("""
            CREATE TABLE products(sku TEXT PRIMARY KEY, name TEXT);
            CREATE TABLE specs(sku TEXT, attribute TEXT, value TEXT);
            CREATE INDEX spec_key ON specs(sku, attribute);
        """)
        db.executemany("INSERT INTO products VALUES (?,?)",
                       read_table(products, ["Артикул", "Название"]))
        db.executemany("INSERT INTO specs VALUES (?,?,?)",
                       read_table(specs, ["Артикул", "Параметр", "Значение"]))
        db.executescript("""
            CREATE VIEW grouped AS
            SELECT sku, attribute, MIN(value) AS value, COUNT(DISTINCT value) AS variants
            FROM specs GROUP BY sku, attribute;
        """)
        book = Workbook()
        book.remove(book.active)
        write_sheet(book, "Каталог", ["Артикул", "Товар", "Параметр", "Значение"], db.execute("""
            SELECT p.sku, p.name, g.attribute, g.value FROM products p
            JOIN grouped g USING(sku) WHERE variants = 1 ORDER BY p.sku, g.attribute
        """))
        write_sheet(book, "На проверку", ["Артикул", "Параметр", "Причина"], db.execute("""
            SELECT sku, attribute, 'Нет товара' FROM grouped WHERE sku NOT IN (SELECT sku FROM products)
            UNION ALL SELECT sku, attribute, 'Несколько значений' FROM grouped WHERE variants > 1
            UNION ALL SELECT sku, '', 'Нет характеристик' FROM products WHERE sku NOT IN (SELECT sku FROM specs)
            ORDER BY 1, 2
        """))
        book.save(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("products", "specs", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    build(args.products, args.specs, args.output)
