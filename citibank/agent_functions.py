from .business_logic import (
    verify_identity, get_account_balance, get_recent_transactions,
    get_payment_info, make_payment, schedule_payment, manage_autopay,
    request_late_fee_waiver, update_address, update_phone, change_pin,
    get_rewards_summary, manage_card_lock, get_branch_info,
)


async def citibank_verify_identity(params):
    return verify_identity(params.get("name", ""), params.get("dob", ""), params.get("last_four", ""))

async def citibank_get_account_balance(params):
    return get_account_balance(params.get("account_id", ""))

async def citibank_get_recent_transactions(params):
    return get_recent_transactions(params.get("account_id", ""), int(params.get("count", 5)))

async def citibank_get_payment_info(params):
    return get_payment_info(params.get("account_id", ""))

async def citibank_make_payment(params):
    return make_payment(params.get("account_id", ""), float(params.get("amount", 0)), params.get("payment_method_id", ""))

async def citibank_schedule_payment(params):
    return schedule_payment(params.get("account_id", ""), float(params.get("amount", 0)), params.get("date", ""), params.get("payment_method_id", ""))

async def citibank_manage_autopay(params):
    return manage_autopay(params.get("account_id", ""), params.get("action", "enroll"), params.get("amount_type"), params.get("fixed_amount"), params.get("payment_method_id"))

async def citibank_request_late_fee_waiver(params):
    return request_late_fee_waiver(params.get("account_id", ""))

async def citibank_update_address(params):
    return update_address(params.get("account_id", ""), params.get("new_address", ""))

async def citibank_update_phone(params):
    return update_phone(params.get("account_id", ""), params.get("new_phone", ""))

async def citibank_change_pin(params):
    return change_pin(params.get("account_id", ""))

async def citibank_get_rewards_summary(params):
    return get_rewards_summary(params.get("account_id", ""))

async def citibank_manage_card_lock(params):
    return manage_card_lock(params.get("account_id", ""), params.get("action", "lock"))

async def citibank_get_branch_info(params):
    return get_branch_info()

async def transfer_to_representative(websocket, params):
    department = params.get("department", "general")
    messages = {
        "branch": "Please hold while I connect you to your local branch.",
        "customer_service_24hr": "Please hold while I transfer you to our 24-hour customer service team.",
        "fraud": "Please hold while I connect you to our fraud prevention team.",
        "general": "Please hold while I transfer you to a representative.",
    }
    message = messages.get(department, messages["general"])
    return {
        "function_response": {"status": "transferring", "department": department},
        "inject_message": {"type": "InjectAgentMessage", "message": message},
        "close_message": {"type": "close"},
    }


CITIBANK_FUNCTION_DEFINITIONS = [
    {
        "name": "verify_identity",
        "description": "Verify a customer's identity before any account access. Collect full name, date of birth, and last four digits of account number. Accept the date of birth in any spoken format (e.g. 'April 20th 1968') and convert it to YYYY-MM-DD internally before calling. If verified, use the returned account_id for ALL subsequent calls — never call this again in the same session.",
        "parameters": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Full name as spoken"},
                "dob": {"type": "string", "description": "Date of birth in YYYY-MM-DD format. Convert from however the customer states it — never ask them to say it in a specific format."},
                "last_four": {"type": "string", "description": "Last 4 digits of account number"},
            },
            "required": ["name", "dob", "last_four"],
        },
    },
    {
        "name": "get_account_balance",
        "description": "Get current account balance. Use account_id from verify_identity. Do NOT re-verify.",
        "parameters": {"type": "object", "properties": {"account_id": {"type": "string"}}, "required": ["account_id"]},
    },
    {
        "name": "get_recent_transactions",
        "description": "Get recent transactions. Use account_id from verify_identity. Read them out naturally.",
        "parameters": {
            "type": "object",
            "properties": {
                "account_id": {"type": "string"},
                "count": {"type": "integer", "default": 5, "description": "Number of transactions (default 5)"},
            },
            "required": ["account_id"],
        },
    },
    {
        "name": "get_payment_info",
        "description": "Get payment details: balance due, minimum payment, due date, autopay status, and payment methods on file. Call before make_payment or schedule_payment to know available methods.",
        "parameters": {"type": "object", "properties": {"account_id": {"type": "string"}}, "required": ["account_id"]},
    },
    {
        "name": "make_payment",
        "description": "Process an immediate payment toward the credit card balance. Call get_payment_info first to get available payment_method_ids. Confirm amount and method with customer before calling.",
        "parameters": {
            "type": "object",
            "properties": {
                "account_id": {"type": "string"},
                "amount": {"type": "number", "description": "Payment amount in dollars"},
                "payment_method_id": {"type": "string", "description": "ID from payment_methods_on_file (e.g. 'bank_001_1')"},
            },
            "required": ["account_id", "amount", "payment_method_id"],
        },
    },
    {
        "name": "schedule_payment",
        "description": "Schedule a future payment. Call get_payment_info first to get payment method IDs. Confirm date, amount, and method before calling.",
        "parameters": {
            "type": "object",
            "properties": {
                "account_id": {"type": "string"},
                "amount": {"type": "number"},
                "date": {"type": "string", "description": "Payment date in YYYY-MM-DD format"},
                "payment_method_id": {"type": "string"},
            },
            "required": ["account_id", "amount", "date", "payment_method_id"],
        },
    },
    {
        "name": "manage_autopay",
        "description": "Enroll, edit, or cancel autopay. For enroll/edit: ask which amount type (minimum, full balance, or fixed amount) and which payment method. For cancel: just call with action=cancel.",
        "parameters": {
            "type": "object",
            "properties": {
                "account_id": {"type": "string"},
                "action": {"type": "string", "enum": ["enroll", "edit", "cancel"]},
                "amount_type": {"type": "string", "enum": ["minimum", "full", "fixed"], "description": "Required for enroll/edit"},
                "fixed_amount": {"type": "number", "description": "Required if amount_type is fixed"},
                "payment_method_id": {"type": "string", "description": "Required for enroll/edit"},
            },
            "required": ["account_id", "action"],
        },
    },
    {
        "name": "request_late_fee_waiver",
        "description": "Request a one-time late fee waiver. Will inform customer if no late fee exists.",
        "parameters": {"type": "object", "properties": {"account_id": {"type": "string"}}, "required": ["account_id"]},
    },
    {
        "name": "update_address",
        "description": "Update the mailing address on file. Confirm the full new address with the customer before calling.",
        "parameters": {
            "type": "object",
            "properties": {
                "account_id": {"type": "string"},
                "new_address": {"type": "string", "description": "Full new mailing address"},
            },
            "required": ["account_id", "new_address"],
        },
    },
    {
        "name": "update_phone",
        "description": "Update the phone number on file. Confirm the new number with the customer before calling.",
        "parameters": {
            "type": "object",
            "properties": {
                "account_id": {"type": "string"},
                "new_phone": {"type": "string"},
            },
            "required": ["account_id", "new_phone"],
        },
    },
    {
        "name": "change_pin",
        "description": "Change the card PIN. Ask the customer for their new 4-digit PIN and confirm it before calling. Do not store or repeat the PIN back.",
        "parameters": {"type": "object", "properties": {"account_id": {"type": "string"}}, "required": ["account_id"]},
    },
    {
        "name": "get_rewards_summary",
        "description": "Get ThankYou rewards points balance and estimated cash value.",
        "parameters": {"type": "object", "properties": {"account_id": {"type": "string"}}, "required": ["account_id"]},
    },
    {
        "name": "manage_card_lock",
        "description": "Lock or unlock the card using Quicklock. Lock prevents new purchases immediately. Unlock restores normal use.",
        "parameters": {
            "type": "object",
            "properties": {
                "account_id": {"type": "string"},
                "action": {"type": "string", "enum": ["lock", "unlock"]},
            },
            "required": ["account_id", "action"],
        },
    },
    {
        "name": "get_branch_info",
        "description": "Get branch hours, address, and phone numbers.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "transfer_to_representative",
        "description": "Transfer to a live representative — for branch connection, 24-hour service, fraud, or anything the automated system can't handle.",
        "parameters": {
            "type": "object",
            "properties": {
                "department": {"type": "string", "enum": ["branch", "customer_service_24hr", "fraud", "general"]},
            },
            "required": ["department"],
        },
    },
    {
        "name": "end_call",
        "description": "End the call when the customer is done.",
        "parameters": {
            "type": "object",
            "properties": {"farewell_type": {"type": "string", "enum": ["thanks", "general", "help"]}},
            "required": ["farewell_type"],
        },
    },
]

CITIBANK_FUNCTION_MAP = {
    "verify_identity": citibank_verify_identity,
    "get_account_balance": citibank_get_account_balance,
    "get_recent_transactions": citibank_get_recent_transactions,
    "get_payment_info": citibank_get_payment_info,
    "make_payment": citibank_make_payment,
    "schedule_payment": citibank_schedule_payment,
    "manage_autopay": citibank_manage_autopay,
    "request_late_fee_waiver": citibank_request_late_fee_waiver,
    "update_address": citibank_update_address,
    "update_phone": citibank_update_phone,
    "change_pin": citibank_change_pin,
    "get_rewards_summary": citibank_get_rewards_summary,
    "manage_card_lock": citibank_manage_card_lock,
    "get_branch_info": citibank_get_branch_info,
    "transfer_to_representative": transfer_to_representative,
}
