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
    parser = argparse.ArgumentParser(description="Bulk upload faculty from Excel")
    parser.add_argument("--excel", required=True, help="Path to faculty.xlsx")
    args = parser.parse_args()

    client = MongoClient(os.getenv("MONGO_URI"))
    db = client[os.getenv("DB_NAME")]

    df = pd.read_excel(args.excel)

    for _, row in df.iterrows():
        email = str(row["email"]).strip().lower()
        role_hint = str(row.get("type", "")).strip().lower()
        user_doc = {
            "name": str(row["Name"]).strip(),
            "email": email,
            "contact": None,
            "idCode": str(row["idCode"]).strip(),
            "department": str(row["department"]).strip(),
            "designation": str(row["designation"]).strip(),
            "primary_type": "faculty",
            "is_active": True,
            "permission_overrides": [],
            "meta": {"bulk_role_hint": role_hint} if role_hint else {},
            "created_at": now(),
            "updated_at": now(),
        }
        db.users.update_one({"email": email}, {"$set": user_doc}, upsert=True)

    print("Faculty bulk upload complete.")

if __name__ == "__main__":
    main()
