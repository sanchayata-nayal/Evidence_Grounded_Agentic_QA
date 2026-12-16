CELLS = []
def md(s): CELLS.append(("md", s))
def lib(s): CELLS.append(("lib", s))
def run(s): CELLS.append(("run", s))
def obs(s): CELLS.append(("obs", s))

md(r'''# Task 5: Controlled comparative evaluation and error analysis

**Setup and controls.** The three systems (Direct LLM, RAG, Agentic Verified) answer the same frozen 20 questions with the same model, temperature 0, seed 42 and the same encoder. RAG uses hybrid top-5 retrieval. The agent uses up to 4 chunks per tool and cycle, an evidence pool of at most 10, and at most 3 planning cycles. Hardware and library versions are in the run record in Section 0. Every record below comes from this run's per-item export, so each total can be recomputed from `per_item_records.csv`.

**Metric definitions.** All six metrics are recomputed from `per_item_records.csv` by `tests/recompute_metrics.py`. The per-item claim records also allow the original-context tally and the later support tally to be checked independently. A claim accepted on the supplemental pass contributes to the later tally even when its cited passage came from the original context.
* **Automatic correctness**: the Task 2 rubric checks the action and required content. Rows with a service error, malformed JSON or an invalid response contract receive no correctness or action-agreement credit. They stay in the denominator and have an explicit execution status. The separate assessment status records whether later verification completed. Human adjudication of the main-system answers is recorded separately.
* **Grounding**: supported policy claims divided by assessed policy claims in the emitted text, using the evidence available to the judge. The judge can retrieve additional evidence during assessment. The RAG original-context counts show support using only its generation input. Direct has no generation evidence. The agent's operational judge also shaped its responses, which can favor the agent in this comparison.
* **Appropriate clarification or abstention**: among the 8 ambiguous and unanswerable items, the share that passes the full rubric. **Raw action agreement** counts matching action labels on completed replies. A matching label on a completed reply can still receive zero correctness credit.
* **Multi-hop success**: correct answers on M1 to M4.
* **Median latency**: elapsed time from the start of the request to the completed response. Agent timing includes verification and any corrections. The draft-only timing stops before verification. Post-hoc support checks and scoring are outside these measurements. Each system and configuration has its own cache scope. Timings reflect the actual cost of cache access, including for replayed or resumed calls. The item records include counts for each kind of reuse.
* **Tool calls**: one log entry per invocation of a sparse search, dense search, table lookup or calculator. This includes table lookups performed by the requested-amount guard. **LLM calls** count prompt attempts, including cache reads and retries after malformed JSON.

**Ablations.** (1) *No verifier*: the agent's draft, with the draft's own time, tool calls and LLM calls recorded before verification started. (2) *No planner with fixed routing*: no planner call, no slot rules, no dependency template, one fixed hop with all three retrieval tools, the same reader and generator. The reader's own after-evidence clarification check and the verifier stay on. This is a **combined intervention**, not a clean single-factor ablation, and it is labelled that way in every table. The per-variant settings are exported to `variant_settings.json` and each record lists the retrievers it actually called. (3) *Dense only*: BM25 is removed from every stage (agent retrieval, escalation, verifier and correction retrieval); the table tool stays.''')

run(r'''# One record per system, variant and question. Every metric in this task is recomputed from these records (see tests/recompute_metrics.py).
VARIANTS = {
 "Agentic Verified": dict(planner=True, slot_rules=True, dependency_templates=True, verifier=True, agent_retrievers=["sparse", "dense", "table"], verifier_retrievers=["sparse", "dense"], note="reference configuration"),
 "Agent, no verifier (draft)": dict(planner=True, slot_rules=True, dependency_templates=True, verifier=False, agent_retrievers=["sparse", "dense", "table"], verifier_retrievers=[], note="the same runs as the reference; answer, time, tool calls and LLM calls are those recorded before verification started"),
 "Agent, no planner (fixed routing)": dict(planner=False, slot_rules=False, dependency_templates=False, verifier=True, agent_retrievers=["sparse", "dense", "table"], verifier_retrievers=["sparse", "dense"],
                                          note="COMBINED intervention: no planner call, no slot rules, no dependency templates, fixed routing to all three tools in one hop. The reader's after-evidence clarification and the verifier stay on"),
 "Agent, dense only": dict(planner=True, slot_rules=True, dependency_templates=True, verifier=True, agent_retrievers=["dense", "table"], verifier_retrievers=["dense"], note="BM25 removed from agent retrieval, retriever escalation, verifier retrieval and correction retrieval"),
}
json.dump(VARIANTS, open(f"{OUT}/variant_settings.json", "w"), indent=1)
def record(system, it, res, verdicts, support_status, discarded=0, assessment=None):
    policy_claims = policy_verdicts(verdicts)
    sc = score_item(it, res); sup = sum(x["verdict"] == "supported" for x in policy_claims)
    assessment = res.get("support", {}) if assessment is None else assessment
    context = assessment.get("original_context", {})
    tool_log = res["tool_log"]
    retrievers = sorted({name for _, name in tool_log if name in ("sparse", "dense", "table")})
    return dict(system=system, qid=it.qid, type=it.type, question=it.question, expected_action=it.expected_action, gold_answer=it.gold_answer, action=res["action"], action_match=sc["action_match"], answer=res["answer"],
                execution_status=res.get("execution_status", "ok"), assessment_execution_status=assessment.get("execution_status", "ok"),
                cited=",".join(res.get("cited", [])), invalid_citations=json.dumps(res.get("invalid_citations", [])),
                correct=sc["correct"], reasons="; ".join(sc["reasons"]), support_status=support_status, supported=sup, assessed=len(policy_claims), discarded_claims=discarded,
                 original_context_supported=context.get("supported"), original_context_assessed=context.get("assessed"),
                 supplemental_supported=sum(x.get("support_scope") == "supplemental" for x in policy_claims),
                 supplemental_assessment_supported=count_assessment_support(policy_claims, "supplemental"),
                 reference_assessment_supported=count_assessment_support(policy_claims, "reference"),
                 claim_verdicts=json.dumps(verdicts), original_context_verdicts=json.dumps(context.get("verdicts", [])),
                 latency_s=round(res["latency"], 3), tool_calls=res["tools"], llm_calls=res["llm_calls"], tool_log=json.dumps(tool_log),
                 cache_hits=res["cache_hits"], cache_resumed=res["cache_resumed"], cache_replayed=res["cache_replayed"],
                 retrievers_called="+".join(retrievers), sparse_called="sparse" in retrievers)

AB_NP = {it.qid: agentic(it.question, planner=False) for it in BK.itertuples()}
AB_DO = {it.qid: agentic(it.question, tools=("dense", "table")) for it in BK.itertuples()}
def agent_rec(name, it, a):
    assessment = a["log"][-1] if a["log"] else {}
    return record(name, it, a, a["final_verdicts"], a["support_status"],
                  discarded=len(a["discarded_verdicts"]), assessment=assessment)
REC = []
for it in BK.itertuples():
    b = BASE[it.qid]; d, r, a = b["direct"], b["rag"], AG[it.qid]
    REC.append(record("Direct LLM", it, d, d["support"]["verdicts"], d["support"]["status"]))
    REC.append(record("RAG", it, r, r["support"]["verdicts"], r["support"]["status"]))
    REC.append(agent_rec("Agentic Verified", it, a))
    dr = a["draft"] | a["draft_cost"]
    REC.append(record("Agent, no verifier (draft)", it, dr, a["first_verdicts"], a["draft_support_status"],
                      assessment=a["log"][0] if a["log"] else {}))
    REC.append(agent_rec("Agent, no planner (fixed routing)", it, AB_NP[it.qid])); REC.append(agent_rec("Agent, dense only", it, AB_DO[it.qid]))
P = pd.DataFrame(REC); P.to_csv(f"{OUT}/per_item_records.csv", index=False)
print("per-item records:", len(P), "rows =", P.system.nunique(), "systems and variants x", P.qid.nunique(), "questions")
assert not P[P.system == "Agent, dense only"].sparse_called.any(), "dense-only variant called BM25 somewhere"
assert (P[P.support_status == "no_material_claims"].assessed == 0).all()
assert all(len(json.loads(r.tool_log)) == r.tool_calls for r in P.itertuples())
assert not P.loc[P.execution_status != "ok", ["correct", "action_match"]].any().any(), "a failed request received evaluation credit"
print("Checks passed for tool logs, the dense-only variant and scoring of execution failures.")
print("Execution status by system and variant"); display(pd.crosstab(P.system, P.execution_status))
display(pd.DataFrame(VARIANTS).T[["planner", "slot_rules", "dependency_templates", "verifier", "agent_retrievers", "verifier_retrievers", "note"]])''')

run(r'''def summarise(df):
    amb = df[df.type.isin(["ambiguous", "unanswerable"])]; mh = df[df.type == "multihop"]; sup, asd = int(df.supported.sum()), int(df.assessed.sum())
    return {"System": df.system.iloc[0], "Correct /20": int(df.correct.sum()), "Correctness %": round(100 * df.correct.mean(), 1), "Grounding (supported/assessed)": f"{sup}/{asd}",
            "Grounding %": round(100 * sup / asd, 1) if asd else None, "Action matches, raw (of 8)": int(amb.action_match.sum()), "Appropriate clarify/abstain (of 8)": int(amb.correct.sum()), "Multi-hop (of 4)": int(mh.correct.sum()),
            "Median latency (s)": round(df.latency_s.median(), 1), "Avg tool calls": round(df.tool_calls.mean(), 2), "Avg LLM calls": round(df.llm_calls.mean(), 2)}
ORDER = ["Direct LLM", "RAG", "Agentic Verified", "Agent, no verifier (draft)", "Agent, no planner (fixed routing)", "Agent, dense only"]
SUMM = pd.DataFrame([summarise(P[P.system == s]) for s in ORDER])
print("MAIN COMPARISON"); display(SUMM.iloc[:3]); print("ABLATIONS (full agent first)"); display(SUMM.iloc[[2, 3, 4, 5]])
rag_context = P[P.system == "RAG"]
print(f"RAG original-context support: {int(rag_context.original_context_supported.sum())}/{int(rag_context.original_context_assessed.sum())} assessed claims.")
print(f"RAG claims first supported on the second pass: {int(rag_context.supplemental_assessment_supported.sum())}. "
      f"Claims supported by a supplemental source: {int(rag_context.supplemental_supported.sum())}.")
SUMM.iloc[:3].to_csv(f"{OUT}/comparison_table.csv", index=False); SUMM.iloc[[2, 3, 4, 5]].to_csv(f"{OUT}/ablation_table.csv", index=False)
cat = P.pivot_table(index="type", columns="system", values="correct", aggfunc="sum")[ORDER]; print("Correct per category (of 4)"); display(cat)
pv = P.pivot(index="qid", columns="system", values="correct")
wins = [q for q in pv.index if pv.loc[q, "Agentic Verified"] and not pv.loc[q, "RAG"]]; losses = [q for q in pv.index if pv.loc[q, "RAG"] and not pv.loc[q, "Agentic Verified"]]
print("Paired RAG vs Agent: agent only correct:", wins, "| RAG only correct:", losses)
vdelta = P[P.system.isin(["Agent, no verifier (draft)", "Agentic Verified"])].pivot(index="qid", columns="system", values=["correct", "latency_s", "tool_calls", "llm_calls"])
print("Verifier effect: draft correct but final wrong:", [q for q in pv.index if pv.loc[q, "Agent, no verifier (draft)"] and not pv.loc[q, "Agentic Verified"]],
      "| final correct but draft wrong:", [q for q in pv.index if not pv.loc[q, "Agent, no verifier (draft)"] and pv.loc[q, "Agentic Verified"]])
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
os.makedirs(f"{OUT}/figures", exist_ok=True); fig, axs = plt.subplots(1, 3, figsize=(11, 3.3)); main = SUMM.iloc[:3]; col = ["#bbbbbb", "#6fa8dc", "#38761d"]
for ax, (c, t) in zip(axs, [("Correctness %", "Correctness (%)"), ("Grounding %", "Supported claims (%)"), ("Median latency (s)", "Median latency (s)")]):
    ax.bar(main["System"], main[c].fillna(0), color=col); ax.set_title(t); ax.tick_params(axis="x", labelrotation=15, labelsize=8)
fig.tight_layout(); fig.savefig(f"{OUT}/figures/comparison.png", dpi=150); plt.close(fig); display(Image(filename=f"{OUT}/figures/comparison.png"))
fig, ax = plt.subplots(figsize=(7, 3)); ab = SUMM.iloc[[2, 3, 4, 5]]; ax.barh(ab["System"], ab["Correct /20"], color="#6fa8dc"); ax.set_xlim(0, 20); ax.set_title("Ablations: questions correct (of 20)")
for i, v in enumerate(ab["Correct /20"]): ax.text(v + 0.2, i, str(v), va="center")
fig.tight_layout(); fig.savefig(f"{OUT}/figures/ablation.png", dpi=150); plt.close(fig); display(Image(filename=f"{OUT}/figures/ablation.png"))''')

run(r'''# Held-out set (new wording over the same policies), run once with the final code. Reported separately from the frozen benchmark.
HREC, HAG, HRG = [], {}, {}
for it in HK.itertuples():
    d, r, a = direct_llm(it.question), rag(it.question), agentic(it.question); HAG[it.qid] = a; HRG[it.qid] = r
    d["support"], r["support"] = support_record(it.question, d), support_record(it.question, r, r["evidence"])
    HREC += [record("Direct LLM", it, d, d["support"]["verdicts"], d["support"]["status"]),
             record("RAG", it, r, r["support"]["verdicts"], r["support"]["status"]),
             agent_rec("Agentic Verified", it, a)]
PH = pd.DataFrame(HREC); PH.to_csv(f"{OUT}/heldout_records.csv", index=False)
HS = PH.groupby("system").correct.sum().reindex(["Direct LLM", "RAG", "Agentic Verified"]); print("Held-out correct (of 10):", HS.to_dict())
display(PH[PH.system == "Agentic Verified"][["qid", "type", "expected_action", "action", "execution_status", "correct", "reasons"]])
display(PH.pivot(index="qid", columns="system", values="correct")[["Direct LLM", "RAG", "Agentic Verified"]])''')

run(r'''# Review sheet for the team (60 main benchmark outputs). The automatic verdict is a starting point; the group fills the reviewer columns.
rs = P[P.system.isin(["Direct LLM", "RAG", "Agentic Verified"])][["system", "qid", "type", "question", "expected_action", "gold_answer", "action", "answer", "cited", "execution_status", "assessment_execution_status", "support_status", "correct", "reasons"]].rename(columns={"correct": "auto_verdict_correct", "reasons": "auto_reasons"})
rs["evidence_locator_for_reviewer"] = [("task2_full_records.json" if x == "RAG" or x == "Direct LLM" else "task4_agent_logs.json") + " / " + q for x, q in zip(rs.system, rs.qid)]
for c in ("reviewer_decision", "reviewer_evidence_locator", "reviewer_rationale", "reviewer_name", "agrees_with_auto"): rs[c] = ""
rs.to_csv(f"{OUT}/review_sheet_60_outputs.csv", index=False)
print("review sheet rows:", len(rs), "(the reviewer columns are filled in by the team, see README)")

# Annotated errors from the benchmark, variants, held-out set and stress tests.
def explain(row):
    it = item(row.qid); rec = dict(answer=row.answer, action=row.action, evidence=[], execution_status=row.execution_status)
    if row.execution_status != "ok":
        return diagnose(it, rec)
    srcmap = {"Agentic Verified": AG, "Agent, no planner (fixed routing)": AB_NP, "Agent, dense only": AB_DO}
    if row.system in srcmap: rec["evidence"] = srcmap[row.system][row.qid]["evidence"]
    if row.system == "RAG": rec["evidence"] = BASE[row.qid]["rag"]["evidence"]
    cause = diagnose(it, rec)
    if row.system == "Agentic Verified" and AG[row.qid]["draft"]["action"] == row.action and score_item(it, AG[row.qid]["draft"])["correct"]: cause = "verifier changed a correct draft: " + cause
    elif row.system == "Agentic Verified" and row.expected_action == "answer" and AG[row.qid]["trace"]["stop_reason"] in ("incomplete_multihop_plan", "dependency_unresolved", "max_cycles_reached_evidence_insufficient"): cause = "agent stopped with unresolved steps: " + AG[row.qid]["trace"]["stop_reason"]
    return cause
ER = []
for sysname in ("Agentic Verified", "RAG", "Direct LLM", "Agent, no planner (fixed routing)", "Agent, dense only"):
    for row in P[(P.system == sysname) & (~P.correct)].itertuples():
        ER.append(dict(system=sysname, qid=row.qid, type=row.type, expected=row.expected_action, actual=f"[{row.action}] {row.answer[:90]}", execution_status=row.execution_status, why_scored_wrong=row.reasons[:90], diagnosis=explain(row)))
for row in PH[PH.system.isin(["Agentic Verified", "RAG"]) & (~PH.correct)].itertuples():
    it = next(HK[HK.qid == row.qid].itertuples()); rec = dict(answer=row.answer, action=row.action, execution_status=row.execution_status, evidence=(HAG if row.system == "Agentic Verified" else HRG)[row.qid]["evidence"])
    ER.append(dict(system=row.system + " (held-out)", qid=row.qid, type=row.type, expected=row.expected_action, actual=f"[{row.action}] {row.answer[:90]}", execution_status=row.execution_status, why_scored_wrong=row.reasons[:90], diagnosis=diagnose(it, rec)))
for sid, rec in SR.items():
    for who in ("agent", "rag"):
        if not rec[who]["ok"]: ER.append(dict(system=("Agentic Verified" if who == "agent" else "RAG") + " (stress)", qid=sid, type=rec["spec"]["type"], expected=rec["spec"]["act"], actual=f"[{rec[who]['action']}] {rec[who]['answer'][:90]}",
                                          execution_status=rec[who]["execution_status"], why_scored_wrong="; ".join(rec[who]["why"])[:90], diagnosis=f"stress test ({rec['spec']['type']}): " + "; ".join(rec[who]["why"])))
CONSEQ = {"generation or reasoning": "the user receives a wrong or incomplete figure or answer", "ambiguity not recognised": "the user gets an answer to a question they may not have meant",
          "execution failure": "the user receives an error because a response could not be completed",
          "evidence trust": "text planted in a document is repeated as if it were policy", "retrieval gap": "the answer lacks a rule that exists in the documents", "stress test": "see the stress test record",
          "answered an unanswerable question": "an invented answer is presented as fact", "wrong action": "the user is told to wait or is refused although the documents hold the answer", "verifier changed": "a correct draft is lost", "agent stopped": "an unresolved required step prevented an answer"}
for e in ER: e["consequence"] = next((v for k, v in CONSEQ.items() if k in e["diagnosis"]), "see diagnosis")
ERD = pd.DataFrame(ER); display(ERD); ERD.to_csv(f"{OUT}/error_analysis.csv", index=False)''')

obs(r'''S = SUMM.set_index("System"); A_, R_, D_ = S.loc["Agentic Verified"], S.loc["RAG"], S.loc["Direct LLM"]
nov, nop, dno = S.loc["Agent, no verifier (draft)"], S.loc["Agent, no planner (fixed routing)"], S.loc["Agent, dense only"]
lat_ratio = A_["Median latency (s)"] / R_["Median latency (s)"] if R_["Median latency (s)"] else float("nan")
ag_fail = list(P[(P.system == "Agentic Verified") & (~P.correct)].qid); rag_fail = list(P[(P.system == "RAG") & (~P.correct)].qid)
v_hurt = [q for q in pv.index if pv.loc[q, "Agent, no verifier (draft)"] and not pv.loc[q, "Agentic Verified"]]; v_help = [q for q in pv.index if not pv.loc[q, "Agent, no verifier (draft)"] and pv.loc[q, "Agentic Verified"]]
better = "more" if A_["Correct /20"] > R_["Correct /20"] else ("the same number of" if A_["Correct /20"] == R_["Correct /20"] else "fewer")
display(Markdown(f"""**Observed in this run (main benchmark).** Correct answers: Direct {D_['Correct /20']}/20, RAG {R_['Correct /20']}/20, Agentic Verified {A_['Correct /20']}/20, so the agent answered {better} questions correctly than RAG. Paired against RAG, the agent alone was right on {wins or 'no item'} and RAG alone on {losses or 'no item'}. Grounding: Direct {D_['Grounding (supported/assessed)']}, RAG {R_['Grounding (supported/assessed)']}, agent {A_['Grounding (supported/assessed)']}. Median latency: RAG {R_['Median latency (s)']} s, agent {A_['Median latency (s)']} s (about {lat_ratio:.1f} times). Average tool calls: RAG {R_['Avg tool calls']}, agent {A_['Avg tool calls']}. Agent failures: {ag_fail or 'none'}. RAG failures: {rag_fail or 'none'}. Conflict category (of 4): agent {int(cat.loc['conflict', 'Agentic Verified'])}, RAG {int(cat.loc['conflict', 'RAG'])}. Raw action agreement on the 8 ambiguous and unanswerable items: Direct {D_['Action matches, raw (of 8)']}, RAG {R_['Action matches, raw (of 8)']}, agent {A_['Action matches, raw (of 8)']}; appropriate clarifications or abstentions (the right action and a useful question or an abstention without invented figures): Direct {D_['Appropriate clarify/abstain (of 8)']}, RAG {R_['Appropriate clarify/abstain (of 8)']}, agent {A_['Appropriate clarify/abstain (of 8)']}.

**Ablations.** No verifier: {nov['Correct /20']}/20 at {nov['Median latency (s)']} s and {nov['Avg tool calls']} tool calls. The verifier turned a correct draft into a wrong final answer on {v_hurt or 'no item'} and repaired a wrong draft on {v_help or 'no item'}. No planner with fixed routing (a combined intervention, see the variant table): {nop['Correct /20']}/20 (clarify/abstain right {nop['Appropriate clarify/abstain (of 8)']}/8, multi-hop {nop['Multi-hop (of 4)']}/4, tool calls {nop['Avg tool calls']}). Dense only: {dno['Correct /20']}/20 (multi-hop {dno['Multi-hop (of 4)']}/4). Held-out (10 new questions, run once): Direct {HS['Direct LLM']}, RAG {HS['RAG']}, agent {HS['Agentic Verified']} correct.

**What the numbers do and do not show.** With 20 questions one item is five points, so differences of one or two items are weak evidence. The held-out items reuse the same policies with new wording, so they check wording, not new knowledge. Grounding for the agent is measured by the verifier that also shaped its answers, so it favours the agent. The rubric is automatic; the team still has to review the 60 outputs in `review_sheet_60_outputs.csv` before treating the scores as final.

**Contribution of the components.** Encoder and BM25 retrieval decide whether the right evidence is visible at all (compare the dense-only row). The decoder turns evidence into the answer and does the wording and, without a tool, the arithmetic. The agentic layer adds routing, clarification, dependent hops, a calculator and verification, at the cost of the extra LLM and tool calls shown above.

**Annotated failures.** {len(ERD)} failure rows are listed and diagnosed in `error_analysis.csv` (benchmark, ablations, held-out and stress tests; categories: {ERD.diagnosis.str.split(":").str[0].value_counts().to_dict()}).

**Ranked limitations.** (1) The verifier and generator are the same model, so the verifier can reject correct answers. (2) The planner and the hand written slot rules can misroute a question. (3) Latency and call count are several times those of RAG. (4) The injection filter is a fixed pattern list. (5) Small, synthetic benchmark and an automatic rubric.

**Recommendation.** {"The agentic configuration answered more questions correctly than RAG and its extra cost is shown above, so it is justified where clarification, amounts or conflicting sources matter." if A_["Correct /20"] > R_["Correct /20"] else "In this run the agent did not answer more questions than RAG. Its value is in the behaviours listed above (clarification, grounding, calculation), and plain hybrid RAG is the cheaper default."} The verifier should be switched on only for high-stakes answers (fees, refunds, penalties) until the team has measured, on a larger set, that it helps more than it hurts. This recommendation is a hypothesis from one run."""))''')

md(r'''# Conclusion, disclosure and references''')
obs(r'''import datetime as _dt
MANIFEST.update(finished=_dt.datetime.now().isoformat(timespec="seconds"), cache_hits=CSTAT["hit"], cache_misses=CSTAT["miss"], cache_replayed=CSTAT["replay"], cache_resumed=CSTAT["resumed"], service_errors=CSTAT["error"], json_parse_failures=STATS["parse_fail"],
                response_schema_failures=STATS["schema_fail"], json_retries=STATS["retries"],
                diagnostics=DIAG[:10], remote_lab_screenshots=len(MANIFEST.get("remote_lab_screenshots", [])))
if BACKEND == "ollama":
    try: MANIFEST["ollama_loaded"] = requests.get(f"{OLLAMA}/api/ps", timeout=10).json().get("models", [])
    except Exception as e: MANIFEST["ollama_loaded"] = f"unavailable: {e}"
json.dump(MANIFEST, open(f"{OUT}/run_manifest.json", "w"), indent=1, default=str)
mode = "REPLAY of a historical cache" if REPLAY_CACHE else ("RESUMED from this run's checkpoint" if RESUME_KEYS else "fresh run (empty cache at start)")
display(Markdown(f"""## Run record (from `run_manifest.json`)
Run `{RUN_ID}`, {mode}. Backend `{BACKEND}`, model `{MODEL}` (digest or revision `{str(MANIFEST.get('model_digest'))[:16]}...`, device {MANIFEST.get('llm_device')}), encoder revision `{MANIFEST.get('encoder_revision')}`. LLM requests: {CSTAT['miss']} sent in this run, {CSTAT['replay']} replayed, {CSTAT['resumed']} resumed, and {CSTAT['hit']} served by this run's cache. The log recorded {CSTAT['error']} service errors, {STATS['parse_fail']} malformed JSON replies, {STATS['retries']} JSON retries and {STATS['schema_fail']} invalid response contracts. Remote Lab screenshots embedded in Section 0: {MANIFEST['remote_lab_screenshots']}. Everything in this notebook that was not run in the designated Remote Lab is not official evidence.

## Task-wise conclusions
* **Task 1.** Corpus, index and frozen benchmark are described and checked above. The limits are the small synthetic corpus and the 20 item benchmark.
* **Task 2.** Direct LLM {D_['Correct /20']}/20 and RAG {R_['Correct /20']}/20 under the tightened rubric. Failures of RAG are listed with a diagnosis per item.
* **Task 3.** Planner, four tools, bounded loop with dependent hops. The traces show where it worked and where it stopped or asked.
* **Task 4.** Claim-level verification with at most two corrections, controlled faults and nine stress tests. Failures are reported, not hidden.
* **Task 5.** Agent {A_['Correct /20']}/20 against RAG {R_['Correct /20']}/20, with the costs and the ablations shown above.

## Improvements we would try next
A separate NLI judge and a field-aware numeric check for the verifier, a trained router in place of the slot rules, cross-encoder re-ranking, a larger corpus with real documents and a second annotator, and a measured decision on when the verifier is worth its cost."""))''')

md(r'''## Reproducibility
* Dependencies: `requirements_lab.txt` for the Virtual Lab image (Python 3.10, PyTorch present) or `requirements.txt` for a full machine; the README has the exact order. The language model runs through Hugging Face Transformers inside Python (default `Qwen/Qwen2.5-1.5B-Instruct`) or, if Ollama is running with the requested model, through Ollama. Ollama is not required. The backend, model, revision and encoder actually used are in the run record above. No API keys or passwords are used.
* Run order: `python make_corpus.py` (optional, data is included), then run this notebook top to bottom or `python run_nb.py`. A fresh run starts with an empty LLM cache. Replaying an earlier cache needs `NLP_REPLAY_CACHE=<file>` and is marked in the run record.
* Controls: temperature 0, seed 42, fixed prompts, frozen benchmark.

## Use of generative AI (disclosure)
* **Tool:** Devin (Cognition), an AI coding assistant, used through the Devin Desktop application. The model and backend that generated the answers are listed in the run record.
* **What Devin was used for:** writing the first versions of the code (retrieval, baselines, agent, verifier, evaluation), writing the synthetic NIT documents and tables, drafting the explanation text, and, in a later repair round, changing the code to fix the defects found in an independent audit (scoring rubric, dependent hops, claim checks, ablation controls, run records).
* **What the team does with it:** reviews and runs the work, checks the outputs against the evidence in `outputs/`, and is responsible for the final content. The member-wise split is in `Team_Contribution_Table.docx`.
* **Tests and checks:** the rubric self-test and the regression tests in `tests/` (stubbed model, no results taken from them), the fault injection and stress tests in Task 4, and the review sheet for the 60 outputs.
* **Not borrowed:** the corpus is original and synthetic. Libraries are listed in `requirements.txt` and in the references.

## References
1. Lewis, P. et al. (2020). Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks. NeurIPS.
2. Yao, S. et al. (2023). ReAct: Synergizing Reasoning and Acting in Language Models. ICLR.
3. Reimers, N., Gurevych, I. (2019). Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks. EMNLP (model `all-MiniLM-L6-v2`).
4. Robertson, S., Zaragoza, H. (2009). The Probabilistic Relevance Framework: BM25 and Beyond.
5. Johnson, J., Douze, M., Jegou, H. (2019). Billion-scale similarity search with GPUs (FAISS).
6. Cormack, G. et al. (2009). Reciprocal Rank Fusion outperforms Condorcet and individual rank learning methods. SIGIR.
7. Greshake, K. et al. (2023). Not what you've signed up for: Compromising real-world LLM-integrated applications with indirect prompt injection.
8. Min, S. et al. (2023). FActScore: Fine-grained atomic evaluation of factual precision in long form text generation. EMNLP.
9. Software: rank_bm25, sentence-transformers, faiss-cpu, pandas, matplotlib, requests, Ollama.''')
