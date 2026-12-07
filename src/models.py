"""Data models for the apartment management system."""

import json
from pathlib import Path

from pydantic import BaseModel


class Parameters(BaseModel):
    """Configuration parameters and numeric limits for the management system."""

    apartments_json_path: str = "data/apartments.json"
    """Path to the JSON file containing apartment definitions."""

    tenants_json_path: str = "data/tenants.json"
    """Path to the JSON file containing tenant records."""

    transfers_json_path: str = "data/transfers.json"
    """Path to the JSON file containing financial transfers."""

    bills_json_path: str = "data/bills.json"
    """Path to the JSON file containing apartment bills."""

    tenants_blacklist_json_path: str = "data/tenants_blacklist.json"
    """Path to the JSON file containing blacklisted tenants."""

    apartment_events_json_path: str = "data/apartment_events.json"
    """Path to the JSON file containing apartment maintenance events."""

    max_transfer_pln: float = 4500.0
    """Maximum allowed incoming transfer amount in PLN."""

    max_refund_pln: float = 2500.0
    """Maximum allowed refund amount in PLN."""


class Room(BaseModel):
    """A single room inside an apartment."""

    name: str
    """Human-readable name of the room."""

    area_m2: float
    """Floor area of the room in square meters."""


class Apartment(BaseModel):
    """An apartment model containing basic metadata and its rooms."""

    key: str
    """Unique identifier of the apartment (e.g. 'apart-polanka')."""

    name: str
    """Display name of the apartment."""

    location: str
    """Street address or location description."""

    area_m2: float
    """Total apartment area in square meters."""

    rooms: dict[str, Room]
    """Mapping of room keys to `Room` instances."""

    @staticmethod
    def from_json_file(file_path: str) -> dict[str, "Apartment"]:
        """Load apartments from a JSON file.

        Args:
            file_path (str): Path to the apartments JSON file.

        Returns:
            dict[str, Apartment]: Dictionary mapping apartment keys to `Apartment` objects.

        """
        with Path(file_path).open(encoding="utf-8") as file:
            data = json.load(file)
        assert isinstance(data, dict), "Expected a dictionary of apartments"
        return {key: Apartment(**apartment) for key, apartment in data.items()}


class Tenant(BaseModel):
    """A tenant assigned to a specific room and apartment."""

    name: str
    """Full name of the tenant."""

    apartment: str
    """Key of the apartment rented by the tenant."""

    room: str
    """Key of the room rented by the tenant."""

    rent_pln: float
    """Monthly rent amount in PLN."""

    deposit_pln: float
    """Required security deposit in PLN."""

    date_agreement_from: str
    """Agreement start date in YYYY-MM-DD format."""

    date_agreement_to: str
    """Agreement end date in YYYY-MM-DD format."""

    @staticmethod
    def from_json_file(file_path: str) -> dict[str, "Tenant"]:
        """Load tenants from a JSON file.

        Args:
            file_path (str): Path to the tenants JSON file.

        Returns:
            dict[str, Tenant]: Dictionary mapping tenant keys to `Tenant` objects.

        """
        with Path(file_path).open(encoding="utf-8") as file:
            data = json.load(file)
        assert isinstance(data, dict), "Expected a dictionary of tenants"
        return {key: Tenant(**tenant) for key, tenant in data.items()}


class TenantBlacklistEntry(BaseModel):
    """An entry representing a blacklisted tenant and the reason."""

    tenant: str
    """Name or identifier of the blacklisted tenant."""

    reason: str
    """Reason why the tenant was added to the blacklist."""

    @staticmethod
    def from_json_file(file_path: str) -> list["TenantBlacklistEntry"]:
        """Load tenant blacklist entries from a JSON file.

        Args:
            file_path (str): Path to the blacklist JSON file.

        Returns:
            list[TenantBlacklistEntry]: List of blacklist entries.

        """
        with Path(file_path).open(encoding="utf-8") as file:
            data = json.load(file)
        assert isinstance(data, list), "Expected a list of blacklist entries"
        return [TenantBlacklistEntry(**entry) for entry in data]


class Transfer(BaseModel):
    """A financial transfer made by or refunded to a tenant."""

    amount_pln: float
    """Transfer amount in PLN (negative values indicate refunds)."""

    date: str
    """Transfer date in YYYY-MM-DD format."""

    settlement_year: int | None
    """Settlement year associated with the transfer, if applicable."""

    settlement_month: int | None
    """Settlement month (1-12) associated with the transfer, if applicable."""

    tenant: str
    """Key of the tenant linked to the transfer."""

    type: str | None = None
    """Optional transfer category (e.g. 'rent', 'deposit')."""

    @staticmethod
    def from_json_file(file_path: str) -> list["Transfer"]:
        """Load transfers from a JSON file.

        Args:
            file_path (str): Path to the transfers JSON file.

        Returns:
            list[Transfer]: List of `Transfer` objects.

        """
        with Path(file_path).open(encoding="utf-8") as file:
            data = json.load(file)
        assert isinstance(data, list), "Expected a list of transfers"
        return [Transfer(**transfer) for transfer in data]


class Bill(BaseModel):
    """A utility or administrative bill assigned to an apartment."""

    amount_pln: float
    """Bill amount in PLN."""

    date_due: str
    """Payment due date in YYYY-MM-DD format."""

    apartment: str
    """Key of the apartment to which the bill applies."""

    settlement_year: int
    """Settlement year of the bill."""

    settlement_month: int
    """Settlement month (1-12) of the bill."""

    type: str
    """Category of the bill (e.g. 'rent', 'electricity')."""

    @staticmethod
    def from_json_file(file_path: str) -> list["Bill"]:
        """Load bills from a JSON file.

        Args:
            file_path (str): Path to the bills JSON file.

        Returns:
            list[Bill]: List of `Bill` objects.

        """
        with Path(file_path).open(encoding="utf-8") as file:
            data = json.load(file)
        assert isinstance(data, list), "Expected a list of bills"
        return [Bill(**bill) for bill in data]


class ApartmentSettlement(BaseModel):
    """Financial summary for an apartment in a specific month and year."""

    key: str
    """Unique settlement key in '<apartment>-<year>-<month>' format."""

    apartment: str
    """Key of the settled apartment."""

    month: int
    """Settlement month (1-12)."""

    year: int
    """Settlement year."""

    total_due_pln: float
    """Total apartment costs due in PLN."""

    total_transfers_pln: float = 0.0
    """Total transfers recorded for the settlement in PLN."""

    balance_pln: float = 0.0
    """Remaining settlement balance in PLN."""


class TenantSettlement(BaseModel):
    """Financial summary for an individual tenant in a given billing period."""

    tenant: str
    """Full name of the tenant."""

    apartment_settlement: str
    """Key of the parent `ApartmentSettlement`."""

    month: int
    """Settlement month (1-12)."""

    year: int
    """Settlement year."""

    total_due_pln: float
    """Share of apartment costs due from this tenant in PLN."""

    total_transfers_pln: float = 0.0
    """Total transfers paid by the tenant in PLN."""

    balance_pln: float = 0.0
    """Remaining tenant balance in PLN."""


class ApartmentEvent(BaseModel):
    """A maintenance issue or notable event logged for an apartment."""

    date: str
    """Event date in YYYY-MM-DD format."""

    apartment: str
    """Key of the apartment where the event occurred."""

    amount_pln: float | None = None
    """Optional cost associated with the event in PLN."""

    tenant: str | None = None
    """Optional tenant key related to the event."""

    description: str
    """Description of the issue or event."""

    solved: bool = False
    """Flag indicating whether the issue has been resolved."""

    @staticmethod
    def from_json_file(file_path: str) -> list["ApartmentEvent"]:
        """Load apartment events from a JSON file.

        Args:
            file_path (str): Path to the apartment events JSON file.

        Returns:
            list[ApartmentEvent]: List of `ApartmentEvent` objects.

        """
        with Path(file_path).open(encoding="utf-8") as file:
            data = json.load(file)
        assert isinstance(data, list), "Expected a list of apartment events"
        return [ApartmentEvent(**event) for event in data]
