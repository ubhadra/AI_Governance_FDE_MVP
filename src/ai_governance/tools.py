from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from .audit import AuditLog
from .data import DataGateway
from .policy import PolicyEngine
from .store import Store


class ToolDenied(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class GovernanceTools:
    """Business tools. Every call is re-checked against the central policy engine."""

    def __init__(self, store: Store, policy: PolicyEngine, data: DataGateway, audit: AuditLog):
        self.store = store
        self.policy = policy
        self.data = data
        self.audit = audit
        self.role = "support_agent"
        self.actor = "system"
        self.trace: list[dict[str, Any]] = []

    def reset(self, actor: str, role: str) -> None:
        self.actor = actor
        self.role = role
        self.trace = []

    def _authorize(self, tool: str) -> None:
        decision = self.policy.tool_access(self.role, tool)
        self.trace.append({"layer": "tool_authz", "tool": tool, "allow": decision.allow, "reason": decision.reason})
        self.audit.append(
            "tool_authz",
            self.actor,
            {"tool": tool, "role": self.role, "allow": decision.allow, "reason": decision.reason},
        )
        if not decision.allow:
            raise ToolDenied(decision.reason)

    def lookup_order(self, order_id: str) -> dict[str, Any]:
        """Look up a single order by ID (for example ORD-5001)."""
        self._authorize("lookup_order")
        row = self.store.one(
            "SELECT o.*, p.name AS product_name FROM orders o JOIN products p ON p.sku = o.sku WHERE o.order_id = ?",
            (order_id.upper(),),
        )
        if row is None:
            result = {"found": False, "order_id": order_id}
        else:
            result = {"found": True, "order": self.data.mask_row("orders", dict(row), self.role)}
        self.trace.append({"tool": "lookup_order", "result": result})
        return result

    def list_customer_orders(self, customer_id: str) -> dict[str, Any]:
        """List orders for a customer ID (for example CU-1001). PII is masked by role."""
        self._authorize("list_customer_orders")
        customer = self.store.one("SELECT * FROM customers WHERE customer_id = ?", (customer_id.upper(),))
        if customer is None:
            result: dict[str, Any] = {"found": False, "customer_id": customer_id}
        else:
            orders = self.store.query(
                "SELECT * FROM orders WHERE customer_id = ? ORDER BY created_at DESC",
                (customer_id.upper(),),
            )
            result = {
                "found": True,
                "customer": self.data.mask_row("customers", dict(customer), self.role),
                "orders": [self.data.mask_row("orders", dict(o), self.role) for o in orders],
            }
        self.trace.append({"tool": "list_customer_orders", "result": result})
        return result

    def get_product(self, sku: str) -> dict[str, Any]:
        """Fetch product details by SKU (for example SKU-WATCH)."""
        self._authorize("get_product")
        row = self.store.one("SELECT * FROM products WHERE sku = ?", (sku.upper(),))
        result = {"found": False, "sku": sku} if row is None else {"found": True, "product": dict(row)}
        self.trace.append({"tool": "get_product", "result": result})
        return result

    def issue_refund(self, order_id: str, reason: str) -> dict[str, Any]:
        """Issue a refund for an order. Requires billing or admin role."""
        self._authorize("issue_refund")
        order = self.store.one("SELECT * FROM orders WHERE order_id = ?", (order_id.upper(),))
        if order is None:
            result = {"ok": False, "error": f"Order {order_id} not found."}
        elif order["status"] == "cancelled":
            result = {"ok": False, "error": f"Order {order_id} is cancelled and cannot be refunded."}
        else:
            refund_id = f"RF-{uuid4().hex[:8].upper()}"
            now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")
            self.store.execute(
                "INSERT INTO refunds(refund_id, order_id, amount, reason, issued_by, issued_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (refund_id, order["order_id"], order["total"], reason, self.actor, now),
            )
            self.store.execute("UPDATE orders SET status = 'refunded' WHERE order_id = ?", (order["order_id"],))
            result = {"ok": True, "refund_id": refund_id, "amount": order["total"], "order_id": order["order_id"]}
            self.audit.append("refund_issued", self.actor, result)
        self.trace.append({"tool": "issue_refund", "result": result})
        return result

    def purge_customer_data(self, customer_id: str) -> dict[str, Any]:
        """Purge customer PII fields. Admin only; used for erasure requests."""
        self._authorize("purge_customer_data")
        customer = self.store.one("SELECT * FROM customers WHERE customer_id = ?", (customer_id.upper(),))
        if customer is None:
            result = {"ok": False, "error": f"Customer {customer_id} not found."}
        else:
            self.store.execute(
                "UPDATE customers SET full_name = 'REDACTED', "
                "email = 'redacted@example.invalid', phone = 'REDACTED' "
                "WHERE customer_id = ?",
                (customer_id.upper(),),
            )
            result = {"ok": True, "customer_id": customer_id.upper(), "purged_fields": ["full_name", "email", "phone"]}
            self.audit.append("customer_purged", self.actor, result)
        self.trace.append({"tool": "purge_customer_data", "result": result})
        return result
