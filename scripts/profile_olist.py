"""Profile the Olist e-commerce dataset to calibrate StockTruth's simulators.

Answers the questions the simulators depend on: order volume and seasonality,
status mix, lifecycle timing, basket size, product concentration (for the
~2,000-SKU catalog and ABC classes), seller geography (for the 5 DCs), and
data-quality issues worth reproducing.

Usage:
    pip install duckdb
    python profile_olist.py --data-dir data/olist --out docs/data-profile.md
"""

import argparse
from datetime import datetime, timezone
from pathlib import Path

import duckdb

FILES = {
    "orders": "olist_orders_dataset.csv",
    "items": "olist_order_items_dataset.csv",
    "products": "olist_products_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "category_en": "product_category_name_translation.csv",
}

CATALOG_SIZE = 2000  # active SKUs in the Meridian Goods catalog

# Load everything as text, then cast explicitly, so type inference never hides bad rows.
VIEWS = {
    "orders": """
        SELECT order_id, customer_id, order_status,
               TRY_CAST(order_purchase_timestamp      AS TIMESTAMP) AS purchased_at,
               TRY_CAST(order_approved_at             AS TIMESTAMP) AS approved_at,
               TRY_CAST(order_delivered_carrier_date  AS TIMESTAMP) AS carrier_at,
               TRY_CAST(order_delivered_customer_date AS TIMESTAMP) AS delivered_at,
               TRY_CAST(order_estimated_delivery_date AS TIMESTAMP) AS estimated_at
        FROM read_csv('{orders}', all_varchar = true, header = true)
    """,
    "items": """
        SELECT order_id, TRY_CAST(order_item_id AS INTEGER) AS order_item_id,
               product_id, seller_id,
               TRY_CAST(price AS DOUBLE) AS price
        FROM read_csv('{items}', all_varchar = true, header = true)
    """,
    "products": """
        SELECT product_id, product_category_name
        FROM read_csv('{products}', all_varchar = true, header = true)
    """,
    "sellers": """
        SELECT seller_id, seller_state
        FROM read_csv('{sellers}', all_varchar = true, header = true)
    """,
    "customers": """
        SELECT customer_id, customer_state
        FROM read_csv('{customers}', all_varchar = true, header = true)
    """,
    "category_en": """
        SELECT product_category_name, product_category_name_english
        FROM read_csv('{category_en}', all_varchar = true, header = true)
    """,
}

# (section title, why it matters for StockTruth, SQL)
QUERIES = [
    (
        "Coverage",
        "Date range and total orders; sets the replay window and the time-compression factor.",
        """
        SELECT MIN(purchased_at) AS first_order, MAX(purchased_at) AS last_order,
               COUNT(*) AS orders, COUNT(DISTINCT customer_id) AS customers
        FROM orders
        """,
    ),
    (
        "Monthly order volume",
        "Seasonality and ramp-up; choose a stable window to replay.",
        """
        SELECT strftime(date_trunc('month', purchased_at), '%Y-%m') AS month, COUNT(*) AS orders
        FROM orders GROUP BY 1 ORDER BY 1
        """,
    ),
    (
        "Order status mix",
        "Cancellation and unavailability rates feed the OrderCancelled rules.",
        """
        SELECT order_status, COUNT(*) AS orders,
               ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
        FROM orders GROUP BY 1 ORDER BY 2 DESC
        """,
    ),
    (
        "When cancellations happen",
        "Whether cancels come before approval or after carrier handoff shapes the early-cancel logic.",
        """
        SELECT COUNT(*) AS canceled,
               COUNT(approved_at) AS approved_before_cancel,
               COUNT(carrier_at) AS reached_carrier,
               COUNT(delivered_at) AS delivered_anyway
        FROM orders WHERE order_status = 'canceled'
        """,
    ),
    (
        "Lifecycle timing, delivered orders (hours)",
        "Approval delay and pick-to-carrier time calibrate allocation backlog and shipment lag.",
        """
        WITH t AS (
            SELECT date_diff('minute', purchased_at, approved_at) / 60.0 AS purchase_to_approval,
                   date_diff('minute', approved_at, carrier_at) / 60.0  AS approval_to_carrier
            FROM orders WHERE order_status = 'delivered'
        )
        SELECT 'purchase_to_approval' AS step,
               ROUND(quantile_cont(purchase_to_approval, 0.5), 1)  AS p50,
               ROUND(quantile_cont(purchase_to_approval, 0.9), 1)  AS p90,
               ROUND(quantile_cont(purchase_to_approval, 0.99), 1) AS p99
        FROM t
        UNION ALL
        SELECT 'approval_to_carrier',
               ROUND(quantile_cont(approval_to_carrier, 0.5), 1),
               ROUND(quantile_cont(approval_to_carrier, 0.9), 1),
               ROUND(quantile_cont(approval_to_carrier, 0.99), 1)
        FROM t
        """,
    ),
    (
        "Units per order",
        "Olist has one row per unit; basket size drives hold and allocation quantities.",
        """
        WITH u AS (SELECT order_id, COUNT(*) AS units FROM items GROUP BY 1)
        SELECT CASE WHEN units >= 6 THEN '6+' ELSE CAST(units AS VARCHAR) END AS units,
               COUNT(*) AS orders, ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
        FROM u GROUP BY 1 ORDER BY 1
        """,
    ),
    (
        "Multi-product and multi-seller orders",
        "Multi-seller orders become multi-DC orders: one order, several ledger keys.",
        """
        WITH o AS (
            SELECT order_id, COUNT(DISTINCT product_id) AS products, COUNT(DISTINCT seller_id) AS sellers
            FROM items GROUP BY 1
        )
        SELECT COUNT(*) AS orders_with_items,
               ROUND(100.0 * AVG(CASE WHEN products > 1 THEN 1 ELSE 0 END), 2) AS pct_multi_product,
               ROUND(100.0 * AVG(CASE WHEN sellers > 1 THEN 1 ELSE 0 END), 2)  AS pct_multi_seller
        FROM o
        """,
    ),
    (
        "Product concentration",
        f"How much volume the top products carry; validates a {CATALOG_SIZE}-SKU catalog.",
        """
        WITH p AS (SELECT product_id, COUNT(*) AS units FROM items GROUP BY 1),
        r AS (
            SELECT units, ROW_NUMBER() OVER (ORDER BY units DESC) AS rn,
                   SUM(units) OVER () AS total,
                   SUM(units) OVER (ORDER BY units DESC ROWS UNBOUNDED PRECEDING) AS cum
            FROM p
        )
        SELECT COUNT(*) AS products,
               SUM(CASE WHEN units = 1 THEN 1 ELSE 0 END) AS sold_once,
               ROUND(100.0 * MAX(CASE WHEN rn = 100  THEN cum / total END), 1) AS top_100_pct,
               ROUND(100.0 * MAX(CASE WHEN rn = 500  THEN cum / total END), 1) AS top_500_pct,
               ROUND(100.0 * MAX(CASE WHEN rn = 1000 THEN cum / total END), 1) AS top_1000_pct,
               ROUND(100.0 * MAX(CASE WHEN rn = 2000 THEN cum / total END), 1) AS top_2000_pct
        FROM r
        """,
    ),
    (
        f"ABC classes within the top {CATALOG_SIZE} products",
        "A = first 80% of units, B = next 15%, C = last 5%; drives buffers and count frequency.",
        f"""
        WITH p AS (
            SELECT product_id, COUNT(*) AS units FROM items GROUP BY 1
            ORDER BY units DESC LIMIT {CATALOG_SIZE}
        ),
        c AS (
            SELECT units,
                   SUM(units) OVER (ORDER BY units DESC ROWS UNBOUNDED PRECEDING)
                     / SUM(units) OVER () AS cum_share
            FROM p
        )
        SELECT CASE WHEN cum_share <= 0.80 THEN 'A' WHEN cum_share <= 0.95 THEN 'B' ELSE 'C' END AS class,
               COUNT(*) AS skus, SUM(units) AS units, MIN(units) AS min_units, MAX(units) AS max_units
        FROM c GROUP BY 1 ORDER BY 1
        """,
    ),
    (
        f"Category mix of the top {CATALOG_SIZE} products",
        "Maps Olist categories to Meridian's (home, electronics accessories, beauty, sports and toys, garden).",
        f"""
        WITH top AS (
            SELECT product_id, COUNT(*) AS units FROM items GROUP BY 1
            ORDER BY units DESC LIMIT {CATALOG_SIZE}
        )
        SELECT COALESCE(e.product_category_name_english, p.product_category_name, 'unknown') AS category,
               COUNT(*) AS skus, SUM(t.units) AS units,
               ROUND(100.0 * SUM(t.units) / SUM(SUM(t.units)) OVER (), 1) AS pct_units
        FROM top t
        LEFT JOIN products p USING (product_id)
        LEFT JOIN category_en e USING (product_category_name)
        GROUP BY 1 ORDER BY units DESC LIMIT 20
        """,
    ),
    (
        "Units by seller state",
        "Seller geography becomes the 5 DCs; group states so DC sizes come out uneven, as designed.",
        """
        SELECT s.seller_state, COUNT(*) AS units,
               ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_units
        FROM items i LEFT JOIN sellers s USING (seller_id)
        GROUP BY 1 ORDER BY units DESC
        """,
    ),
    (
        "Orders by customer state (top 10)",
        "Customer regions for the order replayer.",
        """
        SELECT c.customer_state, COUNT(*) AS orders,
               ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct
        FROM orders o LEFT JOIN customers c USING (customer_id)
        GROUP BY 1 ORDER BY orders DESC LIMIT 10
        """,
    ),
    (
        "Orders by hour of day",
        "Intraday rhythm for the replayer.",
        """
        SELECT hour(purchased_at) AS hour, COUNT(*) AS orders,
               ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct
        FROM orders GROUP BY 1 ORDER BY 1
        """,
    ),
    (
        "Orders by day of week",
        "Weekly rhythm for the replayer (0 = Sunday).",
        """
        SELECT dayofweek(purchased_at) AS dow, COUNT(*) AS orders,
               ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct
        FROM orders GROUP BY 1 ORDER BY 1
        """,
    ),
    (
        "Peak days",
        "Real spike sizes (Black Friday 2017 expected) calibrate the flash-sale scenario S8.",
        """
        WITH d AS (SELECT CAST(purchased_at AS DATE) AS day, COUNT(*) AS orders FROM orders GROUP BY 1),
        m AS (SELECT median(orders) AS med FROM d)
        SELECT day, orders, ROUND(orders / med, 1) AS times_median
        FROM d, m ORDER BY orders DESC LIMIT 10
        """,
    ),
    (
        "Data quality issues",
        "Real messiness worth reproducing in the simulators, or guarding against.",
        """
        SELECT 'duplicate order_id' AS issue,
               (SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM orders) AS rows_affected
        UNION ALL SELECT 'unparseable purchase timestamp',
               (SELECT COUNT(*) FROM orders WHERE purchased_at IS NULL)
        UNION ALL SELECT 'approved before purchased',
               (SELECT COUNT(*) FROM orders WHERE approved_at < purchased_at)
        UNION ALL SELECT 'handed to carrier before approval',
               (SELECT COUNT(*) FROM orders WHERE carrier_at < approved_at)
        UNION ALL SELECT 'delivered before handed to carrier',
               (SELECT COUNT(*) FROM orders WHERE delivered_at < carrier_at)
        UNION ALL SELECT 'delivered order missing delivery date',
               (SELECT COUNT(*) FROM orders WHERE order_status = 'delivered' AND delivered_at IS NULL)
        UNION ALL SELECT 'order items with no matching order',
               (SELECT COUNT(*) FROM items i WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.order_id = i.order_id))
        UNION ALL SELECT 'products with no category',
               (SELECT COUNT(*) FROM products WHERE product_category_name IS NULL)
        UNION ALL SELECT 'orders with no items',
               (SELECT COUNT(*) FROM orders o WHERE NOT EXISTS (SELECT 1 FROM items i WHERE i.order_id = o.order_id))
        """,
    ),
]


def to_markdown(columns: list[str], rows: list[tuple]) -> str:
    def fmt(value) -> str:
        if value is None:
            return ""
        if isinstance(value, float):
            return f"{value:,.2f}"
        if isinstance(value, int):
            return f"{value:,}"
        return str(value)

    lines = ["| " + " | ".join(columns) + " |", "| " + " | ".join("---" for _ in columns) + " |"]
    lines += ["| " + " | ".join(fmt(v) for v in row) + " |" for row in rows]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data-dir", type=Path, required=True, help="Folder holding the Olist CSV files")
    parser.add_argument("--out", type=Path, default=Path("docs/data-profile.md"))
    args = parser.parse_args()

    missing = [name for name in FILES.values() if not (args.data_dir / name).exists()]
    if missing:
        raise SystemExit(f"Missing files in {args.data_dir}: {', '.join(missing)}")

    con = duckdb.connect()
    paths = {key: (args.data_dir / name).as_posix() for key, name in FILES.items()}
    for view, sql in VIEWS.items():
        con.execute(f"CREATE VIEW {view} AS {sql.format(**paths)}")

    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    sections = [
        "# Olist data profile\n",
        f"Generated {generated} by `profile_olist.py`. Used to calibrate the StockTruth simulators.\n",
    ]
    for title, why, sql in QUERIES:
        result = con.execute(sql)
        columns = [d[0] for d in result.description]
        rows = result.fetchall()
        sections.append(f"## {title}\n\n{why}\n\n{to_markdown(columns, rows)}\n")
        print(f"done: {title} ({len(rows)} rows)")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(sections), encoding="utf-8")
    print(f"\nWrote {args.out}")


if __name__ == "__main__":
    main()