# WaymarkLoop | Studio walkthrough

Deploy [the exact standalone source](WaymarkLoop.py) with an empty constructor on Studio Devnet. Use two distinct test accounts A and B, with zero value on every call and test network fees only. Wait for finality after each write. Use the actual ID returned by the opening write for i. The local fixture uses case 0.

Open [example.json](example.json). Let `json(field)` mean `JSON.stringify(example.inputs[field])`. Only inputs, account addresses, the case number and actual readback values belong in the calls. The labels and expected outputs are solely for checking the result. Do not send them to the contract.

1. A calls `register(B, json(floor))`. Save `map_hash` from `get_map(i)`.
2. B checks the floor and calls `survey(i, map_hash, json(signs))`. Find `J0 → J1 → J0` in `report.before`. The proposed correction points J1 right.
3. A confirms the exact `order_hash` with `commission(i, order_hash)`. Read `follow(i, order_hash, '{}')`, then repeat with `json({J1:'RIGHT'})`. The second read should give REACHES in at most three turns.

## Record the observed result

Use the original loop, the two possible repair costs, the selected J1 edit and both follow reads. Save the deployed source comparison, chain ID, Explorer contract URL, finalized transaction hashes and the final `get_map(i)` response. If the real model produces a different receipt, preserve it and report the difference. A synthetic local report is never a substitute for a transaction.

Expected local outcome — J0 → J1 → J0. One sign changes for 2 units. Every permitted route then ends within three turns.
