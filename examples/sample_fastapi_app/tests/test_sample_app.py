"""Unit tests verifying the sample application behavior."""

import pytest
from app.main import (
    fetch_database_record,
    get_user_profile,
    process_payment,
    sync_inventory_item,
)


def test_get_user_profile_success() -> None:
    profile = get_user_profile(42)
    assert profile is not None
    assert profile["user_id"] == 42


def test_get_user_profile_swallowed_failure() -> None:
    # Invalid user_id causes internal ValueError which is swallowed
    result = get_user_profile(-1)
    assert result is None


def test_process_payment_success() -> None:
    assert process_payment(100.0) is True


def test_process_payment_logged_and_reraised() -> None:
    with pytest.raises(RuntimeError, match="Payment amount must be positive"):
        process_payment(-5.0)


def test_sync_inventory_item_success() -> None:
    catalog = {"item_123": {"name": "Widget"}}
    result = sync_inventory_item("item_123", catalog)
    assert result["name"] == "Widget"


def test_sync_inventory_item_propagated() -> None:
    catalog = {"item_123": {"name": "Widget"}}
    with pytest.raises(KeyError):
        sync_inventory_item("missing_item", catalog)


def test_fetch_database_record() -> None:
    record = fetch_database_record(1)
    assert record["record_id"] == 1
    assert record["status"] == "active"

