# WaymarkLoop — Which museum sign sends visitors in circles?

[Studio contract](https://explorer-studio-dev.genlayer.com/address/0xB4C8FF782ee6b2aB55B135A94195e83d0f48716D) · [Finalized transactions](DEPLOYMENT.md) · [Recorded case](evidence/basic-demo.json)

A museum entrance points both ways to the café. One route arrives, the other leads back to the entrance. Changing the second sign costs 2 units. Replacing the entrance sign would cost 9.

[Contract](WaymarkLoop.py) · [Example](example.json) · [Studio walkthrough](STUDIO-TEST.md) · [Final local state](evidence/local-demo.json)

## Who decides what

A junction maps LEFT and RIGHT to other junction IDs or GOAL. A separate survey supplies a complete set of sign texts. Validators agree on each usable turn set. Missing or uncertain directions both require a stop, so NO_SIGN and UNCLEAR have the same operational meaning. BOTH permits either choice, including repeated visits.

## How to check the result

The depth-first walk keeps a path for loop witnesses and memoizes only nodes whose continuations all terminate. For at most six junctions the planner checks up to 729 keep/left/right patterns. It minimizes total cost, then replacement count, maximum turns and the ordered list of edits. Inaccessible bad branches do not force an edit.

**Sample outcome** — J0 → J1 → J0. One sign changes for 2 units. Every permitted route then ends within three turns.

1. A calls `register(B, json(floor))`. Save `map_hash` from `get_map(i)`.
2. B checks the floor and calls `survey(i, map_hash, json(signs))`. Find `J0 → J1 → J0` in `report.before`. The proposed correction points J1 right.
3. A confirms the exact `order_hash` with `commission(i, order_hash)`. Read `follow(i, order_hash, '{}')`, then repeat with `json({J1:'RIGHT'})`. The second read should give REACHES in at most three turns.

In these steps `json(field)` means JSON.stringify of that field in the example's inputs. The result ID comes from the opening call. Always read the current state with `get_map(i)`.

## Consensus boundary

The opening record binds chain, deployment, case number and the named accounts. The model receives only the relevant written evidence. A full prompt over 12,288 UTF-8 bytes is rejected before evaluation. Every validator evaluates that same input independently and compares a canonical receipt including every operational label, the evidence commitment, the prompt byte count and its digest. A different classification cannot pass simply because the final outcome happens to match. All calculations after that comparison use deterministic Python. The input is public. Use fictional or approved public material only.

## Reproduce the evidence

Use Python 3.12. The first two commands require only the standard library. They run the contract with simulated accounts and controlled classifications, compare every stage of the walkthrough and check the named test results against the saved reports.

```sh
python -B check_tests.py
python -B local_demo.py
```

1,296 map and label combinations cross-checked with bounded walks. A separate six-junction fixture covers the full prompt.

For the second check, install the pinned test packages in an isolated environment. [GenLayer Direct Mode](https://docs.genlayer.com/developers/intelligent-contracts/testing) uses the SDK named in the contract header. The first SDK setup can download a public runner bundle unless GENVM_PREBUILT_DIR points to an extracted copy. The recorded checks used the v0.6.0-rc20 release.

```sh
python -m pip install -r requirements-direct.txt
python -B direct_check.py
python -B interface_check.py
```

Direct Mode checks persisted state after each write, round-trips return values and replays the captured validator. The Windows adapter passes the SDK startup message over a pipe because Windows cannot unlink an open file. The model responses remain controlled. These reports make no claim about a live model, validator majority or finalized transaction.

- [Named unit results and source hashes](evidence/unit-tests.json)
- [Inputs, method arguments and saved state](evidence/local-demo.json)
- [Direct Mode checks](evidence/direct-mode.json)
- [SDK interface and verified views](evidence/interface.json)

## Boundary of the claim

The operator and surveyor attest to a static diagram and sign transcript. The survey does not prove what is installed. The computed guarantee covers declared entrances and visitors who follow directions. It is unsuitable for emergency wayfinding.
