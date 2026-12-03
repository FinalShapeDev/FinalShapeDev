"""Локальный журнал складских движений с защитой от повторного списания."""
import argparse
import sqlite3
import sys


def record(db, reference, sku, quantity):
    db.execute("BEGIN IMMEDIATE")
    previous = db.execute("SELECT sku, quantity FROM movements WHERE ref=?", (reference,)).fetchone()
    if previous == (sku, quantity):
        return "Операция уже учтена"
    if previous:
        raise ValueError("Этот номер операции уже использован с другими данными")
    balance, = db.execute("SELECT COALESCE(SUM(quantity), 0) FROM movements WHERE sku=?", (sku,)).fetchone()
    if quantity == 0 or balance + quantity < 0:
        raise ValueError("Движение должно быть ненулевым, остаток — неотрицательным")
    db.execute("INSERT INTO movements VALUES (?,?,?)", (reference, sku, quantity))
    return "Остаток: " + str(balance + quantity)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="stock.sqlite")
    commands = parser.add_subparsers(dest="command", required=True)
    move = commands.add_parser("move")
    move.add_argument("reference")
    move.add_argument("sku")
    move.add_argument("quantity", type=int)
    commands.add_parser("balances")
    args = parser.parse_args()
    with sqlite3.connect(args.db) as db:
        db.execute("CREATE TABLE IF NOT EXISTS movements(ref TEXT PRIMARY KEY, sku TEXT NOT NULL, quantity INTEGER NOT NULL)")
        db.execute("CREATE INDEX IF NOT EXISTS by_sku ON movements(sku)")
        if args.command == "move":
            result = record(db, args.reference, args.sku, args.quantity)
            db.commit()
            print(result)
        else:
            for sku, balance in db.execute("SELECT sku, SUM(quantity) FROM movements GROUP BY sku ORDER BY sku"):
                print(sku, balance, sep="\t")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, sqlite3.Error, OverflowError) as error:
        sys.exit(str(error))
