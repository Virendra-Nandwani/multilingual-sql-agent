"""Create and seed a realistic Indian retail SQLite database for testing."""

from __future__ import annotations

import os
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "retail_india.db"

CUSTOMERS = [
    (1, "Aarav Sharma", "Mumbai", "Maharashtra", "Gold", "2024-03-12"),
    (2, "Priya Verma", "Delhi", "Delhi", "Platinum", "2023-11-05"),
    (3, "Rohan Kulkarni", "Pune", "Maharashtra", "Silver", "2024-07-19"),
    (4, "Ananya Iyer", "Bengaluru", "Karnataka", "Platinum", "2023-08-22"),
    (5, "Vikram Patel", "Ahmedabad", "Gujarat", "Gold", "2024-01-15"),
    (6, "Neha Gupta", "Jaipur", "Rajasthan", "Silver", "2024-09-02"),
    (7, "Kabir Nair", "Bengaluru", "Karnataka", "Gold", "2024-05-27"),
    (8, "Simran Kaur", "Delhi", "Delhi", "Silver", "2025-01-10"),
    (9, "Aditya Joshi", "Pune", "Maharashtra", "Platinum", "2023-12-18"),
    (10, "Meera Reddy", "Hyderabad", "Telangana", "Gold", "2024-06-14"),
    (11, "Siddharth Rao", "Hyderabad", "Telangana", "Silver", "2025-02-03"),
    (12, "Pooja Deshmukh", "Mumbai", "Maharashtra", "Platinum", "2023-10-29"),
    (13, "Karan Malhotra", "Delhi", "Delhi", "Gold", "2024-04-08"),
    (14, "Divya Menon", "Bengaluru", "Karnataka", "Silver", "2025-01-25"),
    (15, "Harsh Agarwal", "Jaipur", "Rajasthan", "Gold", "2024-11-11"),
]

PRODUCTS = [
    (1, "Wireless Earbuds Pro", "Electronics", 2499.0, 1400.0),
    (2, "Mechanical Keyboard", "Electronics", 3999.0, 2300.0),
    (3, "Smartwatch Neo", "Electronics", 5499.0, 3200.0),
    (4, "USB-C Fast Charger", "Electronics", 999.0, 450.0),
    (5, "Cotton Kurta Set", "Fashion", 1499.0, 650.0),
    (6, "Running Sneakers", "Fashion", 2999.0, 1500.0),
    (7, "Denim Jacket", "Fashion", 2299.0, 1100.0),
    (8, "Stainless Steel Kettle", "Home & Kitchen", 1299.0, 620.0),
    (9, "Air Fryer 4L", "Home & Kitchen", 4799.0, 2800.0),
    (10, "Non-Stick Cookware Set", "Home & Kitchen", 2199.0, 1150.0),
    (11, "Organic Basmati Rice 5kg", "Grocery", 699.0, 430.0),
    (12, "Cold Pressed Mustard Oil 2L", "Grocery", 449.0, 280.0),
]

PAYMENT_METHODS = ["UPI", "Credit Card", "Debit Card", "Cash on Delivery"]
STATUS_WEIGHTS = [("Completed", 0.80), ("Returned", 0.10), ("Cancelled", 0.10)]


def seed_database(db_path: str | Path = DEFAULT_DB_PATH, seed: int = 42) -> Path:
    """Create and populate retail_india.db deterministically."""
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    rng = random.Random(seed)
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    cur.executescript(
        """
        PRAGMA foreign_keys = ON;

        CREATE TABLE customers (
            customer_id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            city TEXT NOT NULL,
            state TEXT NOT NULL,
            tier TEXT NOT NULL,
            signup_date TEXT NOT NULL
        );

        CREATE TABLE products (
            product_id INTEGER PRIMARY KEY,
            product_name TEXT NOT NULL,
            category TEXT NOT NULL,
            unit_price REAL NOT NULL,
            cost_price REAL NOT NULL
        );

        CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY,
            customer_id INTEGER NOT NULL,
            order_date TEXT NOT NULL,
            status TEXT NOT NULL,
            payment_method TEXT NOT NULL,
            total_amount REAL NOT NULL,
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
        );

        CREATE TABLE order_items (
            order_item_id INTEGER PRIMARY KEY,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            line_total REAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(order_id),
            FOREIGN KEY (product_id) REFERENCES products(product_id)
        );
        """
    )

    cur.executemany(
        "INSERT INTO customers VALUES (?, ?, ?, ?, ?, ?)",
        CUSTOMERS,
    )
    cur.executemany(
        "INSERT INTO products VALUES (?, ?, ?, ?, ?)",
        PRODUCTS,
    )

    # Anchor dates up to 2026-12-15 so relative queries work realistically
    end_date = date(2026, 12, 15)
    start_date = date(2026, 1, 1)
    total_days = (end_date - start_date).days

    order_rows = []
    item_rows = []
    item_id = 1

    statuses = [s for s, _ in STATUS_WEIGHTS]
    weights = [w for _, w in STATUS_WEIGHTS]

    for order_id in range(1, 241):
        customer = rng.choice(CUSTOMERS)
        # Weight Bengaluru/Mumbai/Delhi slightly higher for realistic city distribution
        if rng.random() < 0.35:
            customer = rng.choice([c for c in CUSTOMERS if c[2] in {"Mumbai", "Bengaluru", "Delhi"}])

        offset = rng.randint(0, total_days)
        o_date = (start_date + timedelta(days=offset)).isoformat()
        status = rng.choices(statuses, weights=weights, k=1)[0]
        payment = rng.choice(PAYMENT_METHODS)

        chosen_products = rng.sample(PRODUCTS, k=rng.randint(1, 3))
        order_total = 0.0
        for prod in chosen_products:
            qty = rng.randint(1, 3)
            line_total = round(prod[3] * qty, 2)
            order_total += line_total
            item_rows.append((item_id, order_id, prod[0], qty, line_total))
            item_id += 1

        order_rows.append((order_id, customer[0], o_date, status, payment, round(order_total, 2)))

    cur.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?)", order_rows)
    cur.executemany("INSERT INTO order_items VALUES (?, ?, ?, ?, ?)", item_rows)

    conn.commit()
    conn.close()
    return db_path


if __name__ == "__main__":
    created = seed_database()
    print(f"Seeded database at: {created}")
