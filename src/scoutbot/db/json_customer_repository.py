"""Customers stored in a JSON file shipped inside the package."""

import json
from importlib.resources import files

from scoutbot.interfaces import CustomerNotFoundError, CustomerRepository
from scoutbot.schema import Customer


class JsonCustomerRepository(CustomerRepository):
    """Customers stored in a JSON file inside a package. Loaded once, on creation."""

    def __init__(self, path: str, package: str = "scoutbot") -> None:
        """Load all customers from the JSON file once."""
        text = files(package).joinpath(path).read_text(encoding="utf-8")
        self.customers: dict[str, dict] = json.loads(text)

    def lookup(self, customer_id: str) -> Customer:
        """Return the customer with this ID, or raise CustomerNotFoundError."""
        record = self.customers.get(customer_id)
        if not record:
            raise CustomerNotFoundError(f"Customer with ID {customer_id} not found.")
        return Customer.model_validate(record)
