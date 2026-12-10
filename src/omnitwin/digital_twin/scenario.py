"""Scenario definition (validated) for the business digital twin."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field, model_validator


class Outage(BaseModel):
    target: str = Field(description="Supplier id (e.g. SUP-A) or 'WAREHOUSE'")
    start_day: int = Field(ge=0)
    duration_days: int = Field(ge=1, le=365)


class ScenarioConfig(BaseModel):
    """All levers a user (or an agent) can pull. Defaults = business as usual."""

    name: str = Field("baseline", max_length=120)
    horizon_days: int = Field(90, ge=7, le=365)
    # commercial levers
    discount: float = Field(0.0, ge=0.0, le=0.7, description="price discount 0-70%")
    marketing_multiplier: float = Field(1.0, ge=0.0, le=5.0, description="x base marketing budget")
    demand_growth: float = Field(0.0, ge=-0.9, le=3.0, description="+2.0 = demand x3 (i.e. +200%)")
    elasticity: float = Field(-1.6, ge=-5.0, le=-0.05)
    # operational levers
    inventory_multiplier: float = Field(1.0, ge=0.0, le=5.0, description="x initial stock")
    safety_stock_factor: float = Field(1.0, ge=0.3, le=3.0, description="x reorder point")
    supplier_capacity_multiplier: float = Field(1.0, ge=0.0, le=5.0)
    warehouse_capacity_multiplier: float = Field(1.0, ge=0.0, le=5.0)
    delivery_capacity_multiplier: float = Field(1.0, ge=0.0, le=5.0)
    # shocks
    product_cost_increase: float = Field(0.0, ge=-0.5, le=1.0)
    supplier_failure_multiplier: float = Field(1.0, ge=0.0, le=50.0)
    economic_downturn: float = Field(0.0, ge=0.0, le=0.8, description="share of demand lost")
    churn_increase: float = Field(0.0, ge=0.0, le=0.8, description="extra share of customers lost")
    outages: list[Outage] = Field(default_factory=list, max_length=128)
    backorder_days: int = Field(3, ge=0, le=30, description="days customers wait before a sale is lost")
    satisfaction_feedback: bool = True
    category_filter: Optional[list[str]] = Field(None, max_length=128)

    @model_validator(mode="after")
    def _check(self) -> "ScenarioConfig":
        for o in self.outages:
            if o.start_day >= self.horizon_days:
                raise ValueError(f"outage on {o.target} starts after the horizon")
        return self

    def label(self) -> str:
        parts = []
        if self.discount:
            parts.append(f"discount {self.discount:.0%}")
        if self.demand_growth:
            parts.append(f"demand {self.demand_growth:+.0%}")
        if self.marketing_multiplier != 1:
            parts.append(f"marketing x{self.marketing_multiplier:.1f}")
        if self.outages:
            parts.append(f"{len(self.outages)} outage(s)")
        if self.economic_downturn:
            parts.append(f"downturn {self.economic_downturn:.0%}")
        return self.name + (" (" + ", ".join(parts) + ")" if parts else "")
