import random
from datetime import datetime, timedelta
import pathlib
import json

FIRST_NAMES = ["Emily", "Marcus", "Sofia", "David", "Rachel", "James", "Aisha", "Carlos", "Mei", "Tyler"]
LAST_NAMES = ["Harper", "Johnson", "Patel", "Kim", "Torres", "Williams", "Davis", "Martinez", "Chen", "Anderson"]

MERCHANTS_DEBIT = [
    ("Starbucks", -5.75), ("Amazon.com", -67.43), ("Whole Foods Market", -124.18),
    ("Netflix", -15.99), ("Shell Gas Station", -58.22), ("CVS Pharmacy", -23.47),
    ("Target", -89.61), ("Uber", -18.40), ("Spotify", -9.99), ("Chipotle", -14.25),
    ("Walmart", -143.87), ("Apple Store", -299.00), ("T-Mobile", -85.00),
    ("Trader Joe's", -76.33), ("Best Buy", -199.99), ("Verizon", -95.00),
    ("Home Depot", -247.85), ("Publix", -112.44), ("Panera Bread", -16.80),
    ("Cheesecake Factory", -87.30),
]

MERCHANTS_CREDIT = [
    "Direct Deposit - Payroll",
    "Zelle Transfer",
    "ACH Deposit",
]

BRANCH_INFO = {
    "name": "Citibank - Aventura",
    "address": "2750 NE 199th St, Aventura, FL 33180",
    "hours": "Monday through Friday, 10 AM to 5 PM, and Saturday, 10 AM to 2 PM",
    "phone": "1-800-374-9700",
    "customer_service_24hr": "1-888-248-4226",
}


def generate_citibank_data():
    accounts = []

    name_pool = [(f, l) for f in FIRST_NAMES for l in LAST_NAMES]
    random.shuffle(name_pool)

    for i in range(5):
        first, last = name_pool[i]
        name = f"{first} {last}"

        # Random DOB (ages 25-65)
        days_ago = random.randint(25 * 365, 65 * 365)
        dob = (datetime.now() - timedelta(days=days_ago)).strftime("%Y-%m-%d")

        last_four = str(random.randint(1000, 9999))
        balance = round(random.uniform(500, 25000), 2)
        account_type = random.choice(["Checking", "Checking", "Savings"])

        # Generate transactions: 1 payroll + 7 debits
        transactions = []

        payroll_amount = round(random.uniform(2200, 4500), 2)
        pay_date = (datetime.now() - timedelta(days=random.randint(1, 14))).strftime("%Y-%m-%d")
        transactions.append({
            "date": pay_date,
            "description": "Direct Deposit - Payroll",
            "amount": payroll_amount,
        })

        debit_pool = random.sample(MERCHANTS_DEBIT, 7)
        for desc, base_amt in debit_pool:
            date = (datetime.now() - timedelta(days=random.randint(1, 30))).strftime("%Y-%m-%d")
            amt = round(base_amt + random.uniform(-5, 5), 2)
            transactions.append({"date": date, "description": desc, "amount": amt})

        transactions.sort(key=lambda t: t["date"], reverse=True)

        accounts.append({
            "id": f"CITI{i+1:04d}",
            "name": name,
            "dob": dob,
            "last_four": last_four,
            "balance": balance,
            "account_type": account_type,
            "transactions": transactions,
        })

    data = {"accounts": accounts, "branch_info": BRANCH_INFO}

    # Save to file
    output_dir = pathlib.Path("mock_data_outputs")
    output_dir.mkdir(exist_ok=True)
    for f in output_dir.glob("citibank_*.json"):
        try:
            f.unlink()
        except Exception:
            pass
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    with open(output_dir / f"citibank_{timestamp}.json", "w") as fh:
        json.dump(data, fh, indent=2)

    return data


# Module-level mutable state so regeneration is reflected everywhere
_state = {"data": None}


def get_citibank_data():
    if _state["data"] is None:
        _state["data"] = generate_citibank_data()
    return _state["data"]


def regenerate_citibank_data():
    _state["data"] = generate_citibank_data()
    return _state["data"]


def verify_identity(name: str, dob: str, last_four: str):
    """Fuzzy name match + exact DOB + exact last-four."""
    data = get_citibank_data()
    input_tokens = set(name.lower().strip().split())

    for account in data["accounts"]:
        stored_tokens = set(account["name"].lower().split())
        name_match = input_tokens.issubset(stored_tokens) or stored_tokens.issubset(input_tokens)
        dob_match = account["dob"] == dob.strip()
        last_four_match = account["last_four"] == last_four.strip()

        if name_match and dob_match and last_four_match:
            return {
                "verified": True,
                "account_id": account["id"],
                "name": account["name"],
            }

    return {
        "verified": False,
        "error": "Identity could not be verified. Please double-check the name, date of birth, and last four digits.",
    }


def get_account_balance(account_id: str):
    data = get_citibank_data()
    account = next((a for a in data["accounts"] if a["id"] == account_id), None)
    if not account:
        return {"error": "Account not found"}
    return {
        "account_id": account_id,
        "balance": account["balance"],
        "account_type": account["account_type"],
        "formatted_balance": f"${account['balance']:,.2f}",
    }


def get_recent_transactions(account_id: str, count: int = 5):
    data = get_citibank_data()
    account = next((a for a in data["accounts"] if a["id"] == account_id), None)
    if not account:
        return {"error": "Account not found"}
    txns = account["transactions"][:count]
    return {"account_id": account_id, "transactions": txns, "count": len(txns)}


def get_branch_info():
    return get_citibank_data()["branch_info"]
