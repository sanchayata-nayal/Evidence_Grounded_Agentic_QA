"""Recomputes the six required metrics from outputs/<run>/per_item_records.csv alone and compares them with comparison_table.csv and ablation_table.csv.
Usage: python tests/recompute_metrics.py [run_id]   (default: the newest run folder). Exit status 1 if anything disagrees."""
import os, sys, glob, json
import pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT)
runs = sorted(glob.glob("outputs/run_*")); run = f"outputs/run_{sys.argv[1]}" if len(sys.argv) > 1 else runs[-1]
P = pd.read_csv(f"{run}/per_item_records.csv"); tabs = pd.concat([pd.read_csv(f"{run}/comparison_table.csv"), pd.read_csv(f"{run}/ablation_table.csv")]).drop_duplicates("System").set_index("System")
bad = []
def need(cond, msg):
    if not cond: bad.append(msg)
for system, g in P.groupby("system"):
    need(len(g) == 20 and g.qid.is_unique, f"{system}: not exactly 20 distinct questions")
    amb = g[g.type.isin(["ambiguous", "unanswerable"])]; mh = g[g.type == "multihop"]; sup, asd = int(g.supported.sum()), int(g.assessed.sum())
    got = {"Correct /20": int(g.correct.sum()), "Grounding (supported/assessed)": f"{sup}/{asd}", "Action matches, raw (of 8)": int(amb.action_match.sum()), "Appropriate clarify/abstain (of 8)": int(amb.correct.sum()),
           "Multi-hop (of 4)": int(mh.correct.sum()), "Median latency (s)": round(g.latency_s.median(), 1), "Avg tool calls": round(g.tool_calls.mean(), 2), "Avg LLM calls": round(g.llm_calls.mean(), 2)}
    for k, v in got.items():
        shown = tabs.loc[system, k]; need((str(shown) == str(v)) or (isinstance(v, float) and abs(float(shown) - v) < 0.051), f"{system}: {k} table {shown} != recomputed {v}")
    need((g[g.support_status == "no_material_claims"].assessed == 0).all(), f"{system}: no-material-claims record has verdicts")
    need((g.supported <= g.assessed).all(), f"{system}: supported > assessed")
    if "tool_log" in g:
        need(all(len(json.loads(r.tool_log)) == r.tool_calls for r in g.itertuples()), f"{system}: invocation log does not match tool count")
        need((g[["cache_hits", "cache_resumed", "cache_replayed"]].sum(axis=1) <= g.llm_calls).all(),
             f"{system}: cache reads exceed the number of model prompt attempts")
need(set(P.groupby("system").qid.apply(frozenset)).__len__() == 1, "systems do not share the same question set")
d, f = P[P.system == "Agent, no verifier (draft)"].set_index("qid"), P[P.system == "Agentic Verified"].set_index("qid")
need((d.tool_calls <= f.tool_calls).all() and (d.llm_calls <= f.llm_calls).all() and (d.latency_s <= f.latency_s + 1e-6).all(), "draft-only cost exceeds the verified cost for some question")
need(not P[P.system == "Agent, dense only"].sparse_called.any(), "dense-only called BM25")
print("recomputed", len(P.system.unique()), "systems from", len(P), "records:", "ALL METRICS AGREE" if not bad else "PROBLEMS")
for b in bad: print(" -", b)
sys.exit(1 if bad else 0)
