"""WAC token ledger primitives for issuance, transfer, staking, and inflation."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Tuple

try:  # pragma: no cover - exercised in test harness when loaded dynamically
    from .digital_signature import DSASignature, SimpleDSASigner
except ImportError:  # pragma: no cover
    from digital_signature import DSASignature, SimpleDSASigner  # type: ignore


@dataclass
class AccountState:
    """Track balances, stakes, and validator status for a WAC account."""

    balance: float = 0.0
    staked: float = 0.0
    public_key: int | None = None
    is_validator: bool = False


class WACTokenLedger:
    """Lightweight in-memory ledger handling WAC token lifecycle events."""

    def __init__(
        self,
        *,
        genesis_triad: str,
        annual_inflation_cap: float = 0.05,
        halving_interval_years: int = 4,
    ) -> None:
        if annual_inflation_cap <= 0:
            raise ValueError("Annual inflation cap must be positive")
        if halving_interval_years <= 0:
            raise ValueError("Halving interval must be positive")
        self.genesis_triad = genesis_triad
        self.annual_cap = annual_inflation_cap
        self.halving_interval_years = halving_interval_years
        self.accounts: Dict[str, AccountState] = {}
        self.nonces: Dict[str, int] = {}
        self.total_supply: float = 0.0
        self.genesis_issued = False
        self._base_inflation_rate = annual_inflation_cap

    # ------------------------------------------------------------------
    # Genesis Issuance
    # ------------------------------------------------------------------
    def issue_genesis_supply(
        self,
        allocations: Dict[str, Tuple[float, int]] | Dict[str, Dict[str, float | int]]
    ) -> None:
        """Allocate the initial supply controlled by the genesis Triad."""

        if self.genesis_issued:
            raise RuntimeError("Genesis supply already issued")

        initial_supply = 0.0
        for account_id, allocation in allocations.items():
            if isinstance(allocation, tuple):
                amount, public_key = allocation
            else:
                amount = float(allocation["amount"])
                public_key = int(allocation["public_key"])
            if amount < 0:
                raise ValueError("Allocation amount cannot be negative")
            if account_id in self.accounts:
                raise ValueError(f"Account {account_id} already exists")
            self.accounts[account_id] = AccountState(
                balance=float(amount), staked=0.0, public_key=public_key, is_validator=False
            )
            self.nonces[account_id] = 0
            initial_supply += float(amount)
        self.total_supply = initial_supply
        self.genesis_issued = True

    # ------------------------------------------------------------------
    # Transfers
    # ------------------------------------------------------------------
    def _transfer_message(self, sender: str, recipient: str, amount: float, nonce: int) -> bytes:
        return f"{sender}|{recipient}|{amount:.12f}|{nonce}".encode("utf-8")

    def transfer(
        self,
        sender: str,
        recipient: str,
        amount: float,
        signature: DSASignature | Tuple[int, int],
    ) -> None:
        """Transfer WAC between accounts with signature verification."""

        if amount <= 0:
            raise ValueError("Transfer amount must be positive")
        if sender not in self.accounts:
            raise KeyError(f"Sender {sender} is not registered")
        if self.accounts[sender].balance < amount:
            raise ValueError("Insufficient balance for transfer")
        nonce = self.nonces.get(sender, 0) + 1
        message = self._transfer_message(sender, recipient, amount, nonce)
        public_key = self.accounts[sender].public_key
        if public_key is None:
            raise RuntimeError("Sender does not have an associated public key")
        if not SimpleDSASigner.verify(message, signature, public_key):
            raise ValueError("Invalid signature for transfer")
        # update balances atomically
        self.accounts[sender].balance -= amount
        recipient_state = self.accounts.setdefault(recipient, AccountState())
        recipient_state.balance += amount
        self.nonces[sender] = nonce

    # ------------------------------------------------------------------
    # Staking
    # ------------------------------------------------------------------
    def stake(self, account_id: str, amount: float, *, validator: bool = False) -> None:
        """Lock WAC tokens for security and governance participation."""

        if amount <= 0:
            raise ValueError("Stake amount must be positive")
        if account_id not in self.accounts:
            raise KeyError(f"Account {account_id} is not registered")
        account = self.accounts[account_id]
        if account.balance < amount:
            raise ValueError("Insufficient balance to stake")
        account.balance -= amount
        account.staked += amount
        if validator:
            account.is_validator = True

    def unstake(self, account_id: str, amount: float) -> None:
        """Utility method to unlock staked funds, keeping validator status intact."""

        if amount <= 0:
            raise ValueError("Unstake amount must be positive")
        if account_id not in self.accounts:
            raise KeyError(f"Account {account_id} is not registered")
        account = self.accounts[account_id]
        if account.staked < amount:
            raise ValueError("Insufficient staked balance to unstake")
        account.staked -= amount
        account.balance += amount

    def get_validator_set(self) -> List[str]:
        """Return the list of active validators."""

        return [account_id for account_id, state in self.accounts.items() if state.is_validator]

    # ------------------------------------------------------------------
    # Inflation schedule
    # ------------------------------------------------------------------
    def _inflation_rate_for_year(self, year_index: int) -> float:
        halvings = year_index // self.halving_interval_years
        rate = self._base_inflation_rate / (2 ** halvings)
        return min(rate, self.annual_cap)

    def simulate_inflation(self, years: int) -> List[Dict[str, float]]:
        """Simulate supply growth for a number of years respecting halving."""

        if years < 0:
            raise ValueError("Years must be non-negative")
        schedule: List[Dict[str, float]] = []
        supply = self.total_supply
        for year in range(1, years + 1):
            rate = self._inflation_rate_for_year(year - 1)
            minted = supply * rate
            supply += minted
            schedule.append(
                {
                    "year": year,
                    "inflation_rate": rate,
                    "minted": minted,
                    "total_supply": supply,
                }
            )
        return schedule

    def apply_inflation(self, years: int = 1) -> Iterable[Dict[str, float]]:
        """Apply inflation to the ledger's total supply and return schedule entries."""

        schedule = self.simulate_inflation(years)
        if schedule:
            self.total_supply = schedule[-1]["total_supply"]
        return schedule


__all__ = ["WACTokenLedger", "AccountState"]
