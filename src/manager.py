"""Manager class for handling apartment management operations."""

from datetime import datetime

from src.models import (
    Apartment,
    ApartmentEvent,
    ApartmentSettlement,
    Bill,
    Parameters,
    Tenant,
    TenantBlacklistEntry,
    TenantSettlement,
    Transfer,
)


class Manager:
    """Orchestrate loading domain data and running rental settlement operations.

    Example:
        ```python
        from src.manager import Manager
        from src.models import Parameters

        manager = Manager(Parameters())
        balance = manager.get_annual_balance(year=2025)
        ```

    """

    def __init__(self, parameters: Parameters) -> None:
        """Initialize the manager and load primary JSON datasets.

        Args:
            parameters (Parameters): Configuration specifying data file paths
                and financial validation limits.

        """
        self.parameters = parameters
        """Configuration parameters used for loading data and validation."""

        self.apartments: dict[str, Apartment] = {}
        """Mapping of apartment keys to `Apartment` instances."""

        self.tenants: dict[str, Tenant] = {}
        """Mapping of tenant keys to `Tenant` instances."""

        self.transfers: list[Transfer] = []
        """List of all recorded tenant transfers."""

        self.bills: list[Bill] = []
        """List of all apartment bills."""

        self.tenants_blacklist: list[TenantBlacklistEntry] = []
        """List of blacklisted tenant entries."""

        self.apartment_events: list[ApartmentEvent] = []
        """List of logged apartment maintenance events (loaded on demand)."""

        self.load_data()

    def load_data(self) -> None:
        """Load apartments, tenants, transfers, bills, and blacklist from JSON files."""
        self.apartments = Apartment.from_json_file(self.parameters.apartments_json_path)
        self.tenants = Tenant.from_json_file(self.parameters.tenants_json_path)
        self.transfers = Transfer.from_json_file(self.parameters.transfers_json_path)
        self.bills = Bill.from_json_file(self.parameters.bills_json_path)
        self.tenants_blacklist = TenantBlacklistEntry.from_json_file(
            self.parameters.tenants_blacklist_json_path,
        )

    def load_additional_data(self) -> None:
        """Load optional datasets such as apartment events from JSON files."""
        self.apartment_events = ApartmentEvent.from_json_file(
            self.parameters.apartment_events_json_path,
        )

    def generate_apartment_events_report(
        self,
        apartment_key: str,
        only_unsolved: bool = True,
    ) -> list[ApartmentEvent]:
        """Generate a report of maintenance events for a specific apartment.

        Args:
            apartment_key (str): Unique key of the apartment.
            only_unsolved (bool): If `True`, include only unresolved events.

        Returns:
            list[ApartmentEvent]: Matching events for the given apartment.

        Raises:
            ValueError: If `apartment_key` does not exist.

        Example:
            ```python
            manager = Manager(Parameters())
            manager.load_additional_data()
            open_issues = manager.generate_apartment_events_report("apart-polanka")
            ```

        """
        if apartment_key not in self.apartments:
            raise ValueError("Apartment key does not exist")
        return [
            event
            for event in self.apartment_events
            if event.apartment == apartment_key
            and (not event.solved or not only_unsolved)
        ]

    def check_tenants_apartment_keys(self) -> bool:
        """Verify that every tenant references an existing apartment key.

        Returns:
            bool: `True` if all tenant apartment keys are valid, `False` otherwise.

        """
        for tenant in self.tenants.values():
            if tenant.apartment not in self.apartments:
                return False
        return True

    def get_apartment(self, apartment_key: str) -> Apartment | None:
        """Retrieve an apartment by its unique key in O(1) time.

        Args:
            apartment_key (str): Unique key of the apartment.

        Returns:
            Apartment | None: Matching `Apartment` instance or `None` if not found.

        """
        return self.apartments.get(apartment_key, None)

    def get_apartment_costs(
        self,
        apartment_key: str,
        year: int | None = None,
        month: int | None = None,
    ) -> float | None:
        """Calculate total bill costs for an apartment, optionally filtered by period.

        Args:
            apartment_key (str): Unique key of the apartment.
            year (int | None): Optional settlement year filter.
            month (int | None): Optional settlement month filter (1-12).

        Returns:
            float | None: Total cost in PLN, or `None` if the apartment does not exist.

        Raises:
            ValueError: If `month` is provided and outside the range 1-12.

        Example:
            ```python
            manager = Manager(Parameters())
            jan_costs = manager.get_apartment_costs("apart-polanka", year=2025, month=1)
            ```

        """
        if month is not None and (month < 1 or month > 12):
            raise ValueError("Month must be between 1 and 12")
        if apartment_key not in self.apartments:
            return None
        total_cost = 0.0
        for bill in self.bills:
            if (
                bill.apartment == apartment_key
                and (year is None or bill.settlement_year == year)
                and (month is None or bill.settlement_month == month)
            ):
                total_cost += bill.amount_pln
        return total_cost

    def get_settlement(
        self,
        apartment_key: str,
        year: int,
        month: int,
    ) -> ApartmentSettlement | None:
        """Create an apartment settlement for a given apartment and month.

        Args:
            apartment_key (str): Unique key of the apartment.
            year (int): Settlement year.
            month (int): Settlement month (1-12).

        Returns:
            ApartmentSettlement | None: Settlement object or `None` if apartment is missing.

        Raises:
            ValueError: If `month` is outside the range 1-12.

        Example:
            ```python
            manager = Manager(Parameters())
            settlement = manager.get_settlement("apart-polanka", year=2025, month=1)
            ```

        """
        if month < 1 or month > 12:
            raise ValueError("Month must be between 1 and 12")
        if apartment_key not in self.apartments:
            return None
        total_cost = self.get_apartment_costs(apartment_key, year, month)
        if total_cost is None:
            return None

        return ApartmentSettlement(
            key=f"{apartment_key}-{year}-{month}",
            apartment=apartment_key,
            year=year,
            month=month,
            total_due_pln=total_cost,
        )

    def create_tenants_settlements(
        self,
        apartment_settlement: ApartmentSettlement,
    ) -> list[TenantSettlement] | None:
        """Split an apartment settlement equally among its assigned tenants.

        Args:
            apartment_settlement (ApartmentSettlement): Apartment settlement to split.

        Returns:
            list[TenantSettlement] | None: List of per-tenant settlements, an empty list
                if no tenants live in the apartment, or `None` if the apartment is unknown.

        Raises:
            ValueError: If the settlement month is outside the range 1-12.

        """
        if apartment_settlement.month < 1 or apartment_settlement.month > 12:
            raise ValueError("Month must be between 1 and 12")
        if apartment_settlement.apartment not in self.apartments:
            return None
        tenants_in_apartment = [
            tenant
            for tenant in self.tenants.values()
            if tenant.apartment == apartment_settlement.apartment
        ]
        if not tenants_in_apartment:
            return []

        return [
            TenantSettlement(
                tenant=tenant.name,
                apartment_settlement=apartment_settlement.key,
                month=apartment_settlement.month,
                year=apartment_settlement.year,
                total_due_pln=apartment_settlement.total_due_pln
                / len(tenants_in_apartment),
            )
            for tenant in tenants_in_apartment
        ]

    def get_debtors(self, apartment_key: str, year: int, month: int) -> list[str]:
        """Return names of tenants whose transfers do not cover their settlement due.

        Args:
            apartment_key (str): Unique key of the apartment.
            year (int): Settlement year.
            month (int): Settlement month (1-12).

        Returns:
            list[str]: Names of tenants with insufficient payments for the period.

        Raises:
            ValueError: If `month` is outside the range 1-12.

        Example:
            ```python
            manager = Manager(Parameters())
            debtors = manager.get_debtors("apart-polanka", year=2025, month=1)
            ```

        """
        if month < 1 or month > 12:
            raise ValueError("Month must be between 1 and 12")
        output = []
        settlement = self.get_settlement(apartment_key, year, month)
        tenant_settlements = self.create_tenants_settlements(settlement)

        for tenant_settlement in tenant_settlements:
            tenant_transfers = [
                transfer
                for transfer in self.transfers
                if self.tenants[transfer.tenant].name == tenant_settlement.tenant
                and transfer.settlement_year == year
                and transfer.settlement_month == month
            ]
            total_paid = sum(
                transfer.amount_pln
                for transfer in tenant_transfers
                if transfer.settlement_year == year
                and transfer.settlement_month == month
            )
            if total_paid < tenant_settlement.total_due_pln:
                output.append(tenant_settlement.tenant)
        return output

    def calculate_tax(self, year: int, month: int, tax_rate: float) -> float:
        """Calculate rounded monthly rental tax from all transfers in a given period.

        Args:
            year (int): Settlement year.
            month (int): Settlement month (1-12).
            tax_rate (float): Tax rate expressed as a decimal (e.g. `0.085` for 8.5%).

        Returns:
            float: Tax due rounded to full PLN.

        Example:
            ```python
            manager = Manager(Parameters())
            tax = manager.calculate_tax(year=2025, month=1, tax_rate=0.085)
            ```

        """
        total_income = sum(
            transfer.amount_pln
            for transfer in self.transfers
            if transfer.settlement_year == year and transfer.settlement_month == month
        )
        return round(total_income * tax_rate, 0)

    def check_deposits(self) -> float:
        """Compute the difference between collected deposit transfers and required deposits.

        Returns:
            float: Net deposit balance in PLN (`0.0` means deposits match exactly).

        """
        total_deposits = 0.0
        total_due = 0.0
        for _, tenant in self.tenants.items():
            total_deposits += sum(
                transfer.amount_pln
                for transfer in self.transfers
                if self.tenants[transfer.tenant].name == tenant.name
                and transfer.type == "deposit"
            )
            total_due += tenant.deposit_pln

        return total_deposits - total_due

    def get_annual_balance(self, year: int) -> float:
        """Calculate the annual financial balance (income minus bills) for a year.

        Args:
            year (int): The calendar year for which to calculate the balance.

        Returns:
            float: Net annual balance in PLN.

        Example:
            ```python
            manager = Manager(Parameters())
            balance = manager.get_annual_balance(year=2025)
            ```

        """
        total_income = sum(
            transfer.amount_pln
            for transfer in self.transfers
            if transfer.settlement_year == year
        )
        total_due = sum(
            bill.amount_pln for bill in self.bills if bill.settlement_year == year
        )
        return total_income - total_due

    def has_any_bills(self, apartment_key: str, year: int, month: int) -> bool:
        """Check whether at least one bill exists for an apartment in a given month.

        Args:
            apartment_key (str): Unique key of the apartment.
            year (int): Settlement year.
            month (int): Settlement month (1-12).

        Returns:
            bool: `True` if at least one bill is recorded, `False` otherwise.

        Raises:
            ValueError: If `month` is out of range (1-12) or `apartment_key` is unknown.

        """
        if month < 1 or month > 12:
            raise ValueError("Month must be between 1 and 12")
        if apartment_key not in self.apartments:
            raise ValueError("Apartment key does not exist")
        return any(
            bill
            for bill in self.bills
            if bill.apartment == apartment_key
            and bill.settlement_year == year
            and bill.settlement_month == month
        )

    def check_transfers_amount_range(self) -> bool:
        """Validate that all transfers fall within the configured min/max limits.

        Returns:
            bool: `True` if every transfer is within allowed bounds, `False` otherwise.

        """
        for transfer in self.transfers:
            if (
                transfer.amount_pln > self.parameters.max_transfer_pln
                or transfer.amount_pln < -self.parameters.max_refund_pln
            ):
                return False
        return True

    def check_tenant_blacklist(self, tenant_name: str) -> bool:
        """Check whether a tenant appears on the blacklist.

        Args:
            tenant_name (str): Name or identifier of the tenant to check.

        Returns:
            bool: `True` if the tenant is blacklisted, `False` otherwise.

        """
        return any(
            entry for entry in self.tenants_blacklist if entry.tenant == tenant_name
        )

    def check_transfers_tenant(self) -> bool:
        """Verify that every transfer belongs to an existing tenant within their lease years.

        Returns:
            bool: `True` if all transfers pass tenant and lease-period checks, `False` otherwise.

        """
        for transfer in self.transfers:
            if transfer.tenant not in self.tenants:
                return False
            if (
                transfer.settlement_year is not None
                and transfer.settlement_month is not None
            ):
                agreement_from = self.tenants[transfer.tenant].date_agreement_from
                agreement_from = datetime.strptime(agreement_from, "%Y-%m-%d").date()
                agreement_to = self.tenants[transfer.tenant].date_agreement_to
                agreement_to = datetime.strptime(agreement_to, "%Y-%m-%d").date()
                if (transfer.settlement_year < agreement_from.year) or (
                    transfer.settlement_year > agreement_to.year
                ):
                    return False

        return True
