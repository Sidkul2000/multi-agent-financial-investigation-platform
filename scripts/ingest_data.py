"""
Kaggle Fraud Detection Dataset Ingestion Script (Optimized with COPY).

Uses PostgreSQL COPY command for 10-100x faster bulk loading.
CSV → Postgres COPY → DB (validation after, not per-row).

Dataset: https://www.kaggle.com/mlg-ulb/creditcardfraud

Usage:
    python scripts/ingest_data.py --csv-path data/raw/creditcard.csv
    python scripts/ingest_data.py --csv-path data/raw/creditcard.csv --limit 10000
"""

import argparse
import csv
import io
import json
import sys
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.config import settings
import psycopg2


def generate_merchant_category(amount: float) -> str:
    """Generate a merchant category based on transaction amount."""
    if amount < 10:
        return "convenience_store"
    elif amount < 50:
        return "restaurant"
    elif amount < 100:
        return "retail"
    elif amount < 500:
        return "electronics"
    elif amount < 1000:
        return "travel"
    else:
        return "luxury_goods"


def generate_merchant_name(category: str, index: int) -> str:
    """Generate a merchant name based on category."""
    merchants = {
        "convenience_store": f"QuickMart #{index % 100}",
        "restaurant": f"Dine & Wine #{index % 50}",
        "retail": f"ShopNow #{index % 75}",
        "electronics": f"TechWorld #{index % 30}",
        "travel": f"TravelCo #{index % 20}",
        "luxury_goods": f"Luxury Boutique #{index % 10}",
    }
    return merchants.get(category, f"Merchant #{index}")


def ingest_kaggle_dataset_fast(
    csv_path: Path,
    limit: int = None,
) -> None:
    """
    Ingest Kaggle credit card fraud dataset using PostgreSQL COPY.

    This is 10-100x faster than ORM inserts.

    Args:
        csv_path: Path to the CSV file
        limit: Maximum number of records to ingest (None for all)
    """
    if not csv_path.exists():
        print(f"Error: CSV file not found at {csv_path}")
        sys.exit(1)

    print(f"Fast ingestion using PostgreSQL COPY")
    print(f"CSV file: {csv_path}")
    if limit:
        print(f"Limit: {limit} records")
    print("=" * 60)

    start_time = time.time()

    # Connect directly to PostgreSQL
    conn = psycopg2.connect(settings.postgres_uri)
    conn.autocommit = False
    cursor = conn.cursor()

    try:
        # Base timestamp (start 90 days ago)
        base_timestamp = datetime.utcnow() - timedelta(days=90)

        # Prepare data in memory
        print("Reading and transforming CSV...")
        buffer = io.StringIO()
        total_processed = 0
        total_fraud = 0

        with open(csv_path, "r") as f:
            reader = csv.DictReader(f)

            # Verify expected columns
            expected_columns = {"Time", "Amount", "Class"}
            if not expected_columns.issubset(set(reader.fieldnames or [])):
                print(f"Error: CSV missing required columns. Expected: {expected_columns}")
                print(f"Found: {reader.fieldnames}")
                sys.exit(1)

            for i, row in enumerate(reader):
                if limit and total_processed >= limit:
                    break

                # Parse row
                time_offset = float(row["Time"])
                amount = float(row["Amount"])
                is_fraud = bool(int(row["Class"]))

                # Generate timestamp
                timestamp = base_timestamp + timedelta(seconds=time_offset)

                # Generate synthetic merchant info
                merchant_category = generate_merchant_category(amount)
                merchant = generate_merchant_name(merchant_category, i)

                # Collect PCA features in metadata
                pca_features = {f"V{j}": float(row[f"V{j}"]) for j in range(1, 29)}
                metadata = {
                    "pca_features": pca_features,
                    "source": "kaggle_creditcard_fraud",
                    "original_index": i,
                }

                # Generate account_id (distribute across 1000 accounts)
                account_id = f"ACC{(i % 1000):04d}"

                # Generate UUID
                tx_id = str(uuid.uuid4())

                # Current timestamp for created_at/updated_at
                now = datetime.utcnow()

                # Write to buffer in PostgreSQL COPY format (tab-separated)
                # Columns: id, account_id, amount, merchant, merchant_category, category,
                #          timestamp, is_fraud, transaction_metadata, created_at, updated_at
                buffer.write(f"{tx_id}\t")
                buffer.write(f"{account_id}\t")
                buffer.write(f"{amount}\t")
                buffer.write(f"{merchant}\t")
                buffer.write(f"{merchant_category}\t")
                buffer.write(f"{merchant_category}\t")  # category = merchant_category
                buffer.write(f"{timestamp.isoformat()}\t")
                buffer.write(f"{'t' if is_fraud else 'f'}\t")
                buffer.write(f"{json.dumps(metadata)}\t")
                buffer.write(f"{now.isoformat()}\t")
                buffer.write(f"{now.isoformat()}\n")

                total_processed += 1
                if is_fraud:
                    total_fraud += 1

                # Progress indicator
                if total_processed % 10000 == 0:
                    elapsed = time.time() - start_time
                    rate = total_processed / elapsed
                    print(f"  Processed {total_processed:,} rows ({rate:.0f} rows/sec)")

        print(f"\nTransformed {total_processed:,} rows in {time.time() - start_time:.2f}s")
        print("=" * 60)

        # Bulk load using COPY
        print("Bulk loading into PostgreSQL...")
        copy_start = time.time()

        buffer.seek(0)  # Reset buffer to beginning

        # Use COPY FROM with the buffer
        cursor.copy_expert(
            sql="""
                COPY transactions (
                    id, account_id, amount, merchant, merchant_category, category,
                    timestamp, is_fraud, transaction_metadata, created_at, updated_at
                )
                FROM STDIN
                WITH (FORMAT TEXT, DELIMITER E'\\t', NULL '')
            """,
            file=buffer,
        )

        conn.commit()
        copy_time = time.time() - copy_start

        print(f"Loaded {total_processed:,} transactions in {copy_time:.2f}s")
        print(f"Load rate: {total_processed / copy_time:,.0f} rows/sec")
        print("=" * 60)

        # Validation
        print("Validating data...")

        # Count total records
        cursor.execute("SELECT COUNT(*) FROM transactions")
        db_count = cursor.fetchone()[0]
        print(f"  Total transactions in DB: {db_count:,}")

        # Count fraud vs legitimate
        cursor.execute("""
            SELECT
                is_fraud,
                COUNT(*) as count,
                ROUND(AVG(amount), 2) as avg_amount,
                ROUND(MIN(amount), 2) as min_amount,
                ROUND(MAX(amount), 2) as max_amount
            FROM transactions
            GROUP BY is_fraud
        """)

        for row in cursor.fetchall():
            is_fraud, count, avg_amt, min_amt, max_amt = row
            fraud_label = "Fraud" if is_fraud else "Legitimate"
            pct = (count / db_count) * 100
            print(f"  {fraud_label}: {count:,} ({pct:.2f}%)")
            print(f"    Avg amount: ${avg_amt}, Range: ${min_amt} - ${max_amt}")

        # Sample validation
        cursor.execute("SELECT COUNT(*) FROM transactions WHERE transaction_metadata IS NULL")
        null_count = cursor.fetchone()[0]
        if null_count > 0:
            print(f"  WARNING: {null_count} transactions with NULL metadata")

        print("=" * 60)

        total_time = time.time() - start_time
        print(f"\nIngestion complete!")
        print(f"Total time: {total_time:.2f}s")
        print(f"Overall rate: {total_processed / total_time:,.0f} rows/sec")
        print(f"Total transactions: {total_processed:,}")
        print(f"Fraud transactions: {total_fraud:,} ({total_fraud/total_processed*100:.2f}%)")
        print(f"Legitimate transactions: {total_processed - total_fraud:,} ({(total_processed - total_fraud)/total_processed*100:.2f}%)")

    except Exception as e:
        print(f"Error during ingestion: {e}")
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Fast ingest of Kaggle credit card fraud dataset using PostgreSQL COPY"
    )
    parser.add_argument(
        "--csv-path",
        type=Path,
        default=Path("data/raw/creditcard.csv"),
        help="Path to the Kaggle creditcard.csv file",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of records to ingest (default: all)",
    )

    args = parser.parse_args()

    ingest_kaggle_dataset_fast(
        csv_path=args.csv_path,
        limit=args.limit,
    )


if __name__ == "__main__":
    main()
