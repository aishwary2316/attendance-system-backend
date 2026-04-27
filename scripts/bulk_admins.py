import os
import argparse
import pandas as pd
from pymongo import MongoClient
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()

def now():
    return datetime.now()

def main():
    parser = argparse.ArgumentParser(description="Bulk upload admins from Excel")
    parser.add_argument("--excel", required=True, help="Path to admins.xlsx")
    args = parser.parse_args()

    client = MongoClient(os.getenv("MONGO_URI"))
    db = client[os.getenv("DB_NAME")]

    df = pd.read_excel(args.excel)

    for _, row in df.iterrows():
        email = str(row["email"]).strip().lower()
        user_doc = {
            "name": str(row["name"]).strip(),
            "email": email,
            "contact": str(row["contact"]).strip() if "contact" in df.columns and not pd.isna(row.get("contact")) else None,
            "primary_type": "admin",
            "department": str(row["department"]).strip() if "department" in df.columns and not pd.isna(row.get("department")) else None,
            "designation": str(row["designation"]).strip() if "designation" in df.columns and not pd.isna(row.get("designation")) else None,
            "is_active": True,
            "permission_overrides": [],
            "created_at": now(),
            "updated_at": now(),
        }
        db.users.update_one({"email": email}, {"$set": user_doc}, upsert=True)

    print("Admin bulk upload complete.")

if __name__ == "__main__":
    main()
