"""Role policy, bounded deliberation and scope-aware sprint scheduling."""
import json
import re

if __package__:
    from . import budget, retro
else:
    import budget
    import retro

LIMITS = {"dev": 5, "reviewer": 2, "qa": 3}
MODES = ("manual", "monitor", "supervised", "autonomous")
# Author first, then independent critics. The next round sees all prior findings.
STAGES = {
    "discovery": ("pm", "architect"),
    "architecture": ("architect", "pm", "tech-lead"),
    "planning": ("tech-lead", "pm", "qa"),
    "complete": ("qa", "tech-lead", "pm"),
    "retro": retro.ROLES,
}
GOALS = {
    "signoff": ("Check the whole implementation diff, task, quality evidence and risk. "
                "Architect: verify design and security boundaries. Tech Lead: verify scope, "
                "dependencies, readiness and all decisions. Escalate understated risk. "
                "Do not perform merges or publish GitHub approvals."),
    "discovery": "Draft requirements and acceptance criteria. Challenge feasibility and flag unknowns.",
    "architecture": "Design the solution. PM checks scope. Tech Lead checks dependencies and implementation risks.",
    "planning": "Order the proposed tasks by dependency and risk. PM checks business priorities. QA proposes stable case IDs, steps, expected results and regression scope before development.",
    "complete": "QA summarizes delivered evidence. Lead checks integration. PM checks business acceptance.",
    "retro": ("Review current sprint evidence. Select only justified practice codes from evidence.practices "
              "in a lessons array. Exclude names, companies, teams, customer data, identifiers, secrets, "
              "infrastructure and blame. No external feedback or issue creation."),
    "route": "Classify the failure. Route implementation to dev, scope to pm, design to architect, "
             "test defects to qa, and business decisions or uncertainty to owner.",
    "diagnose": "Investigate the routed failure and propose corrective action for owner review.",
}


def configure(cfg):
    if not 1 <= cfg["max_rounds"] <= 5:
        raise ValueError("Expected 1-5 collaboration rounds")
    if set(cfg["roles"]) - set(cfg["providers"]):
        raise ValueError("Unknown team role")
    for role in cfg["providers"]:
        changes = cfg["roles"].get(role, {})
        maximum = cfg["max_parallel_developers"] if role == "dev" else 1
        opts = dict(mode=cfg["mode"], provider=cfg["providers"][role], model=cfg["models"].get(role, ""),
                    max_instances=maximum, min_instances=1, dynamic_allocation=False,
                    allow_publish=True, weekly_budget_usd=None)
        if not isinstance(changes, dict) or set(changes) - set(opts):
            raise ValueError(f"Invalid policy for {role}")
        opts.update(changes)
        low, high = opts["min_instances"], opts["max_instances"]
        if (opts["mode"] not in MODES or type(low) is not int or type(high) is not int
                or not 1 <= low <= high <= LIMITS.get(role, 1)
                or type(opts["allow_publish"]) is not bool or type(opts["dynamic_allocation"]) is not bool
                or opts["dynamic_allocation"] and role != "dev"
                or not isinstance(opts["model"], str) or ("model" in changes and not opts["model"])):
            raise ValueError(f"Invalid role settings for {role}")
        if "weekly_budget_usd" in changes:
            opts["weekly_budget_usd"] = budget.money(opts["weekly_budget_usd"])
        cfg["providers"][role] = opts["provider"]
        if opts["model"]:
            cfg["models"][role] = opts["model"]
        cfg["roles"][role] = opts
    cfg["max_parallel_developers"] = cfg["roles"]["dev"]["max_instances"]


def scope(cfg, number, body):
    paths = cfg["task_paths"].get(str(number))
    if paths:
        return paths
    if not cfg["roles"]["dev"]["dynamic_allocation"]:
        return cfg["allowed_paths"]
    rows = re.findall(r"(?im)^Paths:[ \t]*(.*)$", body or "")
    if not rows:
        return cfg["allowed_paths"]  # Unknown ownership takes an exclusive slot.
    paths = [p.strip() for p in rows[0].split(",")]
    if len(rows) != 1 or any(not re.fullmatch(r"[\w-][\w./-]*", p) or ".." in p or "//" in p
                             or not any(p == a or a.endswith("/") and p.startswith(a)
                                        for a in cfg["allowed_paths"]) for p in paths):
        raise ValueError(f"Unsafe Paths on task #{number}")
    return paths


def overlap(left, right):
    return any(a.casefold().startswith(b.casefold()) or b.casefold().startswith(a.casefold())
               for a in left for b in right)


def decision(response, stage):
    choices = ("pm", "architect", "qa", "dev", "owner") if stage == "route" else ("PASS", "REVISE", "ESCALATE")
    if response.get("verdict") not in choices:
        raise ValueError("Invalid team verdict")
    result = {k: response[k] for k in ("summary", "verdict")}
    if stage == "retro":
        codes = response.get("lessons", [])
        if not isinstance(codes, list) or any(k not in retro.PRACTICES for k in codes):
            raise ValueError("Expected known lesson codes")
        result["lessons"] = sorted(set(codes))
    return json.dumps(result)


def discuss(runner, state, stage, sha, issues, evidence):
    """Reconstruct the decision from durable job results, one poll at a time."""
    roles = STAGES[stage]
    if stage == "retro" and evidence["report"]["retrospective"]["mode"] == "automatic":
        roles = roles[:3]
    feedback = []
    for turn in range(1, runner.cfg["max_rounds"] + 1):
        draft = runner.ask(state, stage, roles[0], sha, issues, evidence, turn, feedback)
        if not draft:
            return False
        if draft["verdict"] == "ESCALATE":
            break
        critics = [runner.ask(state, stage, role, sha, issues, evidence, turn, [draft])
                   for role in roles[1:]]
        if not all(critics):
            return False
        feedback = [draft, *critics]
        if any(x["verdict"] == "ESCALATE" for x in feedback):
            break
        if all(x["verdict"] == "PASS" for x in feedback):
            runner.notify(stage, f"Consensus in round {turn}. See dashboard for findings")
            return feedback
    runner.notify(stage, "Owner decision needed. Resolve findings before continuing")
    return False


def dependencies(body):
    match = re.search(r"(?im)^Depends on:[ \t]*(.*)$", body)
    return {int(n) for n in re.findall(r"#(\d+)", match[1])} if match else set()


def ordered(bodies):
    """Stable topological order. External prerequisites still require GitHub evidence."""
    pending = {n: dependencies(bodies[n]) for n in bodies}
    result = []
    while pending:
        ready = next((n for n, deps in pending.items() if not deps.intersection(pending)), None)
        if ready is None:
            raise ValueError("Dependency cycle. Ask Tech Lead to revise the sprint")
        result.append(ready)
        del pending[ready]
    return result
