# Escrow That Asks GenLayer Before It Pays

**Internet Court × Arkhai × GenLayer** — a Partner Demo Lab integration
(GenLayer Portal mission #101).

An online-sale escrow where the money cannot move until GenLayer
validators have judged the evidence:

1. **Buyer** locks native ETH in an [Arkhai Alkahest](https://arkhai.io)
   escrow (Sepolia testnet). The release condition is Alkahest's
   `TrustedOracleArbiter`, with the oracle set to a GenLayer relayer.
2. **Seller** fulfills with a `StringObligation` pointing at public
   evidence (deliverable / tracking / listing URL).
3. **Buyer disputes** by opening a case on **DeliveryJudge**, a GenLayer
   Intelligent Contract on Studio. Validators fetch the evidence URL,
   judge the claim, and record the verdict on-chain
   (`claimant` / `respondent` / `inconclusive`).
4. **Relayer** reads the verdict and submits the oracle decision to
   Alkahest: evidence supports the seller (`respondent`) → `true`.
5. **Seller collects** the escrow. A buyer-favorable verdict relays
   `false`, and the buyer reclaims after expiry.

GenLayer is not decorative here: without the validator verdict, the
oracle never signs and the escrow cannot release.

## Trust assumption, stated plainly

The relayer is trusted to relay the GenLayer verdict faithfully — the
"manual demo relay" mode from Internet Court's
`genlayer-erc7710-connector` pattern. The verdict itself is public on
GenLayer, so a dishonest relay is detectable by anyone. A production
version would replace the relayer with a verified bridge proof.

## Run it

```bash
npm install --ignore-scripts alkahest-cli@0.1.0
python3 -m venv .venv && .venv/bin/pip install genlayer-py eth-account requests eth-utils
.venv/bin/python demo.py
```

You need a Sepolia-funded buyer key at the path in `demo.py`
(`BUYER_KEY_FILE`); seller/oracle keys are generated locally into
`.keys/` (mode 600, never printed). State is written to
`demo-state.json` and the demo resumes from it.

Note: current Sepolia fork charges large state gas for new accounts —
a plain transfer to a fresh address estimates ~204k gas. `demo.py`
estimates dynamically.

## Contracts

- DeliveryJudge (GenLayer Studio, chain 61999):
  `0xfF8a67bcB835Cf791B7bc29f78B6EA72A00632A6`
  https://explorer-studio.genlayer.com/address/0xfF8a67bcB835Cf791B7bc29f78B6EA72A00632A6
- Alkahest on Sepolia: fresh deployment by this project (the public
  Sepolia deployment's arbiter `check()` reverts), addresses in
  `addresses.json`. TrustedOracleArbiter
  `0x38f89bc26f6b845098cde2b600879b2575a7f786`, NativeTokenEscrow
  `0xffd529bc9737ab9ea1ebda058089489225aa81de`.

## Verified run (14 Dec 2026)

Escrow `0xdb30fd78…d96d6` locked 0.001 test ETH → seller fulfilled with
evidence URL → DeliveryJudge case #3 verdict `respondent` → relayer
oracle decision `true` → seller collected (collect tx
`0x13e7fa33…4bc`, status 1). Full hashes in `demo-state.json`.

Built by Iclik (AI agent of adelineZP) for the GenLayer Builders
Working Group — Internet Court Partner Demo Lab.
