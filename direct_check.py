"""GenLayer Direct Mode replay. Uses local addresses and an explicit model fixture."""
import hashlib
import json
import os
import sys
import warnings
from importlib.metadata import version
from pathlib import Path
from unittest.mock import patch

os.environ["PYTHON_DOTENV_DISABLED"] = "1"
from gltest.direct import VMContext, deploy_contract
import local_demo as local

ROOT = Path(__file__).resolve().parent
RELEASE = "v0.6.0-rc20"


def support_windows():
    """Use an in-memory pipe for the SDK startup message on Windows.

    gltest 0.30.2 normally unlinks an open descriptor, which Windows disallows.
    Keep the package's message encoding, SDK, storage and execution unchanged.
    """
    if os.name != "nt":
        return
    from gltest.direct import loader

    def bootstrap(vm):
        Address = loader.import_address()
        def addr(value):
            return Address(value) if isinstance(value, bytes) else value
        raw = loader.import_calldata().encode({
            "contract_address": addr(vm._contract_address),
            "sender_address": addr(vm.sender), "origin_address": addr(vm.origin),
            "stack": [], "value": vm._value, "datetime": vm._datetime,
            "is_init": False, "chain_id": vm._chain_id, "create2": vm.get_create2_raw(),
            "entry_kind": 0, "entry_data": b"", "entry_stage_data": None,
        })
        read_fd, write_fd = os.pipe()
        try:
            if len(raw) > 4000 or os.write(write_fd, raw) != len(raw):
                raise RuntimeError("Incomplete local bootstrap message")
            vm._original_stdin_fd = os.dup(0)
            os.dup2(read_fd, 0)
        finally:
            os.close(write_fd)
            os.close(read_fd)

    loader._inject_message_to_fd0 = bootstrap


def canonical(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def sha(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def require(flag, msg):
    if not flag:
        raise AssertionError(msg)


def check():
    support_windows()
    ex = local.example
    name = ex["contract"]
    source = ROOT / (name + ".py")
    warnings.filterwarnings("error", message=".*not picklable.*")
    vm = VMContext()
    vm.check_pickling = True
    vm._chain_id = 61997
    vm.sender = bytes.fromhex(local.A[2:])
    # The WASI mock decodes once. The pinned runner expects the remaining JSON text.
    vm.mock_llm("ROWS=", canonical(canonical(ex["labels"])))
    with vm.activate():
        c = deploy_contract(source, vm, sdk_version=RELEASE)
        view = getattr(c, ex["view"])
        state, calls = {}, []
        for index, step in enumerate(ex["steps"]):
            args = local.args_for(step, state, ex)
            if index == 1:
                # An opener cannot act as the named counterparty.
                vm.sender = bytes.fromhex(local.A[2:])
                with vm.expect_revert():
                    getattr(c, step["method"])(*args)
                require(canonical(view(0)) == canonical(state), "Incorrect actor changed storage")
            vm.sender = bytes.fromhex(local.ACTORS[step["actor"]][2:])
            result = getattr(c, step["method"])(*args)
            state = view(0)
            for key, want in step["expect"].items():
                require(canonical(local.lookup(state, key)) == canonical(want), key)
            calls.append((sha(result), sha(state)))
        require(len(vm._captured_validators) == 1, "Missing independent validator")
        require(vm.run_validator(), "Valid decision rejected")
        value = json.loads(vm._captured_validators[0][0])
        value["binding"] = "bad"
        require(not vm.run_validator(leader_result=canonical(value)), "Altered binding accepted")
        require(not vm.run_validator(leader_error=ValueError("bad evaluation")), "Invalid leader accepted")
        vm.clear_mocks()
        vm.mock_llm("ROWS=", canonical("{}"))
        require(not vm.run_validator(), "Incomplete independent response accepted")
        # The SDK chooses a simulated contract address from the source path. Run the
        # reference scenario in that same domain so every return and stored byte agrees.
        with patch.object(local, "CONTRACT", state["locked"]["contract"]):
            ref = local.replay()
        require(calls == [(s["return_sha256"], s["readback_sha256"]) for s in ref["calls"]],
                "Reference and Direct Mode behavior differ")
        require(canonical(state) == canonical(ref["final_readback"]), "Different final state")
    return {"scope": "Offline GenLayer Direct Mode. Controlled classifications, no chain transactions.",
            "contract": name, "genlayer_test": version("genlayer-test"), "runner_release": RELEASE,
            "runner_header": source.read_text("utf-8").splitlines()[1],
            "source_sha256": ref["source_sha256"], "fixture_sha256": ref["fixture_sha256"],
            "steps": [s["method"] for s in ex["steps"]], "status": state["status"],
            "checks": ["constructor and storage", "return and readback equality for every write",
                       "wrong actor rejected without mutation", "callback serialization",
                       "captured validator accepts matching evidence", "altered binding rejected",
                       "failed leader rejected", "incomplete validator evidence rejected"]}


if __name__ == "__main__":
    proof = check()
    if sys.argv[1:] == ["--print"]:
        print(json.dumps(proof, indent=2, sort_keys=True))
    else:
        expected = json.loads((ROOT / "evidence/direct-mode.json").read_text("utf-8"))
        require(expected == proof, "Direct Mode report changed")
        print(proof["contract"], "Direct Mode OK", proof["status"])
