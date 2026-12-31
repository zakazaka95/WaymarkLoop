# WaymarkLoop on Studio Devnet

[Open the verified deployment](https://explorer-studio-dev.genlayer.com/address/0xB4C8FF782ee6b2aB55B135A94195e83d0f48716D) · chain 61997 · case 0

In Studio case 0 the signs led from J0 to J1 and back. Changing J1 cost 2 units. The follow view confirmed that all routes then reach the café in at most three turns.

The deployment and all 3 calls finalized with majority agreement. Each transaction carried zero value. Only devnet fees applied. Each participant is a separate synthetic test account.

| Account role | Transaction | Status | Initial validators |
| --- | --- | --- | ---: |
| owner | [deployment](https://explorer-studio-dev.genlayer.com/tx/0xbc27ea907ccde464ec082a143ec7db35bb10c3875a7e4db09ffff4b6521f81b9) | FINALIZED | 5 |
| owner | [step-1-register](https://explorer-studio-dev.genlayer.com/tx/0x97593b21b046792c04a0b761f1ea5e843c5263f89594207fcbcbddf564e7d631) | FINALIZED | 5 |
| peer | [step-2-survey](https://explorer-studio-dev.genlayer.com/tx/0x7e646b5dd2478fe938df8e33122d88fa767748991ba97d08a2cc3d19a2461d3d) | FINALIZED | 5 |
| owner | [step-3-commission](https://explorer-studio-dev.genlayer.com/tx/0xd5b0cd64e0164cf458ca61caf9377495c2ac02f230f0216e77ad950326806cd9) | FINALIZED | 5 |

## Inspect this case

Read `get_map(0)` and compare the response with `finalState` in the [recorded demo](evidence/basic-demo.json). The checks array records the additional view calls, arguments and returned values.

The source bytes and SDK schema were compared with the Studio deployment. Run `python -B verify_studio.py` to recompute each transition locally from the recorded verdict. The transaction links above provide the independent network records.

Source SHA-256 `fef43a6fc441dfa4373d369bf3bcfd8bc22e6b839c0eebdddae1a2ffcaec2f87`

[Walkthrough](STUDIO-TEST.md) · [Contract source](WaymarkLoop.py)
