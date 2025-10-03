import unittest
import time
from unittest.mock import patch

from seirchain.token.wac_token import WACToken, INITIAL_SUPPLY, ANNUAL_INFLATION_RATE, HALVING_PERIOD_YEARS
from seirchain.svm.security.safe_math import SafeMath


class TestWACToken(unittest.TestCase):

    def setUp(self):
        """Set up a new WACToken instance for each test."""
        self.genesis_address = "genesis_triad"
        self.user1 = "user1"
        self.user2 = "user2"
        self.token = WACToken(self.genesis_address)

    def test_initial_supply_and_genesis_issuance(self):
        """Test that the initial supply is correctly issued to the genesis address."""
        self.assertEqual(self.token.total_supply, INITIAL_SUPPLY)
        self.assertEqual(self.token.balances.get(self.genesis_address), INITIAL_SUPPLY)
        self.assertEqual(sum(self.token.balances.values()), INITIAL_SUPPLY)

    def test_simple_transfer(self):
        """Test a simple valid transfer between two users."""
        self.token.balances[self.user1] = 1000
        signature = f"transfer:{self.user1}:{self.user2}:500"
        
        self.assertTrue(self.token.transfer(self.user1, self.user2, 500, signature))
        self.assertEqual(self.token.balances.get(self.user1), 500)
        self.assertEqual(self.token.balances.get(self.user2), 500)

    def test_transfer_insufficient_balance(self):
        """Test a transfer that should fail due to insufficient balance."""
        self.token.balances[self.user1] = 100
        signature = f"transfer:{self.user1}:{self.user2}:200"
        
        self.assertFalse(self.token.transfer(self.user1, self.user2, 200, signature))
        self.assertEqual(self.token.balances.get(self.user1), 100)
        self.assertIsNone(self.token.balances.get(self.user2))

    def test_transfer_invalid_signature(self):
        """Test a transfer that should fail due to an invalid signature."""
        self.token.balances[self.user1] = 1000
        invalid_signature = "invalid_signature"
        
        self.assertFalse(self.token.transfer(self.user1, self.user2, 500, invalid_signature))
        self.assertEqual(self.token.balances.get(self.user1), 1000)
        self.assertIsNone(self.token.balances.get(self.user2))
        
    def test_transfer_to_self(self):
        """Test a transfer from a user to themselves."""
        self.token.balances[self.user1] = 1000
        signature = f"transfer:{self.user1}:{self.user1}:100"
        
        self.assertTrue(self.token.transfer(self.user1, self.user1, 100, signature))
        self.assertEqual(self.token.balances.get(self.user1), 1000)

    def test_transfer_zero_amount(self):
        """Test a transfer of zero tokens."""
        self.token.balances[self.user1] = 1000
        signature = f"transfer:{self.user1}:{self.user2}:0"

        self.assertTrue(self.token.transfer(self.user1, self.user2, 0, signature))
        self.assertEqual(self.token.balances.get(self.user1), 1000)
        self.assertIsNone(self.token.balances.get(self.user2))

    def test_staking(self):
        """Test the staking mechanism."""
        self.token.balances[self.user1] = 1000
        
        self.assertTrue(self.token.stake(self.user1, 500))
        self.assertEqual(self.token.balances.get(self.user1), 500)
        self.assertEqual(self.token.staked_balances.get(self.user1), 500)
        self.assertTrue(self.token.validators.get(self.user1))

    def test_staking_insufficient_balance(self):
        """Test staking with insufficient balance."""
        self.token.balances[self.user1] = 100
        
        self.assertFalse(self.token.stake(self.user1, 200))
        self.assertEqual(self.token.balances.get(self.user1), 100)
        self.assertIsNone(self.token.staked_balances.get(self.user1))
        self.assertIsNone(self.token.validators.get(self.user1))

    def test_multiple_stakes(self):
        """Test staking multiple times from the same user."""
        self.token.balances[self.user1] = 1000
        
        self.assertTrue(self.token.stake(self.user1, 300))
        self.assertEqual(self.token.staked_balances.get(self.user1), 300)
        
        self.assertTrue(self.token.stake(self.user1, 200))
        self.assertEqual(self.token.staked_balances.get(self.user1), 500)
        self.assertEqual(self.token.balances.get(self.user1), 500)

    def test_inflation_rate_no_halving(self):
        """Test the inflation rate within the first halving period."""
        self.assertEqual(self.token.get_current_inflation_rate(), ANNUAL_INFLATION_RATE)

    @patch('time.time')
    def test_inflation_rate_after_one_halving(self, mock_time):
        """Test the inflation rate after one halving event."""
        # Simulate time 4 years after genesis
        mock_time.return_value = self.token.genesis_time + (HALVING_PERIOD_YEARS * 365 * 24 * 60 * 60)
        self.assertAlmostEqual(self.token.get_current_inflation_rate(), ANNUAL_INFLATION_RATE / 2)

    @patch('time.time')
    def test_inflation_rate_after_multiple_halvings(self, mock_time):
        """Test the inflation rate after multiple halving events."""
        # Simulate time 8 years after genesis
        mock_time.return_value = self.token.genesis_time + (2 * HALVING_PERIOD_YEARS * 365 * 24 * 60 * 60)
        self.assertAlmostEqual(self.token.get_current_inflation_rate(), ANNUAL_INFLATION_RATE / 4)

    def test_inflation_reward_distribution(self):
        """Test the distribution of inflation rewards to validators."""
        self.token.balances[self.user1] = 1000
        self.token.balances[self.user2] = 1000
        
        self.token.stake(self.user1, 500)
        self.token.stake(self.user2, 500)
        
        initial_total_supply = self.token.total_supply
        
        # Manually trigger reward distribution
        self.token.distribute_inflation_rewards()
        
        # Check that total supply increased
        self.assertGreater(self.token.total_supply, initial_total_supply)
        
        # Check that validators received rewards
        # The exact reward depends on the current inflation rate, so we check if balance increased
        self.assertGreater(self.token.balances.get(self.user1), 500)
        self.assertGreater(self.token.balances.get(self.user2), 500)
        
        # Check that rewards are proportional to stake
        inflation_amount = self.token.total_supply - initial_total_supply
        expected_reward = int(inflation_amount / 2) # Since they have equal stake
        self.assertAlmostEqual(self.token.balances.get(self.user1), 500 + expected_reward, delta=1)
        self.assertAlmostEqual(self.token.balances.get(self.user2), 500 + expected_reward, delta=1)

    def test_inflation_with_no_validators(self):
        """Test that no rewards are distributed if there are no validators."""
        initial_total_supply = self.token.total_supply
        self.token.distribute_inflation_rewards()
        self.assertEqual(self.token.total_supply, initial_total_supply)

    def test_inflation_with_no_staked_balance(self):
        """Test that no rewards are distributed if there are validators with no stake."""
        self.token.validators[self.user1] = True
        initial_total_supply = self.token.total_supply
        self.token.distribute_inflation_rewards()
        self.assertEqual(self.token.total_supply, initial_total_supply)


if __name__ == '__main__':
    unittest.main()