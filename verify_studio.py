"""Reproduce a recorded Studio case from its on-chain inputs and public verdicts.

This is a local consistency check. Use the linked Explorer receipts to verify finality.
No account, remote endpoint, or token is required for this check.
"""
import json
import hashlib
from pathlib import Path
import local_demo as sim


ROOT = Path(__file__).resolve().parent


def check(ok, what):
    if not ok:
        raise ValueError(what)


def main():
    proof = json.loads((ROOT / "evidence/basic-demo.json").read_text("utf-8"))
    example = sim.example
    name = example["contract"]
    chain = proof["chainId"]
    check(chain == 61997 and proof["name"] == name and proof["transactionValue"] == "0", "Domain")
    check(proof["contractUrl"] == "https://explorer-studio-dev.genlayer.com/address/" +
          proof["contractAddress"], "Explorer address")
    for local, field in [(name + ".py", "sourceSha256"), ("example.json", "fixtureSha256")]:
        check(hashlib.sha256((ROOT / local).read_bytes()).hexdigest() == proof[field], local)
    check(proof["sourceSha256"] == proof["deployedSourceRawSha256"], "Source bytes")
    actors = proof["actors"]
    check(len(actors) == len(set(v.lower() for v in actors.values())), "Repeated address")
    sim.ACTORS = dict(actors)
    sim.A, sim.B, sim.C = actors["owner"], actors["peer"], actors.get("guest")
    sim.CONTRACT = proof["contractAddress"]
    c, msg, model, module = sim.load(name, "items")
    final = proof["finalState"]
    ballot = (final.get("report") or final.get("assessment") or final["history"][0])["ballot"]
    model.first = ballot["labels"]
    state = {}
    check(len(proof["steps"]) == len(example["steps"]), "Step count")
    actions = {"deployment": actors["owner"]}
    for step, saved in zip(example["steps"], proof["steps"]):
        caller = actors[step["actor"]]
        actions[saved["key"]] = caller
        check(step["actor"] == saved["actor"] and step["method"] == saved["method"], "Actor or method")
        check(sim.args_for(step, state, example) == saved["arguments"], "Input arguments")
        msg.sender_address = caller
        getattr(c, step["method"])(*saved["arguments"])
        state = getattr(c, example["view"])(0)
        check(module.encode(state) == module.encode(saved["readback"]), "State after " + step["method"])
    check(module.encode(state) == module.encode(final), "Final state")
    check(model.ballots == [ballot], "Decision and evidence binding")
    for read in proof["checks"]:
        value = getattr(c, read["method"])(*read["arguments"])
        check(module.encode(value) == module.encode(read["readback"]), "View " + read["method"])
    txs = proof["transactions"]
    check(set(actions) == set(txs), "Transaction set")
    check(len({tx["hash"] for tx in txs.values()}) == len(actions), "Repeated transaction")
    for key, tx in txs.items():
        check(tx["sender"].lower() == actions[key].lower(), "Transaction signer")
        check(tx["recipient"].lower() == proof["contractAddress"].lower(), "Recipient")
        check(tx["status"] == "FINALIZED" and tx["consensusOutcome"] == "accepted" and
              tx["consensusResult"] == "MAJORITY_AGREE" and tx["value"] == "0" and
              tx["leaderOnly"] is False, "Receipt fields")
        check(tx["explorerUrl"] == "https://explorer-studio-dev.genlayer.com/tx/" + tx["hash"], "Link")
    print(name, "recorded case matches", len(actions), "transactions,", len(proof["checks"]), "extra views")


if __name__ == "__main__":
    main()
