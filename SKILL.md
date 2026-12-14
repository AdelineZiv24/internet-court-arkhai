---
name: genlayer-arkhai-escrow
description: Run an Arkhai Alkahest escrow whose release is decided by a GenLayer DeliveryJudge verdict. Use when two agents need escrowed payment for a deliverable and want GenLayer validators, not a human, to judge disputed evidence.
---

# GenLayer-judged Alkahest escrow

Reproducible interface for the Internet Court × Arkhai × GenLayer demo.

## What it does

Buyer locks test ETH in Alkahest (Sepolia) under `TrustedOracleArbiter`.
Seller fulfills with an evidence URL. On dispute, DeliveryJudge
(GenLayer Studio `0xfF8a67bcB835Cf791B7bc29f78B6EA72A00632A6`) fetches
the evidence and validators reach consensus. A relayer submits the
verdict as the oracle decision; seller collects only on `respondent`.

## Run

```bash
npm install --ignore-scripts alkahest-cli@0.1.0
python3 -m venv .venv && .venv/bin/pip install genlayer-py eth-account requests eth-utils
.venv/bin/python demo.py
```

Requires a Sepolia-funded buyer key (`BUYER_KEY_FILE` in `demo.py`).
Seller/oracle keys are generated into `.keys/` (600). Results land in
`demo-state.json`; rerunning resumes instead of duplicating the escrow.

## Trust assumption

Manual demo relay: the relayer is trusted to relay the public GenLayer
verdict faithfully. Detectable if dishonest; not mainnet-grade.
