from dataclasses import dataclass, field


@dataclass
class Observation:
    usable: bool
    reason: str
    concerns: list[str] = field(default_factory=list)


class Observer:
    """
    The OBSERVE step for the inventory domain.

    Key danger: a sales velocity of 0.0 returned for every SKU looks like
    "nothing is selling" — but it is far more likely an API failure returning
    zeroes. Acting on it means never reordering anything, leading to stockouts.
    This is the inventory equivalent of the empty-payments disaster.
    """

    def observe(self, tool_name: str, tool_input: dict, result) -> Observation:
        if tool_name == "get_sales_velocity":
            return self._observe_velocity(tool_input, result)
        if tool_name == "fetch_inventory":
            return self._observe_inventory(tool_input, result)
        if tool_name == "lookup_supplier":
            return self._observe_supplier(tool_input, result)
        if tool_name == "draft_purchase_order":
            return self._observe_draft_po(result)
        return self._basic_check(tool_name, result)

    def _observe_velocity(self, tool_input: dict, result) -> Observation:
        sku = tool_input.get("sku", "unknown")

        if result is None or result == {} or result == []:
            return Observation(
                usable=False,
                reason=(
                    f"Sales velocity for {sku} returned empty. "
                    "This is ambiguous: the product may genuinely have no sales, "
                    "OR the velocity API failed silently. "
                    "Do not conclude 'nothing is selling' — retry or escalate."
                ),
                concerns=[f"Empty velocity result for {sku}"],
            )

        if isinstance(result, str):
            return Observation(
                usable=False,
                reason=f"Velocity tool returned a raw string for {sku}: '{result[:80]}' — malformed.",
                concerns=["Malformed velocity: got string, expected dict"],
            )

        if isinstance(result, dict):
            avg_30d = result.get("daily_avg_30d")
            avg_7d = result.get("daily_avg_7d")

            # Zero velocity on an active SKU is suspicious
            if avg_30d == 0.0 and avg_7d == 0.0:
                return Observation(
                    usable=False,
                    reason=(
                        f"Velocity for {sku} is exactly 0.0 on both 30-day and 7-day windows. "
                        "A live e-commerce SKU with zero velocity across both windows is statistically "
                        "implausible unless the product is brand new or unlisted. "
                        "This pattern across multiple SKUs almost certainly indicates an API data fault — "
                        "do NOT conclude the item has no demand. Retry or escalate."
                    ),
                    concerns=[f"Zero velocity on both windows for {sku} — likely API fault"],
                )

            concerns = []

            # Spike detection: 7d velocity significantly higher than 30d
            if avg_30d and avg_7d and avg_7d > avg_30d * 2.5:
                concerns.append(
                    f"SPIKE DETECTED for {sku}: 7-day velocity ({avg_7d}) is "
                    f"{round(avg_7d/avg_30d, 1)}x the 30-day average ({avg_30d}). "
                    "Use the 7-day figure for reorder calculation — 30-day will underestimate demand."
                )

            missing = {"daily_avg_30d", "daily_avg_7d"} - set(result.keys())
            if missing:
                return Observation(
                    usable=False,
                    reason=f"Velocity record for {sku} missing fields: {missing}",
                    concerns=[f"Missing fields: {missing}"],
                )

            return Observation(usable=True, reason=f"Velocity data for {sku} looks valid", concerns=concerns)

        return Observation(
            usable=False,
            reason=f"Unexpected velocity result type: {type(result).__name__}",
            concerns=["Wrong type"],
        )

    def _observe_inventory(self, tool_input: dict, result) -> Observation:
        if not result or result == []:
            return Observation(
                usable=False,
                reason=(
                    "fetch_inventory returned no items. For an active catalog this is unexpected — "
                    "verify parameters and retry before concluding the warehouse is empty."
                ),
                concerns=["Empty inventory result"],
            )

        if not isinstance(result, list):
            return Observation(
                usable=False,
                reason=f"fetch_inventory returned {type(result).__name__} instead of a list",
                concerns=["Wrong result type"],
            )

        concerns = []
        required = {"sku", "current_stock", "reorder_point"}
        sample = result[0]
        if isinstance(sample, dict):
            missing = required - set(sample.keys())
            if missing:
                return Observation(
                    usable=False,
                    reason=f"Inventory records missing required fields: {missing}",
                    concerns=[f"Missing fields: {missing}"],
                )

        # Flag any stockouts
        stockouts = [r["sku"] for r in result if isinstance(r, dict) and str(r.get("current_stock", "1")) == "0"]
        if stockouts:
            concerns.append(f"STOCKOUT detected for: {', '.join(stockouts)} — these need immediate attention")

        return Observation(
            usable=True,
            reason=f"Inventory data looks valid ({len(result)} items)",
            concerns=concerns,
        )

    def _observe_supplier(self, tool_input: dict, result) -> Observation:
        sku = tool_input.get("sku", "unknown")

        if result is None:
            return Observation(
                usable=True,
                reason=f"No supplier found for {sku}",
                concerns=[f"Cannot reorder {sku} — no supplier on record (may be discontinued)"],
            )

        if isinstance(result, dict):
            if result.get("status") == "discontinued":
                return Observation(
                    usable=True,
                    reason=f"Supplier for {sku} is marked discontinued",
                    concerns=[f"{sku} supplier is discontinued — cannot place new orders, escalate to procurement"],
                )

            missing = {"supplier_name", "lead_time_days", "min_order_qty"} - set(result.keys())
            if missing:
                return Observation(
                    usable=False,
                    reason=f"Supplier record for {sku} missing fields: {missing}",
                    concerns=[f"Incomplete supplier data: {missing}"],
                )

        return Observation(usable=True, reason=f"Supplier found for {sku}")

    def _observe_draft_po(self, result) -> Observation:
        if not result or (isinstance(result, str) and len(result.strip()) < 30):
            return Observation(
                usable=False,
                reason="draft_purchase_order returned an empty or unusably short draft",
                concerns=["Empty PO draft"],
            )
        if isinstance(result, dict) and not result.get("line_items"):
            return Observation(
                usable=False,
                reason="Draft PO has no line items — nothing would be ordered",
                concerns=["PO draft has empty line_items"],
            )
        return Observation(usable=True, reason="Purchase order draft looks complete")

    def _basic_check(self, tool_name: str, result) -> Observation:
        if result is None or result == "" or result == [] or result == {}:
            return Observation(
                usable=False,
                reason=f"{tool_name} returned an empty result",
                concerns=["Empty result"],
            )
        return Observation(usable=True, reason="Result present")
