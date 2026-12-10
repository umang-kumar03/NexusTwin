"""Reproducible SYNTHETIC sample that follows the Olist schema.

Why this exists: the real Olist dataset must be downloaded from Kaggle with an
authenticated account and could not be fetched from the development sandbox. The
sample lets every engine, test and the dashboard run offline. It is clearly labelled
`Provenance.SYNTHETIC_SAMPLE` everywhere it appears and must never be presented as
real Olist figures.

Behavioural assumptions baked in (all synthetic, documented in docs/simulation_assumptions.md):
* order volume grows over time, has weekly seasonality and a Black-Friday spike;
* transit time grows with seller-customer distance and with system load;
* review scores fall when an order is delivered after the estimated date;
* a small share of orders are cancelled / unavailable.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

import numpy as np
import pandas as pd

from omnitwin.data_engineering.olist_schema import BRAZIL_STATE_CENTROIDS, OLIST_COLUMNS

# Real Olist category names (Portuguese) with synthetic economic parameters.
# (name, english, demand_weight, median_price_brl, price_sigma, median_weight_g)
CATEGORY_SPECS: list[tuple[str, str, float, float, float, float]] = [
    ("cama_mesa_banho", "bed_bath_table", 0.11, 75, 0.45, 1800),
    ("beleza_saude", "health_beauty", 0.10, 90, 0.60, 600),
    ("esporte_lazer", "sports_leisure", 0.09, 85, 0.65, 1200),
    ("moveis_decoracao", "furniture_decor", 0.08, 90, 0.60, 2600),
    ("informatica_acessorios", "computers_accessories", 0.08, 110, 0.75, 900),
    ("utilidades_domesticas", "housewares", 0.07, 70, 0.60, 1500),
    ("relogios_presentes", "watches_gifts", 0.06, 180, 0.70, 400),
    ("telefonia", "telephony", 0.05, 60, 0.80, 300),
    ("ferramentas_jardim", "garden_tools", 0.05, 100, 0.55, 2200),
    ("automotivo", "auto", 0.04, 110, 0.70, 1500),
    ("brinquedos", "toys", 0.04, 95, 0.65, 1100),
    ("cool_stuff", "cool_stuff", 0.04, 140, 0.70, 1700),
    ("perfumaria", "perfumery", 0.03, 100, 0.60, 500),
    ("bebes", "baby", 0.03, 105, 0.60, 1600),
    ("eletronicos", "electronics", 0.03, 55, 0.85, 400),
    ("papelaria", "stationery", 0.02, 65, 0.70, 700),
    ("fashion_bolsas_e_acessorios", "fashion_bags_accessories", 0.02, 60, 0.60, 450),
    ("pet_shop", "pet_shop", 0.02, 85, 0.60, 1400),
    ("moveis_escritorio", "office_furniture", 0.02, 160, 0.45, 9000),
    ("consoles_games", "consoles_games", 0.02, 120, 0.85, 600),
]

# Customer state weights (rough population/e-commerce shares; synthetic assumption).
STATE_WEIGHTS: dict[str, float] = {
    "SP": 0.42,
    "RJ": 0.13,
    "MG": 0.12,
    "RS": 0.055,
    "PR": 0.05,
    "SC": 0.036,
    "BA": 0.034,
    "DF": 0.021,
    "ES": 0.02,
    "GO": 0.02,
    "PE": 0.017,
    "CE": 0.013,
    "PA": 0.01,
    "MT": 0.009,
    "MA": 0.008,
    "MS": 0.007,
    "PB": 0.005,
    "PI": 0.005,
    "RN": 0.005,
    "AL": 0.004,
    "SE": 0.003,
    "TO": 0.003,
    "RO": 0.002,
    "AM": 0.0015,
    "AC": 0.0008,
    "AP": 0.0007,
    "RR": 0.0005,
}
SELLER_STATE_WEIGHTS: dict[str, float] = {
    "SP": 0.60,
    "PR": 0.11,
    "MG": 0.08,
    "SC": 0.06,
    "RJ": 0.05,
    "RS": 0.05,
    "GO": 0.02,
    "DF": 0.01,
    "ES": 0.01,
    "BA": 0.01,
}

POSITIVE_COMMENTS = [
    "produto chegou antes do prazo, recomendo",
    "otimo produto, muito bom",
    "entrega rapida e produto de qualidade",
    "excelente, superou expectativas",
]
NEGATIVE_COMMENTS = [
    "produto nao chegou ate agora",
    "atraso na entrega, pessimo",
    "veio com defeito, nao recomendo",
    "demorou muito, ruim",
]
NEUTRAL_COMMENTS = ["produto ok", "conforme descrito", ""]


@dataclass(frozen=True)
class SampleSpec:
    n_orders: int = 30000
    start_date: str = "2016-10-01"
    end_date: str = "2018-08-31"
    seed: int = 42
    n_sellers: int = 900
    products_per_category: int = 60


def _hash_id(prefix: str, i: int, seed: int) -> str:
    return hashlib.md5(f"{prefix}-{seed}-{i}".encode()).hexdigest()


def _haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * np.arcsin(np.sqrt(a))


def daily_intensity(dates: pd.DatetimeIndex) -> np.ndarray:
    """Relative order intensity per day: trend x weekly x yearly x Black-Friday."""
    doy = np.asarray(dates.dayofyear, dtype=float)
    dow = np.asarray(dates.dayofweek, dtype=int)
    t = np.arange(len(dates)) / max(len(dates) - 1, 1)
    trend = 0.25 + 1.75 * (1 - np.exp(-3.0 * t))
    weekly = np.array([1.08, 1.10, 1.06, 1.03, 0.98, 0.85, 0.90])[dow]
    yearly = 1 + 0.08 * np.sin(2 * np.pi * (doy - 60) / 365.25)
    bf = np.ones(len(dates))
    for year in sorted(set(dates.year)):
        nov = pd.Timestamp(f"{year}-11-01")
        black_friday = nov + pd.offsets.Week(weekday=4) * 4  # 4th Friday of November
        delta = np.abs(np.asarray((dates - black_friday).days, dtype=float))
        bf += 2.2 * np.exp(-delta / 1.5)
    return np.asarray(trend * weekly * yearly * bf, dtype=float)


def generate_olist_sample(spec: SampleSpec | None = None) -> dict[str, pd.DataFrame]:
    """Generate all nine Olist tables. Deterministic for a given spec.seed."""
    spec = spec or SampleSpec()
    rng = np.random.default_rng(spec.seed)

    # ---------------- geolocation + zip prefixes ----------------
    states = list(BRAZIL_STATE_CENTROIDS)
    geo_rows, zips_by_state = [], {}
    zp = 1000
    for st in states:
        lat, lng = BRAZIL_STATE_CENTROIDS[st]
        zips = []
        for _ in range(12):
            zp += int(rng.integers(50, 400))
            zips.append(zp)
            geo_rows.append(
                (zp, lat + rng.normal(0, 0.8), lng + rng.normal(0, 0.8), f"cidade_{st.lower()}_{len(zips)}", st)
            )
        zips_by_state[st] = zips
    geolocation = pd.DataFrame(geo_rows, columns=OLIST_COLUMNS["geolocation"])
    zip_lat = dict(zip(geolocation.geolocation_zip_code_prefix, geolocation.geolocation_lat))
    zip_lng = dict(zip(geolocation.geolocation_zip_code_prefix, geolocation.geolocation_lng))

    # ---------------- categories + products ----------------
    cat_w = np.array([c[2] for c in CATEGORY_SPECS])
    cat_w /= cat_w.sum()
    translation = pd.DataFrame([(c[0], c[1]) for c in CATEGORY_SPECS], columns=OLIST_COLUMNS["category_translation"])
    prod_rows, prod_cat, prod_price = [], [], []
    for ci, (name, _, _, med_price, sigma, med_w) in enumerate(CATEGORY_SPECS):
        for j in range(spec.products_per_category):
            pid = _hash_id("product", ci * 10000 + j, spec.seed)
            weight = float(np.clip(rng.lognormal(np.log(med_w), 0.6), 50, 30000))
            dims = np.clip(rng.lognormal(np.log(25), 0.4, size=3), 2, 105)
            prod_rows.append(
                (
                    pid,
                    name,
                    int(rng.integers(20, 64)),
                    int(rng.integers(100, 3000)),
                    int(rng.integers(1, 6)),
                    round(weight),
                    *[round(d) for d in dims],
                )
            )
            prod_cat.append(ci)
            prod_price.append(float(np.clip(rng.lognormal(np.log(med_price), sigma), 5, 4000)))
    products = pd.DataFrame(prod_rows, columns=OLIST_COLUMNS["products"])
    prod_cat = np.array(prod_cat)
    prod_price = np.array(prod_price)
    # product popularity inside a category (Zipf-like)
    pop = 1.0 / np.arange(1, spec.products_per_category + 1) ** 0.9
    pop /= pop.sum()

    # ---------------- sellers ----------------
    s_states = list(SELLER_STATE_WEIGHTS)
    s_w = np.array(list(SELLER_STATE_WEIGHTS.values()))
    s_w /= s_w.sum()
    seller_state = rng.choice(s_states, size=spec.n_sellers, p=s_w)
    seller_zip = np.array([rng.choice(zips_by_state[s]) for s in seller_state])
    sellers = pd.DataFrame(
        {
            "seller_id": [_hash_id("seller", i, spec.seed) for i in range(spec.n_sellers)],
            "seller_zip_code_prefix": seller_zip,
            "seller_city": [f"cidade_{s.lower()}" for s in seller_state],
            "seller_state": seller_state,
        }
    )
    seller_handling = rng.gamma(2.0, 1.0, spec.n_sellers) + 0.5  # mean handling days per seller
    seller_pop = rng.pareto(1.2, spec.n_sellers) + 1
    seller_pop /= seller_pop.sum()

    # ---------------- order dates ----------------
    dates = pd.date_range(spec.start_date, spec.end_date, freq="D")
    intensity = daily_intensity(dates)
    day_idx = rng.choice(len(dates), size=spec.n_orders, p=intensity / intensity.sum())
    day_idx.sort()
    seconds = rng.integers(7 * 3600, 23 * 3600, size=spec.n_orders)
    purchase = dates[day_idx] + pd.to_timedelta(seconds, unit="s")
    load = intensity[day_idx] / intensity.mean()  # congestion proxy for delays

    # ---------------- customers ----------------
    c_states = list(STATE_WEIGHTS)
    c_w = np.array(list(STATE_WEIGHTS.values()))
    c_w /= c_w.sum()
    n_unique = int(spec.n_orders * 0.97)
    uniq_state = rng.choice(c_states, size=n_unique, p=c_w)
    uniq_ids = [_hash_id("cu", i, spec.seed) for i in range(n_unique)]
    owner = np.concatenate([np.arange(n_unique), rng.integers(0, n_unique, spec.n_orders - n_unique)])
    rng.shuffle(owner)
    cust_state = uniq_state[owner]
    cust_zip = np.array([rng.choice(zips_by_state[s]) for s in cust_state])
    customer_ids = [_hash_id("customer", i, spec.seed) for i in range(spec.n_orders)]
    customers = pd.DataFrame(
        {
            "customer_id": customer_ids,
            "customer_unique_id": [uniq_ids[o] for o in owner],
            "customer_zip_code_prefix": cust_zip,
            "customer_city": [f"cidade_{s.lower()}" for s in cust_state],
            "customer_state": cust_state,
        }
    )

    # ---------------- items ----------------
    n_items = rng.choice([1, 1, 1, 1, 1, 1, 1, 2, 2, 3], size=spec.n_orders)
    order_ids = [_hash_id("order", i, spec.seed) for i in range(spec.n_orders)]
    item_order = np.repeat(np.arange(spec.n_orders), n_items)
    item_seq = np.concatenate([np.arange(1, k + 1) for k in n_items])
    # month-dependent category mix so categories have different seasonality
    month = purchase.month.values[item_order]
    cat_choice = np.empty(len(item_order), dtype=int)
    for m in range(1, 13):
        mask = month == m
        if not mask.any():
            continue
        w = cat_w * (1 + 0.35 * np.sin(2 * np.pi * (m + np.arange(len(cat_w))) / 12))
        w /= w.sum()
        cat_choice[mask] = rng.choice(len(cat_w), size=mask.sum(), p=w)
    local = rng.choice(spec.products_per_category, size=len(item_order), p=pop)
    prod_idx = cat_choice * spec.products_per_category + local
    item_price = np.round(prod_price[prod_idx] * rng.uniform(0.92, 1.08, len(prod_idx)), 2)
    item_seller = rng.choice(spec.n_sellers, size=len(item_order), p=seller_pop)

    s_lat = np.array([zip_lat[z] for z in seller_zip[item_seller]])
    s_lng = np.array([zip_lng[z] for z in seller_zip[item_seller]])
    c_lat = np.array([zip_lat[z] for z in cust_zip[item_order]])
    c_lng = np.array([zip_lng[z] for z in cust_zip[item_order]])
    dist = _haversine_km(s_lat, s_lng, c_lat, c_lng)
    weight = products.product_weight_g.values[prod_idx]
    freight = np.round(8 + 0.006 * dist + 0.0012 * weight + rng.gamma(2, 2, len(dist)), 2)

    purchase_item = purchase[item_order]
    shipping_limit = purchase_item + pd.to_timedelta(rng.integers(3, 8, len(item_order)), unit="D")
    order_items = pd.DataFrame(
        {
            "order_id": np.array(order_ids)[item_order],
            "order_item_id": item_seq,
            "product_id": products.product_id.values[prod_idx],
            "seller_id": sellers.seller_id.values[item_seller],
            "shipping_limit_date": shipping_limit,
            "price": item_price,
            "freight_value": freight,
        }
    )

    # ---------------- order lifecycle ----------------
    first_item = np.r_[0, np.cumsum(n_items)[:-1]]
    o_dist = dist[first_item]
    o_handling = seller_handling[item_seller[first_item]]
    approve_h = rng.gamma(1.5, 6.0, spec.n_orders)
    approved = purchase + pd.to_timedelta(approve_h, unit="h")
    carrier_days = rng.gamma(o_handling * load**0.8, 1.0)
    carrier = approved + pd.to_timedelta(carrier_days, unit="D")
    transit_mean = 4.0 + o_dist / 190.0
    transit = rng.gamma(4.0, transit_mean * load**0.6 / 4.0)
    delivered = carrier + pd.to_timedelta(transit, unit="D")
    est_days = np.round(10 + o_dist / 170.0 + rng.integers(0, 7, spec.n_orders))
    estimated = purchase.normalize() + pd.to_timedelta(est_days, unit="D")

    status = np.full(spec.n_orders, "delivered", dtype=object)
    u = rng.random(spec.n_orders)
    status[u < 0.006] = "canceled"
    status[(u >= 0.006) & (u < 0.012)] = "unavailable"
    status[(u >= 0.012) & (u < 0.022)] = "shipped"
    # most recent orders are still in transit
    in_flight = delivered > pd.Timestamp(spec.end_date)
    status[in_flight & (status == "delivered")] = "shipped"

    # Realistic data-quality quirks seen in marketplace logs: ~1.5% carrier scans
    # recorded before payment approval (back-office timestamp lag).
    quirk = rng.random(spec.n_orders) < 0.015
    carrier = pd.DatetimeIndex(np.where(quirk, (approved - pd.Timedelta(hours=6)).values, carrier.values))
    delivered_col = pd.Series(delivered).where(status == "delivered")
    carrier_col = pd.Series(carrier).where(np.isin(status, ["delivered", "shipped"]))
    approved_col = pd.Series(approved).where(status != "canceled")
    orders = pd.DataFrame(
        {
            "order_id": order_ids,
            "customer_id": customer_ids,
            "order_status": status,
            "order_purchase_timestamp": purchase,
            "order_approved_at": approved_col.values,
            "order_delivered_carrier_date": carrier_col.values,
            "order_delivered_customer_date": delivered_col.values,
            "order_estimated_delivery_date": estimated,
        }
    )

    # ---------------- payments ----------------
    order_value = pd.Series(item_price + freight).groupby(item_order).sum().values
    p_type = rng.choice(
        ["credit_card", "boleto", "voucher", "debit_card"], size=spec.n_orders, p=[0.74, 0.19, 0.055, 0.015]
    )
    installments = np.where(
        p_type == "credit_card",
        rng.choice([1, 2, 3, 4, 5, 6, 8, 10], size=spec.n_orders, p=[0.5, 0.13, 0.1, 0.08, 0.06, 0.05, 0.04, 0.04]),
        1,
    )
    payments = pd.DataFrame(
        {
            "order_id": order_ids,
            "payment_sequential": 1,
            "payment_type": p_type,
            "payment_installments": installments,
            "payment_value": np.round(order_value, 2),
        }
    )

    # ---------------- reviews ----------------
    late_days = (delivered - estimated).days.values.astype(float)
    base = 4.45 - 0.18 * np.clip(late_days, 0, 20) - 0.6 * (late_days > 0)
    base = np.where(status == "delivered", base, 1.8)
    score = np.clip(np.round(base + rng.normal(0, 0.9, spec.n_orders)), 1, 5).astype(int)
    has_comment = rng.random(spec.n_orders) < 0.4
    comments = np.where(
        score >= 4,
        rng.choice(POSITIVE_COMMENTS, spec.n_orders),
        np.where(score <= 2, rng.choice(NEGATIVE_COMMENTS, spec.n_orders), rng.choice(NEUTRAL_COMMENTS, spec.n_orders)),
    )
    # Survey is sent on delivery, or on the estimated date if the order is late/undelivered,
    # so late orders can be reviewed before they arrive (a real conformance deviation).
    survey_at = np.where((status == "delivered") & (delivered <= estimated), delivered, estimated)
    review_date = pd.Series(survey_at).dt.normalize() + pd.Timedelta(days=1)
    reviews = pd.DataFrame(
        {
            "review_id": [_hash_id("review", i, spec.seed) for i in range(spec.n_orders)],
            "order_id": order_ids,
            "review_score": score,
            "review_comment_title": None,
            "review_comment_message": np.where(has_comment, comments, None),
            "review_creation_date": review_date.values,
            "review_answer_timestamp": (
                review_date + pd.to_timedelta(rng.gamma(2, 20, spec.n_orders), unit="h")
            ).values,
        }
    )
    keep = reviews.review_creation_date <= pd.Timestamp(spec.end_date) + pd.Timedelta(days=30)
    reviews = reviews[keep].reset_index(drop=True)

    tables = {
        "customers": customers,
        "orders": orders,
        "order_items": order_items,
        "payments": payments,
        "reviews": reviews,
        "products": products,
        "sellers": sellers,
        "geolocation": geolocation,
        "category_translation": translation,
    }
    for name, df in tables.items():
        tables[name] = df[OLIST_COLUMNS[name]]
    return tables
