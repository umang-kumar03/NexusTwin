"""SimPy discrete-event digital twin of an e-commerce enterprise.

Entities and processes (one simulated day = 1.0 time unit; intra-day ordering by offsets):
  t+0.10 supplier_monitor   - random/forced supplier outages; daily shipping capacity reset
  t+0.15 warehouse_monitor  - forced warehouse shutdowns
  t+0.20 demand(cat)        - stochastic demand (NegBin) shaped by levers + satisfaction feedback
  t+0.40 fulfilment         - pick from inventory (simpy.Container) under warehouse capacity;
                              unmet demand waits `backorder_days` then becomes a lost sale
  t+0.60 shipping           - carriers take picked orders under delivery capacity; transit
                              times sampled; lateness vs promise computed per cohort
  t+0.80 replenishment(cat) - (s,S) review; spawns `supplier_shipment` processes that respect
                              supplier capacity/outages and arrive after a random lead time
  t+0.90 accounting         - revenue, COGS, freight, holding, marketing, opex, cash
Business invariants enforced by construction:
  * inventory never goes negative (Container.get only for available units);
  * picks never exceed warehouse capacity; shipments never exceed carrier capacity;
  * every demanded unit ends as fulfilled, lost or still in backlog (conservation).
Common random numbers: each process draws from its own seeded stream, so two scenarios
run with the same seed see the same underlying randomness (paired comparison).
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
import simpy

from omnitwin.common.provenance import Provenance
from omnitwin.data_engineering.enterprise_generator import EnterpriseParams
from omnitwin.digital_twin.scenario import ScenarioConfig
from omnitwin.marketing.analytics import discount_demand_multiplier, marketing_demand_multiplier

ITEMS_PER_ORDER = 1.15
DOW_FACTORS = np.array([1.08, 1.10, 1.06, 1.03, 0.98, 0.85, 0.90])
CAPACITY_COST_PER_SLOT = 6.0  # synthetic: daily cost of one extra order slot (warehouse or carrier)
STREAMS = {"demand": 1, "lead": 2, "supplier": 3, "transit": 4, "misc": 5}


@dataclass
class RunResult:
    kpis: dict[str, float]
    daily: pd.DataFrame
    category: pd.DataFrame
    provenance: str = Provenance.SIMULATED.value
    delivery_samples: pd.DataFrame = field(default_factory=pd.DataFrame)


class _Supplier:
    def __init__(self, name: str, capacity: float, fail_rate: float, mean_outage: float):
        self.name, self.capacity, self.fail_rate, self.mean_outage = name, capacity, fail_rate, mean_outage
        self.down_until = -1.0
        self.available = capacity
        self.down_days = 0

    def is_down(self, t: float) -> bool:
        return t < self.down_until


class EnterpriseTwin:
    """One stochastic replication of the enterprise under a scenario."""

    def __init__(
        self,
        ent: EnterpriseParams,
        scenario: ScenarioConfig,
        seed: int = 0,
        start_date: str | pd.Timestamp = "2018-09-01",
        capture_delivery: bool = False,
    ):
        self.ent, self.sc, self.seed = ent, scenario, seed
        self.start_date = pd.Timestamp(start_date)
        self.capture_delivery = capture_delivery
        self.delivery_samples = []
        cats = ent.categories
        if scenario.category_filter:
            cats = [c for c in cats if c.category in scenario.category_filter]
        self.cats = cats
        self.rng = {k: np.random.default_rng([seed, v]) for k, v in STREAMS.items()}
        self.cat_rng = {c.category: np.random.default_rng([seed, 100 + i]) for i, c in enumerate(cats)}
        self.env = simpy.Environment()
        self.stock = {
            c.category: simpy.Container(
                self.env, capacity=1e12, init=max(c.initial_stock * scenario.inventory_multiplier, 0)
            )
            for c in cats
        }
        self.on_order = {c.category: 0.0 for c in cats}
        self.backlog: dict[str, deque] = {c.category: deque() for c in cats}  # [day, units]
        self.ship_queue: deque = deque()  # [order_day, pick_day, orders]
        self.suppliers = {
            s.name if hasattr(s, "name") else s.supplier: _Supplier(
                s.supplier,
                s.capacity_per_day * scenario.supplier_capacity_multiplier,
                min(s.failure_rate_per_day * scenario.supplier_failure_multiplier, 0.95),
                s.mean_outage_days,
            )
            for s in ent.suppliers
        }
        self.wh_down_until = -1.0
        self.H = scenario.horizon_days
        self.wh_cap = ent.warehouse_capacity_per_day * scenario.warehouse_capacity_multiplier
        self.dl_cap = ent.delivery_capacity_per_day * scenario.delivery_capacity_multiplier
        self.cash = ent.initial_cash
        self.satisfaction = 4.2
        self.recent_late: deque = deque(maxlen=14)
        self.recent_lost: deque = deque(maxlen=14)

        # daily metric arrays
        def z():
            return np.zeros(self.H)

        self.m = {
            k: z()
            for k in [
                "demand_units",
                "fulfilled_units",
                "lost_units",
                "backlog_units",
                "revenue",
                "cogs",
                "freight_cost",
                "holding_cost",
                "marketing",
                "opex",
                "orders_picked",
                "orders_shipped",
                "orders_late",
                "delivery_days_sum",
                "inventory_units",
                "stockout_categories",
                "suppliers_down",
                "warehouse_util",
                "delivery_util",
                "cash",
                "satisfaction",
                "profit",
                "receipts_units",
            ]
        }
        self.cat_m = {
            c.category: {
                "demand": 0.0,
                "fulfilled": 0.0,
                "lost": 0.0,
                "stockout_days": 0,
                "revenue": 0.0,
                "ending_stock": 0.0,
            }
            for c in cats
        }
        self._picked_today: list = []
        self.base_rev_per_day = sum(c.base_daily_demand * c.unit_price for c in cats)

    # ------------------------------------------------------------------ helpers
    def _day(self) -> int:
        return int(self.env.now)

    def _outage_active(self, target: str, day: int) -> bool:
        return any(o.target == target and o.start_day <= day < o.start_day + o.duration_days for o in self.sc.outages)

    def _demand_mean(self, c, day: int) -> float:
        sc = self.sc
        date = self.start_date + pd.Timedelta(days=day)
        ramp = min(1.0, (day + 1) / 14.0)  # growth ramps in over two weeks
        growth = 1 + sc.demand_growth * ramp
        mkt_ratio = self.ent.marketing_budget_per_day * sc.marketing_multiplier / max(self.base_rev_per_day, 1)
        mkt_base = self.ent.marketing_budget_per_day / max(self.base_rev_per_day, 1)
        mkt = marketing_demand_multiplier(mkt_ratio) / marketing_demand_multiplier(mkt_base)
        disc = discount_demand_multiplier(sc.discount, sc.elasticity)
        macro = (1 - sc.economic_downturn) * (1 - sc.churn_increase * ramp)
        sat = 1.0
        if sc.satisfaction_feedback:
            sat = float(np.clip(1 - 0.12 * max(0.0, 4.2 - self.satisfaction), 0.6, 1.05))
        return c.base_daily_demand * DOW_FACTORS[date.dayofweek] * growth * mkt * disc * macro * sat

    # ------------------------------------------------------------------ processes
    def supplier_monitor(self):
        yield self.env.timeout(0.10)
        rng = self.rng["supplier"]
        while True:
            day = self._day()
            for s in self.suppliers.values():
                forced = self._outage_active(s.name, day)
                if forced:
                    s.down_until = max(s.down_until, day + 1)
                elif not s.is_down(day) and rng.random() < s.fail_rate:
                    s.down_until = day + max(1.0, rng.exponential(s.mean_outage))
                else:
                    rng.random()  # keep stream aligned across scenarios (CRN)
                s.available = 0.0 if s.is_down(day) else s.capacity
                s.down_days += int(s.is_down(day))
            self.m["suppliers_down"][day] = sum(s.is_down(day) for s in self.suppliers.values())
            yield self.env.timeout(1)

    def warehouse_monitor(self):
        yield self.env.timeout(0.15)
        while True:
            if self._outage_active("WAREHOUSE", self._day()):
                self.wh_down_until = self._day() + 1
            yield self.env.timeout(1)

    def demand(self, c):
        yield self.env.timeout(0.20)
        rng = self.cat_rng[c.category]
        k = 1.0 / max(c.demand_cv**2 - 1.0 / max(c.base_daily_demand, 0.5), 0.05)  # NegBin shape
        while True:
            day = self._day()
            mu = self._demand_mean(c, day)
            lam = rng.gamma(k, mu / k) if mu > 0 else 0.0
            units = float(rng.poisson(lam))
            if units > 0:
                self.backlog[c.category].append([day, units])
            self.m["demand_units"][day] += units
            self.cat_m[c.category]["demand"] += units
            yield self.env.timeout(1)

    def fulfilment(self):
        yield self.env.timeout(0.40)
        while True:
            day = self._day()
            cap_units = 0.0 if day < self.wh_down_until else self.wh_cap * ITEMS_PER_ORDER
            used = 0.0
            price_factor = 1 - self.sc.discount
            # serve oldest demand first across categories (round-robin by age)
            queue = sorted(((b[0], cat, b) for cat, dq in self.backlog.items() for b in dq), key=lambda x: x[0])
            picked_by_day: dict[int, float] = {}
            for order_day, cat, b in queue:
                if used >= cap_units:
                    break
                avail = self.stock[cat].level
                take = min(b[1], avail, cap_units - used)
                if take > 0:
                    self.stock[cat].get(take)
                    b[1] -= take
                    used += take
                    cp = self._cat(cat)
                    self.m["fulfilled_units"][day] += take
                    self.m["revenue"][day] += take * cp.unit_price * price_factor
                    self.m["cogs"][day] += (
                        take * cp.unit_price * cp.unit_cost_ratio * (1 + self.sc.product_cost_increase)
                    )
                    self.cat_m[cat]["fulfilled"] += take
                    self.cat_m[cat]["revenue"] += take * cp.unit_price * price_factor
                    picked_by_day[order_day] = picked_by_day.get(order_day, 0.0) + take
            # expire old backlog -> lost sales; drop empty entries
            lost_today = 0.0
            for cat, dq in self.backlog.items():
                keep = deque()
                for b in dq:
                    if b[1] <= 1e-9:
                        continue
                    if day - b[0] >= self.sc.backorder_days:
                        lost_today += b[1]
                        self.cat_m[cat]["lost"] += b[1]
                    else:
                        keep.append(b)
                self.backlog[cat] = keep
                if self.stock[cat].level <= 1e-9 and keep:
                    self.cat_m[cat]["stockout_days"] += 1
                    self.m["stockout_categories"][day] += 1
            self.m["lost_units"][day] = lost_today
            self.m["backlog_units"][day] = sum(b[1] for dq in self.backlog.values() for b in dq)
            self.m["warehouse_util"][day] = used / max(self.wh_cap * ITEMS_PER_ORDER, 1e-9)
            for od, units in picked_by_day.items():
                orders = units / ITEMS_PER_ORDER
                self.ship_queue.append([od, day, orders])
                self.m["orders_picked"][day] += orders
            dem = self.m["demand_units"][day]
            self.recent_lost.append(lost_today / max(dem, 1.0))
            yield self.env.timeout(1)

    def shipping(self):
        yield self.env.timeout(0.60)
        rng = self.rng["transit"]
        shape = 4.0
        base = self.ent.base_delivery_days
        promise = self.ent.promised_delivery_days
        profile = np.asarray(getattr(self.ent, "delivery_profile", ()))
        regions = np.asarray(getattr(self.ent, "delivery_regions", ()))
        while True:
            day = self._day()
            cap = self.dl_cap
            shipped = late = dsum = 0.0
            while self.ship_queue and shipped < cap:
                od, pd_, orders = self.ship_queue[0]
                n = min(orders, cap - shipped)
                waited = day - od
                k = max(int(round(n)), 1)
                if profile.size:
                    indices = rng.integers(len(profile), size=min(k, 200))
                    draws = profile[indices]
                    total = waited + draws[:, 0]
                    late_flags = total > draws[:, 1]
                else:
                    total = waited + rng.gamma(shape, base / shape, size=min(k, 200))
                    late_flags = total > promise
                if self.capture_delivery:
                    labels = regions[indices] if regions.size else ["Pooled"] * len(total)
                    self.delivery_samples.extend(zip(labels, total, ~late_flags, [n / len(total)] * len(total)))
                frac_late = float(late_flags.mean())
                shipped += n
                late += n * frac_late
                dsum += n * float(total.mean())
                if n >= orders - 1e-9:
                    self.ship_queue.popleft()
                else:
                    self.ship_queue[0][2] -= n
            self.m["orders_shipped"][day] = shipped
            self.m["orders_late"][day] = late
            self.m["delivery_days_sum"][day] = dsum
            self.m["delivery_util"][day] = shipped / max(cap, 1e-9)
            self.recent_late.append(late / shipped if shipped > 0 else 0.0)
            yield self.env.timeout(1)

    def supplier_shipment(self, c, qty: float):
        sup = self.suppliers[c.supplier]
        rng = self.rng["lead"]
        remaining = qty
        while remaining > 1e-9:  # dispatch in chunks limited by supplier daily capacity
            if sup.is_down(self.env.now) or sup.available <= 1e-9:
                yield self.env.timeout(1)
                continue
            chunk = min(remaining, sup.available)
            sup.available -= chunk
            remaining -= chunk
            lt = max(1.0, rng.gamma(1 / c.lead_time_cv**2, c.lead_time_mean * c.lead_time_cv**2))
            self.env.process(self._arrive(c, chunk, lt))
            if remaining > 1e-9:
                yield self.env.timeout(1)

    def _arrive(self, c, qty: float, lead: float):
        yield self.env.timeout(lead)
        yield self.stock[c.category].put(qty)
        self.on_order[c.category] -= qty
        d = min(self._day(), self.H - 1)
        self.m["receipts_units"][d] += qty

    def replenishment(self, c):
        yield self.env.timeout(0.80)
        rop = c.reorder_point * self.sc.safety_stock_factor
        S = c.order_up_to * self.sc.safety_stock_factor
        growth = 1 + max(self.sc.demand_growth, 0) * 0.5  # planner partially anticipates growth
        rop, S = rop * growth, S * growth
        while True:
            backlog = sum(b[1] for b in self.backlog[c.category])
            position = self.stock[c.category].level + self.on_order[c.category] - backlog
            if position <= rop:
                qty = S - position
                self.on_order[c.category] += qty
                self.env.process(self.supplier_shipment(c, qty))
            yield self.env.timeout(1)

    def accounting(self):
        yield self.env.timeout(0.90)
        while True:
            day = self._day()
            inv_units = inv_value = 0.0
            for c in self.cats:
                lvl = self.stock[c.category].level
                inv_units += lvl
                inv_value += lvl * c.unit_price * c.unit_cost_ratio
            self.m["inventory_units"][day] = inv_units
            self.m["holding_cost"][day] = inv_value * 0.0008
            self.m["freight_cost"][day] = self.m["orders_shipped"][day] * self.ent.freight_cost_per_order
            self.m["marketing"][day] = self.ent.marketing_budget_per_day * self.sc.marketing_multiplier
            extra = (
                max(self.sc.delivery_capacity_multiplier - 1, 0) * self.ent.delivery_capacity_per_day
                + max(self.sc.warehouse_capacity_multiplier - 1, 0) * self.ent.warehouse_capacity_per_day
            )
            self.m["opex"][day] = self.ent.fixed_opex_per_day + extra * CAPACITY_COST_PER_SLOT
            profit = (
                self.m["revenue"][day]
                - self.m["cogs"][day]
                - self.m["freight_cost"][day]
                - self.m["holding_cost"][day]
                - self.m["marketing"][day]
                - self.m["opex"][day]
            )
            self.m["profit"][day] = profit
            self.cash += profit
            self.m["cash"][day] = self.cash
            late_share = float(np.mean(self.recent_late)) if self.recent_late else 0.0
            lost_share = float(np.mean(self.recent_lost)) if self.recent_lost else 0.0
            target = 4.35 - 1.6 * late_share - 1.2 * lost_share
            self.satisfaction += 0.25 * (target - self.satisfaction)  # smoothed feedback loop
            self.m["satisfaction"][day] = self.satisfaction
            yield self.env.timeout(1)

    def _cat(self, name: str):
        return next(c for c in self.cats if c.category == name)

    # ------------------------------------------------------------------ run
    def run(self) -> RunResult:
        env = self.env
        env.process(self.supplier_monitor())
        env.process(self.warehouse_monitor())
        env.process(self.fulfilment())
        env.process(self.shipping())
        env.process(self.accounting())
        for c in self.cats:
            env.process(self.demand(c))
            env.process(self.replenishment(c))
        env.run(until=self.H)
        for c in self.cats:
            self.cat_m[c.category]["ending_stock"] = self.stock[c.category].level
        return self._summarize()

    def _summarize(self) -> RunResult:
        m = self.m
        daily = pd.DataFrame(m, index=pd.date_range(self.start_date, periods=self.H, freq="D"))
        daily["on_time_rate"] = 1 - daily.orders_late / daily.orders_shipped.replace(0, np.nan)
        dem = m["demand_units"].sum()
        ful = m["fulfilled_units"].sum()
        lost = m["lost_units"].sum()
        shipped = m["orders_shipped"].sum()
        avg_price = float(np.mean([c.unit_price for c in self.cats])) * (1 - self.sc.discount)
        kpis = {
            "revenue": float(m["revenue"].sum()),
            "profit": float(m["profit"].sum()),
            "cogs": float(m["cogs"].sum()),
            "opex": float(m["opex"].sum()),
            "operating_cost": float(
                m["cogs"].sum()
                + m["freight_cost"].sum()
                + m["holding_cost"].sum()
                + m["marketing"].sum()
                + m["opex"].sum()
            ),
            "demand_units": float(dem),
            "fulfilled_units": float(ful),
            "lost_units": float(lost),
            "ending_backlog_units": float(m["backlog_units"][-1]),
            "fill_rate": float(ful / dem) if dem else 1.0,
            "lost_sales_value": float(lost * avg_price),
            "stockout_category_days": float(m["stockout_categories"].sum()),
            "stockout_rate": float(m["stockout_categories"].sum() / (self.H * max(len(self.cats), 1))),
            "orders_shipped": float(shipped),
            "on_time_rate": float(1 - m["orders_late"].sum() / shipped) if shipped else 1.0,
            "avg_delivery_days": float(m["delivery_days_sum"].sum() / shipped) if shipped else float("nan"),
            "warehouse_util": float(np.mean(m["warehouse_util"])),
            "delivery_util": float(np.mean(m["delivery_util"])),
            "ending_cash": float(m["cash"][-1]),
            "min_cash": float(m["cash"].min()),
            "avg_satisfaction": float(np.mean(m["satisfaction"])),
            "ending_satisfaction": float(m["satisfaction"][-1]),
            "supplier_down_days": float(sum(s.down_days for s in self.suppliers.values())),
            "ending_inventory_units": float(m["inventory_units"][-1]),
            "marketing_spend": float(m["marketing"].sum()),
        }
        kpis["operating_margin"] = kpis["profit"] / kpis["revenue"] if kpis["revenue"] else float("nan")
        cat = pd.DataFrame(self.cat_m).T
        cat["fill_rate"] = cat.fulfilled / cat.demand.replace(0, np.nan)
        samples = pd.DataFrame(self.delivery_samples, columns=["region", "days", "on_time", "weight"])
        return RunResult(kpis, daily, cat, delivery_samples=samples)


def simulate(
    ent: EnterpriseParams,
    scenario: ScenarioConfig,
    seed: int = 0,
    start_date="2018-09-01",
    *,
    capture_delivery: bool = False,
) -> RunResult:
    return EnterpriseTwin(ent, scenario, seed=seed, start_date=start_date, capture_delivery=capture_delivery).run()
