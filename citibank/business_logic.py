import random
import math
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

FAKE_ADDRESSES = [
    "142 Brickell Ave, Miami, FL 33131",
    "8800 SW 107th Ave, Miami, FL 33176",
    "3301 NE 1st Ave, Miami, FL 33137",
    "19999 Biscayne Blvd, Aventura, FL 33180",
    "550 Biltmore Way, Coral Gables, FL 33134",
]

BANK_NAMES = ["Chase", "Wells Fargo", "Bank of America", "TD Bank", "SunTrust"]

# The demo is branded Acme Bank (configs/citibank.json). DO NOT put a real bank's
# name, branch address or phone numbers here: the agent reads them out to callers.
# 555-01xx numbers are reserved for fiction.
BRANCH_INFO = {
    "name": "Acme Bank - Aventura",
    "address": "100 Acme Plaza, Aventura, FL 33180",
    "hours": "Monday through Friday, 10 AM to 5 PM, and Saturday, 10 AM to 2 PM",
    "phone": "1-800-555-0142",
    "customer_service_24hr": "1-888-555-0199",
}


def generate_citibank_data():
    accounts = []
    name_pool = [(f, l) for f in FIRST_NAMES for l in LAST_NAMES]
    random.shuffle(name_pool)

    for i in range(5):
        first, last = name_pool[i]
        name = f"{first} {last}"

        days_ago = random.randint(25 * 365, 65 * 365)
        dob = (datetime.now() - timedelta(days=days_ago)).strftime("%Y-%m-%d")
        last_four = str(random.randint(1000, 9999))
        balance = round(random.uniform(500, 25000), 2)
        account_type = random.choice(["Checking", "Checking", "Savings"])

        # Transactions
        transactions = []
        payroll_amount = round(random.uniform(2200, 4500), 2)
        pay_date = (datetime.now() - timedelta(days=random.randint(1, 14))).strftime("%Y-%m-%d")
        transactions.append({"date": pay_date, "description": "Direct Deposit - Payroll", "amount": payroll_amount})
        for desc, base_amt in random.sample(MERCHANTS_DEBIT, 7):
            date = (datetime.now() - timedelta(days=random.randint(1, 30))).strftime("%Y-%m-%d")
            transactions.append({"date": date, "description": desc, "amount": round(base_amt + random.uniform(-5, 5), 2)})
        transactions.sort(key=lambda t: t["date"], reverse=True)

        # Payment info
        balance_due = round(random.uniform(200, 5000), 2)
        minimum_payment = round(max(25.0, balance_due * 0.02), 2)
        due_date = (datetime.now() + timedelta(days=random.randint(8, 25))).strftime("%Y-%m-%d")
        last_pay_days = random.randint(10, 35)
        last_payment = {
            "amount": round(random.uniform(50, 500), 2),
            "date": (datetime.now() - timedelta(days=last_pay_days)).strftime("%Y-%m-%d"),
        }

        # Autopay
        autopay_enrolled = random.random() < 0.4
        autopay = {
            "enrolled": autopay_enrolled,
            "amount_type": random.choice(["minimum", "full", "fixed"]) if autopay_enrolled else None,
            "fixed_amount": round(random.uniform(100, 300), 2) if autopay_enrolled else None,
            "payment_method": f"bank_{i+1:03d}_1" if autopay_enrolled else None,
        }

        # Payment methods (bank accounts on file)
        num_banks = random.randint(1, 2)
        payment_methods = []
        used_banks = random.sample(BANK_NAMES, num_banks)
        for j, bank in enumerate(used_banks):
            payment_methods.append({
                "id": f"bank_{i+1:03d}_{j+1}",
                "name": f"{bank} Checking",
                "last_four": str(random.randint(1000, 9999)),
            })

        # Rewards
        rewards_points = random.randint(1000, 75000)
        rewards_pending = random.randint(0, 2000)

        # Late fee (20% chance)
        late_fee = 39.00 if random.random() < 0.2 else 0.00

        accounts.append({
            "id": f"CITI{i+1:04d}",
            "name": name,
            "dob": dob,
            "last_four": last_four,
            "balance": balance,
            "account_type": account_type,
            "transactions": transactions,
            # Payment
            "balance_due": balance_due,
            "minimum_payment": minimum_payment,
            "payment_due_date": due_date,
            "last_payment": last_payment,
            "autopay": autopay,
            "payment_methods": payment_methods,
            # Rewards
            "rewards_points": rewards_points,
            "rewards_pending": rewards_pending,
            # Contact
            "address": random.choice(FAKE_ADDRESSES),
            "phone": f"{random.randint(200,999)}-{random.randint(200,999)}-{random.randint(1000,9999)}",
            # Card
            "card_locked": False,
            "late_fee": late_fee,
        })

    data = {"accounts": accounts, "branch_info": BRANCH_INFO}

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


_state = {"data": None}


def get_citibank_data():
    if _state["data"] is None:
        _state["data"] = generate_citibank_data()
    return _state["data"]


def regenerate_citibank_data():
    _state["data"] = generate_citibank_data()
    return _state["data"]


def _get_account(account_id):
    data = get_citibank_data()
    account = next((a for a in data["accounts"] if a["id"] == account_id), None)
    return account


def verify_identity(name: str, dob: str, last_four: str):
    data = get_citibank_data()
    input_tokens = set(name.lower().strip().split())
    for account in data["accounts"]:
        stored_tokens = set(account["name"].lower().split())
        name_match = input_tokens.issubset(stored_tokens) or stored_tokens.issubset(input_tokens)
        if name_match and account["dob"] == dob.strip() and account["last_four"] == last_four.strip():
            return {"verified": True, "account_id": account["id"], "name": account["name"]}
    return {"verified": False, "error": "Identity could not be verified. Please double-check the name, date of birth, and last four digits."}


def get_account_balance(account_id: str):
    account = _get_account(account_id)
    if not account:
        return {"error": "Account not found"}
    return {
        "account_id": account_id,
        "balance": account["balance"],
        "account_type": account["account_type"],
        "formatted_balance": f"${account['balance']:,.2f}",
    }


def get_recent_transactions(account_id: str, count: int = 5):
    account = _get_account(account_id)
    if not account:
        return {"error": "Account not found"}
    txns = account["transactions"][:count]
    return {"account_id": account_id, "transactions": txns, "count": len(txns)}


def get_payment_info(account_id: str):
    account = _get_account(account_id)
    if not account:
        return {"error": "Account not found"}
    pm_list = [f"{p['name']} ending in {p['last_four']} (id: {p['id']})" for p in account["payment_methods"]]
    return {
        "balance_due": account["balance_due"],
        "minimum_payment": account["minimum_payment"],
        "payment_due_date": account["payment_due_date"],
        "last_payment": account["last_payment"],
        "late_fee": account["late_fee"],
        "autopay": account["autopay"],
        "payment_methods_on_file": pm_list,
    }


def make_payment(account_id: str, amount: float, payment_method_id: str):
    account = _get_account(account_id)
    if not account:
        return {"error": "Account not found"}
    pm = next((p for p in account["payment_methods"] if p["id"] == payment_method_id), None)
    if not pm:
        return {"error": "Payment method not found. Available: " + ", ".join(p["id"] for p in account["payment_methods"])}
    amount = round(amount, 2)
    if amount <= 0:
        return {"error": "Payment amount must be greater than zero"}
    account["balance_due"] = round(max(0, account["balance_due"] - amount), 2)
    account["last_payment"] = {"amount": amount, "date": datetime.now().strftime("%Y-%m-%d")}
    account["transactions"].insert(0, {"date": datetime.now().strftime("%Y-%m-%d"), "description": f"Payment - Thank You ({pm['name']})", "amount": amount})
    return {
        "success": True,
        "amount_paid": f"${amount:,.2f}",
        "payment_method": f"{pm['name']} ending in {pm['last_four']}",
        "new_balance_due": f"${account['balance_due']:,.2f}",
        "confirmation_number": f"PAY{random.randint(100000, 999999)}",
    }


def schedule_payment(account_id: str, amount: float, date: str, payment_method_id: str):
    account = _get_account(account_id)
    if not account:
        return {"error": "Account not found"}
    pm = next((p for p in account["payment_methods"] if p["id"] == payment_method_id), None)
    if not pm:
        return {"error": "Payment method not found"}
    return {
        "success": True,
        "scheduled_amount": f"${amount:,.2f}",
        "scheduled_date": date,
        "payment_method": f"{pm['name']} ending in {pm['last_four']}",
        "confirmation_number": f"SCH{random.randint(100000, 999999)}",
    }


def manage_autopay(account_id: str, action: str, amount_type: str = None, fixed_amount: float = None, payment_method_id: str = None):
    account = _get_account(account_id)
    if not account:
        return {"error": "Account not found"}
    if action == "cancel":
        account["autopay"] = {"enrolled": False, "amount_type": None, "fixed_amount": None, "payment_method": None}
        return {"success": True, "message": "Autopay has been cancelled."}
    amount_type = amount_type or "minimum"
    if amount_type not in ("minimum", "full", "fixed"):
        return {"error": f"Unknown autopay amount type: {amount_type}"}
    if amount_type == "fixed":
        try:
            fixed_amount = float(fixed_amount)
        except (TypeError, ValueError):
            return {"error": "A fixed autopay amount is required for the fixed amount type."}
        if not math.isfinite(fixed_amount) or fixed_amount <= 0:
            return {"error": "The fixed autopay amount must be greater than zero."}
    else:
        fixed_amount = None
    pm = next((p for p in account["payment_methods"] if p["id"] == payment_method_id), None) if payment_method_id else None
    if not pm and account["payment_methods"]:
        pm = account["payment_methods"][0]
    account["autopay"] = {
        "enrolled": True,
        "amount_type": amount_type,
        "fixed_amount": fixed_amount,
        "payment_method": pm["id"] if pm else None,
    }
    desc = f"${fixed_amount:,.2f}" if amount_type == "fixed" else {"minimum": "minimum payment", "full": "full balance"}[amount_type]
    return {
        "success": True,
        "message": f"Autopay {'enrolled' if action == 'enroll' else 'updated'} for {desc} from {pm['name']} ending in {pm['last_four']}." if pm else f"Autopay set to {desc}.",
    }


def request_late_fee_waiver(account_id: str):
    account = _get_account(account_id)
    if not account:
        return {"error": "Account not found"}
    if account["late_fee"] == 0:
        return {"success": False, "message": "No late fee found on this account."}
    fee = account["late_fee"]
    account["late_fee"] = 0.00
    account["balance_due"] = round(max(0, account["balance_due"] - fee), 2)
    return {"success": True, "message": f"Late fee of ${fee:.2f} has been waived. This is a one-time courtesy waiver."}


def update_address(account_id: str, new_address: str):
    account = _get_account(account_id)
    if not account:
        return {"error": "Account not found"}
    old = account["address"]
    account["address"] = new_address
    return {"success": True, "old_address": old, "new_address": new_address, "message": "Address updated successfully. Allow 5-7 business days for mail to reflect the change."}


def update_phone(account_id: str, new_phone: str):
    account = _get_account(account_id)
    if not account:
        return {"error": "Account not found"}
    old = account["phone"]
    account["phone"] = new_phone
    return {"success": True, "old_phone": old, "new_phone": new_phone, "message": "Phone number updated successfully."}


def change_pin(account_id: str):
    account = _get_account(account_id)
    if not account:
        return {"error": "Account not found"}
    return {"success": True, "message": "PIN changed successfully. Your new PIN is active immediately.", "confirmation_number": f"PIN{random.randint(100000, 999999)}"}


def get_rewards_summary(account_id: str):
    account = _get_account(account_id)
    if not account:
        return {"error": "Account not found"}
    return {
        "rewards_points": account["rewards_points"],
        "pending_points": account["rewards_pending"],
        "total_available": account["rewards_points"],
        "estimated_cash_value": f"${account['rewards_points'] / 100:.2f}",
        "message": f"You have {account['rewards_points']:,} ThankYou points available, with {account['rewards_pending']:,} pending.",
    }


def manage_card_lock(account_id: str, action: str):
    account = _get_account(account_id)
    if not account:
        return {"error": "Account not found"}
    if action == "lock":
        account["card_locked"] = True
        return {"success": True, "card_locked": True, "message": "Your card has been locked. No new purchases will be authorized. You can unlock it at any time."}
    else:
        account["card_locked"] = False
        return {"success": True, "card_locked": False, "message": "Your card has been unlocked and is ready to use."}


def get_branch_info():
    return get_citibank_data()["branch_info"]
