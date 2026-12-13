# ParcelParity

**Category** · Intelligent Contracts

ParcelParity releases native GEN per file when a published npm artifact matches a pinned GitHub commit. A sponsor deposits the manifest's rewards up front. A partial delivery earns only the rewards for proven files. Unpaid funds can be returned to the sponsor after the deadline.

The leader and validators acquire both byte sequences themselves and independently check availability, size and exact equality. Consensus commits the observations and decisions for all unpaid files. The contract aggregates the earned rewards into one transfer and skips paid files in later audits.

In the finalized StudioNet demonstration, two files matched and one was missing from the npm delivery endpoint. Balance checks confirmed 0.03 test GEN went to the supplier and 0.03 returned to the sponsor after expiry.

[Source and method](README.md) · [StudioNet contract](https://explorer-studio.genlayer.com/address/0x4bE62aDB32872758b14d97dD1a2da6e45129C091) · [Settlement](https://explorer-studio.genlayer.com/tx/0x19cc4ba24459719959834eb23ed76046d1dd971bc7cacecc84d1e3a8fd0eb074) · [Refund](https://explorer-studio.genlayer.com/tx/0xfa69fc80f2a5ee0e4ae203ce13eb7d08180b5463407a211655d6d8273d881a04) · [Proof journal](proofs/studionet.json)
