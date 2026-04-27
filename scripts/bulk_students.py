import os
import argparse
import pandas as pd
from pathlib import Path
from pymongo import MongoClient
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()

def now():
    return datetime.now()

# 🎯 Function to extract batch, department, branch from roll
def parse_roll(roll):
    roll = str(roll).strip()

    # Batch (first 2 digits → 20XX)
    year_prefix = int(roll[:2])
    batch = f"20{year_prefix}"

    # Department/Branch code (digits 6 & 7 → index 5:7)
    code = roll[5:7]

    mapping = {
        "10": ("CSE", "CSE"),
        "20": ("ECE", "ECE"),
        "30": ("CSE", "AIDS"),
        "40": ("ECE", "VLSI"),
        "50": ("CSE", "CS"),
        "60": ("CSE", "QT"),
    }

    department, branch = mapping.get(code, ("UNKNOWN", "UNKNOWN"))

    return batch, department, branch


def main():
    parser = argparse.ArgumentParser(description="Bulk upload students from Excel")
    parser.add_argument("--excel", required=True, help="Path to students.xlsx")
    parser.add_argument("--dataset-root", default="app/dataset/students", help="Dataset root folder")
    args = parser.parse_args()

    client = MongoClient(os.getenv("MONGO_URI"))
    db = client[os.getenv("DB_NAME")]

    df = pd.read_excel(args.excel)
    df.columns = df.columns.str.strip().str.replace('\n', '').str.lower()
    print("COLUMNS RAW:")
    for col in df.columns:
        print(repr(col))

    root = Path(args.dataset_root)

    for _, row in df.iterrows():
        roll = str(row["roll"]).strip()

        # 🎯 Extract derived values
        batch, department, branch = parse_roll(roll)

        user_doc = {
            "name": str(row["name"]).strip(),
            "email": str(row["email"]).strip().lower(),
            "contact": str(row["contact"]).strip() if not pd.isna(row.get("Contact")) else None,
            "roll": roll,
            "batch": batch,
            "department": department,
            "branch": branch,
            "primary_type": "student",
            "is_active": True,
            "permission_overrides": [],
            "created_at": now(),
            "updated_at": now(),
        }

        # 🔄 Upsert user
        db.users.update_one(
            {"email": user_doc["email"]},
            {"$set": user_doc},
            upsert=True
        )

        # 📂 Handle images
        folder = root / roll
        if folder.exists():
            for img in folder.iterdir():
                if img.is_file():
                    db.media_assets.update_one(
                        {"roll": roll, "path": str(img)},
                        {"$set": {
                            "roll": roll,
                            "file_name": img.name,
                            "path": str(img),
                            "mime_type": "image/jpeg",
                            "uploaded_at": now(),
                            "kind": "student_face",
                            "source": "bulk_import"
                        }},
                        upsert=True
                    )
        print(f"Processed: {roll}")

    print("Student bulk upload complete.")


if __name__ == "__main__":
    main()