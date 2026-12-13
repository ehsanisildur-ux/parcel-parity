# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
import datetime
import hashlib
import json
import re

from genlayer import *


SEGMENT = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,79}")
PACKAGE = re.compile(r"(?:@[a-z0-9][a-z0-9_-]*/)?[a-z0-9][a-z0-9_.-]*")
VERSION = re.compile(r"(?:0|[1-9][0-9]{0,3})(?:\.(?:0|[1-9][0-9]{0,3})){2}")
GITHUB = "https://raw.githubusercontent.com/"
NPM = "https://cdn.jsdelivr.net/npm/"
MAX_BYTES = 131_072


def _now() -> int:
    return int(datetime.datetime.now(datetime.timezone.utc).timestamp())


@gl.evm.contract_interface
class _Recipient:
    class View:
        pass

    class Write:
        pass


def _read(url: str) -> tuple[dict, bytes | None]:
    response = gl.nondet.web.get(url)
    status = int(response.status)
    if status != 200:
        return {"http": status, "result": "unavailable"}, None
    body = response.body
    if not 1 <= len(body) <= MAX_BYTES:
        return {"http": status, "result": "size_outside_policy", "bytes": len(body)}, None
    return {"http": status, "result": "read", "bytes": len(body),
            "sha256": hashlib.sha256(body).hexdigest()}, body


class ParcelParity(gl.Contract):
    orders: TreeMap[u256, str]
    next_id: u256

    def __init__(self):
        self.next_id = u256(1)

    @gl.public.write.payable
    def open_order(self, supplier: Address, owner: str, repository: str, commit: str,
                   package: str, version: str, files: list[str], rewards: list[u256], ttl: u32) -> dict:
        sponsor = gl.message.sender_address
        if supplier in (sponsor, gl.message.contract_address, Address("0x" + "0" * 40)):
            raise gl.vm.UserError("Use a separate supplier payout address")
        if not SEGMENT.fullmatch(owner) or not SEGMENT.fullmatch(repository) or not re.fullmatch(r"[0-9a-f]{40}", commit):
            raise gl.vm.UserError("Use a GitHub repository and exact lowercase commit SHA")
        if len(package) > 120 or not PACKAGE.fullmatch(package) or not VERSION.fullmatch(version):
            raise gl.vm.UserError("Use an exact npm package and numeric release version")
        if not 1 <= len(files) <= 3 or len(files) != len(rewards) or len(set(files)) != len(files):
            raise gl.vm.UserError("Use one to three distinct paths, with one reward per path")
        if any(len(path) > 160 or not all(SEGMENT.fullmatch(part) for part in path.split("/")) for path in files):
            raise gl.vm.UserError("Use relative ASCII file paths")
        amounts = [int(reward) for reward in rewards]
        total = sum(amounts)
        if any(amount <= 0 for amount in amounts) or total != int(gl.message.value):
            raise gl.vm.UserError("Deposit exactly the sum of positive file rewards")
        if not 90 <= int(ttl) <= 30 * 86400:
            raise gl.vm.UserError("Use a lifetime of 90 seconds to 30 days")

        order_id = self.next_id
        order = {"id": str(int(order_id)), "sponsor": str(sponsor), "supplier": str(supplier),
                 "source_base": f"{GITHUB}{owner}/{repository}/{commit}/",
                 "delivery_base": f"{NPM}{package}@{version}/",
                 "expires": _now() + int(ttl), "deposit_wei": str(total), "locked_wei": str(total),
                 "released_wei": "0", "refunded_wei": "0",
                 "files": [{"path": path, "reward_wei": str(amount), "paid": False, "evidence": None}
                           for path, amount in zip(files, amounts)]}
        self.orders[order_id] = json.dumps(order)
        self.next_id = u256(int(order_id) + 1)
        return order

    @gl.public.view
    def get_order(self, order_id: u256) -> dict | None:
        return json.loads(self.orders[order_id]) if order_id in self.orders else None

    @gl.public.write
    def settle(self, order_id: u256) -> dict:
        order = self.get_order(order_id)
        if order is None or order["locked_wei"] == "0":
            raise gl.vm.UserError("No outstanding order funds")
        if _now() >= order["expires"]:
            raise gl.vm.UserError("Order expired")
        pending = [line for line in order["files"] if not line["paid"]]
        source_base, delivery_base = order["source_base"], order["delivery_base"]

        def observe():
            results = []
            for line in pending:
                path = line["path"]
                reference, original = _read(source_base + path)
                delivery, published = _read(delivery_base + path)
                results.append({"path": path, "reference": reference, "delivery": delivery,
                                "match": original is not None and published is not None and original == published})
            return json.dumps(results)

        def validator(leader):
            return isinstance(leader, gl.vm.Return) and leader.calldata == observe()

        audited = json.loads(gl.vm.run_nondet_unsafe(observe, validator))
        released = 0
        for line, evidence in zip(pending, audited):
            line["evidence"] = evidence
            if evidence["match"]:
                line["paid"] = True
                released += int(line["reward_wei"])
        order["released_wei"] = str(int(order["released_wei"]) + released)
        order["locked_wei"] = str(int(order["locked_wei"]) - released)
        self.orders[order_id] = json.dumps(order)
        if released:
            _Recipient(Address(order["supplier"])).emit_transfer(value=u256(released))
        return order

    @gl.public.write
    def refund(self, order_id: u256) -> dict:
        order = self.get_order(order_id)
        if order is None or order["locked_wei"] == "0":
            raise gl.vm.UserError("No outstanding order funds")
        if _now() < order["expires"]:
            raise gl.vm.UserError("Order is still open")
        value = order["locked_wei"]
        order["locked_wei"] = "0"
        order["refunded_wei"] = value
        self.orders[order_id] = json.dumps(order)
        _Recipient(Address(order["sponsor"])).emit_transfer(value=u256(int(value)))
        return order
