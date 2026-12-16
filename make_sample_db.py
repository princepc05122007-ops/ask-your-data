"""Generate a realistic e-commerce SQLite database for demoing Ask Your Data.

Usage:  python scripts/make_sample_db.py  [--out data/shop.db] [--seed 42]
"""
from __future__ import annotations

import argparse
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

CITIES = [
    ("Mumbai", "Maharashtra"), ("Delhi", "Delhi"), ("Bengaluru", "Karnataka"),
    ("Hyderabad", "Telangana"), ("Chennai", "Tamil Nadu"), ("Kolkata", "West Bengal"),
    ("Pune", "Maharashtra"), ("Ahmedabad", "Gujarat"), ("Jaipur", "Rajasthan"),
    ("Lucknow", "Uttar Pradesh"),
]
CATEGORIES = {
    "Electronics": [("Wireless Earbuds", 2499), ("Smartwatch", 5999), ("Power Bank", 1299), ("Bluetooth Speaker", 1999)],
    "Fashion": [("Running Shoes", 2999), ("Denim Jacket", 2199), ("Cotton T-Shirt", 599), ("Backpack", 1499)],
    "Home": [("Air Fryer", 4499), ("Desk Lamp", 899), ("Bedsheet Set", 1799), ("Water Bottle", 399)],
    "Beauty": [("Face Serum", 999), ("Sunscreen SPF50", 549), ("Hair Dryer", 1599)],
    "Books": [("Python Cookbook", 799), ("Data Science Handbook", 1099), ("Atomic Habits", 499)],
}
FIRST = ["Aarav", "Vivaan", "Aditya", "Ananya", "Diya", "Isha", "Kabir", "Meera", "Rohan", "Saanvi",
         "Arjun", "Priya", "Neha", "Rahul", "Sneha", "Vikram", "Tara", "Yash", "Zoya", "Karan"]
LAST = ["Sharma", "Verma", "Iyer", "Reddy", "Gupta", "Nair", "Singh", "Das", "Patel", "Mehta"]
STATUSES = ["delivered"] * 80 + ["returned"] * 12 + ["cancelled"] * 8

SCHEMA = """
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    email       TEXT NOT NULL,
    city        TEXT NOT NULL,
    state       TEXT NOT NULL,
    signup_date DATE NOT NULL
);
CREATE TABLE products (
    product_id INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    category   TEXT NOT NULL,
    unit_price REAL NOT NULL
);
CREATE TABLE orders (
    order_id    INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    order_date  DATE NOT NULL,
    status      TEXT NOT NULL CHECK (status IN ('delivered','returned','cancelled'))
);
CREATE TABLE order_items (
    item_id    INTEGER PRIMARY KEY,
    order_id   INTEGER NOT NULL REFERENCES orders(order_id),
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    quantity   INTEGER NOT NULL,
    unit_price REAL NOT NULL
);
"""


def build(out: Path, seed: int = 42, n_customers: int = 300, n_orders: int = 3000) -> None:
    rng = random.Random(seed)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()
    con = sqlite3.connect(out)
    con.executescript(SCHEMA)

    today = date.today()
    customers = []
    for cid in range(1, n_customers + 1):
        city, state = rng.choice(CITIES)
        name = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
        signup = today - timedelta(days=rng.randint(30, 900))
        customers.append((cid, name, f"user{cid}@example.com", city, state, signup.isoformat()))
    con.executemany("INSERT INTO customers VALUES (?,?,?,?,?,?)", customers)

    products = []
    pid = 1
    for cat, items in CATEGORIES.items():
        for pname, price in items:
            products.append((pid, pname, cat, float(price)))
            pid += 1
    con.executemany("INSERT INTO products VALUES (?,?,?,?)", products)

    item_id = 1
    for oid in range(1, n_orders + 1):
        cid = rng.randint(1, n_customers)
        odate = today - timedelta(days=rng.randint(0, 540))
        con.execute("INSERT INTO orders VALUES (?,?,?,?)", (oid, cid, odate.isoformat(), rng.choice(STATUSES)))
        for _ in range(rng.randint(1, 4)):
            p = rng.choice(products)
            con.execute("INSERT INTO order_items VALUES (?,?,?,?,?)", (item_id, oid, p[0], rng.randint(1, 3), p[3]))
            item_id += 1
    con.commit()
    con.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/shop.db", type=Path)
    ap.add_argument("--seed", default=42, type=int)
    args = ap.parse_args()
    build(args.out, args.seed)
    print(f"Created {args.out}")
