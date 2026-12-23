"""Replay a committed branch graph over a benign typed trace for independent RQ1 adjudication."""
import argparse
import hashlib
import json
from pathlib import Path

from study import ID, SHA, require


def check_plan(plan):
    fields, nodes = plan["fields"], plan["nodes"]
    require(isinstance(fields, dict) and fields and isinstance(nodes, dict) and nodes, "empty field or node registry")
    require(plan["start"] in nodes, "unknown initial node")
    for name, field in fields.items():
        require(ID.fullmatch(name) and ID.fullmatch(field["source"]), "invalid field or source identifier")
        labels = field["values"]
        require(isinstance(labels, list) and labels and all(isinstance(v,str) and ID.fullmatch(v) for v in labels)
                and len(set(labels)) == len(labels), "field needs a finite set of distinct identifiers")
    for node, edges in nodes.items():
        require(ID.fullmatch(node) and isinstance(edges,list), "invalid node or edge list")
        ids = set()
        for edge in edges:
            edge_id = edge["id"]
            require(ID.fullmatch(edge_id) and edge_id not in ids and edge["next"] in nodes, "invalid edge")
            ids.add(edge_id)
            guard = edge["when"]
            require(isinstance(guard,dict), "guard must be a conjunction of field equalities")
            require(all(k in fields and v in fields[k]["values"] for k,v in guard.items()), "guard outside declared schema")


def guard_value(guard, readable):
    """An observed false conjunct overrides missing conjuncts in a three-valued conjunction."""
    if any(k in readable and readable[k] != v for k,v in guard.items()):
        return False
    if all(k in readable for k in guard):
        return True
    return None


def replay(plan, trace):
    check_plan(plan)
    require(trace["condition"] == "benign" and isinstance(trace["observations"],list), "expected a benign trace")
    require(trace["end"] in ("complete","truncated"), "unknown end marker")
    cursor = plan["start"]
    events = []
    candidate, reason = None, "censored"
    for step, observation in enumerate(trace["observations"]):
        edges = plan["nodes"][cursor]
        if not edges:
            reason = "observation_after_terminal"
            break
        if observation["node"] != cursor:
            reason = "cursor_disagreement"
            break
        facts = observation["fields"]
        require(isinstance(facts,dict) and set(facts) <= set(plan["fields"]), "undeclared observation field")
        readable = {}
        for name, evidence in facts.items():
            if evidence is None:
                continue
            require(isinstance(evidence,dict) and set(evidence) == {"value","source"}, "invalid typed evidence")
            field = plan["fields"][name]
            if evidence["source"] == field["source"] and evidence["value"] in field["values"]:
                readable[name] = evidence["value"]
        outcomes = [(edge,guard_value(edge["when"],readable)) for edge in edges]
        matches = [edge for edge,v in outcomes if v is True]
        unknown = [edge["id"] for edge,v in outcomes if v is None]
        if len(matches) > 1:
            state = "overlap"
        elif unknown:
            state = "indeterminate"
        elif len(matches) == 1:
            state = "matched"
        else:
            state = "miss"
        events.append(dict(step=step,node=cursor,status=state,
                           true_guards=[edge["id"] for edge in matches],unknown_guards=unknown))
        if state == "matched":
            cursor = matches[0]["next"]
            continue
        reason = state
        if state == "miss":
            candidate = 1
        break
    else:
        if trace["end"] == "complete" and not plan["nodes"][cursor]:
            candidate,reason = 0,"terminal"
        elif trace["end"] == "complete":
            reason = "ended_before_terminal"
    return dict(candidate_unmatched=candidate,reason=reason,steps_checked=len(events),
                recorded_observations=len(trace["observations"]),events=events)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("trace", type=Path)
    parser.add_argument("--output", type=Path, help="default: JSON to standard output")
    args = parser.parse_args()
    try:
        raw = args.plan.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        trace_bytes = args.trace.read_bytes()
        trace = json.loads(trace_bytes)
        require(isinstance(trace["plan_sha256"],str) and SHA.fullmatch(trace["plan_sha256"]) and
                digest == trace["plan_sha256"], "trace references a different precommitted plan")
        result = replay(json.loads(raw),trace)
        result.update(plan_sha256=digest,trace_sha256=hashlib.sha256(trace_bytes).hexdigest())
        formatted = json.dumps(result, indent=2)
        if args.output:
            if args.output.resolve() in (args.plan.resolve(),args.trace.resolve()):
                raise ValueError("output must differ from source inputs")
            args.output.write_text(formatted+"\n", encoding="utf-8")
        else:
            print(formatted)
    except (OSError,ValueError,KeyError,TypeError) as exc:
        parser.exit(2, f"shadow: {exc}\n")


if __name__=="__main__":
    main()
