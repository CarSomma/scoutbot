"""Tests for the JSON customer repository."""

import pytest

from scoutbot.interfaces import CustomerNotFoundError


def test_lookup_finds_known_customer(customers) -> None:
    """Passes if a known ID returns that customer's data."""
    customer = customers.lookup("1003")

    assert customer.account_age_days == 900


def test_lookup_raises_own_error_for_unknown_customer(customers) -> None:
    """Passes if an unknown ID raises the repository's own CustomerNotFoundError."""
    with pytest.raises(CustomerNotFoundError):
        customers.lookup("9999")


def test_not_found_is_still_a_lookup_error() -> None:
    """Passes if the triage loop's `except LookupError` still catches it."""
    assert issubclass(CustomerNotFoundError, LookupError)
