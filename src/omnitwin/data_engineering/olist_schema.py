"""Schema of the public Olist Brazilian E-Commerce dataset (9 CSV files).

Column names follow the published Kaggle files exactly (including the original
spelling `product_name_lenght`). The schema is used both to validate real CSVs and
to make the synthetic sample drop-in compatible.
"""

from __future__ import annotations

OLIST_FILES: dict[str, str] = {
    "customers": "olist_customers_dataset.csv",
    "orders": "olist_orders_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "payments": "olist_order_payments_dataset.csv",
    "reviews": "olist_order_reviews_dataset.csv",
    "products": "olist_products_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "geolocation": "olist_geolocation_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
}

OLIST_COLUMNS: dict[str, list[str]] = {
    "customers": ["customer_id", "customer_unique_id", "customer_zip_code_prefix", "customer_city", "customer_state"],
    "orders": [
        "order_id",
        "customer_id",
        "order_status",
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ],
    "order_items": [
        "order_id",
        "order_item_id",
        "product_id",
        "seller_id",
        "shipping_limit_date",
        "price",
        "freight_value",
    ],
    "payments": ["order_id", "payment_sequential", "payment_type", "payment_installments", "payment_value"],
    "reviews": [
        "review_id",
        "order_id",
        "review_score",
        "review_comment_title",
        "review_comment_message",
        "review_creation_date",
        "review_answer_timestamp",
    ],
    "products": [
        "product_id",
        "product_category_name",
        "product_name_lenght",
        "product_description_lenght",
        "product_photos_qty",
        "product_weight_g",
        "product_length_cm",
        "product_height_cm",
        "product_width_cm",
    ],
    "sellers": ["seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"],
    "geolocation": [
        "geolocation_zip_code_prefix",
        "geolocation_lat",
        "geolocation_lng",
        "geolocation_city",
        "geolocation_state",
    ],
    "category_translation": ["product_category_name", "product_category_name_english"],
}

PRIMARY_KEYS: dict[str, list[str]] = {
    "customers": ["customer_id"],
    "orders": ["order_id"],
    "order_items": ["order_id", "order_item_id"],
    "payments": ["order_id", "payment_sequential"],
    "products": ["product_id"],
    "sellers": ["seller_id"],
    "category_translation": ["product_category_name"],
}

FOREIGN_KEYS: list[tuple[str, str, str, str]] = [
    # (child_table, child_col, parent_table, parent_col)
    ("orders", "customer_id", "customers", "customer_id"),
    ("order_items", "order_id", "orders", "order_id"),
    ("order_items", "product_id", "products", "product_id"),
    ("order_items", "seller_id", "sellers", "seller_id"),
    ("payments", "order_id", "orders", "order_id"),
    ("reviews", "order_id", "orders", "order_id"),
]

TIMESTAMP_COLUMNS: dict[str, list[str]] = {
    "orders": [
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ],
    "order_items": ["shipping_limit_date"],
    "reviews": ["review_creation_date", "review_answer_timestamp"],
}

# Approximate state centroids (public geography) used for distance features.
BRAZIL_STATE_CENTROIDS: dict[str, tuple[float, float]] = {
    "AC": (-9.0, -70.5),
    "AL": (-9.6, -36.6),
    "AM": (-4.0, -63.0),
    "AP": (1.4, -51.8),
    "BA": (-12.5, -41.7),
    "CE": (-5.2, -39.5),
    "DF": (-15.8, -47.9),
    "ES": (-19.6, -40.7),
    "GO": (-15.9, -49.6),
    "MA": (-5.0, -45.3),
    "MG": (-18.5, -44.6),
    "MS": (-20.5, -54.8),
    "MT": (-12.7, -56.0),
    "PA": (-3.8, -52.5),
    "PB": (-7.1, -36.8),
    "PE": (-8.3, -37.9),
    "PI": (-7.7, -42.7),
    "PR": (-24.6, -51.6),
    "RJ": (-22.3, -42.7),
    "RN": (-5.8, -36.5),
    "RO": (-10.9, -62.8),
    "RR": (2.1, -61.4),
    "RS": (-29.7, -53.2),
    "SC": (-27.3, -50.4),
    "SE": (-10.6, -37.4),
    "SP": (-22.2, -48.7),
    "TO": (-10.2, -48.3),
}

BRAZIL_REGIONS: dict[str, str] = {
    "AC": "North",
    "AM": "North",
    "AP": "North",
    "PA": "North",
    "RO": "North",
    "RR": "North",
    "TO": "North",
    "AL": "Northeast",
    "BA": "Northeast",
    "CE": "Northeast",
    "MA": "Northeast",
    "PB": "Northeast",
    "PE": "Northeast",
    "PI": "Northeast",
    "RN": "Northeast",
    "SE": "Northeast",
    "DF": "Center-West",
    "GO": "Center-West",
    "MS": "Center-West",
    "MT": "Center-West",
    "ES": "Southeast",
    "MG": "Southeast",
    "RJ": "Southeast",
    "SP": "Southeast",
    "PR": "South",
    "RS": "South",
    "SC": "South",
}
