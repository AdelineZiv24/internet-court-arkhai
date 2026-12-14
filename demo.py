#!/usr/bin/env python3
"""Internet Court x Arkhai x GenLayer — escrow that asks GenLayer before it pays.

Flow (all testnet):
  1. Buyer locks native ETH in an Arkhai Alkahest escrow on Sepolia.
     Release condition: TrustedOracleArbiter, oracle = the GenLayer relayer.
  2. Seller fulfills with a StringObligation pointing at public evidence.
  3. Buyer disputes: opens a case on DeliveryJudge (GenLayer Studio).
     Validators fetch the evidence URL and reach consensus on the verdict.
  4. Relayer reads the on-chain verdict and submits the oracle decision
     to Alkahest: verdict "respondent" (evidence supports seller) -> true.
  5. Seller collects the escrow. If the verdict had favored the buyer,
     the decision would be false and the buyer reclaims after expiry.

Trust assumption (stated plainly): the relayer is trusted to relay the
GenLayer verdict faithfully — the "manual demo relay" mode from the
Internet Court genlayer-erc7710-connector pattern. The verdict itself is
public on GenLayer, so a dishonest relay is detectable by anyone.

Keys are read from files / generated locally; never printed.
"""
import json
import os
import subprocess
import sys
import time

import requests
from eth_account import Account
from genlayer_py import create_account, create_client, studionet

HERE = os.path.dirname(os.path.abspath(__file__))
ALKAHEST = os.path.join(HERE, "node_modules", ".bin", "alkahest")
RPC = "https://ethereum-sepolia-rpc.publicnode.com"
BUYER_KEY_FILE = os.environ["BUYER_PRIVATE_KEY_FILE"]  # path to a local testnet key file
JUDGE = "0xfF8a67bcB835Cf791B7bc29f78B6EA72A00632A6"  # DeliveryJudge, GenLayer Studio
TRUSTED_ORACLE_ARBITER = json.load(open(os.path.join(HERE, "addresses.json")))["trustedOracleArbiter"]
ESCROW_WEI = 10**15  # 0.001 test ETH
STATE = os.path.join(HERE, "demo-state.json")

CLAIM = ("The seller promised the deliverable page describes GenLayer "
         "intelligent contracts, but I say it does not mention them at all.")
EVIDENCE_URL = "https://docs.genlayer.com/"


def log(step, msg):
    print(f"[{step}] {msg}", flush=True)


def load_or_make_key(name):
    path = os.path.join(HERE, ".keys", f"{name}.key")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path):
        k = open(path).read().strip()
        return k if k.startswith("0x") else "0x" + k
    acct = Account.create()
    with open(path, "w") as f:
        f.write("0x" + acct.key.hex())
    os.chmod(path, 0o600)
    return "0x" + acct.key.hex()


def rpc(method, params):
    r = requests.post(RPC, json={"jsonrpc": "2.0", "id": 1,
                                 "method": method, "params": params}, timeout=30)
    out = r.json()
    if "error" in out:
        raise RuntimeError(out["error"])
    return out["result"]


def balance(addr):
    return int(rpc("eth_getBalance", [addr, "latest"]), 16)


def fund(from_key, to_addr, wei):
    if balance(to_addr) >= wei:
        return None
    acct = Account.from_key(from_key)
    est = int(rpc("eth_estimateGas", [{"from": acct.address, "to": to_addr,
                                       "value": hex(wei)}]), 16)
    tx = {
        "to": to_addr, "value": wei, "gas": int(est * 1.3),
        "maxFeePerGas": int(rpc("eth_gasPrice", []), 16) * 2 + 10**9,
        "maxPriorityFeePerGas": 10**9,
        "nonce": int(rpc("eth_getTransactionCount", [acct.address, "pending"]), 16),
        "chainId": 11155111,
    }
    signed = acct.sign_transaction(tx)
    raw = signed.raw_transaction.hex()
    h = rpc("eth_sendRawTransaction", [raw if raw.startswith("0x") else "0x" + raw])
    wait_receipt(h)
    return h


def wait_receipt(h):
    for _ in range(60):
        r = rpc("eth_getTransactionReceipt", [h])
        if r:
            if int(r["status"], 16) != 1:
                raise RuntimeError(f"tx reverted {h}")
            return r
        time.sleep(3)
    raise TimeoutError(h)


def alkahest(key, *args):
    env = dict(os.environ, ALKAHEST_PRIVATE_KEY=key)
    p = subprocess.run([ALKAHEST, "--chain", "sepolia", "--rpc-url", RPC,
                        "--addresses-file", os.path.join(HERE, "addresses.json"), *args],
                       capture_output=True, text=True, env=env, timeout=300)
    try:
        out = json.loads(p.stdout.strip().splitlines()[-1])
    except Exception:
        raise RuntimeError(f"alkahest {' '.join(args[:2])}: {p.stdout} {p.stderr}")
    if not out.get("success"):
        raise RuntimeError(f"alkahest {' '.join(args[:2])}: {out}")
    return out["data"]


def main():
    buyer_key = open(BUYER_KEY_FILE).read().strip()
    if not buyer_key.startswith("0x"):
        buyer_key = "0x" + buyer_key
    seller_key = load_or_make_key("seller")
    oracle_key = load_or_make_key("oracle")
    buyer = Account.from_key(buyer_key).address
    seller = Account.from_key(seller_key).address
    oracle = Account.from_key(oracle_key).address
    log("roles", f"buyer={buyer} seller={seller} oracle(relayer)={oracle}")
    state = {}
    if os.path.exists(STATE):
        state = json.load(open(STATE))
    state.update({"buyer": buyer, "seller": seller, "oracle": oracle})

    def save():
        with open(STATE, "w") as f:
            json.dump(state, f, indent=2)

    log("fund", "funding seller + oracle with test ETH for gas")
    fund(buyer_key, seller, 3 * 10**15)
    fund(buyer_key, oracle, 3 * 10**15)

    log("demand", "encoding TrustedOracleArbiter demand (oracle = relayer)")
    demand = alkahest(buyer_key, "arbiter", "encode-demand",
                      "--type", "trusted-oracle", "--oracle", oracle,
                      "--data", "0x")["encoded"]
    state["demand"] = demand
    save()

    if state.get("escrow_uid"):
        esc = {"uid": state["escrow_uid"], "hash": state.get("escrow_tx")}
        log("escrow", f"resuming uid={esc['uid']}")
    else:
        expiry = int(time.time()) + 7 * 24 * 3600
        log("escrow", f"buyer locks {ESCROW_WEI} wei in Alkahest escrow (Sepolia)")
        esc = alkahest(buyer_key, "escrow", "create", "--native",
                       "--token", "0x0000000000000000000000000000000000000000",
                       "--amount", str(ESCROW_WEI),
                       "--arbiter", TRUSTED_ORACLE_ARBITER,
                       "--demand", demand, "--expiration", str(expiry))
        state["escrow_uid"] = esc["uid"]
        state["escrow_tx"] = esc.get("hash")
        save()
        log("escrow", f"uid={esc['uid']} tx={esc.get('hash')}")

    log("fulfill", "seller fulfills with evidence URL")
    ful = alkahest(seller_key, "string", "create",
                   "--item", f"Deliverable: {EVIDENCE_URL}",
                   "--ref-uid", esc["uid"])
    state["fulfillment_uid"] = ful["uid"]
    log("fulfill", f"uid={ful['uid']} tx={ful.get('hash')}")

    log("dispute", "buyer opens DeliveryJudge case on GenLayer Studio")
    acct = create_account(buyer_key)
    client = create_client(chain=studionet, account=acct)

    def judge_write(fn, args):
        est = client.estimate_transaction_fees_for_write(
            address=JUDGE, function_name=fn, account=acct, args=args)
        fees = {"distribution": est["distribution"], "feeValue": est["feeValue"]}
        tx = client.write_contract(address=JUDGE, function_name=fn,
                                   account=acct, args=args, fees=fees)
        client.wait_for_transaction_receipt(tx, wait_until="decided",
                                            interval=5000, retries=60)
        return tx

    total_before = client.read_contract(address=JUDGE, function_name="total_cases", args=[])
    state["open_case_tx"] = judge_write("open_case", [CLAIM, EVIDENCE_URL])
    case_id = str(int(total_before) + 1)
    state["case_id"] = case_id
    log("dispute", f"case #{case_id} opened")

    log("judge", "GenLayer validators fetch evidence and judge")
    state["judge_tx"] = judge_write("judge_case", [case_id])
    case = client.read_contract(address=JUDGE, function_name="get_case", args=[case_id])
    verdict = case["verdict"]
    state["verdict"] = verdict
    log("judge", f"verdict={verdict}")

    decision = "true" if verdict == "respondent" else "false"
    log("relay", f"relayer submits oracle decision={decision} to Alkahest")
    # TrustedOracleArbiter keys decisions by (fulfillmentUid, demand.data);
    # demand.data here is the inner context bytes (0x), not the full demand.
    arb = alkahest(oracle_key, "arbiter", "arbitrate",
                   "--obligation", ful["uid"], "--demand", "0x",
                   "--decision", decision)
    state["arbitrate_tx"] = arb.get("hash")
    log("relay", f"tx={arb.get('hash')}")

    if decision == "true":
        before = balance(seller)
        log("collect", "seller collects escrow")
        col = alkahest(seller_key, "escrow", "collect", "--native",
                       "--escrow-uid", esc["uid"],
                       "--fulfillment-uid", ful["uid"])
        state["collect_tx"] = col.get("hash")
        after = balance(seller)
        state["seller_balance_delta_wei"] = after - before
        log("collect", f"tx={col.get('hash')} seller delta={after - before} wei "
                       f"(escrow {ESCROW_WEI} minus gas)")

    with open(STATE, "w") as f:
        json.dump(state, f, indent=2)
    log("done", f"state written to {STATE}")
    print(json.dumps(state, indent=2))


if __name__ == "__main__":
    main()
