#!/usr/bin/env python3
"""Summarise a Harbor job: per trial the reward, agent steps, time, tokens, cost and the
non-zero fail_* metrics; per task the solve count.

Usage: python tools/summarize_jobs.py <job-dir>
"""
import collections
import datetime
import json
import pathlib
import sys


def secs(span):
    if not span or not span.get("started_at") or not span.get("finished_at"):
        return None
    f = datetime.datetime.fromisoformat
    return (f(span["finished_at"].replace("Z", "+00:00"))
            - f(span["started_at"].replace("Z", "+00:00"))).total_seconds()


def steps(trial):
    for p in sorted((trial / "agent").glob("**/trajectory*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and isinstance(data.get("steps"), list):
            return sum(1 for s in data["steps"] if s.get("source") == "agent")
    return None


def main():
    job = pathlib.Path(sys.argv[1])
    per_task = collections.defaultdict(list)
    for res in sorted(job.glob("*/result.json")):
        r = json.loads(res.read_text(encoding="utf-8"))
        trial = res.parent
        rewards = (r.get("verifier_result") or {}).get("rewards") or {}
        ar = r.get("agent_result") or {}
        exc = (r.get("exception_info") or {}).get("exception_type")
        fails = {k[5:]: int(v) for k, v in rewards.items() if k.startswith("fail_") and v}
        row = {
            "trial": r["trial_name"], "reward": rewards.get("reward"), "steps": steps(trial),
            "agent_min": round((secs(r.get("agent_execution")) or 0) / 60, 1),
            "in_tok": ar.get("n_input_tokens"), "out_tok": ar.get("n_output_tokens"),
            "cost": ar.get("cost_usd"), "exception": exc, "fails": fails,
        }
        per_task[r["task_name"]].append(row)
    total_cost = 0.0
    for task, rows in sorted(per_task.items()):
        solved = sum(1 for x in rows if x["reward"] == 1.0)
        print(f"{task}: solved {solved}/{len(rows)}")
        for x in rows:
            total_cost += x["cost"] or 0.0
            cost = "-" if x["cost"] is None else f"${x['cost']:.2f}"
            print(f"  {x['trial']:28} reward {x['reward']}  steps {x['steps']}  "
                  f"agent {x['agent_min']} min  tokens {x['in_tok']}/{x['out_tok']}  {cost}"
                  + (f"  EXC {x['exception']}" if x["exception"] else "")
                  + (f"  fails {x['fails']}" if x["fails"] else ""))
    print(f"total cost ${total_cost:.2f}")


if __name__ == "__main__":
    main()
