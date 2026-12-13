# ParcelParity

**Pay for files that were actually delivered in a package release.**

[![GenVM checks](https://github.com/ehsanisildur-ux/parcel-parity/actions/workflows/checks.yml/badge.svg)](https://github.com/ehsanisildur-ux/parcel-parity/actions/workflows/checks.yml)

[Contract](contracts/parcel_parity.py) · [Tests](tests/direct) · [Submission](SUBMISSION.md)

[StudioNet contract](https://explorer-studio.genlayer.com/address/0x4bE62aDB32872758b14d97dD1a2da6e45129C091) · [Finalized proof](proofs/studionet.json) · [Hosted balance verification](https://github.com/ehsanisildur-ux/parcel-parity/actions/runs/49071737536)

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

The audit covers the listed paths as served during the transaction. The pinned Git commit defines the reference bytes for each path.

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

The vault received 0.06 GEN. After settlement, the supplier held 0.03 GEN and the vault held 0.03 GEN. After expiry, the sponsor recovered the balance and the vault reached zero. The proof records the native balances and the complete consensus evidence.

| Finalized StudioNet transaction | Agree votes |
| --- | ---: |
| [Deploy](https://explorer-studio.genlayer.com/tx/0x7366fb86cb196aaea33039c1324dc21349f9b053c7616b3a7b85fdf8874c5197) | 4/5 |
| [Fund the order](https://explorer-studio.genlayer.com/tx/0x8c33ac051217d7f961e4ea903c8141c7ad70a1a9e94443362d642e89a7df2552) | 4/5 |
| [Settle two files](https://explorer-studio.genlayer.com/tx/0x19cc4ba24459719959834eb23ed76046d1dd971bc7cacecc84d1e3a8fd0eb074) | 3/5 |
| [Refund the remainder](https://explorer-studio.genlayer.com/tx/0xfa69fc80f2a5ee0e4ae203ce13eb7d08180b5463407a211655d6d8273d881a04) | 3/5 |

## Reproduce

```sh
python -m pip install -r requirements-dev.txt
genvm-lint download --version v0.2.16
genvm-lint check contracts/parcel_parity.py
python -m pytest tests/direct -q
npm ci
npm run preflight
npm run verify
```

`npm run verify` independently checks the public files, deployed bytecode, all four receipts, live order state and final balances using read-only calls. [GenVM lint and four tests](https://github.com/ehsanisildur-ux/parcel-parity/actions/runs/49071568890)
