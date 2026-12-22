import re
import sys
from pathlib import Path
import duckdb

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

DB_PATH = Path("data/processed/zippto.duckdb")
SQL_PATH = Path("sql/12_questions.sql")
OUT_MD = Path("report/q12_results.md")

sql_raw = SQL_PATH.read_text(encoding="utf-8")
blocks = re.split(r"-- === (Q\d+) ===", sql_raw)
fence = chr(96) * 3

con = duckdb.connect(str(DB_PATH), read_only=True)
md_lines = ["# M3: The 12 Business Questions (SQL Outputs)", ""]

for i in range(1, len(blocks), 2):
    q_label = blocks[i].strip()
    q_body = blocks[i + 1].strip()
    print(f"\n=== {q_label} ===")
    df = con.execute(q_body).fetchdf()
    print(df.to_string(index=False))

    md_lines.append(f"## {q_label}")
    cols = list(df.columns)
    md_lines.append("| " + " | ".join(cols) + " |")
    md_lines.append("| " + " | ".join(["---"] * len(cols)) + " |")
    for _, row in df.iterrows():
        md_lines.append("| " + " | ".join(str(row[c]) for c in cols) + " |")
    md_lines.append("")
    md_lines.append(fence + "sql")
    md_lines.append(q_body)
    md_lines.append(fence)
    md_lines.append("")

naive_ref = con.execute("""
    SELECT
        is_night,
        COUNT(*) AS refund_rows,
        ROUND(ABS(SUM(refund_gmv)), 2) AS refund_gmv
    FROM (
        SELECT (EXTRACT(HOUR FROM refund_ts_ist) < 4) AS is_night, refund_gmv
        FROM refunds_clean
        WHERE refund_ts_ist >= TIMESTAMP '2026-09-28 00:00:00'
    )
    GROUP BY is_night
    ORDER BY is_night DESC
""").fetchdf()
print("\n=== DIAGNOSTIC: NAIVE REFUND TIMESTAMP (6h LAG TRAP) ===")
print(naive_ref.to_string(index=False))

naive_utc = con.execute("""
    SELECT
        COUNT(*) FILTER (WHERE d.is_night) AS true_ist_night_orders,
        COUNT(*) FILTER (
            WHERE EXTRACT(HOUR FROM CAST(REPLACE(REPLACE(o.created_at_raw, 'T', ' '), 'Z', '') AS TIMESTAMP)) < 4
        ) AS raw_hour_night_orders
    FROM orders_delivered_clean d
    JOIN orders_dedup o ON d.order_id = o.order_id
    WHERE d.is_post_launch = TRUE
""").fetchdf()
print("\n=== DIAGNOSTIC: IF UTC->IST CONVERSION WERE SKIPPED ===")
print(naive_utc.to_string(index=False))

OUT_MD.parent.mkdir(parents=True, exist_ok=True)
OUT_MD.write_text("\n".join(md_lines), encoding="utf-8")
print(f"\nSaved markdown report to {OUT_MD}")
con.close()