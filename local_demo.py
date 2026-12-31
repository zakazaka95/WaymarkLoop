"""Local example with controlled model responses. No network or key required."""
import copy
import importlib.util
import json
from pathlib import Path
import sys
import types
import hashlib
from unittest.mock import patch

A, B, C, CONTRACT = ["0x" + d * 40 for d in "1234"]
ROOT = Path(__file__).resolve().parent


class UserError(Exception):
    pass


class Return:
    def __init__(self, calldata):
        self.calldata = calldata


def load(name, storage):
    mock = types.SimpleNamespace(first=None, second=None, mutate=None, phase=0, prompts=[], ballots=[])
    gl = types.ModuleType("genlayer")
    gl.contract = types.SimpleNamespace(Contract=object)
    gl.storage = types.SimpleNamespace(TreeMap=dict)
    gl.public = types.SimpleNamespace(write=lambda f: f, view=lambda f: f)
    gl.message = types.SimpleNamespace(sender_address=A, contract_address=CONTRACT, chain_id=61997)

    def model(prompt, response_format):
        assert response_format == "json"
        mock.prompts.append(prompt)
        return copy.deepcopy(mock.second if mock.phase and mock.second is not None else mock.first)

    def consensus(leader, validator):
        mock.phase = 0
        payload = leader()
        if mock.mutate:
            payload = json.dumps(mock.mutate(json.loads(payload)), sort_keys=True,
                                 separators=(",", ":"), ensure_ascii=False)
        mock.phase = 1
        if not validator(Return(payload)):
            raise AssertionError("Independent validator disagreed")
        mock.ballots.append(json.loads(payload))
        return payload

    gl.vm = types.SimpleNamespace(UserError=UserError, Return=Return, run_nondet_default=consensus)
    gl.nondet = types.SimpleNamespace(exec_prompt=model)
    ty = types.ModuleType("genlayer.types")
    ty.u64, ty.__all__ = int, ["u64"]
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    m = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"genlayer": gl, "genlayer.types": ty}):
        spec.loader.exec_module(m)
    contract = getattr(m, name)()
    setattr(contract, storage, {})
    return contract, gl.message, mock, m


example = json.loads((ROOT / "example.json").read_text("utf-8"))



ACTORS = {"owner": A, "peer": B, "guest": C}


def lookup(state, dotted):
    for key in dotted.split("."):
        state = state[int(key)] if type(state) is list else state[key]
    return state


def args_for(step, state, ex):
    def expand(arg):
        if type(arg) is str and arg.startswith("$"):
            return ACTORS[arg[1:]]
        if type(arg) is str and arg.startswith(":"):
            return json.dumps(ex["inputs"][arg[1:]], ensure_ascii=False, separators=(",", ":"))
        if type(arg) is str and arg.startswith("@"):
            return lookup(state, arg[1:])
        return arg
    return [expand(arg) for arg in step["args"]]


def replay(ex=None):
    ex = copy.deepcopy(example if ex is None else ex)
    name = ex["contract"]
    c, msg, ai, m = load(name, "items")
    ai.first = ex["labels"]
    # Same classification in a different member order for the independent check.
    ai.second = dict(reversed(list(ex["labels"].items())))
    state, trace = {}, []
    for step in ex["steps"]:
        msg.sender_address = ACTORS[step["actor"]]
        args = args_for(step, state, ex)
        result = getattr(c, step["method"])(*args)
        state = getattr(c, ex["view"])(0)
        for key, wanted in step["expect"].items():
            actual = lookup(state, key)
            if m.encode(actual) != m.encode(wanted):
                raise AssertionError((key, wanted, actual))
        trace.append({"actor": step["actor"], "method": step["method"], "arguments": args,
                      "return_sha256": m.digest(result), "readback_sha256": m.digest(state),
                      "verified": step["expect"]})
    if len(ai.ballots) != 1 or len(ai.prompts) != 2 or ai.prompts[0] != ai.prompts[1]:
        raise AssertionError("Expected the same full input on both independent calls")
    body = ai.prompts[0].encode("utf-8")
    if len(body) != ai.ballots[0]["prompt_bytes"] or hashlib.sha256(body).hexdigest() != ai.ballots[0]["prompt_sha256"]:
        raise AssertionError("Wrong inspected input")
    return {"scope": "LOCAL ONLY. Synthetic addresses and fixed classifications. No chain or live model.",
            "contract": name, "source_sha256": hashlib.sha256((ROOT / (name + ".py")).read_bytes()).hexdigest(),
            "fixture_sha256": hashlib.sha256((ROOT / "example.json").read_bytes()).hexdigest(),
            "calls": trace, "model_calls": len(ai.prompts), "view": ex["view"], "final_readback": state}


if __name__ == "__main__":
    receipt = replay()
    if sys.argv[1:] == ["--print"]:
        print(json.dumps(receipt, ensure_ascii=True, indent=2, sort_keys=True))
    else:
        saved = json.loads((ROOT / "evidence/local-demo.json").read_text("utf-8"))
        if json.dumps(saved, sort_keys=True) != json.dumps(receipt, sort_keys=True):
            raise SystemExit("Local evidence differs")
        print(receipt["contract"], "local replay matched", receipt["calls"][-1]["readback_sha256"])
