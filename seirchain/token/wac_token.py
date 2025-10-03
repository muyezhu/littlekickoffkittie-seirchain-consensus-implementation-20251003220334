"""
WAC Token Implementation for SeirChain.

This module provides the core functionality for the WAC token, including:
- Token issuance
- Secure transfers
- Staking for validators
- Inflation schedule modeling
"""

import time
from typing import Dict, Any

from seirchain.svm.security.safe_math import SafeMath

# Constants
INITIAL_SUPPLY = 1_000_000_000  # 1 billion WAC tokens
ANNUAL_INFLATION_RATE = 0.05  # 5%
HALVING_PERIOD_YEARS = 4  # 4 years


class WACToken:
    """
    Implements the WAC token for the SeirChain ecosystem.
    """

    def __init__(self, genesis_address: str):
        """
        Initializes the WAC token contract.

        Args:
            genesis_address: The address of the genesis Triad to receive the initial supply.
        """
        self.balances: Dict[str, int] = {}
        self.total_supply: int = 0
        self.staked_balances: Dict[str, int] = {}
        self.validators: Dict[str, bool] = {}
        self.genesis_time: int = int(time.time())

        # Issue the initial supply to the genesis address
        self._issue_genesis_supply(genesis_address)

    def _issue_genesis_supply(self, genesis_address: str):
        """
        Issues the initial supply of WAC tokens to the genesis address.
        """
        self.total_supply = SafeMath.add(self.total_supply, INITIAL_SUPPLY)
        self.balances[genesis_address] = SafeMath.add(
            self.balances.get(genesis_address, 0), INITIAL_SUPPLY
        )

    def _verify_signature(self, sender: str, recipient: str, amount: int, signature: Any) -> bool:
        """
        Simulates the verification of a digital signature.

        In a real-world scenario, this would involve using asymmetric cryptography.
        For this simulation, we'll use a simple hash-based approach.

        Args:
            sender: The sender's address.
            recipient: The recipient's address.
            amount: The amount to be transferred.
            signature: The provided signature for verification.

        Returns:
            True if the signature is valid, False otherwise.
        """
        # In a real implementation, a proper signature verification library would be used.
        # This is a placeholder to simulate the authentication step.
        message = f"transfer:{sender}:{recipient}:{amount}"
        # For simulation, we assume the signature is the message itself.
        # A more advanced simulation could involve a shared secret or a simple hash.
        return signature == message

    def transfer(self, sender: str, recipient: str, amount: int, signature: Any) -> bool:
        """
        Transfers WAC tokens from one address to another securely.

        Args:
            sender: The address of the token sender.
            recipient: The address of the token recipient.
            amount: The amount of tokens to transfer.
            signature: The digital signature to authenticate the transaction.

        Returns:
            True if the transfer is successful, False otherwise.
        """
        if amount == 0:
            return True

        if not self._verify_signature(sender, recipient, amount, signature):
            # In a real system, this would be a cryptographic failure.
            print("Transaction signature verification failed.")
            return False

        if self.balances.get(sender, 0) < amount:
            print("Insufficient balance for the transfer.")
            return False

        try:
            # Safely deduct the amount from the sender
            self.balances[sender] = SafeMath.sub(self.balances[sender], amount)
            # Safely add the amount to the recipient
            self.balances[recipient] = SafeMath.add(
                self.balances.get(recipient, 0), amount
            )
            return True
        except OverflowError as e:
            # Handle potential overflow/underflow errors during balance updates
            print(f"Transfer failed due to a math error: {e}")
            # Note: In a real blockchain, the transaction would be reverted.
            # Here, we assume that if the subtraction fails, the state is not altered.
            return False

    def stake(self, staker: str, amount: int) -> bool:
        """
        Allows a user to stake WAC tokens to become a validator.

        Args:
            staker: The address of the user who wants to stake tokens.
            amount: The amount of tokens to stake.

        Returns:
            True if the staking is successful, False otherwise.
        """
        if self.balances.get(staker, 0) < amount:
            print("Insufficient balance to stake.")
            return False

        try:
            # Safely move the tokens from the main balance to the staked balance
            self.balances[staker] = SafeMath.sub(self.balances[staker], amount)
            self.staked_balances[staker] = SafeMath.add(
                self.staked_balances.get(staker, 0), amount
            )

            # Mark the staker as a validator
            self.validators[staker] = True
            print(f"{staker} has successfully staked {amount} WAC and is now a validator.")
            return True
        except OverflowError as e:
            print(f"Staking failed due to a math error: {e}")
            # Revert the state change if an error occurs
            # This is a simplified reversion for this simulation
            if self.validators.get(staker):
                self.staked_balances[staker] = SafeMath.sub(
                    self.staked_balances.get(staker, 0), amount
                )
                self.balances[staker] = SafeMath.add(self.balances[staker], amount)
            return False

    def get_current_inflation_rate(self) -> float:
        """
        Calculates the current annual inflation rate based on the halving schedule.

        Returns:
            The current annual inflation rate.
        """
        years_since_genesis = (int(time.time()) - self.genesis_time) / (365 * 24 * 60 * 60)
        halving_events = int(years_since_genesis / HALVING_PERIOD_YEARS)
        current_rate = ANNUAL_INFLATION_RATE / (2 ** halving_events)
        return current_rate

    def distribute_inflation_rewards(self):
        """
        Mints and distributes new tokens to validators based on the current inflation rate.
        """
        if not self.validators:
            print("No validators to distribute rewards to.")
            return

        current_inflation_rate = self.get_current_inflation_rate()
        inflation_amount = int(self.total_supply * current_inflation_rate)

        if inflation_amount == 0:
            print("Inflation amount is too small to distribute.")
            return

        total_staked = sum(self.staked_balances.values())
        if total_staked == 0:
            print("No tokens are staked, so no rewards can be distributed.")
            return

        try:
            # Mint the new tokens
            self.total_supply = SafeMath.add(self.total_supply, inflation_amount)

            # Distribute the rewards to validators based on their stake
            for validator, staked_amount in self.staked_balances.items():
                reward = int(inflation_amount * (staked_amount / total_staked))
                if reward > 0:
                    self.balances[validator] = SafeMath.add(
                        self.balances.get(validator, 0), reward
                    )
            print(f"Distributed {inflation_amount} WAC in inflation rewards to validators.")
        except OverflowError as e:
            print(f"Inflation reward distribution failed due to a math error: {e}")
            # In a real scenario, this would require a more robust error handling
            # and potentially a transaction rollback.
            self.total_supply = SafeMath.sub(self.total_supply, inflation_amount)