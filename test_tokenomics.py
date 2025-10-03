import importlib.util
import math
import pathlib


def _load_module(module_name: str, file_name: str):
    base_path = pathlib.Path(__file__).parent / "seirchain" / "svm" / "tokenomics"
    spec = importlib.util.spec_from_file_location(module_name, base_path / file_name)
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    import sys

    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


digital_signature = _load_module("digital_signature", "digital_signature.py")
wac_token = _load_module("wac_token", "wac_token.py")

SimpleDSASigner = digital_signature.SimpleDSASigner
WACTokenLedger = wac_token.WACTokenLedger


def test_genesis_and_transfer():
    ledger = WACTokenLedger(genesis_triad="triad-0")
    alice_signer = SimpleDSASigner()
    bob_signer = SimpleDSASigner()
    ledger.issue_genesis_supply(
        {
            "alice": (1_000.0, alice_signer.public_key),
            "bob": (0.0, bob_signer.public_key),
        }
    )
    nonce = ledger.nonces["alice"] + 1
    message = ledger._transfer_message("alice", "bob", 125.0, nonce)
    signature = alice_signer.sign(message).to_tuple()
    ledger.transfer("alice", "bob", 125.0, signature)
    assert math.isclose(ledger.accounts["alice"].balance, 875.0)
    assert math.isclose(ledger.accounts["bob"].balance, 125.0)


def test_staking_and_inflation_schedule():
    ledger = WACTokenLedger(genesis_triad="triad-0")
    signer = SimpleDSASigner()
    ledger.issue_genesis_supply({"validator": (5_000.0, signer.public_key)})
    ledger.stake("validator", 1_000.0, validator=True)
    assert ledger.accounts["validator"].is_validator
    assert math.isclose(ledger.accounts["validator"].staked, 1_000.0)
    schedule = ledger.simulate_inflation(5)
    assert len(schedule) == 5
    assert schedule[0]["inflation_rate"] == ledger.annual_cap
    assert schedule[4]["inflation_rate"] == ledger.annual_cap / 2
