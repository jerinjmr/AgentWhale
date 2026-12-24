"""Meter noninteractive runs in one local SQLite ledger. Money is in micro-USD."""
import argparse
import contextlib
import json
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from decimal import Decimal, ROUND_CEILING
from pathlib import Path


def money(value):
    amount = Decimal(str(value)) * 1_000_000
    if not amount.is_finite() or amount <= 0 or amount != int(amount):
        raise ValueError("Use positive USD amounts with at most six decimal places")
    return int(amount)


def reserve(db, week, tool, amount):
    with db:
        db.execute("BEGIN IMMEDIATE")
        limit = db.execute("SELECT cap FROM settings").fetchone()
        used = db.execute("SELECT coalesce(sum(cost),0) FROM runs WHERE week=?", (week,)).fetchone()[0]
        if not limit or used + amount > limit[0]:
            raise SystemExit("Weekly limit missing or insufficient remaining budget")
        return db.execute("INSERT INTO runs VALUES(?,?,?,?)", (week, tool, amount, "reserved")).lastrowid


def codex_cost(output, rates):
    total = Decimal(0)
    turns = 0
    for line in output.splitlines():
        event = json.loads(line)
        if event["type"] == "turn.completed":
            usage = event["usage"]
            incoming, cached, outgoing = (usage[k] for k in ("input_tokens", "cached_input_tokens", "output_tokens"))
            if not 0 <= cached <= incoming or outgoing < 0:
                raise ValueError("Invalid usage")
            total += sum(n * rate for n, rate in zip((incoming-cached, cached, outgoing), rates))
            turns += 1
    if not turns or total <= 0:
        raise ValueError("No billable turn data")
    return int(total.to_integral_value(rounding=ROUND_CEILING))


def main(stack):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("limit").add_argument("usd", type=money)
    commands.add_parser("status")
    for tool in ("claude", "codex"):
        cmd = commands.add_parser(tool)
        cmd.add_argument("reserve", type=money)
        cmd.add_argument("prompt")
        if tool == "codex":
            cmd.add_argument("--model", required=True)
            cmd.add_argument("--rates", nargs=3, type=Decimal, required=True,
                             metavar=("INPUT", "CACHED", "OUTPUT"))
    args = parser.parse_args()
    folder = Path.home() / ".agentwhale"
    folder.mkdir(mode=0o700, exist_ok=True)
    db = stack.enter_context(contextlib.closing(sqlite3.connect(folder / "budget.sqlite")))
    db.executescript("CREATE TABLE IF NOT EXISTS settings(cap INTEGER);"
                     "CREATE TABLE IF NOT EXISTS runs(week TEXT, tool TEXT, cost INTEGER, state TEXT);")
    week = datetime.now(timezone.utc).strftime("%G-W%V")
    if args.action == "limit":
        with db:
            db.execute("DELETE FROM settings")
            db.execute("INSERT INTO settings VALUES(?)", (args.usd,))
    if args.action in ("limit", "status"):
        cap = db.execute("SELECT cap FROM settings").fetchone()
        print(week, "weekly USD limit", cap[0]/1e6 if cap else "unset")
        total = 0
        for tool, cost, state in db.execute("SELECT tool,cost,state FROM runs WHERE week=?", (week,)):
            print(tool, state, cost/1e6)
            total += cost
        print("Used including reservations", total/1e6)
        return
    if args.action == "codex":
        if any(not r.is_finite() or r <= 0 for r in args.rates):
            parser.error("Supply three positive USD rates per million tokens")
        command = ["codex", "exec", "--model", args.model, "--json", "-"]
    else:
        command = ["claude", "-p", "--output-format", "json", "--max-budget-usd", f"{args.reserve/1e6:.6f}"]
    row = reserve(db, week, args.action, args.reserve)
    try:
        run = subprocess.run(command, input=args.prompt, stdout=subprocess.PIPE, encoding="utf8", check=True)
        if args.action == "codex":
            cost = codex_cost(run.stdout, args.rates)
            answer = run.stdout
        else:
            result = json.loads(run.stdout)
            cost = money(Decimal(str(result["total_cost_usd"])).quantize(Decimal("0.000001"), rounding=ROUND_CEILING))
            answer = result.get("result", "")
    except BaseException:
        print("Run or metering failed. Full reservation retained.", file=sys.stderr)
        raise
    with db:
        db.execute("UPDATE runs SET cost=?,state=? WHERE rowid=?", (cost, "estimated" if args.action=="codex" else "reported", row))
    print(answer)
    print(f"Recorded USD {cost/1e6:.6f}", file=sys.stderr)
    if cost > args.reserve:
        raise SystemExit("Run exceeded reservation. Actual recorded amount charged to weekly ledger.")


if __name__ == "__main__":
    with contextlib.ExitStack() as stack:
        main(stack)
