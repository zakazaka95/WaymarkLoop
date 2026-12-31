"""Build the public interface from the pinned GenLayer SDK and exercise the final views."""
import json
import sys
from direct_check import ROOT, RELEASE, VMContext, canonical, deploy_contract, local, require, support_windows


def check():
    support_windows()
    ex = local.example
    name = ex["contract"]
    vm = VMContext()
    vm._chain_id = 61997
    vm.sender = bytes.fromhex(local.A[2:])
    vm.mock_llm("ROWS=", canonical(canonical(ex["labels"])))
    with vm.activate():
        c = deploy_contract(ROOT / (name + ".py"), vm, sdk_version=RELEASE)
        from genlayer._internal.get_schema import get_schema
        from genlayer import calldata
        cls = getattr(sys.modules["_contract_" + name], name)
        schema = get_schema(cls)
        require(schema["ctor"] == {"params": [], "kwparams": {}}, "Unexpected constructor")
        methods = schema["methods"]
        require(methods[ex["view"]]["readonly"], "Missing view")
        require(all(not row.get("payable", False) for row in methods.values()), "Payable method")
        state = {}

        def invoke(method, args, readonly):
            description = methods[method]
            require(description["readonly"] == readonly, "Unexpected mutability")
            require(len(args) == len(description["params"]), "Parameter count")
            result = getattr(c, method)(*args)
            require(canonical(calldata.decode(calldata.encode(result))) == canonical(result),
                    "Return cannot be round-tripped")
            return result

        for step in ex["steps"]:
            vm.sender = bytes.fromhex(local.ACTORS[step["actor"]][2:])
            args = local.args_for(step, state, ex)
            invoke(step["method"], args, False)
            state = invoke(ex["view"], [0], True)
        require(vm.run_validator(), "Validator mismatch")
        issue = invoke("follow", [0, state["order_hash"], "{}"], True)
        fixed = invoke("follow", [0, state["order_hash"], canonical(state["report"]["order"]["edits"])], True)
        require(issue["kind"] == "LOOP" and fixed == {"kind": "REACHES", "max_turns": 3}, "Repair")
        require(canonical(invoke(ex["view"], [0], True)) == canonical(state), "View changed state")
        return {"contract": name, "scope": "Local SDK schema and return serialization checks",
                "interface": schema, "verified_views": sorted(k for k in methods if methods[k]["readonly"])}


if __name__ == "__main__":
    result = check()
    if sys.argv[1:] == ["--print"]:
        print(json.dumps(result, sort_keys=True, indent=2))
    else:
        expected = json.loads((ROOT / "evidence/interface.json").read_text("utf-8"))
        require(result == expected, "Interface differs")
        print(result["contract"], "SDK interface and reads OK")
