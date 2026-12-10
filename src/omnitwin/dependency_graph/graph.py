"""Enterprise dependency graph and cascading-failure propagation (NetworkX).

Edge u -> v with weight w in (0, 1] means "a disruption in u transmits a share w of its
severity to v". Weights are partly data-derived (supplier revenue shares, late-delivery
effect on reviews) and partly documented expert assumptions.

Propagation model (linear threshold-free cascade, bounded):
    impact = clip( s + A^T impact * damping )   iterated to a fixed point
where s is the vector of direct shocks in [0, 1]. Equivalent to a damped Leontief-style
inverse when it converges; clipping keeps severities in [0, 1].
"""

from __future__ import annotations

import networkx as nx
import numpy as np
import pandas as pd

from omnitwin.data_engineering.enterprise_generator import EnterpriseParams

DEPARTMENTS = [
    "Suppliers",
    "Inventory",
    "Warehouse",
    "Logistics",
    "Customers",
    "Sales",
    "Marketing",
    "Finance",
    "Order-to-Cash Process",
    "Data Platform",
]

BASE_EDGES: list[tuple[str, str, float, str]] = [
    ("Suppliers", "Inventory", 0.85, "replenishment depends on supplier shipments"),
    ("Inventory", "Sales", 0.80, "stockouts directly remove sales"),
    ("Inventory", "Warehouse", 0.30, "low stock idles picking; overstock congests"),
    ("Warehouse", "Order-to-Cash Process", 0.75, "picking is a process stage"),
    ("Logistics", "Order-to-Cash Process", 0.70, "carrier pickup + transit stages"),
    ("Order-to-Cash Process", "Customers", 0.60, "late delivery lowers satisfaction"),
    ("Customers", "Sales", 0.55, "dissatisfaction reduces repeat demand"),
    ("Marketing", "Sales", 0.45, "campaigns drive demand"),
    ("Sales", "Inventory", 0.35, "demand spikes deplete stock"),
    ("Sales", "Warehouse", 0.40, "order volume loads picking"),
    ("Sales", "Logistics", 0.40, "order volume loads carriers"),
    ("Sales", "Finance", 0.90, "revenue"),
    ("Inventory", "Finance", 0.30, "working capital / holding cost"),
    ("Logistics", "Finance", 0.25, "freight cost"),
    ("Marketing", "Finance", 0.20, "spend"),
    ("Data Platform", "Sales", 0.25, "forecasts and pricing depend on data"),
    ("Data Platform", "Inventory", 0.35, "replenishment uses forecasts"),
    ("Data Platform", "Finance", 0.15, "reporting"),
]


def build_graph(ent: EnterpriseParams | None = None, late_review_penalty: float | None = None) -> nx.DiGraph:
    g = nx.DiGraph()
    for d in DEPARTMENTS:
        g.add_node(d, kind="department")
    for u, v, w, why in BASE_EDGES:
        g.add_edge(u, v, weight=w, rationale=why, source="assumption")
    if late_review_penalty is not None:  # data-derived: review drop when late (out of 4 points)
        g["Order-to-Cash Process"]["Customers"]["weight"] = float(np.clip(late_review_penalty / 2.0, 0.2, 0.95))
        g["Order-to-Cash Process"]["Customers"]["source"] = "estimated_from_data"
    if ent is not None:
        rev = {c.category: c.base_daily_demand * c.unit_price for c in ent.categories}
        tot = sum(rev.values()) or 1.0
        for s in ent.suppliers:
            share = sum(rev[c] for c in s.categories) / tot
            g.add_node(s.supplier, kind="supplier")
            g.add_edge(
                s.supplier,
                "Suppliers",
                weight=float(np.clip(share * 1.5, 0.05, 1.0)),
                rationale=f"supplies {share:.0%} of modelled revenue",
                source="estimated_from_data",
            )
    return g


def propagate(g: nx.DiGraph, shocks: dict[str, float], damping: float = 0.9, iters: int = 50) -> pd.Series:
    nodes = list(g.nodes)
    idx = {n: i for i, n in enumerate(nodes)}
    A = nx.to_numpy_array(g, nodelist=nodes, weight="weight")
    s = np.zeros(len(nodes))
    for n, v in shocks.items():
        if n in idx:
            s[idx[n]] = float(np.clip(v, 0, 1))
    x = s.copy()
    for _ in range(iters):
        nx_ = np.clip(s + damping * A.T @ x * (1 - s), 0, 1)
        nx_ = np.maximum(nx_, s)
        if np.max(np.abs(nx_ - x)) < 1e-6:
            x = nx_
            break
        x = nx_
    return pd.Series(x, index=nodes).sort_values(ascending=False)


def downstream(g: nx.DiGraph, node: str) -> list[str]:
    return sorted(nx.descendants(g, node))


def criticality(g: nx.DiGraph) -> pd.DataFrame:
    """Rank nodes by systemic importance: reach, betweenness and cascade size of a full shock."""
    btw = nx.betweenness_centrality(g, weight=None)
    rows = []
    for n in g.nodes:
        imp = propagate(g, {n: 1.0})
        rows.append(
            {
                "node": n,
                "downstream_nodes": len(nx.descendants(g, n)),
                "betweenness": btw[n],
                "cascade_severity": float(imp.drop(n).sum()),
                "finance_impact": float(imp.get("Finance", 0.0)),
            }
        )
    return pd.DataFrame(rows).set_index("node").sort_values("cascade_severity", ascending=False)


def shocks_from_kpis(kpis: dict[str, float], baseline: dict[str, float]) -> dict[str, float]:
    """Translate simulated KPI degradation into node shock severities for the graph view."""
    rel = lambda a, b: float(np.clip((b - a) / max(abs(b), 1e-9), 0, 1))  # noqa: E731
    return {
        "Suppliers": float(np.clip(kpis["supplier_down_days"] / 30, 0, 1)),
        "Inventory": float(np.clip(kpis["stockout_rate"] * 2, 0, 1)),
        "Warehouse": float(np.clip((kpis["warehouse_util"] - 0.85) * 4, 0, 1)),
        "Logistics": rel(kpis["on_time_rate"], baseline["on_time_rate"]) * 3,
        "Customers": rel(kpis["avg_satisfaction"], baseline["avg_satisfaction"]) * 4,
        "Sales": rel(kpis["revenue"], baseline["revenue"]),
        "Finance": rel(kpis["profit"], baseline["profit"]) if baseline["profit"] > 0 else 0.0,
    }


DEPT_POS = {
    "Data Platform": (1.6, 1.9),
    "Suppliers": (1.0, 0.0),
    "Inventory": (2.2, 0.0),
    "Warehouse": (3.3, 1.1),
    "Logistics": (3.3, -1.1),
    "Order-to-Cash Process": (4.4, 0.0),
    "Customers": (5.4, -1.3),
    "Marketing": (5.4, 1.6),
    "Sales": (6.4, 0.3),
    "Finance": (7.5, 0.0),
}


def to_plotly_positions(g: nx.DiGraph, seed: int = 7) -> dict[str, tuple[float, float]]:
    """Hand-placed left-to-right layout following the value flow; supplier nodes stacked on the left."""
    pos = {n: DEPT_POS[n] for n in g.nodes if n in DEPT_POS}
    sups = sorted(n for n in g.nodes if n not in pos)
    for i, n in enumerate(sups):
        pos[n] = (0.0, float((len(sups) - 1) / 2 - i) * 1.1)
    return pos
