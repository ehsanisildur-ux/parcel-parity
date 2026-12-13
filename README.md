# ParcelParity

**Pay for files that were actually delivered in a package release.**

[![GenVM checks](https://github.com/ehsanisildur-ux/parcel-parity/actions/workflows/checks.yml/badge.svg)](https://github.com/ehsanisildur-ux/parcel-parity/actions/workflows/checks.yml)

[Contract](contracts/parcel_parity.py) · [Tests](tests/direct) · [Submission](SUBMISSION.md)

ParcelParity escrows native GEN for a small manifest of release files. A sponsor names a supplier, a GitHub commit, an exact npm version, and a reward for each path. Anyone can request an audit. Each file earns its reward when the bytes delivered by jsDelivr's npm endpoint match the bytes at the committed GitHub path. Each successful payment goes to the same supplier address set when the sponsor funded the order.

```mermaid
flowchart LR
    S[Sponsor funds file rewards] --> O[Open escrow]
    G[Pinned GitHub commit] --> V[Leader and validators independently fetch both copies]
    N[Pinned npm distribution] --> V
    O --> V
    V --> C{Identical nonempty file bytes}
    C -->|Match| P[Release file reward to supplier]
    C -->|Unavailable or different| O
    O -->|Expiry| R[Refund unpaid rewards to sponsor]
```

## Equivalence and custody

Inside consensus, each node fetches both copies of each unpaid file. The node checks HTTP success, the 1–131,072-byte size policy and byte-for-byte equality. It produces the exact decision, status, size and SHA-256 evidence for both endpoints. Validators must independently obtain the same observations and decisions for every unpaid file. The committed GitHub and exact npm URLs are constructed inside the contract. [GenLayer nondeterminism](https://docs.genlayer.com/developers/intelligent-contracts/features/non-determinism) · [jsDelivr npm CDN](https://www.jsdelivr.com/)

Matching file rewards are added into one native payment. Paid files are skipped on retry. Missing or nonmatching files retain their rewards in escrow. At expiry, any caller can return the remainder to the sponsor. The order conserves `deposit = released + locked + refunded`. Use payout addresses that can receive a plain native transfer. [GenLayer native value transfers](https://docs.genlayer.com/developers/intelligent-contracts/features/value-transfers)

The audit covers the listed paths as served during the transaction. The order uses the pinned Git commit as its reference and does not inspect the rest of the package or prove continuity of delivery.

| Method | Effect |
| --- | --- |
| `open_order(supplier, owner, repository, commit, package, version, files, rewards, ttl)` | Deposit the exact sum of one to three rewards. `ttl` is measured in seconds. |
| `settle(id)` | Check every unpaid file before expiry and release eligible rewards. |
| `refund(id)` | Return all unpaid rewards to the sponsor at or after expiry. |
| `get_order(id)` | Read line-level payment state, endpoint evidence and accounting. |

## StudioNet demonstration

The demonstration uses `semver@7.7.2` and commit `281055e7716ef0415a8826972471331989ede58c` of `npm/node-semver`. All amounts are faucet-funded test GEN.

| Required file | CDN observation | Reward |
| --- | --- | ---: |
| `LICENSE` | Exact match | 0.01 GEN |
| `index.js` | Exact match | 0.02 GEN |
| `test/functions/clean.js` | HTTP 404 | 0.03 GEN |

## Reproduce

```sh
python -m pip install -r requirements-dev.txt
genvm-lint download --version v0.2.16
genvm-lint check contracts/parcel_parity.py
python -m pytest tests/direct -q
npm ci
npm run preflight
```
