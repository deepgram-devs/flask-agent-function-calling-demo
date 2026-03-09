import json
from .business_logic import (
    verify_identity,
    get_account_balance,
    get_recent_transactions,
    get_branch_info,
)


async def citibank_verify_identity(params):
    return verify_identity(
        params.get("name", ""),
        params.get("dob", ""),
        params.get("last_four", ""),
    )


async def citibank_get_account_balance(params):
    return get_account_balance(params.get("account_id", ""))


async def citibank_get_recent_transactions(params):
    return get_recent_transactions(
        params.get("account_id", ""),
        int(params.get("count", 5)),
    )


async def citibank_get_branch_info(params):
    return get_branch_info()


async def transfer_to_representative(websocket, params):
    """Transfer the customer to a live representative — behaves like end_call."""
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
        "name": "agent_filler",
        "description": (
            "Use this function to provide natural conversational filler before looking up information. "
            "ALWAYS call this first with message_type='lookup' when you're about to look up customer information. "
            "After calling this, immediately follow up with the appropriate lookup function."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "message_type": {
                    "type": "string",
                    "enum": ["lookup", "general"],
                }
            },
            "required": ["message_type"],
        },
    },
    {
        "name": "verify_identity",
        "description": (
            "Verify a customer's identity to grant account access. Call this when the customer wants "
            "to check their balance, view transactions, or access any account information.\n\n"
            "Collect all three pieces before calling:\n"
            "1. Full name as spoken\n"
            "2. Date of birth — convert to YYYY-MM-DD (e.g. 'September 15, 1982' → '1982-09-15')\n"
            "3. Last four digits of account number — as a 4-digit string (e.g. 'four eight two nine' → '4829')\n\n"
            "If verification fails, apologize and offer to try again or transfer to a representative."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Customer's full name as spoken (e.g. 'Maria Rodriguez')",
                },
                "dob": {
                    "type": "string",
                    "description": "Date of birth in YYYY-MM-DD format. Convert spoken dates: 'September 15, 1982' → '1982-09-15'",
                },
                "last_four": {
                    "type": "string",
                    "description": "Last 4 digits of account number as a string. Convert spoken: 'four eight two nine' → '4829'",
                },
            },
            "required": ["name", "dob", "last_four"],
        },
    },
    {
        "name": "get_account_balance",
        "description": (
            "Get the current balance for a verified customer's account. "
            "Use the account_id returned by verify_identity earlier in this conversation. "
            "Do NOT call verify_identity again if you already have an account_id."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "account_id": {
                    "type": "string",
                    "description": "Account ID returned from verify_identity (e.g. 'CITI0001')",
                },
            },
            "required": ["account_id"],
        },
    },
    {
        "name": "get_recent_transactions",
        "description": (
            "Get recent transactions for a verified customer's account. "
            "Use the account_id returned by verify_identity earlier in this conversation. "
            "Do NOT call verify_identity again if you already have an account_id. "
            "Read transactions naturally: 'Your most recent transactions are: [list them out]'"
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "account_id": {
                    "type": "string",
                    "description": "Account ID returned from verify_identity",
                },
                "count": {
                    "type": "integer",
                    "description": "Number of transactions to return (default 5, max 10)",
                    "default": 5,
                },
            },
            "required": ["account_id"],
        },
    },
    {
        "name": "get_branch_info",
        "description": (
            "Get Citibank branch hours, address, and phone numbers. Use this when the customer "
            "asks about branch hours, location, address, or customer service phone numbers."
        ),
        "parameters": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "transfer_to_representative",
        "description": (
            "Transfer the customer to a live representative. Use this when:\n"
            "- Customer asks to 'connect to the branch' or 'speak with someone'\n"
            "- Customer asks for '24-hour customer service'\n"
            "- Verification fails twice and the customer needs help\n"
            "- Customer's issue cannot be resolved by the automated system"
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "department": {
                    "type": "string",
                    "enum": ["branch", "customer_service_24hr", "fraud", "general"],
                    "description": "Which department to transfer to",
                },
            },
            "required": ["department"],
        },
    },
    {
        "name": "end_call",
        "description": (
            "End the call when the customer is done. Use when the customer says goodbye, "
            "thank you, or indicates they're finished."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "farewell_type": {
                    "type": "string",
                    "enum": ["thanks", "general", "help"],
                }
            },
            "required": ["farewell_type"],
        },
    },
]

CITIBANK_FUNCTION_MAP = {
    "verify_identity": citibank_verify_identity,
    "get_account_balance": citibank_get_account_balance,
    "get_recent_transactions": citibank_get_recent_transactions,
    "get_branch_info": citibank_get_branch_info,
    "transfer_to_representative": transfer_to_representative,
}
