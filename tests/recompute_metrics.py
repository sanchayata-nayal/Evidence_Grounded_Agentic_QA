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

def check_provenance(row):
    label = f"{row.system}/{row.qid}"
    try:
        final = json.loads(row.claim_verdicts)
        original = json.loads(row.original_context_verdicts)
    except (TypeError, ValueError):
        need(False, f"{label}: unreadable claim records")
        return
    material = [claim for claim in final if claim.get("support_scope") != "question"]
    supported = [claim for claim in material if claim.get("verdict") == "supported"]
    first_assessed = [claim for claim in original if claim.get("support_scope") != "question"]
    first_supported = [claim for claim in first_assessed if claim.get("verdict") == "supported"]
    counts = {stage: sum(claim.get("assessment_stage") == stage for claim in supported)
              for stage in ("original", "supplemental", "reference", "structured_refund")}
    need((row.supported, row.assessed) == (len(supported), len(material)), f"{label}: final counts disagree with claims")
    need(sum(counts.values()) == len(supported), f"{label}: supported claim has no recognised assessment stage")
    need(row.supplemental_assessment_supported == counts["supplemental"], f"{label}: second-pass count disagrees with claims")
    need(row.reference_assessment_supported == counts["reference"], f"{label}: reference-check count disagrees with claims")
    need(row.supplemental_supported == sum(claim.get("support_scope") == "supplemental" for claim in supported),
         f"{label}: supplemental-source count disagrees with claims")
    for claim in supported:
        origins = claim.get("evidence_origins", {})
        kinds = set(origins.values())
        scope = next((kind for kind in ("supplemental", "calculation", "original_context") if kind in kinds), None)
        claim_label = f"{label} claim {claim.get('claim_id')}"
        need(set(origins) == set(claim.get("evidence_ids", [])) and bool(kinds)
             and kinds <= {"original_context", "supplemental", "calculation"}
             and scope == claim.get("support_scope"), f"{claim_label}: citation origins disagree with its support scope")
        stage = claim.get("assessment_stage")
        need(stage != "original" or kinds == {"original_context"},
             f"{claim_label}: original assessment uses a later source")
        if stage == "structured_refund":
            tuition_ids = [cid for cid, origin in origins.items() if origin == "original_context"
                           and cid.startswith("T-FEE-") and cid.endswith("|tuition_per_semester_inr")]
            need(len(origins) == 3 and len(tuition_ids) == 1
                 and origins.get("D03-2.1") == "original_context" and origins.get("CALC-1") == "calculation",
                 f"{claim_label}: structured refund requires the original withdrawal rule, tuition field and calculator")
    if pd.isna(row.original_context_assessed):
        need(pd.isna(row.original_context_supported) and not original and counts["original"] == 0,
             f"{label}: unavailable original context has assessment details")
    else:
        need((row.original_context_supported, row.original_context_assessed) == (len(first_supported), len(first_assessed)),
             f"{label}: original-context counts disagree with first-pass claims")
        need(first_supported == [claim for claim in supported if claim.get("assessment_stage") == "original"],
             f"{label}: first-pass support disagrees with the final claim records")

for system, g in P.groupby("system"):
    need(len(g) == 20 and g.qid.is_unique, f"{system}: not exactly 20 distinct questions")
    amb = g[g.type.isin(["ambiguous", "unanswerable"])]; mh = g[g.type == "multihop"]; sup, asd = int(g.supported.sum()), int(g.assessed.sum())
    got = {"Correct /20": int(g.correct.sum()), "Grounding (supported/assessed)": f"{sup}/{asd}", "Action matches, raw (of 8)": int(amb.action_match.sum()), "Appropriate clarify/abstain (of 8)": int(amb.correct.sum()),
           "Multi-hop (of 4)": int(mh.correct.sum()), "Median latency (s)": round(g.latency_s.median(), 1), "Avg tool calls": round(g.tool_calls.mean(), 2), "Avg LLM calls": round(g.llm_calls.mean(), 2)}
    for k, v in got.items():
        shown = tabs.loc[system, k]; need((str(shown) == str(v)) or (isinstance(v, float) and abs(float(shown) - v) < 0.051), f"{system}: {k} table {shown} != recomputed {v}")
    need((g[g.support_status == "no_material_claims"].assessed == 0).all(), f"{system}: no-material-claims record has verdicts")
    need((g.supported <= g.assessed).all(), f"{system}: supported > assessed")
    if "execution_status" in g:
        allowed = {"ok", "service_error", "malformed_json", "schema_error"}
        need(g.execution_status.isin(allowed).all(), f"{system}: unknown execution status")
        failed = g[g.execution_status != "ok"]
        need(not (failed.correct | failed.action_match).any(), f"{system}: execution failure received evaluation credit")
    if "tool_log" in g:
        need(all(len(json.loads(r.tool_log)) == r.tool_calls for r in g.itertuples()), f"{system}: invocation log does not match tool count")
        need((g[["cache_hits", "cache_resumed", "cache_replayed"]].sum(axis=1) <= g.llm_calls).all(),
             f"{system}: cache reads exceed the number of model prompt attempts")
    if "claim_verdicts" in g:
        for row in g.itertuples():
            check_provenance(row)
need(set(P.groupby("system").qid.apply(frozenset)).__len__() == 1, "systems do not share the same question set")
d, f = P[P.system == "Agent, no verifier (draft)"].set_index("qid"), P[P.system == "Agentic Verified"].set_index("qid")
need((d.tool_calls <= f.tool_calls).all() and (d.llm_calls <= f.llm_calls).all() and (d.latency_s <= f.latency_s + 1e-6).all(), "draft-only cost exceeds the verified cost for some question")
need(not P[P.system == "Agent, dense only"].sparse_called.any(), "dense-only called BM25")
print("recomputed", len(P.system.unique()), "systems from", len(P), "records:", "ALL METRICS AGREE" if not bad else "PROBLEMS")
for b in bad: print(" -", b)
sys.exit(1 if bad else 0)
