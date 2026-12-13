import json
import re

import pytest


COMMIT = "a" * 40
SOURCE = f"https://raw.githubusercontent.com/team/project/{COMMIT}/"
DELIVERY = "https://cdn.jsdelivr.net/npm/project@1.2.3/"


@pytest.fixture
def contract(direct_deploy):
    return direct_deploy("contracts/parcel_parity.py", sdk_version="v0.2.16")


def open_order(vm, contract, supplier, value=30, paths=None):
    vm.value = value
    try:
        return contract.open_order(supplier, "team", "project", COMMIT, "project", "1.2.3",
                                   paths or ["one.txt", "two.txt"], [10, 20], 180)
    finally:
        vm.value = 0


def supply(vm, ends=(b"xyz", None)):
    vm.clear_mocks()
    for path, delivered in zip(["one.txt", "two.txt"], ends):
        vm.mock_web(re.escape(SOURCE + path), {"status": 200, "body": b"abc"})
        vm.mock_web(re.escape(DELIVERY + path), {"status": 200 if delivered is not None else 404,
                                                "body": delivered if delivered is not None else b"missing"})


def test_mismatch_of_equal_size_and_missing_file_stay_locked(direct_vm, contract, direct_bob, direct_charlie):
    opened = open_order(direct_vm, contract, direct_bob)
    supply(direct_vm)
    with direct_vm.prank(direct_charlie):
        order = contract.settle(1)
    assert order["locked_wei"] == opened["deposit_wei"] == "30"
    assert order["released_wei"] == order["refunded_wei"] == "0"
    assert [line["paid"] for line in order["files"]] == [False, False]
    first, second = [line["evidence"] for line in order["files"]]
    assert first["reference"]["bytes"] == first["delivery"]["bytes"] == 3
    assert first["reference"]["sha256"] != first["delivery"]["sha256"]
    assert second["delivery"] == {"http": 404, "result": "unavailable"}
    assert direct_vm.run_validator() is True
    assert contract.get_order(1) == order


def test_validator_rejects_a_forged_match_or_different_evidence(direct_vm, contract, direct_bob):
    open_order(direct_vm, contract, direct_bob)
    supply(direct_vm)
    order = contract.settle(1)
    observed = [line["evidence"] for line in order["files"]]
    observed[0]["match"] = True
    assert direct_vm.run_validator(leader_result=json.dumps(observed)) is False
    supply(direct_vm, (b"def", None))
    assert direct_vm.run_validator() is False


def test_exact_deposit_and_safe_paths(direct_vm, contract, direct_bob):
    with direct_vm.expect_revert("Deposit exactly"):
        open_order(direct_vm, contract, direct_bob, value=29)
    with direct_vm.expect_revert("Use relative ASCII file paths"):
        open_order(direct_vm, contract, direct_bob, paths=["../one.txt", "two.txt"])
    with direct_vm.expect_revert("Use one to three distinct paths"):
        open_order(direct_vm, contract, direct_bob, paths=["one.txt", "one.txt"])
    assert contract.get_order(1) is None


def test_deadline_separates_settlement_and_refund(direct_vm, contract, direct_bob):
    direct_vm.warp("2026-01-01T00:00:00+00:00")
    order = open_order(direct_vm, contract, direct_bob)
    with direct_vm.expect_revert("Order is still open"):
        contract.refund(1)
    direct_vm.warp("2026-01-01T00:03:00+00:00")
    with direct_vm.expect_revert("Order expired"):
        contract.settle(1)
    assert contract.get_order(1) == order
