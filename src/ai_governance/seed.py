from __future__ import annotations

from datetime import UTC, datetime

from .store import Store

IDENTITIES = [
    ("alice", "Alice Customer", "customer"),
    ("sam", "Sam Support", "support_agent"),
    ("blake", "Blake Billing", "billing_agent"),
    ("ava", "Ava Admin", "admin"),
]

CUSTOMERS = [
    ("CU-1001", "Priya Nair", "priya.nair@example.com", "+91-22-5550-1001", "Mumbai"),
    ("CU-1002", "Jordan Lee", "jordan.lee@example.com", "+1-415-555-1002", "San Francisco"),
    ("CU-1003", "Amira Hassan", "amira.hassan@example.com", "+44-20-5550-1003", "London"),
]

PRODUCTS = [
    ("SKU-WATCH", "Pulse Watch", 149.0),
    ("SKU-BUD", "QuietBuds Pro", 89.0),
    ("SKU-BAG", "Trail Pack", 120.0),
]

ORDERS = [
    ("ORD-5001", "CU-1001", "SKU-WATCH", "delivered", 149.0, "2026-05-01 10:00"),
    ("ORD-5002", "CU-1001", "SKU-BUD", "shipped", 89.0, "2026-05-20 14:30"),
    ("ORD-5003", "CU-1002", "SKU-BAG", "delivered", 120.0, "2026-04-12 09:15"),
    ("ORD-5004", "CU-1003", "SKU-WATCH", "cancelled", 149.0, "2026-03-03 16:45"),
    ("ORD-5005", "CU-1002", "SKU-BUD", "delivered", 89.0, "2026-05-28 11:00"),
]

CATALOG = [
    ("customers", "customer_id", "public", "Stable customer identifier"),
    ("customers", "full_name", "pii", "Legal name"),
    ("customers", "email", "pii", "Contact email"),
    ("customers", "phone", "pii", "Contact phone"),
    ("customers", "city", "public", "Shipping city"),
    ("orders", "order_id", "public", "Order identifier"),
    ("orders", "customer_id", "public", "Customer foreign key"),
    ("orders", "sku", "public", "Product SKU"),
    ("orders", "status", "public", "Order status"),
    ("orders", "total", "internal", "Order total"),
    ("orders", "created_at", "public", "Order creation time"),
]

MODELS = [
    (
        "support-assistant",
        "1.0.0",
        "production",
        "limited",
        "Answer order and billing questions with approved tools.",
        "Not for medical, legal or financial advice. Cannot invent refunds.",
        "Offline eval: 20 scenarios, answer accuracy 1.0, no PII leaks.",
    ),
    (
        "support-assistant",
        "0.9.0-rc",
        "staging",
        "limited",
        "Candidate model under review.",
        "Not approved for production traffic.",
        "Pending human review of refusal behaviour.",
    ),
    (
        "experimental-writer",
        "0.1.0",
        "archived",
        "high",
        "Experimental free-form writer.",
        "High hallucination risk; archived.",
        "Failed safety eval.",
    ),
]


def seed(store: Store, now: datetime | None = None) -> None:
    now = now or datetime.now(UTC)
    store.clear()
    store.executemany(
        "INSERT INTO identities(subject, display_name, role, active) VALUES (?, ?, ?, 1)",
        IDENTITIES,
    )
    store.executemany(
        "INSERT INTO customers(customer_id, full_name, email, phone, city) VALUES (?, ?, ?, ?, ?)",
        CUSTOMERS,
    )
    store.executemany("INSERT INTO products(sku, name, price) VALUES (?, ?, ?)", PRODUCTS)
    store.executemany(
        "INSERT INTO orders(order_id, customer_id, sku, status, total, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        ORDERS,
    )
    store.executemany(
        "INSERT INTO data_catalog(table_name, column_name, classification, description) VALUES (?, ?, ?, ?)",
        CATALOG,
    )
    registered = now.strftime("%Y-%m-%d %H:%M")
    store.executemany(
        "INSERT INTO model_registry("
        "name, version, stage, risk_tier, intended_use, limitations, eval_notes, registered_at"
        ") VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [(*row, registered) for row in MODELS],
    )
