"""Regression tests for agent function handlers."""

import asyncio

import pytest


@pytest.fixture
def account(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)  # generate_citibank_data writes mock_data_outputs/
    from citibank import business_logic

    data = business_logic.regenerate_citibank_data()
    return data["accounts"][0]


def test_autopay_minimum_without_fixed_amount_enrolls(account):
    from citibank.business_logic import manage_autopay

    result = manage_autopay(account["id"], "enroll", "minimum")
    assert result["success"] is True
    assert "minimum payment" in result["message"]
    assert account["autopay"]["enrolled"] is True


def test_autopay_fixed_without_amount_errors_before_changing_state(account):
    from citibank.business_logic import manage_autopay

    before = dict(account["autopay"])
    result = manage_autopay(account["id"], "enroll", "fixed")
    assert "error" in result
    assert account["autopay"] == before


def test_autopay_fixed_amount_from_llm_string(account):
    from citibank.business_logic import manage_autopay

    result = manage_autopay(account["id"], "enroll", "fixed", "150")
    assert result["success"] is True and "$150.00" in result["message"]


@pytest.mark.parametrize("amount", ["NaN", "inf", "-5", "0"])
def test_autopay_fixed_amount_must_be_finite_and_positive(account, amount):
    from citibank.business_logic import manage_autopay

    before = dict(account["autopay"])
    assert "error" in manage_autopay(account["id"], "enroll", "fixed", amount)
    assert account["autopay"] == before


def test_autopay_unknown_amount_type_is_refused(account):
    from citibank.business_logic import manage_autopay

    assert "error" in manage_autopay(account["id"], "enroll", "<b>everything</b>")


@pytest.mark.parametrize("blank", ["", "   ", None])
def test_blank_hotword_means_no_hotword(blank):
    from common import agent_functions

    agent_functions.set_hotword(blank)
    assert agent_functions._current_hotword is None


def test_hotword_does_not_match_unrelated_speech():
    from common import agent_functions

    agent_functions.set_hotword("hey saga")
    result = asyncio.run(agent_functions.check_hotword({"transcript": "what time is it"}))
    assert result["active"] is False
    agent_functions.set_hotword(None)


def test_branch_info_carries_the_demo_brand_not_a_real_bank(account):
    from citibank.business_logic import get_branch_info

    info = get_branch_info()
    assert info["name"].startswith("Acme Bank")
    assert "citi" not in str(info).lower()
