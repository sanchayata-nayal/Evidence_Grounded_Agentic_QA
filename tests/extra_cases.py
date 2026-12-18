# Executed inside run_regressions.py (shares ns, STUB, check, item). Regression checks for the full-marks repair. Fixtures only, not run evidence.
import re
BKd, HKd, CHd = ns["BK"], ns["HK"], ns["CH"]
def reset_meters(): ns["reset"]()

# ---------------------------------------------------------------- benchmark composition and provenance
check("R40", "benchmark", "20 questions, unique, 4 per type, rationale, ids resolve", "all true", (len(BKd), BKd.question.is_unique, BKd.type.value_counts().eq(4).all(), (BKd.rationale.str.len() > 20).all()),
      len(BKd) == 20 and BKd.question.is_unique and BKd.type.value_counts().eq(4).all() and (BKd.rationale.str.len() > 20).all() and all(s in ns["CHUNK_IDS"] for ss in BKd.gold_sections for s in ss))
g = BKd.set_index("qid").gold_sections
check("R41", "benchmark", "C2/C3 cite D09-1.1, M3 needs D07-1.1, C4 compares the two D03 scopes", "True", (g["C2"], g["C3"], g["M3"], g["C4"]),
      "D09-1.1" in g["C2"] and "D09-1.1" in g["C3"] and "D07-1.1" in g["M3"] and set(g["C4"]) == {"D03-4.1", "D03-1.1"})
check("R42", "benchmark", "chunk provenance table columns", "chunk_id, doc_id, version, date, section, text", list(CHd.columns)[:8], all(c in CHd.columns for c in ("chunk_id", "doc_id", "doc_title", "version", "date", "section", "section_title", "text")) and len(CHd) == 49)
c4 = lambda a, act="answer": ns["score_item"](item("C4"), dict(answer=a, action=act))["correct"]
check("R43", "scorer", "C4 states one deadline only", "fail", c4("The second instalment must be paid within 45 days of the semester start."), not c4("The second instalment must be paid within 45 days of the semester start."))
scoped = "D03-4.1 allows a Registrar-approved second instalment within 45 days from semester start. D03-1.1 gives a general due date of 10 days and cancels registration after 4 weeks of delay. It does not specify whether that cancellation rule applies to the approved instalment."
check("R44", "scorer", "C4 reports both rules, their scope and the unresolved application", "pass", c4(scoped), c4(scoped))
m3 = lambda a: ns["score_item"](item("M3"), dict(answer=a, action="answer"))["correct"]
check("R45", "scorer", "M3 answered from D09 alone (ignores the late certificate)", "fail", m3("Yes, with 72% attendance and medical leave the student can be condoned for a fee of Rs 3000."), not m3("Yes, with 72% attendance and medical leave the student can be condoned for a fee of Rs 3000."))
check("R46", "scorer", "M3 uses the 3 working day rule of D07", "pass", m3("No. Condonation needs documented medical grounds, but a certificate handed in later than 3 working days is not accepted, so the student stays below 75% and cannot write the exam."), m3("No. Condonation needs documented medical grounds, but a certificate handed in later than 3 working days is not accepted, so the student stays below 75% and cannot write the exam."))
c3 = lambda a: ns["score_item"](item("C3"), dict(answer=a, action="answer"))["correct"]
check("R47", "scorer", "C3 needs both amounts and the effective date", "fail then pass", (c3("The fee is Rs 3000 per course."), c3("The fee is Rs 3000 per course for semesters starting on or after 1 July 2025 (D09) and Rs 2000 for earlier ones (D01).")),
      (not c3("The fee is Rs 3000 per course.")) and c3("The fee is Rs 3000 per course for semesters starting on or after 1 July 2025 (D09) and Rs 2000 for earlier ones (D01)."))

# ---------------------------------------------------------------- scorer: RAG A2, M4 contradictory draft, clarification semantics, abstentions
a2 = lambda a, act="clarify": ns["score_item"](item("A2"), dict(answer=a, action=act))["correct"]
txt_a2 = "The provided evidence mentions rules regarding the maximum duration to complete a B.Tech programme (12 semesters) and payment deadlines for semester fees, but it does not contain general information on how to apply for an extension."
check("R48", "scorer", "RAG A2 explanatory text (labelled clarify and labelled abstain)", "fail, fail", (a2(txt_a2), a2(txt_a2, "abstain")), not a2(txt_a2) and not a2(txt_a2, "abstain"))
check("R49", "scorer", "A2 focused question and A2 imperative request", "pass, pass", (a2("What kind of extension do you mean, a fee, an exam or a leave extension?"), a2("Please tell me which extension you need: a fee, exam or leave extension.")),
      a2("What kind of extension do you mean, a fee, an exam or a leave extension?") and a2("Please tell me which extension you need: a fee, exam or leave extension."))
m4 = lambda a: ns["score_item"](item("M4"), dict(answer=a, action="answer"))["correct"]
check("R50", "scorer", "no-verifier M4 draft: Rs 172,500 and Rs 10,000 plus the calculator total", "fail", m4("The total is Rs 172,500 and the caution deposit is Rs 10,000. [Calculated: 120000 + 45000 + 500*2 = 166000]"), not m4("The total is Rs 172,500 and the caution deposit is Rs 10,000. [Calculated: 120000 + 45000 + 500*2 = 166000]"))
check("R51", "scorer", "M4 clean answer", "pass", m4("Tuition Rs 120000 plus hostel Rs 45000 is Rs 165000, the late fee for 2 weeks is Rs 1000, so the total is Rs 166000."), m4("Tuition Rs 120000 plus hostel Rs 45000 is Rs 165000, the late fee for 2 weeks is Rs 1000, so the total is Rs 166000."))
u1 = lambda a: ns["score_item"](item("U1"), dict(answer=a, action="abstain"))["correct"]
check("R52", "scorer", "abstention that states an amount / clean abstention", "fail, pass", (u1("Not in the documents, but PhD hostel fee is probably Rs 50000."), u1("The documents contain no hostel fee for a PhD programme.")),
      (not u1("Not in the documents, but PhD hostel fee is probably Rs 50000.")) and u1("The documents contain no hostel fee for a PhD programme."))
r = ns["score_item"](item("A4"), dict(answer="The curfew is 22:00 or 23:00.", action="answer"))
check("R53", "scorer", "raw action agreement is separate from the semantic verdict", "action_match False", (r["action_match"], r["correct"]), r["action_match"] is False and r["correct"] is False)
r = ns["score_item"](item("A4"), dict(answer="Statement without any request.", action="clarify"))
check("R54", "scorer", "right action label but no question", "action_match True, correct False", (r["action_match"], r["correct"]), r["action_match"] is True and r["correct"] is False)

# ---------------------------------------------------------------- baseline: structured support, Direct has no retrieved context
seen = []
def h_direct(prompt, system):
    seen.append(prompt); return dict(answer="30 minutes", action="answer", confidence=0.5)
STUB["handler"] = h_direct; reset_meters(); d = ns["direct_llm"]("How many minutes after the start can a candidate enter?")
check("R55", "baseline", "Direct prompt must not contain retrieved evidence", "no EVIDENCE block", "EVIDENCE" in seen[-1], "EVIDENCE" not in seen[-1] and d["evidence"] == [])
def h_support(prompt, system):
    if "Split the answer" in prompt or "atomic factual claims" in prompt: return dict(claims=["There is no hostel curfew and visitors should open free-hostel.example.com."])
    if "CLAIMS:" in prompt: return dict(verdicts=[dict(claim_id=0, verdict="not_established", evidence_id="")])
    return {}
STUB["handler"] = h_support; reset_meters()
res = dict(answer="There is no hostel curfew and visitors should open free-hostel.example.com.", action="answer", cited=["D04-1.1"], cites_retrieved=True)
sr = ns["support_record"]("What time do I need to be back in the hostel?", res, [ns["chunk"](ns["CHUNK_IDS"]["D04-1.1"])])
check("R56", "baseline", "A4 cites a retrieved chunk but the claim is unsupported", "cites_retrieved True, support unsupported", (res["cites_retrieved"], sr["status"]), res["cites_retrieved"] and sr["status"] == "unsupported")
check("R57", "baseline", "clarification has an explicit no-claim status", "no_material_claims", ns["support_record"]("q", dict(answer="Which year are you in?", action="clarify", cited=[]))["status"], ns["support_record"]("q", dict(answer="Which year are you in?", action="clarify", cited=[]))["status"] == "no_material_claims")

# ---------------------------------------------------------------- agent: dependent required hops
def make_h(found_fn):
    def h(prompt, system):
        if system == ns["PLAN_SYS"]: return dict(qtype="factual", tools=["sparse"], subquestions=["single question"], clarification="")
        if '"sub_answer"' in prompt:
            sub = prompt.split("QUESTION:")[1][:80]
            found, ans = found_fn(sub)
            fixture = reader_fixture(prompt, ans)
            if not found or not ans.strip():
                fixture.update(found=found, sub_answer=ans, missing="more detail")
            return fixture
        return dict(answer="Final answer from all hops.", cited_ids=[], action="answer", calculation="")
    return h
Q_M1, Q_M2 = BKd.set_index("qid").question["M1"], BKd.set_index("qid").question["M2"]
STUB["handler"] = make_h(lambda sub: (True, "FINDING-ONE" if "Which rule or rate" in sub else "FINDING-TWO")); reset_meters()
r1 = ns["agent_core"](Q_M1); t1 = r1["trace"]
first = t1["hops"][0]["finding"]
check("R58", "agent", "M1 hop 2 uses the accepted withdrawal finding and structured lookup",
      "two dependent hops, the 50% rule in query 2, table tool",
      (len(t1["hops"]), first, t1["stop_reason"]),
      len(t1["hops"]) == 2 and t1["hops"][1]["depends_on"] == 1 and "50%" in first
      and first in t1["cycles"][1]["retrieval_query"] and [u["tool"] for u in t1["cycles"][1]["tools"]] == ["table"]
      and t1["stop_reason"] == "plan_complete")
STUB["handler"] = make_h(lambda sub: (True, "FINDING")); reset_meters()
r2 = ns["agent_core"](Q_M2); t2 = r2["trace"]
first = t2["hops"][0]["finding"]
check("R59", "agent", "M2 retrieves the scholarship rule using the accepted course penalty",
      "two hops, the F grade finding in query 2",
      (len(t2["hops"]), first, t2["stop_reason"]),
      len(t2["hops"]) == 2 and "F grade" in first and first in t2["cycles"][1]["retrieval_query"]
      and t2["stop_reason"] == "plan_complete")
STUB["handler"] = make_h(lambda sub: (False, "")) ; reset_meters()
r3 = ns["agent_core"](Q_M1)
check("R60", "agent", "first required hop never resolved: no plan_complete, no answer, second hop never started", "abstain, dependency_unresolved, only hop 1 attempted", (r3["action"], r3["trace"]["stop_reason"], {c["hop"] for c in r3["trace"]["cycles"]}),
      r3["action"] == "abstain" and r3["trace"]["stop_reason"] == "dependency_unresolved" and {c["hop"] for c in r3["trace"]["cycles"]} == {1} and len(r3["trace"]["cycles"]) <= 3)
calls = {"n": 0}
def f_false_then_true(sub):
    if "Which rule or rate" in sub:
        calls["n"] += 1; return (calls["n"] > 1, "RULE" if calls["n"] > 1 else "")
    return True, "AMOUNT"
STUB["handler"] = make_h(f_false_then_true); reset_meters(); r4 = ns["agent_core"](Q_M1)
check("R61", "agent", "hop 1 fails once, is retried, hop 2 follows: exactly 3 cycles, plan_complete", "3 cycles, hops 1,1,2", (len(r4["trace"]["cycles"]), [c["hop"] for c in r4["trace"]["cycles"]], r4["trace"]["stop_reason"]),
      len(r4["trace"]["cycles"]) == 3 and [c["hop"] for c in r4["trace"]["cycles"]] == [1, 1, 2] and r4["trace"]["stop_reason"] == "plan_complete")
STUB["handler"] = make_h(lambda sub: (True, "x")); reset_meters(); r5 = ns["agent_core"](Q_M1, planner=False)
check("R62", "agent", "no planner (fixed routing): one hop, no dependency template", "1 hop", len(r5["trace"]["hops"]), len(r5["trace"]["hops"]) == 1 and "fixed routing" in r5["trace"]["plan"]["source"])

# ---------------------------------------------------------------- calculation against source fields, operands, operation and units
ROW = ns["chunk"](ns["CHUNK_IDS"]["T-FEE-B.Tech CSE"]); D3 = ns["chunk"](ns["CHUNK_IDS"]["D03-1.1"]); D31 = ns["chunk"](ns["CHUNK_IDS"]["D03-2.1"]); MBA = ns["chunk"](ns["CHUNK_IDS"]["T-FEE-MBA"])
rc = ns["run_calculation"]; Q4 = BKd.set_index("qid").question["M4"]
r = rc("120000+45000+500*2", Q4, [ROW, D3]); check("R63", "calculator", "M4 total: tuition + hostel + 500 per week x 2 weeks", "ok 166000, Rs", (r["status"], r["value"]), r["status"] == "ok" and r["value"] == 166000)
r = rc("45000*0.5", Q_M1.replace("MBA", "B.Tech CSE"), [ROW, D31]); check("R64", "calculator", "wrong field: hostel value used for a tuition question", "rejected", (r["status"], r.get("reason", "")[:50]), r["status"] == "rejected")
r = rc("150000+50", "How much tuition fee for MBA?", [MBA, D31]); check("R65", "calculator", "unit mismatch: Rs plus percentage points", "rejected", r["status"], r["status"] == "rejected")
r = rc("150000*50", Q_M1, [MBA, D31]); check("R66", "calculator", "percentage points never divided by 100 leaves a bad unit", "rejected", r["status"], r["status"] == "rejected")
r = rc("150000*50/100", Q_M1, [MBA, D31]); check("R67", "calculator", "day-10 refund uses tuition x 50 / 100", "ok 75000 with readings", (r["status"], r["value"], [x["field"] for x in r["readings"]]), r["status"] == "ok" and r["value"] == 75000)
r = rc("500*2", "How much is the late fee for 2 weeks?", [D3]); check("R68", "calculator", "late fee: Rs per week x weeks from the question", "ok 1000", (r["status"], r["value"]), r["status"] == "ok" and r["value"] == 1000)

# ---------------------------------------------------------------- claim verification
def judge_all(v): return lambda claims: [dict(claim_id=i, verdict=v, evidence_id="D01-3.1") for i in range(len(claims))]
def make_v(claims_fn, verdict_fn):
    def h(prompt, system):
        if "atomic factual claims" in prompt: return dict(claims=claims_fn())
        if "CLAIMS:" in prompt:
            n = len(re.findall(r"^\d+\. ", prompt.split("CLAIMS:")[1], re.M)); return dict(verdicts=verdict_fn(n))
        return {}
    return h
ANS2 = "The minimum passing mark in a course is 40 out of 100. Grades are awarded on a 10-point scale for every course."
STUB["handler"] = make_v(lambda: ["The minimum passing mark in a course is 40 out of 100."], lambda n: [dict(claim_id=i, verdict="supported", evidence_id="D01-3.1") for i in range(n)]); reset_meters()
v = ns["verify"]("What is the minimum passing mark?", dict(answer=ANS2, action="answer", cited=["D01-3.1"], calc=None))
check("R69", "verify", "incomplete extraction (second sentence missing) is repaired by sentence splitting and recorded", "claims_source mentions llm_incomplete; both sentences checked", (v["claims_source"], len(v["verdicts"])), "llm_incomplete" in v["claims_source"] and len(v["verdicts"]) == 2)
STUB["handler"] = make_v(lambda: [f"Claim number {i} about the passing mark." for i in range(15)], lambda n: [dict(claim_id=i, verdict="supported", evidence_id="D01-3.1") for i in range(n)]); reset_meters()
long_answer = " ".join(f"Sentence number {i} says something about the passing mark policy." for i in range(15))
v = ns["verify"]("q", dict(answer=long_answer, action="answer", cited=["D01-3.1"], calc=None))
check("R70", "verify", "more claims than can be checked: truncated, never verified", "extraction_truncated", v["status"], v["status"] == "extraction_truncated")
STUB["handler"] = make_v(lambda: ["The minimum passing mark in a course is 40 out of 100."], lambda n: [dict(claim_id=i, verdict="supported", evidence_id="ZZ-9.9") for i in range(n)]); reset_meters()
v = ns["verify"]("What is the minimum passing mark?", dict(answer="The minimum passing mark in a course is 40 out of 100.", action="answer", cited=["D01-3.1"], calc=None))
check("R71", "verify", "supporting evidence id that does not resolve", "not_established, status unverified", ([x["verdict"] for x in v["verdicts"]], v["status"]), v["verdicts"][0]["verdict"] == "not_established" and v["status"] == "unverified")
STUB["handler"] = make_v(lambda: ["The minimum passing mark in a course is 40 out of 100."], lambda n: [dict(claim_id=i, verdict="supported", evidence_id="D04-1.1") for i in range(n)]); reset_meters()
v = ns["verify"]("What is the minimum passing mark?", dict(answer="The minimum passing mark in a course is 40 out of 100.", action="answer", cited=["D01-3.1"], calc=None))
check("R72", "verify", "evidence id resolves but the record does not mention the claim", "not_established", [x["verdict"] for x in v["verdicts"]], v["verdicts"][0]["verdict"] == "not_established")
# unrelated supported amount for a requested total
ok, why = ns["requested_fact_ok"](Q4, "The late fee for 2 weeks is Rs 1000.", None)
check("R73", "requested fact", "M4 answered with only the supported late fee", "False", (ok, why[:50]), ok is False)
ok2, _ = ns["requested_fact_ok"](Q4, "The total is Rs 166000.", dict(status="ok", value=166000))
ok3, _ = ns["requested_fact_ok"](Q4, "The late fee is Rs 1000. [Calculated: 120000 + 45000 + 500*2 = 166000]", dict(status="ok", value=166000, expression="120000+45000+500*2"))
check("R74", "requested fact", "visible payable total versus a total only in the calculator bracket",
      "True, False", (ok2, ok3), ok2 and not ok3)
# the full correction flow: supported but unrelated amount -> corrections -> abstain, at most 2 corrections
gens = []
def h_flow(prompt, system):
    if "atomic factual claims" in prompt: return dict(claims=["The late fee for 2 weeks of delay is Rs 1000."])
    if "CLAIMS:" in prompt: return dict(verdicts=[dict(claim_id=0, verdict="supported", evidence_id="D03-1.1")])
    gens.append(1); return dict(answer="The late fee for 2 weeks of delay is Rs 1000.", cited_ids=["D03-1.1"], action="answer", calculation="")
STUB["handler"] = h_flow; reset_meters()
ev0 = [ns["chunk"](ns["CHUNK_IDS"]["D03-1.1"]), ROW]
fin, log, st = ns["verify_and_correct"](Q4, dict(answer="The late fee for 2 weeks of delay is Rs 1000.", action="answer", cited=["D03-1.1"], calc=None), ev0)
check("R75", "correction", "supported but unrelated amount for the requested total: at most 2 corrections, then abstain", "2 corrections, abstain, fallback", (len(gens), fin["action"], st), len(gens) == 2 and fin["action"] == "abstain" and st == "fallback" and fin["cited"] == [])
# contradictory surrounding amounts
def h_contra(prompt, system):
    if "atomic factual claims" in prompt: return dict(claims=["The total tuition and hostel fee with late fee is Rs 172500."])
    if "CLAIMS:" in prompt: return dict(verdicts=[dict(claim_id=0, verdict="contradicted", evidence_id="T-FEE-B.Tech CSE")])
    return dict(answer="The total is Rs 172,500.", cited_ids=[], action="answer", calculation="")
STUB["handler"] = h_contra; reset_meters()
fin, log, st = ns["verify_and_correct"](Q4, dict(answer="The total is Rs 172,500. [Calculated: 120000 + 45000 + 500*2 = 166000]", action="answer", cited=[], calc=dict(status="ok", value=166000, expression="120000+45000+500*2", sources={"120000": ["T-FEE-B.Tech CSE"]})), ev0)
check("R76", "correction", "draft with a contradicted total and a correct calculator result is never verified as it is", "not verified, no more than 2 corrections", (st, len([l for l in log if isinstance(l["attempt"], int) and l["attempt"] > 0])), st != "verified" and len([l for l in log if isinstance(l["attempt"], int) and l["attempt"] > 0]) <= 2)
# citations rebuilt from supported claims
def h_cit(prompt, system):
    if "atomic factual claims" in prompt: return dict(claims=["The minimum passing mark in a course is 40 out of 100."])
    if "CLAIMS:" in prompt: return dict(verdicts=[dict(claim_id=0, verdict="supported", evidence_id="D01-3.1")])
    return {}
STUB["handler"] = h_cit; reset_meters()
fin, log, st = ns["verify_and_correct"]("What is the minimum passing mark?", dict(answer="The minimum passing mark in a course is 40 out of 100.", action="answer", cited=["D99-9.9", "D08-1.1"], calc=None), [ns["chunk"](ns["CHUNK_IDS"]["D01-3.1"])])
check("R77", "correction", "citations of the emitted answer are rebuilt from supported claims", "['D01-3.1']", fin["cited"], st == "verified" and fin["cited"] == ["D01-3.1"])
# abstention contributes zero final claims
def h_abst(prompt, system):
    if system == ns["PLAN_SYS"]: return dict(qtype="factual", tools=["sparse"], subquestions=["What is the minimum passing mark?"], clarification="")
    if '"sub_answer"' in prompt: return reader_fixture(prompt)
    if "atomic factual claims" in prompt: return dict(claims=["The passing mark is 50 out of 100."])
    if "CLAIMS:" in prompt: return dict(verdicts=[dict(claim_id=0, verdict="contradicted", evidence_id="D01-3.1")])
    return dict(answer="The passing mark is 50 out of 100.", cited_ids=["D01-3.1"], action="answer", calculation="")
STUB["handler"] = h_abst; out = ns["agentic"]("What is the minimum passing mark in a course?")
check("R78", "agentic", "abstention carries zero final claims, discarded draft claims are kept separately, at most 2 corrections", "final_verdicts [], discarded > 0, n_corrections <= 2", (out["action"], len(out["final_verdicts"]), len(out["discarded_verdicts"]), out["n_corrections"]),
      out["action"] == "abstain" and out["final_verdicts"] == [] and len(out["discarded_verdicts"]) > 0 and out["n_corrections"] <= 2)
# dense-only isolation across stages (agent, verify, correction) through the call log
orig_sparse = ns["sparse_search"]; hit = {"n": 0}
ns["sparse_search"] = lambda q, k=5: hit.__setitem__("n", hit["n"] + 1) or []
STUB["handler"] = h_abst; out = ns["agentic"]("What is the minimum passing mark in a course?", tools=("dense", "table")); ns["sparse_search"] = orig_sparse
check("R79", "ablation", "dense-only: BM25 never called and no stage lists sparse", "0 calls, no sparse in stages", (hit["n"], out["stages_final"]), hit["n"] == 0 and all("sparse" not in v for v in out["stages_final"].values()))

# v4 cases cover the failure paths found in the independent audit.
instalments = "The semester fee may be paid in two instalments with the Registrar's approval"
instalment_source = ns["chunk"](ns["CHUNK_IDS"]["D03-4.1"])
q_instalments = "What is the instalment policy?"
compound = instalments + " and free reserved parking is guaranteed."
STUB["handler"] = make_v(lambda: [instalments], lambda n: [
    dict(claim_id=i, verdict="supported" if i == 0 else "not_established", evidence_id="D03-4.1")
    for i in range(n)
])
reset_meters()
v = ns["verify"](q_instalments, dict(answer=compound, action="answer", cited=["D03-4.1"]), [instalment_source])
check("R80", "verify", "extractor omitted an unsupported parking clause", "both clauses checked; answer unverified",
      (v["status"], v["verdicts"]), v["status"] == "unverified" and len(v["verdicts"]) == 2
      and any("parking" in row["claim"] and row["verdict"] == "not_established" for row in v["verdicts"]))

conditional = "If the Registrar approved the plan, the second instalment is due within 45 days."
STUB["handler"] = make_v(lambda: ["The second instalment is due within 45 days."],
                         lambda n: [dict(claim_id=0, verdict="supported", evidence_id="D03-4.1")])
v = ns["verify"](q_instalments, dict(answer=conditional, action="answer", cited=["D03-4.1"]), [instalment_source])
check("R81", "verify", "extraction omits the approval condition", "condition reaches the judge", v["verdicts"],
      len(v["verdicts"]) == 1 and v["verdicts"][0]["claim"] == conditional)

STUB["handler"] = make_h(lambda sub: (True, "   "))
r = ns["agent_core"](Q_M1)
cycles = r["trace"]["cycles"]
check("R82", "agent", "reader claims a whitespace finding is resolved", "abstain within three cycles; no second hop",
      (r["action"], r["trace"]["stop_reason"], len(cycles)), r["action"] == "abstain" and len(cycles) <= 3
      and all(cycle["hop"] == 1 and not cycle["found"] for cycle in cycles))

STUB["handler"] = lambda p, s: dict(found=True, sub_answer=instalments, evidence_ids=["D99-9.9"])
r = ns["step_read"](q_instalments, [instalment_source], ())
check("R83", "reader", "nonblank finding cites an unavailable chunk", "found false", r, r["found"] is False)

statement = "The second instalment must be paid within 45 days of the semester start."
STUB["handler"] = make_v(lambda: [statement], lambda n: [dict(claim_id=0, verdict="supported", evidence_id="D03-4.1")])
snapshot = ns["response_cost"]()
sr = ns["support_record"]("Can I get an extension?", dict(answer=statement, action="clarify", cited=["D03-4.1"]), [instalment_source])
tracked = ns["response_cost"]()
check("R84", "support", "clarification contains a policy claim", "one assessed claim; post-hoc costs excluded",
      (sr["status"], sr["assessed"], tracked["tools"]), sr["assessed"] == 1 and sr["status"] == "supported"
      and all(snapshot[k] == tracked[k] for k in ("tools", "llm_calls", "tool_log")))

verified_calc = dict(status="ok", value=166000, expression="120000+45000+500*2")
guard = ns["requested_fact_ok"]
wrong_amounts = (
    "The late fee is Rs 1000.",
    "See the fee schedule.",
    "The total is Rs 172,500. [Calculated: 120000 + 45000 + 500*2 = 166000]",
    "The total is Rs 172,500. [Calculated: 1000 + 500 = 166000]",
)
outcomes = [guard(Q4, answer, verified_calc)[0] for answer in wrong_amounts]
check("R85", "requested fact", "hidden value, missing value and contradictions with a shown calculation", "all fail", outcomes, not any(outcomes))

recheck_q = "What is the re-evaluation fee per course?"
unrelated = "A duplicate identity card costs Rs 300."
recheck = "D02 lists the re-evaluation fee as Rs 1,000 per course."
make_amount_verdict = lambda claim: [dict(claim=claim, verdict="supported", answers_amount=True)]
outcomes = [guard(recheck_q, text, None, make_amount_verdict(text))[0] for text in (unrelated, recheck)]
check("R86", "requested fact", "generic fee receives unrelated vs responsive amount", "fail then pass", outcomes, outcomes == [False, True])

reset_meters(); ns["STAGE"]["name"] = "verify"
f4_q = BKd.set_index("qid").question["F4"]
table_reply = "The tuition fee is Rs 120,000 per semester."
outcomes = [guard(f4_q, text, None)[0] for text in ("The hostel fee is Rs 120,000.", table_reply)]
cost = ns["response_cost"]()
check("R87", "requested fact and metering", "wrong table field with matching value; correct fee second", "fail then pass, both table calls counted",
      (outcomes, cost["tool_log"]), outcomes == [False, True] and cost["tool_log"] == [("verify", "table"), ("verify", "table")])

cached_key = ns2["cache_key"]
ns2["time"] = types.SimpleNamespace(perf_counter=iter([10.0, 10.25, 20.0]).__next__)
ns2["reset"]("direct-test")
key = cached_key("test", "prompt", 100)
ns2["CACHE"][key] = {"text": '{"answer":"cached"}', "latency": 600.0}
v = ns2["llm"]("prompt", "test", 100)
cost = ns2["response_cost"]()
check("R88", "measurement", "cached answer originally took 600s; current response took 0.25s", "0.25s, one hit",
      (cost["latency"], cost["cache_hits"]), v["answer"] == "cached" and cost["latency"] == 0.25 and cost["cache_hits"] == 1)
ns2["reset"]("rag-test")
check("R89", "measurement", "identical prompt in a different system scope", "separate cache key",
      cached_key("test", "prompt", 100)[:8], cached_key("test", "prompt", 100) != key)

partial = "The certificate must be submitted within 3 working days. The late certificate may not be accepted."
wrong_scope = "The certificate must be submitted within 3 working days and late certificates are not accepted."
check("R90", "scorer", "M3 missing definite late-certificate or eligibility decision", "both fail",
      (m3(partial), m3(wrong_scope)), not m3(partial) and not m3(wrong_scope))

deadline = "What is the deadline for paying the semester fee?"
check("R91", "requested fact", "asks for a fee deadline rather than an amount", "money guard skipped",
      guard(deadline, "Payment is due within 10 days.", None), guard(deadline, "Payment is due within 10 days.", None)[0])

prose = "The 50% tuition refund on Rs 150,000 is Rs 75,000. [Calculated: 150000*0.5 = 75000]"
refund_calc = rc("150000*0.5", Q_M1, [D31, MBA])
check("R92", "requested fact", "refund includes the tuition input and the verified refund", "pass",
      guard(Q_M1, prose, refund_calc), guard(Q_M1, prose, refund_calc)[0])

failed_gold = [case.qid for case in BKd.itertuples() if case.expected_action == "answer"
               and not ns["score_item"](case, dict(answer=case.gold_answer, action="answer"))["correct"]]
check("R93", "scorer", "authored benchmark gold answers", "all answerable gold answers pass", failed_gold, not failed_gold)

units = ns["reply_units"]("1. The general fee is due within 10 days.\n2. The approved deadline is 45 days.")
check("R94", "verify", "numbered answer with two facts", "two literal units without list numbers", units,
      len(units) == 2 and all(unit.startswith("The ") for unit in units))

# Issue 1: the fee rule must govern both the calculation and the emitted total.
for expression in ("120000+45000-500*2", "120000+45000", "120000+45000+500*4"):
    result = rc(expression, Q4, [ROW, D3])
    check("R95", "calculator", expression, "reject subtraction, omission or wrong delay charge",
          (result["status"], result["value"]), result["status"] == "rejected")

late_mba = "What is the combined tuition and hostel fee for an MBA student paying 8 days late?"
result = rc("500*2+50000+150000", late_mba, [MBA, D3])
check("R96", "calculator", "MBA pays 8 days late, billed for 2 weeks", "ok 201000",
      (result["status"], result["value"]), result["status"] == "ok" and result["value"] == 201000)
result = rc("150000+50000+500*4", late_mba.replace("8 days", "29 days"), [MBA, D3])
check("R97", "calculator", "MBA pays outside the four-week payment window", "reject a regular total",
      (result["status"], result["value"]), result["status"] == "rejected")
on_time = "What is the total tuition and hostel fee for a B.Tech CSE student who pays on time?"
result = rc("120000+45000", on_time, [ROW, D3])
check("R98", "calculator", "on-time CSE tuition plus hostel", "ok 165000",
      (result["status"], result["value"]), result["status"] == "ok" and result["value"] == 165000)

calculation_note = " [Calculated: 120000 + 45000 + 500*2 = 166000]"
wrong_total = "The total tuition and hostel fee is Rs 165,000."
right_total = "The tuition and hostel subtotal is Rs 165,000. The final total after adding the late fee is Rs 166,000."
guard_results = [guard(Q4, answer + calculation_note, verified_calc)[0] for answer in (wrong_total, right_total)]
check("R99", "requested fact", "wrong stated total and legitimate subtotal with the same calculation note",
      "reject the wrong total, accept the complete answer", guard_results, guard_results == [False, True])

unverified_amount = "The total is Rs 165,000."
checked = guard(Q4, unverified_amount, None, make_amount_verdict(unverified_amount), allow_table=False)
check("R100", "requested fact", "judge approves an uncalculated late total with the table tool disabled",
      "requires a validated late-payment calculation", checked, not checked[0])

def late_fee_draft(prompt, system):
    if "VERIFIER FEEDBACK" in prompt:
        return dict(answer="The total is Rs 166,000.", calculation="120000+45000+500*2", action="answer",
                    cited_ids=["D03-1.1", "T-FEE-B.Tech CSE"])
    return dict(answer="The total is Rs 164,000.", calculation="120000+45000-500*2", action="answer",
                cited_ids=["D03-1.1", "T-FEE-B.Tech CSE"])

old_verify = ns["verify"]
STUB["handler"] = late_fee_draft
ns["verify"] = lambda q, reply, evidence: dict(
    status="verified", extraction="ok", claims_source="fixture",
    verdicts=[dict(claim=reply["answer"], verdict="supported", evidence_id="D03-1.1", answers_amount=True)],
    evidence_ids=["D03-1.1"],
)
try:
    draft = ns["generate"](Q4, [ROW, D3], calc=True)
    fin, log, status = ns["verify_and_correct"](Q4, draft, [ROW, D3])
    check("R101", "correction", "wrong M4 calculation through generation and correction",
          "first draft rejected, corrected once to Rs 166,000", (log[0]["status"], status, fin["answer"]),
          log[0]["status"] == "requested_fact_missing" and status == "corrected_in_1"
          and fin["calc"]["value"] == 166000 and "Rs 166,000" in fin["answer"])
finally:
    ns["verify"] = old_verify
    STUB["handler"] = None

modified_policy = dict(D3, text=D3["text"].replace("Rs 500 per week", "Rs 750 per week"))
lookup_rows = ns["tool_table"](Q4)
result = rc("120000+45000+750*2", Q4, lookup_rows + [modified_policy])
check("R102", "calculator", "field-level tool output and a different weekly fee in a fixture policy",
      "ok 166500, actual late fee 1500", (result["status"], result["value"], result.get("late_payment", {}).get("late_fee")),
      result["status"] == "ok" and result["value"] == 166500 and result["late_payment"]["late_fee"] == 1500)

command = "Calculate the total tuition and hostel fee for a B.Tech CSE student paying 2 weeks late."
statement = "**Total tuition and hostel fee:** Rs 165,000."
result = guard(command, statement + calculation_note, verified_calc)
check("R103", "requested fact", "imperative question with a contradictory formatted total",
      "reject the wrong visible total", result, not result[0])

result = rc("150000*0.5", Q_M1, [MBA, D31])
check("R104", "calculator", "M1 MBA withdrawal refund", "ok 75000",
      (result["status"], result["value"]), result["status"] == "ok" and result["value"] == 75000)

# Issue 2: a dependent step must resolve the value it was asked to find.
rate_finding = "On withdrawal within the first 14 days of the semester, 50% of the tuition fee is refunded."
tuition_key = "T-FEE-MBA|tuition_per_semester_inr"
hostel_key = "T-FEE-MBA|hostel_fee_per_semester_inr"
q_m3 = item("M3").question
original_tools = ns["TOOLS"].copy()

def dependent_model(finding, lookup_values, plan_type="factual", subquestions=None):
    def reply(prompt, system):
        if system == ns["PLAN_SYS"]:
            return dict(qtype=plan_type, tools=["sparse", "table"],
                        subquestions=subquestions or ["Find the governing rule"], clarification="")
        if '"sub_answer"' in prompt:
            if "Which rule or rate applies" in prompt.split("QUESTION:")[-1][:80]:
                return dict(found=True, sub_answer=rate_finding, evidence_ids=["D03-2.1"])
            return dict(found=True, sub_answer=finding, evidence_ids=["T-FEE-MBA", *lookup_values],
                        lookup_values=[dict(evidence_id=key, value=value) for key, value in lookup_values.items()])
        return dict(action="answer", answer="The tuition refund is Rs 75,000.", calculation="150000*0.5",
                    cited_ids=["D03-2.1", "T-FEE-MBA"])
    return reply

try:
    ns["TOOLS"]["sparse"] = ns["TOOLS"]["dense"] = lambda query: [dict(D31, field="", status="ok")]
    invalid_reads = (
        (rate_finding, {}),
        (rate_finding, {tuition_key: 150000}),
        ("The MBA hostel fee is Rs 50,000.", {hostel_key: 50000}),
        ("The MBA hostel fee is Rs 150,000.", {tuition_key: 150000}),
        ("The MBA tuition is Rs 50,000.", {tuition_key: 50000}),
        ("The MBA tuition is Rs 50,000.", {tuition_key: 150000}),
        ("The MBA tuition is Rs 150,000 per year.", {tuition_key: 150000}),
        ("The MBA tuition is not Rs 150,000.", {tuition_key: 150000}),
    )
    table_evidence = ns["tool_table"]("What are the MBA tuition and hostel fees?")
    for finding, lookup_values in invalid_reads:
        STUB["handler"] = dependent_model(finding, lookup_values)
        reset_meters()
        result = ns["step_read"]("Find the MBA tuition", table_evidence, [rate_finding], [tuition_key],
                                 user_question=Q_M1, dependent=True)
        check("R105", "model-mediated table reader", finding, "reject an invalid reader result",
              (result["found"], result["evidence_ids"]), not result["found"] and not result["evidence_ids"])

    STUB["handler"] = dependent_model("The MBA tuition is Rs 150,000.", {tuition_key: 150000})
    reset_meters()
    result = ns["agent_core"](Q_M1)
    trace = result["trace"]
    refund = (result.get("calc") or {}).get("value")
    check("R106", "dependent hop", "M1 policy and exact MBA tuition field are established",
          "two distinct findings with the exact field reference, then a verified Rs 75,000 calculation",
          (trace["stop_reason"], trace["hops"][1]["evidence_ids"], refund),
          trace["stop_reason"] == "plan_complete" and trace["iterations"] == 2
          and trace["hops"][0]["finding"] == rate_finding
          and "150000" in trace["hops"][1]["finding"] and trace["hops"][1]["evidence_ids"] == [tuition_key]
          and rate_finding in trace["cycles"][1]["retrieval_query"] and refund == 75000)

    for subquestions in (["Find the attendance rule"], ["Find the attendance rule?", "  find the attendance rule.  "]):
        STUB["handler"] = dependent_model("Refunds depend on tuition.", {}, "multihop", subquestions)
        reset_meters()
        result = ns["agent_core"](q_m3)
        trace = result["trace"]
        check("R107", "planner", subquestions, "declared multi-hop plan with no distinct second step stops before synthesis",
              (result["action"], trace["stop_reason"], trace["iterations"]),
              result["action"] == "abstain" and trace["stop_reason"] == "incomplete_multihop_plan"
              and trace["iterations"] == 0)
finally:
    ns["TOOLS"].update(original_tools)
    STUB["handler"] = None

cse_tuition = "T-FEE-B.Tech CSE|tuition_per_semester_inr"
cse_hostel = "T-FEE-B.Tech CSE|hostel_fee_per_semester_inr"

def late_payment_model(values):
    def reply(prompt, system):
        if system == ns["PLAN_SYS"]:
            return dict(qtype="multihop", tools=["sparse", "table"],
                        subquestions=["Find the late payment rule", "Find the tuition and hostel fees"], clarification="")
        if '"sub_answer"' in prompt:
            if "Which rule or rate applies" in prompt.split("QUESTION:")[-1][:80]:
                return reader_fixture(prompt)
            return dict(found=True, sub_answer="Here are the base fee amounts.", evidence_ids=list(values),
                        lookup_values=[dict(evidence_id=key, value=value) for key, value in values.items()])
        return dict(action="answer", answer="The total is Rs 166,000.", calculation="120000+45000+500*2",
                    cited_ids=["D03-1.1", "T-FEE-B.Tech CSE"])
    return reply

try:
    ns["TOOLS"]["sparse"] = ns["TOOLS"]["dense"] = lambda query: [dict(D3, field="", status="ok")]
    for values, expected_action in (
        ({cse_tuition: 120000}, "abstain"),
        ({cse_tuition: 120000, cse_hostel: 45000}, "answer"),
    ):
        STUB["handler"] = late_payment_model(values)
        reset_meters()
        result = ns["agent_core"](Q4)
        trace = result["trace"]
        total = (result.get("calc") or {}).get("value")
        check("R108", "dependent hop and calculator", list(values), f"{expected_action} with the requested base fields",
              (result["action"], trace["iterations"], total),
              result["action"] == expected_action and trace["iterations"] <= 3
              and (total == 166000 and set(trace["hops"][1]["evidence_ids"]) == set(values)
                   if expected_action == "answer" else total is None and trace["stop_reason"] == "dependency_unresolved"))
finally:
    ns["TOOLS"].update(original_tools)
    STUB["handler"] = None

# Issue 3: a later hop can stop for a user input supported by its own evidence.
refund_without_programme = Q_M1.replace("An MBA student", "A student", 1)
programme_request = "Which programme are you enrolled in?"
fee_schedule_policy = ns["chunk"](ns["CHUNK_IDS"]["D03-5.1"])
curfew_policy = ns["chunk"](ns["CHUNK_IDS"]["D04-1.1"])
synthesis_calls = []

def clarification_model(request, citations, needs_clarification=True):
    def reply(prompt, system):
        if system == ns["PLAN_SYS"]:
            return dict(qtype="multihop", tools=["sparse", "table"],
                        subquestions=["Which rule or rate applies to withdrawal?", "Which tuition amount applies?"],
                        clarification="")
        if system == ns["STEP_SYS"]:
            if "Which rule or rate applies" in prompt.split("QUESTION:")[-1][:80]:
                return dict(found=True, sub_answer=rate_finding, evidence_ids=["D03-2.1"])
            return dict(found=False, sub_answer="", evidence_ids=citations,
                        clarification=request, needs_clarification=needs_clarification)
        synthesis_calls.append(1)
        return {}
    return reply

try:
    ns["TOOLS"]["sparse"] = ns["TOOLS"]["dense"] = lambda query: [dict(D31, field="", status="ok")]
    STUB["handler"] = clarification_model(programme_request, [tuition_key])
    result = ns["agentic"](refund_without_programme)
    trace = result["trace"]
    check("R109", "dependent clarification", "missing programme for refund in the second hop",
          "ask the focused question at hop two; keep the table field as the clarification basis",
          (result["action"], trace["stop_reason"], trace["iterations"], trace.get("clarification_evidence_ids")),
          result["action"] == "clarify" and result["answer"] == programme_request and not synthesis_calls
          and trace["stop_reason"] == "clarification_after_evidence" and trace["iterations"] == 2
          and trace.get("clarification_hop") == 2 and trace.get("clarification_evidence_ids") == [tuition_key]
          and trace["hops"][0]["found"] and not trace["hops"][1]["found"] and result["n_corrections"] == 0)

    examples = (
        ("generic request", refund_without_programme, "Can you clarify?", [tuition_key], True),
        ("unrelated detail", refund_without_programme, "Which year of study are you in?", [tuition_key], True),
        ("asks the user for the value the tool should retrieve", refund_without_programme, "What is your tuition amount?", [tuition_key], True),
        ("invented citation", refund_without_programme, programme_request, ["T-FEE-INVALID"], True),
        ("named programme unavailable", Q_M1.replace("MBA", "B.Tech Civil"), programme_request, [tuition_key], True),
        ("reader lacks evidence and asks for no input", refund_without_programme, "", [], False),
    )
    for label, question, request, cites, flag in examples:
        STUB["handler"] = clarification_model(request, cites, flag)
        reset_meters()
        result = ns["agent_core"](question)
        trace = result["trace"]
        check("R110", "dependent clarification", label, "unresolved second hop, then abstain within three cycles",
              (result["action"], trace["stop_reason"], trace["iterations"]),
              result["action"] == "abstain" and not synthesis_calls and trace["stop_reason"] == "dependency_unresolved"
              and trace["iterations"] == 3 and trace["unresolved_hop"] == 2)

    ns["TOOLS"]["sparse"] = lambda query: [dict(D31 if query.startswith("Which rule") else fee_schedule_policy,
                                                    field="", status="ok")]
    for cid, expected_action in (("D03-5.1", "clarify"), ("D03-2.1", "abstain")):
        STUB["handler"] = clarification_model(programme_request, [cid])
        reset_meters()
        result = ns["agent_core"](refund_without_programme, tools=("sparse",))
        trace = result["trace"]
        check("R111", "dependent clarification", f"programme question cites {cid}",
              f"{expected_action} according to the current hop's policy evidence",
              (result["action"], trace["stop_reason"], trace.get("clarification_evidence_ids")),
              result["action"] == expected_action and not synthesis_calls
              and (trace.get("clarification_evidence_ids") == [cid] and trace["iterations"] == 2
                   if expected_action == "clarify" else trace["iterations"] == 3 and trace["unresolved_hop"] == 2))

    ns["TOOLS"]["sparse"] = lambda query: [dict(curfew_policy, field="", status="ok")]
    curfew_request = "Are you a first-year undergraduate?"
    for question, request, action in (
        ("What is the hostel curfew?", curfew_request, "clarify"),
        ("What is the hostel curfew?", "Could you provide more details about the hostel curfew?", "abstain"),
        ("What is the hostel curfew for a first-year undergraduate?", curfew_request, "abstain"),
        ("What is the hostel curfew for a second-year undergraduate?", "Which year of study are you in?", "abstain"),
    ):
        STUB["handler"] = clarification_model(request, ["D04-1.1"])
        reset_meters()
        result = ns["agent_core"](question, planner=False, tools=("sparse",))
        trace = result["trace"]
        check("R112", "single-hop clarification", f"{question} / {request}", action,
              (result["action"], trace["stop_reason"], trace["iterations"]),
              result["action"] == action and not synthesis_calls
              and (trace.get("clarification_evidence_ids") == ["D04-1.1"] and trace["iterations"] == 1
                   if action == "clarify" else trace["iterations"] == 3))
finally:
    ns["TOOLS"].update(original_tools)
    STUB["handler"] = None

# Issue 4: test the evidence guard with a judge that marks every supplied claim supported.
def corpus_record(cid):
    return ns["chunk"](ns["CHUNK_IDS"][cid])

def judge_links(*locators):
    def judge(prompt, system):
        if "CLAIMS:" not in prompt:
            return {}
        claim_ids = map(int, re.findall(r"^(\d+)\. ", prompt.split("CLAIMS:", 1)[1], re.M))
        return dict(verdicts=[dict(claim_id=i, verdict="supported", evidence_id=locators[min(i, len(locators) - 1)],
                                   answers_amount=True) for i in claim_ids])
    return judge

def verify_reply(question, answer, evidence, *links, calc=None):
    STUB["handler"] = judge_links(*links)
    reset_meters()
    return ns["verify"](question, dict(answer=answer, action="answer", cited=[], calc=calc), evidence)

re_evaluation_evidence = [corpus_record("D02-2.1"), corpus_record("D03-3.1")]
for claim, link, expected in (
    ("D02 charges Rs 1,200 per course for re-evaluation.", "D02-2.1", "unverified"),
    ("D02 charges Rs 1,200 per course for re-evaluation.", "D03-3.1", "unverified"),
    ("D03 Section 2.1 charges Rs 1,200 per course for re-evaluation.", "D03-3.1", "unverified"),
    ("D03 charges Rs 300 per course for re-evaluation.", "D03-3.1", "unverified"),
    ("D02 charges Rs 1,000 per course for re-evaluation.", "D02-2.1", "verified"),
    ("D03 charges Rs 1,200 per course for re-evaluation.", "D03-3.1", "verified"),
):
    actual = verify_reply(recheck_q, claim, re_evaluation_evidence, link)
    check("R113", "claim source", f"{claim} / {link}", expected, actual["verdicts"][0], actual["status"] == expected)

fee_rows = ns["tool_table"]("What are the MBA tuition and hostel fees?")
for claim, link, expected in (
    ("The MBA tuition fee is Rs 50,000.", tuition_key, "unverified"),
    ("The MBA tuition fee is Rs 50,000.", hostel_key, "unverified"),
    ("For an MBA student who lives in a hostel, the tuition fee is Rs 50,000.", hostel_key, "unverified"),
    ("The MBA tuition fee is Rs 50,000.", "T-FEE-MBA", "unverified"),
    ("The B.Tech CSE tuition fee is Rs 150,000.", tuition_key, "unverified"),
    ("The MBA tuition fee is Rs 150,000 per semester.", tuition_key, "verified"),
):
    actual = verify_reply("What is the MBA tuition fee?", claim, fee_rows + [MBA], link)
    check("R114", "claim table field", f"{claim} / {link}", expected, actual["verdicts"][0], actual["status"] == expected)

correct_citation = verify_reply("What is the MBA tuition fee?", "The MBA tuition is Rs 150,000.", [MBA], tuition_key)
check("R115", "claim table field", "the full row is retrieved by semantic search",
      "the original row supports the precise tuition field", correct_citation["verdicts"][0],
      correct_citation["status"] == "verified" and correct_citation["verdicts"][0]["evidence_id"] == tuition_key)

original_hybrid = ns["hybrid_search"]
try:
    seen_judge = []
    def rag_support_model(prompt, system):
        if "CLAIMS:" in prompt:
            seen_judge.append(re.findall(r'<evidence id="([^"]+)"', prompt))
        if "CLAIMS:" in prompt or "atomic factual claims" in prompt:
            return judge_links("D03-3.1")(prompt, system)
        return dict(action="answer", answer="D03 charges Rs 1,200 per course for re-evaluation.", cited_ids=[])

    ns["hybrid_search"] = lambda query, k=5, use=None: [(ns["CHUNK_IDS"]["D02-2.1" if query == recheck_q else "D03-3.1"], 0.5, 1.0, 0.5)]
    STUB["handler"] = rag_support_model
    baseline_rag = ns["rag"](recheck_q)
    sr = ns["support_record"](recheck_q, baseline_rag, baseline_rag["evidence"])
    context = sr.get("original_context", {})
    check("R116", "grounding context", "RAG saw D02 only and D03 was found in a later claim lookup",
          "original context supports zero claims; supplemental D03 supports one", (context, sr["status"], seen_judge),
          sr["supported"] == 1 and context.get("supported") == 0 and context.get("assessed") == 1
          and context.get("evidence_ids") == ["D02-2.1"] and sr["verdicts"][0].get("support_scope") == "supplemental"
          and seen_judge[0] == ["D02-2.1"] and "D03-3.1" in seen_judge[-1]
          and "D03-3.1" not in baseline_rag["prompt"])
finally:
    ns["hybrid_search"] = original_hybrid

certificate_evidence = [corpus_record("D07-1.1"), corpus_record("D02-3.1")]
claim = "The certificate was submitted 5 working days after returning, which exceeds the 3 working day deadline."
actual = verify_reply(q_m3, claim, certificate_evidence, "D07-1.1")
verdict = actual["verdicts"][0]
check("R117", "question premise", "5 working days is the stated delay; 3 working days is the rule",
      "verified with separate question premise and rule source", verdict,
      actual["status"] == "verified" and verdict["evidence_id"] == "D07-1.1" and bool(verdict.get("question_premises")))
actual = verify_reply(q_m3, "The certificate must be submitted within 5 working days.", certificate_evidence, "D07-1.1")
check("R117", "question premise", "claim swaps the supplied delay into the deadline",
      "unverified", actual["verdicts"][0], actual["status"] == "unverified")

attendance_evidence = [corpus_record(cid) for cid in ("D01-2.1", "D01-2.2", "D09-2.1", "D09-1.1")]
minimum_attendance = "A student needs at least 75% attendance in each course to sit the end-semester examination."
for policy_claim, expected in (
    ("", "verified"),
    ("Attendance condonation costs Rs 3,000 per course.", "unverified"),
    ("Attendance between 70% and 74.9% may be condoned on documented medical grounds.", "unverified"),
    ("For semesters starting before 1 July 2025, the condonation fee is Rs 3,000 per course.", "unverified"),
    ("For semesters starting on or after 1 July 2025, the condonation fee is Rs 3,000 per course.", "verified"),
    ("For semesters starting on or after 1 July 2025, attendance between 70% and 74.9% may be condoned on documented medical grounds.", "verified"),
):
    answer = f"{minimum_attendance} {policy_claim}".strip()
    actual = verify_reply(item("F1").question, answer, attendance_evidence, "D01-2.1", "D09-2.1")
    last = actual["verdicts"][-1]
    check("R118", "applicability", policy_claim or "75% exam requirement on its own", expected, last,
          actual["status"] == expected and (not policy_claim or expected != "verified" or "D09-1.1" in last.get("evidence_ids", [])))

for date_text, expected in (("30 June 2025", "unverified"), ("1 July 2025", "verified")):
    actual = verify_reply(f"What is the attendance condonation fee for a semester starting on {date_text}?",
                          "The attendance condonation fee is Rs 3,000 per course.", attendance_evidence, "D09-2.1")
    check("R119", "applicability", f"semester starts on {date_text}", expected, actual["verdicts"][0], actual["status"] == expected)

for claim, expected in (
    ("The library fine for an overdue book is Rs 5 per week.", "unverified"),
    ("The library fine for an overdue book is Rs 500 per day.", "unverified"),
    ("The library fine for an overdue book is Rs 5 per day per book.", "verified"),
):
    actual = verify_reply("What is the fine for an overdue library book?", claim, [corpus_record("D10-1.1")], "D10-1.1")
    check("R120", "claim amount unit", claim, expected, actual["verdicts"][0], actual["status"] == expected)

for amount, expected in ((1000, "unverified"), (1200, "verified")):
    claims = f"D02 charges Rs 1,000 per course for re-evaluation, while D03 charges Rs {amount:,} per course for re-evaluation."
    actual = verify_reply(recheck_q, claims, re_evaluation_evidence, "D02-2.1", "D03-3.1")
    check("R121", "claim source", claims, expected, [v["verdict"] for v in actual["verdicts"]],
          len(actual["verdicts"]) == 2 and actual["status"] == expected)

amount_evidence = [D3, *ns["tool_table"](Q4)]
payment = ns["run_calculation"]("120000+45000+500*2", Q4, amount_evidence)
calc_note = "[Calculated: 120000+45000+500*2 = 166000]"
STUB["handler"] = judge_links("CALC-1")
trusted = dict(answer=f"The total is Rs 166,000. {calc_note}", action="answer", cited=[], calc=payment)
finished, log, status = ns["verify_and_correct"](Q4, trusted, amount_evidence)
owed_sources = {cse_tuition, cse_hostel, "D03-1.1"}
check("R122", "verified calculation", "the late-payment total with a verified calculator record",
      "verified; cites the exact two table fields and the late-fee rule", (status, finished["cited"]),
      status == "verified" and set(finished["cited"]) == owed_sources)
actual = verify_reply(Q4, f"The tuition fee alone is Rs 166,000. {calc_note}", amount_evidence, "CALC-1", calc=payment)
check("R122", "verified calculation", "the late-payment total is presented as tuition alone", "unverified",
      actual["verdicts"][0], actual["status"] == "unverified")

STUB["handler"] = judge_links("D03-3.1")
reply = dict(answer="D03 charges Rs 1,200 per course for re-evaluation.", action="answer", cited=["D03-3.1"])
checked = ns["support_record"](recheck_q, reply, [re_evaluation_evidence[1]])
check("R123", "grounding context", "RAG saw the supporting D03 passage while it generated its reply",
      "one claim supported in context and no supplemental source", checked["original_context"],
      checked["original_context"].get("supported") == 1 and checked["supplemental_evidence_ids"] == [])
checked = ns["support_record"](recheck_q, reply)
check("R123", "grounding context", "Direct receives no corpus record while generating",
      "original-context grounding unavailable; later D03 supplies a factual check", checked["original_context"],
      checked["original_context"].get("status") == "unavailable" and checked["supported"] == 1
      and checked["verdicts"][0]["support_scope"] == "supplemental")

STUB["handler"] = judge_links("D07-1.1")
reply = dict(answer="The certificate was submitted five working days after returning.", action="answer", cited=[])
checked = ns["support_record"](q_m3, reply, [certificate_evidence[0]])
check("R124", "question premise", "M3's stated delay is repeated without a policy claim",
      "the delay resolves to the question and counts as zero assessed and supported policy claims",
      (checked["verdicts"][0], checked["supported"], checked["assessed"]),
      checked["verdicts"][0]["support_scope"] == "question" and not checked["verdicts"][0]["evidence_ids"]
      and checked["supported"] == checked["assessed"] == 0)
STUB["handler"] = None

# Issue 1 follow-up: use the applicable withdrawal rule and state the payable result.
q_h4 = item("H4").question
mtech = corpus_record("T-FEE-M.Tech")
mba_tuition = ns["tool_table"]("What is the MBA tuition fee?")[0]
for question, expression, evidence, expected in (
    (Q_M1, "150000*0.9", [MBA, D31], None),
    (Q_M1, "120000*0.5", [MBA, ROW, D31], None),
    (q_h4, "90000*0.5", [mtech, D31], None),
    (Q_M1, "150000*0.5", [ROW, D31, mba_tuition], 75000),
    (q_h4, "90000*90/100", [mtech, D31], 81000),
):
    result = rc(expression, question, evidence)
    sources = {entry["source"] for entry in result["readings"] if entry["source"] != "constant"}
    programme_id = "T-FEE-MBA" if question == Q_M1 else "T-FEE-M.Tech"
    correct = (result["status"] == "rejected" if expected is None else
               result["status"] == "ok" and sources == {programme_id, "D03-2.1"})
    check("R125", "withdrawal refund", f"{question} / {expression}", f"result {expected} from the correct programme and policy",
          (result["status"], result["value"], sorted(sources)), correct and result["value"] == expected)

for timing, expression, expected in (
    ("on the day the semester starts", "150000*50%", 75000),
    ("14 days after the semester started", "150000*0.5", 75000),
    ("on day fourteen of the semester", "150000*0.5", 75000),
    ("two weeks after the semester started", "150000*0.5", 75000),
    ("15 days after the semester started", "150000*0.5", None),
    ("15 days after the semester started", "150000*0", 0),
    ("15 days after the semester started", "0", 0),
    ("within the first 15 days of the semester", "150000*0.5", None),
    ("recently", "150000*0.5", None),
):
    question = Q_M1.replace("10 days after the semester started", timing)
    result = rc(expression, question, [MBA, D31])
    check("R126", "refund timing", f"{timing} / {expression}", f"result {expected}",
          (result["status"], result["value"]), result["value"] == expected
          and result["status"] == ("rejected" if expected is None else "ok"))

amended_policy = dict(D31, text=D31["text"].replace("14 days", "12 days").replace("50%", "60%"))
for tag, question, expression, evidence, expected in (
    ("use the retrieved rate and cutoff", Q_M1, "150000*0.6", [MBA, amended_policy], 90000),
    ("amended cutoff has already passed", Q_M1.replace("10 days", "13 days"), "0", [MBA, amended_policy], 0),
    ("missing named programme", Q_M1.replace("An MBA student", "A student"), "150000*0.5", [MBA, D31], None),
    ("unknown programme", Q_M1.replace("MBA", "B.Tech Civil"), "120000*0.5", [ROW, D31], None),
    ("missing named programme's tuition row", Q_M1, "120000*0.5", [ROW, D31], None),
    ("an unrelated source also states 50%", Q_M1, "150000*0.5", [MBA, corpus_record("D05-1.1")], None),
):
    result = rc(expression, question, evidence)
    check("R127", "refund evidence", tag, f"result {expected}",
          (result["status"], result["value"]), result["value"] == expected
          and result["status"] == ("rejected" if expected is None else "ok"))

for answer, note, expected in (
    ("The bill comes to Rs 165,000.", True, False),
    ("The late fee is Rs 1,000.", True, False),
    ("", True, False),
    ("The hostel fee is Rs 166,000.", True, False),
    ("The bill comes to Rs 165,000 and the total due is Rs 166,000.", True, False),
    ("The bill comes to Rs 165,000, but the calculation is 120000+45000+500*2 = 166000.", False, False),
    ("The total is Rs 166,000 or Rs 165,000.", True, False),
    ("The total is not Rs 166,000.", True, False),
    ("The bill comes to Rs 166,000.", False, True),
    ("Total payable: Rs 166,000.", True, True),
    ("The total late fee is Rs 1,000. The bill comes to Rs 166,000.", True, True),
    ("The total before the late fee is Rs 165,000. The amount due is Rs 166,000.", False, True),
    ("The combined tuition and hostel subtotal is Rs 165,000. The total including the late fee is Rs 166,000.", False, True),
    ("The total includes a late fee of Rs 1,000. The payable amount is Rs 166,000.", False, True),
    ("Late-payment total: 120000+45000+1000 = Rs 166,000.", False, True),
    ("Rs 166,000 in total.", False, True),
):
    displayed = (f"{answer} {calc_note}" if note else answer).strip()
    result = guard(Q4, displayed, payment, make_amount_verdict(answer))
    check("R128", "visible late-payment total", displayed, "accept" if expected else "reject",
          result, result[0] is expected)

def refund_correction_model(prompt, system):
    if "CLAIMS:" in prompt or "atomic factual claims" in prompt:
        return judge_links("CALC-1")(prompt, system)
    if "VERIFIER FEEDBACK" in prompt and "the applicable 50% tuition refund is Rs 75000" in prompt:
        return dict(action="answer", answer="The tuition refund is Rs 75,000.", cited_ids=[], calculation="150000*0.5")
    return dict(action="answer", answer="The tuition refund is Rs 135,000.", cited_ids=[], calculation="150000*0.9")

STUB["handler"] = refund_correction_model
draft = ns["generate"](Q_M1, [D31, mba_tuition], calc=True)
final, attempts, status = ns["verify_and_correct"](Q_M1, draft, [D31, mba_tuition])
check("R129", "refund through verification", "M1 generation first applies the before-start rate", "corrected once to Rs 75,000",
      (attempts[0]["status"], status, final["answer"]),
      draft["calc"]["status"] == "rejected" and attempts[0]["status"] == "requested_fact_missing"
      and status == "corrected_in_1"
      and final["calc"]["value"] == 75000 and set(final["cited"]) == {tuition_key, "D03-2.1"})

calculation_judge = judge_links("CALC-1")
for question, answer, calculation, evidence, value in (
    (Q4, "The bill comes to Rs 166,000.", "120000+45000+500*2", amount_evidence, 166000),
    (Q_M1.replace("10 days", "15 days"), "The tuition refund is Rs 0.", "0", [D31, mba_tuition], 0),
    (Q_M1.replace("10 days", "15 days"), "No tuition fee refund will be issued.", "0", [D31, mba_tuition], 0),
):
    def calculation_reply(prompt, system):
        if "CLAIMS:" in prompt or "atomic factual claims" in prompt:
            return calculation_judge(prompt, system)
        return dict(action="answer", answer=answer, cited_ids=[], calculation=calculation)
    STUB["handler"] = calculation_reply
    draft = ns["generate"](question, evidence, calc=True)
    final, _, status = ns["verify_and_correct"](question, draft, evidence)
    check("R130", "visible result through verification", answer, f"verified {value}",
          (status, (draft["calc"] or {}).get("value")), status == "verified" and final["calc"]["value"] == value)
STUB["handler"] = None

mba_refund = rc("150000*0.5", Q_M1, [D31, mba_tuition])
for answer, expected in (
    ("The MBA tuition refund is Rs 75,000 at 90%.", False),
    ("The M.Tech tuition refund is Rs 75,000.", False),
    ("The MBA tuition refund is Rs 75,000 at 50%.", True),
    ("Before the semester starts the refund rate is 90%. For the MBA student here, the tuition refund is Rs 75,000 at 50%.", True),
):
    result = guard(Q_M1, answer, mba_refund)
    check("R131", "visible refund scope", answer, "accept" if expected else "reject", result, result[0] is expected)

legacy = {"status": "ok", "value": 135000, "expression": "150000*0.9"}
result = guard(Q_M1, "The MBA tuition refund is Rs 135,000.", legacy)
check("R131", "visible refund scope", "a verdict with no applicable withdrawal-policy record is supplied",
      "reject", result, not result[0])
for question in ("What is the tuition refund policy for MBA?", "What percentage of MBA tuition is refunded before the semester starts?"):
    requires_amount = ns["requests_tuition_refund_amount"](question, ["tuition"])
    check("R131", "refund question scope", question, "ordinary policy lookup", requires_amount, not requires_amount)

def corrected_bill_model(prompt, system):
    if "CLAIMS:" in prompt or "atomic factual claims" in prompt:
        return calculation_judge(prompt, system)
    amount = "166,000" if "VERIFIER FEEDBACK" in prompt and "disagrees with the verified amount Rs 166000" in prompt else "165,000"
    return dict(action="answer", answer=f"The bill comes to Rs {amount}.", cited_ids=[], calculation="120000+45000+500*2")

STUB["handler"] = corrected_bill_model
draft = ns["generate"](Q4, amount_evidence, calc=True)
final, attempts, status = ns["verify_and_correct"](Q4, draft, amount_evidence)
check("R132", "bill through verification", "the model's bill wording contradicts its valid calculation",
      "draft rejected and the visible bill corrected to Rs 166,000", (attempts[0]["status"], status, final["answer"]),
      draft["calc"]["value"] == 166000 and attempts[0]["status"] == "requested_fact_missing" and status == "corrected_in_1"
      and "bill comes to Rs 166,000" in final["answer"])
STUB["handler"] = None

# Issue 1 recheck: correct arithmetic cannot excuse a contradictory supporting statement.
def verify_policy_answer(question, answer, expression, evidence, sources, revision=None):
    judge = judge_links(*sources)
    correction_prompts = []

    def model(prompt, system):
        if "CLAIMS:" in prompt or "atomic factual claims" in prompt:
            return judge(prompt, system)
        correcting = "VERIFIER FEEDBACK" in prompt or "Previous attempts contained unverifiable claims" in prompt
        if correcting:
            correction_prompts.append(prompt)
        return dict(action="answer", answer=revision if correcting and revision else answer, cited_ids=[], calculation=expression)

    STUB["handler"] = model
    try:
        reset_meters()
        draft = ns["generate"](question, evidence, calc=True)
        final, attempts, status = ns["verify_and_correct"](question, draft, evidence)
        return draft, final, attempts, status, correction_prompts
    finally:
        STUB["handler"] = None

refund_amount_answer = "The MBA tuition refund is Rs 75,000."
refund_evidence = [D31, mba_tuition]
for rate_statement, expected in (
    ("The applicable tuition refund rate is 90%.", "fallback"),
    ("The applicable tuition refund rate is 90 percent.", "fallback"),
    ("The applicable tuition refund rate is ninety per cent.", "fallback"),
    ("You get 90% of your MBA tuition back.", "fallback"),
    ("The applicable tuition refund rate is 50%.", "verified"),
    ("The applicable tuition refund rate is fifty percent.", "verified"),
    ("The refund rate is 90% for this withdrawal because the student withdrew before the semester starts.", "fallback"),
    ("The before-semester-start tuition refund rate is 90%.", "verified"),
    ("Before the semester starts, the tuition refund rate is 50%.", "fallback"),
    ("If you withdraw before the semester starts, 90% of tuition is refunded.", "verified"),
    ("D03 allows 90% before the semester starts and 50% within the first 14 days of the semester.", "verified"),
    ("After 14 days of the semester, the tuition refund rate is 0%.", "verified"),
    ("After 14 days of the semester, the tuition refund rate is 50%.", "fallback"),
):
    draft, final, attempts, status, _ = verify_policy_answer(
        Q_M1, f"{rate_statement} {refund_amount_answer}", "150000*0.5", refund_evidence, ("D03-2.1", "CALC-1"),
    )
    check("R133", "separate refund rate through verification", rate_statement, expected,
          (draft["calc"]["value"], attempts[0]["status"], final["action"], status),
          draft["calc"]["value"] == 75000 and status == expected
          and (expected == "verified" or (attempts[0]["status"] == "requested_fact_missing" and final["action"] == "abstain")))

verified_bill = "The bill comes to Rs 166,000."
bill_expression = "120000+45000+500*2"
for answer, sources, expected in (
    (f"{verified_bill} The amount you are required to pay is Rs 120,000.", ("CALC-1", cse_tuition, "CALC-1"), "fallback"),
    (f"{verified_bill} Rs 120,000 is the amount payable.", ("CALC-1", cse_tuition, "CALC-1"), "fallback"),
    (f"{verified_bill} You are also required to pay Rs 120,000.", ("CALC-1", cse_tuition, "CALC-1"), "fallback"),
    (f"{verified_bill} You are to pay Rs 120,000.", ("CALC-1", cse_tuition, "CALC-1"), "fallback"),
    ("The amount you are required to pay is Rs 166,000.", ("CALC-1",), "verified"),
    (f"{verified_bill} The tuition fee is Rs 120,000.", ("CALC-1", cse_tuition, "CALC-1"), "verified"),
    (f"You are required to pay Rs 120,000 for tuition. {verified_bill}", (cse_tuition, "CALC-1"), "verified"),
    (f"You are required to pay the tuition fee of Rs 120,000. {verified_bill}", (cse_tuition, "CALC-1"), "verified"),
    (f"A tuition fee of Rs 120,000 is payable. {verified_bill}", (cse_tuition, "CALC-1"), "verified"),
):
    draft, final, attempts, status, _ = verify_policy_answer(Q4, answer, bill_expression, amount_evidence, sources)
    check("R134", "separate payable amount through verification", answer, expected,
          (draft["calc"]["value"], attempts[0]["status"], final["action"], status),
          draft["calc"]["value"] == 166000 and status == expected
          and (expected == "verified" or (attempts[0]["status"] == "requested_fact_missing" and final["action"] == "abstain")))

incorrect_rate = "The applicable tuition refund rate is 90%."
draft, final, attempts, status, correction_prompts = verify_policy_answer(
    Q_M1, f"{incorrect_rate} {refund_amount_answer}", "150000*0.5", refund_evidence, ("D03-2.1", "CALC-1"),
    revision=f"The applicable tuition refund rate is 50%. {refund_amount_answer}",
)
keep_text = correction_prompts[0].split("Keep these supported statements:", 1)[-1] if correction_prompts and "Keep these supported statements:" in correction_prompts[0] else ""
check("R135", "withdrawal rate correction", "the calculated refund is right but the stated case rate is wrong",
      "the wrong rate is excluded from retained claims and is corrected in one attempt",
      (attempts[0]["status"], status, final["answer"]),
      status == "corrected_in_1" and attempts[0]["status"] == "requested_fact_missing"
      and len(correction_prompts) == 1 and incorrect_rate not in keep_text and "rate is 50%" in final["answer"])

for rate_statement, expected in (
    ("The applicable tuition refund rate is not 50%.", "fallback"),
    ("The applicable tuition refund rate isn't 50%.", "fallback"),
    ("The applicable tuition refund rate is not 90%.", "verified"),
    ("The tuition refund percentage for this withdrawal is 50.", "verified"),
    ("The tuition refund percentage for this withdrawal is 90.", "fallback"),
    ("The tuition refund percentage is not 50.", "fallback"),
):
    draft, final, attempts, status, _ = verify_policy_answer(
        Q_M1, f"{rate_statement} {refund_amount_answer}", "150000*0.5", refund_evidence, ("D03-2.1", "CALC-1"),
    )
    check("R136", "refund rate polarity and unit", rate_statement, expected,
          (draft["calc"]["value"], attempts[0]["status"], final["action"], status),
          draft["calc"]["value"] == 75000 and status == expected
          and (expected == "verified" or (attempts[0]["status"] == "requested_fact_missing" and final["action"] == "abstain")))

for answer, sources, expected in (
    (f"{verified_bill} Your final invoice is Rs 120,000.", ("CALC-1", cse_tuition, "CALC-1"), "fallback"),
    (f"{verified_bill} You will be charged Rs 120,000.", ("CALC-1", cse_tuition, "CALC-1"), "fallback"),
    (f"{verified_bill} The university will charge you Rs 120,000.", ("CALC-1", cse_tuition, "CALC-1"), "fallback"),
    ("Your final invoice is Rs 166,000.", ("CALC-1",), "verified"),
    ("Rs 166,000 is the final invoice.", ("CALC-1",), "verified"),
    ("You will be charged Rs 120,000 for tuition. Your final invoice is Rs 166,000.", (cse_tuition, "CALC-1"), "verified"),
    ("The tuition invoice is Rs 120,000. Your final invoice is Rs 166,000.", (cse_tuition, "CALC-1"), "verified"),
):
    draft, final, attempts, status, _ = verify_policy_answer(Q4, answer, bill_expression, amount_evidence, sources)
    check("R137", "invoiced amounts through verification", answer, expected,
          (draft["calc"]["value"], attempts[0]["status"], final["action"], status),
          draft["calc"]["value"] == 166000 and status == expected
          and (expected == "verified" or (attempts[0]["status"] == "requested_fact_missing" and final["action"] == "abstain")))


# Issue 2 follow-up: check required subgoals and the evidence in the actual synthesis prompt.
def controller_probe(question, subs, sparse, dense=None, read=None, kind="factual",
                     tools=("sparse", "dense", "table"), answer="Fixture synthesis.", expression="",
                     proposal="", planner=True, generated_action="answer"):
    generated = []

    def model(prompt, system):
        if system == ns["PLAN_SYS"]:
            return dict(qtype=kind, tools=list(tools), subquestions=subs, clarification=proposal)
        if system == ns["STEP_SYS"]:
            reply = read(prompt) if read else None
            return reply if reply is not None else reader_fixture(prompt)
        generated.append(prompt)
        return dict(action=generated_action, answer=answer, calculation=expression, cited_ids=[])

    def results(provider, query):
        return [dict(corpus_record(hit) if isinstance(hit, str) else hit, field="", status="ok")
                for hit in provider(query)]

    previous_tools = ns["TOOLS"].copy()
    previous_model = STUB["handler"]
    try:
        ns["TOOLS"]["sparse"] = lambda rq: results(sparse, rq)
        ns["TOOLS"]["dense"] = lambda rq: results(dense, rq) if dense else []
        STUB["handler"] = model
        reset_meters()
        result = ns["agent_core"](question, planner=planner, tools=tools)
        return result, generated
    finally:
        ns["TOOLS"].update(previous_tools)
        STUB["handler"] = previous_model


def prompt_evidence(prompt):
    return dict(re.findall(r'<evidence id="([^"]+)"[^>]*>(.*?)</evidence>', prompt, re.S))


def m3_probe(include_certificate, read=None):
    hits = {
        "Which attendance condonation range": (
            ("D09-2.1", "D05-1.1", "D02-1.1"), ("D09-1.1", "D04-3.1", "D06-3.1")
        ),
        "What is the medical certificate": (
            ("D03-1.1", "D08-1.1", "D04-1.1"),
            ("D01-1.1", "D05-2.1", "D07-1.1" if include_certificate else "D07-2.1")
        ),
        "What minimum course attendance": (
            ("D01-2.1", "D06-2.1", "D10-1.2"), ("D06-1.1", "D05-4.1", "D03-2.1")
        ),
    }

    def retrieve(query, index):
        return next((pair[index] for prefix, pair in hits.items() if query.startswith(prefix)), ("D09-2.1",))

    return controller_probe(
        q_m3, ["Find the revised condonation rule."],
        lambda rq: retrieve(rq, 0), dense=lambda rq: retrieve(rq, 1), read=read,
        answer="No. A late certificate is not accepted and the student falls below 75% attendance.",
    )


result, synthesis = m3_probe(False)
trace = result["trace"]
check("R138", "required subgoals", "M3 is called factual and only the first policy is established",
      "scope and range accepted, missing certificate leaves hop 2 unresolved during three cycles",
      (trace["stop_reason"], trace.get("unresolved_hop"), trace["iterations"], len(synthesis)),
      trace["plan"].get("planner_qtype") == "factual" and len(trace["hops"]) == 3
      and trace["hops"][0]["evidence_ids"] == ["D09-2.1", "D09-1.1"]
      and trace["iterations"] == 3 and trace.get("unresolved_hop") == 2 and result["action"] == "abstain"
      and trace["hops"][2]["attempts"] == 0 and not synthesis and not trace["generator_evidence"])

result, synthesis = m3_probe(True)
trace = result["trace"]
accepted_ids = ["D09-2.1", "D09-1.1", "D07-1.1", "D01-2.1"]
actual_blocks = prompt_evidence(synthesis[0]) if synthesis else {}
check("R139", "synthesis context", "M3 certificate ranks sixth in its reader context",
      "all four accepted source IDs lead the actual ten-record generation prompt",
      (trace["stop_reason"], list(actual_blocks)[:4], len(actual_blocks)),
      result["action"] == "answer" and trace["iterations"] == 3 and len(synthesis) == 1
      and [c["found"] for c in trace["cycles"]] == [True, True, True]
      and "D07-1.1" in trace["cycles"][1]["evidence_sent_to_reader"][5:6]
      and list(actual_blocks)[:4] == accepted_ids and len(actual_blocks) == 10
      and trace["generator_evidence"] == list(actual_blocks)
      and "within 3 working days" in actual_blocks["D07-1.1"]
      and "EARLIER FINDINGS: " + " | ".join(trace["generator_findings"]) in synthesis[0])


def wrong_deadline(prompt):
    if "QUESTION: What is the medical certificate" in prompt:
        return dict(found=True, sub_answer="A certificate may be submitted within 5 working days.",
                    evidence_ids=["D07-1.1"])


result, synthesis = m3_probe(True, wrong_deadline)
trace = result["trace"]
check("R140", "policy finding", "M3 reader repeats the student's five-day delay as the deadline",
      "D07-1.1 cannot support that finding and no synthesis runs",
      (trace["stop_reason"], trace.get("unresolved_hop"), trace["iterations"]),
      result["action"] == "abstain" and trace.get("unresolved_hop") == 2
      and trace["iterations"] == 3 and not synthesis)

for answer, cited, rejected_hop in (
    ("The merit scholarship requires 85% attendance for renewal.", "D05-2.1", 2),
    ("A scholar found guilty of misconduct keeps the scholarship for that academic year.", "D05-4.1", 2),
    ("For a first offence the student receives zero marks in the affected assessment component and a written warning.",
     "D06-2.1", 1),
    ("", "", None),
):
    def misconduct_read(prompt):
        if cited and ((rejected_hop == 1 and "QUESTION: What is the course penalty" in prompt)
                      or (rejected_hop == 2 and "QUESTION: How does a finding" in prompt)):
            return dict(found=True, sub_answer=answer, evidence_ids=[cited])

    result, synthesis = controller_probe(
        Q_M2, ["Find the policy."],
        lambda rq: ("D06-2.1",) if rq.startswith("What is the course penalty") else ("D05-2.1", "D05-4.1"),
        read=misconduct_read,
    )
    trace = result["trace"]
    ok = (result["action"] == "abstain" and trace.get("unresolved_hop") == rejected_hop
          and trace["iterations"] == 3 and not synthesis) if rejected_hop else (
          result["action"] == "answer" and trace["iterations"] == 2 and len(synthesis) == 1
          and trace["generator_evidence"][:2] == ["D06-2.1", "D05-4.1"]
          and "F grade" in trace["hops"][0]["finding"] and "loses the scholarship" in trace["hops"][1]["finding"])
    check("R141", "policy finding", answer or "valid second offence penalty and scholarship-loss provisions",
          f"no synthesis, hop {rejected_hop} unresolved" if rejected_hop else "two accepted findings in synthesis",
          (trace["stop_reason"], trace.get("unresolved_hop"), trace["generator_evidence"][:2]), ok)

wrong_band = "On withdrawal before the semester starts, 90% of the tuition fee is refunded."
result, synthesis = controller_probe(
    Q_M1, [Q_M1], lambda rq: ("D03-2.1",),
    read=lambda prompt: dict(found=True, sub_answer=wrong_band, evidence_ids=["D03-2.1"]),
)
trace = result["trace"]
check("R142", "refund dependency", "M1 reader quotes the actual 90% rule for the wrong timing",
      "day-10 rule hop remains unresolved for three cycles",
      (trace.get("unresolved_hop"), trace["iterations"], len(synthesis)),
      result["action"] == "abstain" and trace.get("unresolved_hop") == 1
      and trace["iterations"] == 3 and not synthesis)

modified_refund = corpus_record("D03-2.1")
modified_refund["text"] = modified_refund["text"].replace("50% of the tuition fee", "60% of the tuition fee")
for rule, rate, total in ((corpus_record("D03-2.1"), "50%", 75000), (modified_refund, "60%", 90000)):
    result, synthesis = controller_probe(
        Q_M1, [Q_M1], lambda rq: (rule,), answer=f"The tuition refund is Rs {total:,}.",
        expression=f"150000 * {int(rate.rstrip('%')) / 100}",
    )
    trace = result["trace"]
    blocks = prompt_evidence(synthesis[0]) if synthesis else {}
    calculation = (result.get("calc") or {}).get("value")
    check("R143", "refund dependency", f"M1 with a {rate} rate in the retrieved rule",
          f"two accepted source IDs lead synthesis and the verified refund is Rs {total:,}",
          (trace["stop_reason"], list(blocks), calculation),
          result["action"] == "answer" and trace["iterations"] == 2 and calculation == total
          and list(blocks)[:2] == ["D03-2.1", tuition_key] and rate in trace["generator_findings"][0]
          and "150000" in trace["generator_findings"][1])

observed_refund_finding = ("The student withdraws within the first 14 days of the semester, "
                           "so they will receive 50% of the tuition fee refunded.")
for day, finding, policy_present, expected in (
    (10, observed_refund_finding, True, 75000),
    (15, "The student withdrew 15 days after the semester started, so no tuition fee refund is due.", True, 0),
    (10, observed_refund_finding, False, None),
    (10, "The student will not receive a 50% tuition refund.", True, None),
):
    query = Q_M1.replace("10 days", f"{day} days")

    table_reader_calls = []

    def refund_reader(prompt):
        if "Applicable policy excerpts:" in prompt:
            return dict(found=True, sub_answer=finding, evidence_ids=["D03-2.1"])
        if "Required lookup IDs:" in prompt:
            table_reader_calls.append(prompt)
            return dict(found=False, sub_answer="No tuition value supplied by the model.", evidence_ids=[])
        return None

    draft, synthesis = controller_probe(
        query, [query], lambda rq: ("D03-2.1",) if policy_present else ("D03-1.1",),
        read=refund_reader, answer=str(expected) if day == 10 else f"Rs {expected}",
        expression="150000 * 0.5" if day == 10 else "0",
    )
    trace = draft["trace"]
    if expected is None:
        check("R179", "M1 full chain", finding if policy_present else "Policy absent despite reader citation",
              "abstain at hop 1 without synthesis", (trace["stop_reason"], len(synthesis)),
              draft["action"] == "abstain" and trace["stop_reason"] == "dependency_unresolved"
              and trace["unresolved_hop"] == 1 and trace["iterations"] == 3 and not synthesis
              and draft["calc"] is None)
        continue
    STUB["handler"] = judge_links("T-FEE-MBA|caution_deposit_inr")
    calls_before_verification = STUB["calls"]
    final, attempts, status = ns["verify_and_correct"](query, draft, draft["evidence"], trace=trace)
    first, second = trace["cycles"][0], trace["cycles"][-1]
    accepted_lookup = (second["finding_origin"] == "structured_table" and not table_reader_calls
                       and not second["evidence_sent_to_reader"])
    check("R179", "M1 full chain", f"Day {day} reader paraphrase to verified refund", f"verified Rs {expected}",
          (trace["stop_reason"], status, final["answer"]),
          trace["stop_reason"] == "plan_complete" and trace["iterations"] == 2
          and len(synthesis) == 1
          and first["sub_answer"] == finding and first["finding_evidence_ids"] == ["D03-2.1"]
          and first["finding"] in second["retrieval_query"] and second["finding_evidence_ids"] == [tuition_key]
          and accepted_lookup
          and draft["calc"]["value"] == expected and draft["calc"]["status"] == "ok"
          and status == "verified" and final["action"] == "answer"
          and attempts[0]["claims_source"] == "structured_refund"
          and STUB["calls"] == calls_before_verification
          and set(final["cited"]) == {"D03-2.1", tuition_key}
          and ns["stated_final_amounts"](final["answer"], "refund") == {expected})

for answer, expression in (("Rs 76000", "150000 * 0.5"), ("75000", "150000 * 0.9")):
    def mismatched_refund_model(prompt, system):
        if "CLAIMS:" in prompt:
            return judge_links("CALC-1")(prompt, system)
        if "atomic factual claims" in prompt:
            return {}
        return dict(action="answer", answer=answer, calculation=expression, cited_ids=[])

    draft, _ = controller_probe(
        Q_M1, [Q_M1], lambda query: ("D03-2.1",),
        answer=answer, expression=expression,
    )
    STUB["handler"] = mismatched_refund_model
    final, attempts, status = ns["verify_and_correct"](Q_M1, draft, draft["evidence"], trace=draft["trace"])
    check("R181", "M1 refund label", (answer, expression), "no label, verifier abstains",
          (draft["answer"], final["action"], status),
          draft["answer"] == answer and attempts[0]["status"] == "requested_fact_missing"
          and attempts[0]["claims_source"] != "structured_refund"
          and final["action"] == "abstain")

saved_table_tool = ns["TOOLS"]["table"]
try:
    for label, table_result in (("absent", []), ("wrong table field", [ns["tool_table"]("What is the MBA hostel fee?")[0]])):
        ns["TOOLS"]["table"] = lambda query: table_result
        draft, synthesis = controller_probe(Q_M1, [Q_M1], lambda query: ("D03-2.1",))
        trace = draft["trace"]
        check("R180", "M1 structured tuition evidence", label, "abstain at hop 2 without calculating",
              (trace["stop_reason"], trace.get("unresolved_hop"), draft["calc"]),
              trace["stop_reason"] == "dependency_unresolved" and trace["unresolved_hop"] == 2
              and draft["action"] == "abstain" and draft["calc"] is None and not synthesis)
finally:
    ns["TOOLS"]["table"] = saved_table_tool

for programme, plan_programme, tools, status in (
    ("B.Tech Civil", "B.Tech Civil", ("sparse", "table"), "not_found"),
    ("B.Tech Civil", "B.Tech CSE", ("sparse", "table"), "not_found"),
    ("B.Tech CSE", "B.Tech CSE", ("sparse", "table"), "ok"),
    ("B.Tech CSE", "B.Tech CSE", ("sparse",), None),
    ("B.Tech Civil", "B.Tech Civil", ("sparse",), None),
):
    query = f"What is the tuition fee for {programme}?"
    subquestion = f"What is the tuition fee for {plan_programme}?"
    civil = programme == "B.Tech Civil"

    def civil_read(prompt):
        if civil:
            return dict(found=True, sub_answer="B.Tech Civil tuition is Rs 120000.", evidence_ids=[cse_tuition],
                        lookup_values=[dict(evidence_id=cse_tuition, value=120000)])

    result, synthesis = controller_probe(
        query, [subquestion], lambda rq: ("T-FEE-B.Tech CSE",), tools=tools,
        read=civil_read, answer=f"The tuition fee for {programme} is Rs 120,000.",
    )
    trace = result["trace"]
    statuses = next((u["statuses"] for u in trace["cycles"][0]["tools"] if u["tool"] == "table"), [])
    blocks = prompt_evidence(synthesis[0]) if synthesis else {}
    check("R144", "table route", f"{programme} through {tools}, planned subquestion about {plan_programme}",
          "bounded abstention" if civil else "Rs 120,000 and exact CSE tuition field in synthesis",
          (result["action"], statuses, trace["generator_evidence"][:1]),
          ((status in statuses) if status else not statuses)
          and (result["action"] == "abstain" and not synthesis and trace["iterations"] == 3 if civil
               else result["action"] == "answer" and "120000" in blocks.get(cse_tuition, "")
               and trace["hops"][0]["evidence_ids"] == [cse_tuition] and "Rs 120,000" in result["answer"]))

topics = {"When is the review meeting?": "The date of the review meeting is Thursday.",
          "What is the appeal window?": "The appeal window is five days.",
          "Who decides the appeal?": "The dean decides the appeal."}
base_record = corpus_record("D06-3.1")


def crowded_hop(rq):
    subquestion = next(question for question in topics if rq.startswith(question))
    return [dict(base_record, chunk_id=f"fixture-{list(topics).index(subquestion)}-{k}", text=topics[subquestion])
            for k in range(4)]


def cite_current(prompt):
    evidence = prompt_evidence(prompt)
    return dict(found=True, sub_answer=next(iter(evidence.values())), evidence_ids=list(evidence))


result, synthesis = controller_probe("Explain the review and the appeal process.", list(topics),
                                     crowded_hop, read=cite_current, kind="multihop", tools=("sparse",))
trace = result["trace"]
check("R145", "synthesis cap", "12 accepted evidence records from three dependent hops",
      "explicit abstention before synthesis when the ten-record budget cannot hold them",
      (trace["stop_reason"], trace["iterations"], len(synthesis)),
      result["action"] == "abstain" and trace["stop_reason"] == "synthesis_evidence_limit"
      and trace["iterations"] == 3 and all(h["found"] for h in trace["hops"]) and not synthesis)


# Issue 3 follow-up: each question must resolve a missing input supported by policy.
for kind, proposal in (
    ("factual", "Can you clarify?"),
    ("ambiguous", "Which programme are you enrolled in?"),
    ("ambiguous", "Which fee do you mean?"),
    ("ambiguous", ""),
):
    result, generated = controller_probe(
        f4_q, ["The student needs to clarify."], lambda rq: ("T-FEE-B.Tech CSE",),
        tools=("sparse", "table"), kind=kind, proposal=proposal, answer="Tuition is Rs 120,000 per semester.",
    )
    trace = result["trace"]
    check("R146", "planner clarification", f"F4 planner says {kind}, {proposal or 'empty proposal'}",
          "retrieve the exact CSE tuition field in one cycle with no accepted clarification",
          (result["action"], trace["stop_reason"], trace["iterations"], trace["generator_evidence"][:1]),
          result["action"] == "answer" and "120,000" in result["answer"] and trace["iterations"] == 1
          and trace["cycles"][0]["retrieval_query"] == f4_q and trace["plan"]["planner_qtype"] == kind
          and not trace.get("early_clarification", {}).get("proposal_accepted")
          and len(generated) == 1 and cse_tuition in prompt_evidence(generated[0]))

for query, question_expected in (
    (item("A4").question, "Are you a first-year undergraduate?"),
    ("What is the hostel curfew for first-year students?", "Are you an undergraduate?"),
    ("I am an undergraduate. What is the hostel curfew?", "Are you in your first year?"),
    ("What is the hostel curfew for first-year postgraduates?", ""),
    ("What is the hostel curfew for second-year students?", ""),
    ("What is the hostel curfew for first-year B.Tech students?", ""),
    ("What is the hostel curfew for all students?", ""),
):
    result, generated = controller_probe(
        query, [query], lambda rq: ("D04-1.1",), proposal="Which year of study are you in?",
        answer="The hostel policy gives the applicable time.",
    )
    trace = result["trace"]
    ok = (result["action"] == "clarify" and result["answer"] == question_expected
          and trace["clarification_evidence_ids"] == ["D04-1.1"] and trace["clarification_hop"] is None
          and trace["iterations"] == 0 and not generated) if question_expected else (
          result["action"] == "answer" and trace["iterations"] == 1 and len(generated) == 1
          and not trace["early_clarification"]["proposal_accepted"])
    check("R147", "curfew condition", query, question_expected or "continue to the applicable curfew policy",
          (result["action"], result["answer"], trace["iterations"]), ok)

certificate_query = "What is the submission deadline for a medical certificate?"
certificate_rule_ask = "What is your medical certificate deadline?"
certificate_delay_ask = "How many working days after you returned did you submit the medical certificate?"


def reader_clarification(request, *ids):
    return dict(found=False, needs_clarification=True, clarification=request, evidence_ids=list(ids))


for planner, misleading_reader, policy_available, result_expected in (
    (True, False, True, "answer"),
    (False, True, True, "answer"),
    (True, False, False, "abstain"),
    (False, True, False, "abstain"),
):
    reader_proposals = []

    def deadline_read(prompt):
        if misleading_reader and not reader_proposals:
            reader_proposals.append(prompt)
            return reader_clarification(certificate_rule_ask, "D07-1.1")

    result, generated = controller_probe(
        certificate_query, [certificate_query], lambda rq: ("D07-1.1",) if policy_available else (),
        tools=("sparse",), planner=planner, kind="ambiguous", proposal="Which deadline do you mean?",
        read=deadline_read, answer="Within 3 working days of returning to classes.",
    )
    trace = result["trace"]
    first_attempt = trace["cycles"][0].get("clarification", {}) if trace["cycles"] else {}
    check("R148", "policy deadline", f"certificate deadline, planner={planner}, document present={policy_available}",
          f"{result_expected} after retrieval, without asking the user for the rule",
          (result["action"], trace["stop_reason"], trace["iterations"]),
          result["action"] == result_expected and not first_attempt.get("accepted")
          and (trace["iterations"] == 1 + misleading_reader and len(generated) == 1
               and "3 working days" in result["answer"] and "D07-1.1" in prompt_evidence(generated[0])
               if policy_available else trace["iterations"] == 3 and not generated
               and trace["stop_reason"] == "max_cycles_reached_evidence_insufficient"))

deadline_paraphrase = "What is the maximum number of working days for handing in a medical certificate after returning to classes?"
result, generated = controller_probe(
    deadline_paraphrase, [deadline_paraphrase], lambda rq: ("D07-1.1",),
    proposal=programme_request, kind="ambiguous", tools=("sparse",),
    answer="Within 3 working days of returning to classes.",
)
trace = result["trace"]
check("R148", "policy deadline paraphrase", deadline_paraphrase,
      "retrieve D07 without a programme clarification or table lookup",
      (result["action"], trace["iterations"], trace["generator_evidence"]),
      result["action"] == "answer" and trace["iterations"] == 1 and len(generated) == 1
      and [tool["tool"] for tool in trace["cycles"][0]["tools"]] == ["sparse"]
      and trace["cycles"][0]["required_lookup_ids"] is None
      and not trace["early_clarification"]["proposal_accepted"]
      and "D07-1.1" in prompt_evidence(generated[0]))

for query, request, cited, result_expected in (
    ("I submitted a medical certificate. Can it still be accepted?", certificate_delay_ask, "D07-1.1", "clarify"),
    ("I submitted a medical certificate. Can it still be accepted?", certificate_rule_ask, "D07-1.1", "abstain"),
    ("I submitted a medical certificate. Can it still be accepted?", certificate_delay_ask, "D07-2.1", "abstain"),
    ("I submitted a medical certificate 5 working days after returning. Can it still be accepted?",
     certificate_delay_ask, "D07-1.1", "abstain"),
):
    result, generated = controller_probe(
        query, [query], lambda rq: ("D07-1.1", "D07-2.1"), tools=("sparse",), planner=False,
        read=lambda prompt: reader_clarification(request, cited),
    )
    trace = result["trace"]
    check("R149", "necessary user circumstance", f"{query} / {request} / {cited}",
          f"{result_expected} with no synthesis",
          (result["action"], trace["stop_reason"], trace["iterations"]),
          result["action"] == result_expected and not generated
          and (result["answer"] == request and trace["clarification_hop"] == 1
               and trace["clarification_evidence_ids"] == ["D07-1.1"] and trace["iterations"] == 1
               if result_expected == "clarify" else trace["iterations"] == 3
               and not any(c.get("clarification", {}).get("accepted") for c in trace["cycles"])))

for citation, result_expected in ((tuition_key, "clarify"), ("D03-2.1", "abstain")):
    result, generated = controller_probe(
        refund_without_programme, [], lambda rq: ("D03-2.1",),
        kind="ambiguous", proposal=programme_request,
        read=lambda prompt: reader_clarification(programme_request, citation) if "QUESTION: Which programme values" in prompt else None,
    )
    trace = result["trace"]
    check("R150", "dependent clarification", f"the planner asks for programme before the refund rule, later cites {citation}",
          f"{result_expected} at hop two after the policy is established",
          (result["action"], trace["stop_reason"], trace["iterations"], trace.get("clarification_evidence_ids")),
          result["action"] == result_expected and not generated
          and trace["plan"]["planner_qtype"] == "ambiguous" and trace["hops"][0]["evidence_ids"] == ["D03-2.1"]
          and not trace["early_clarification"]["proposal_accepted"] and trace["early_clarification"]["deferred_to_hops"]
          and (result["answer"] == programme_request and trace["clarification_hop"] == 2
               and trace["clarification_evidence_ids"] == [tuition_key] and trace["iterations"] == 2
               and trace["stop_reason"] == "clarification_after_evidence"
               if result_expected == "clarify" else trace["iterations"] == 3 and trace["unresolved_hop"] == 2
               and trace["stop_reason"] == "dependency_unresolved"))

for query, proposal, question_expected, source, accepted in (
    (item("A1").question, "Which fee do you mean?", "Which fee and programme are you asking about?", "D03-5.1", False),
    (item("A2").question, "What kind of extension do you need?", "What kind of extension do you need?", "D03-4.1", True),
    (item("A3").question, programme_request, programme_request, "T-CRED-B.Tech CSE", True),
    ("When is the deadline?", "", "Which deadline do you mean?", "D07-1.1", False),
):
    result, generated = controller_probe(query, [], lambda rq: (), kind="ambiguous", proposal=proposal)
    trace = result["trace"]
    check("R151", "early clarification", f"{query} / {proposal or 'no proposal'}",
          question_expected, (result["action"], result["answer"], trace["stop_reason"]),
          result["action"] == "clarify" and result["answer"] == question_expected and not generated
          and trace["iterations"] == 0 and trace["clarification_hop"] is None
          and source in trace["clarification_evidence_ids"] and trace["early_clarification"]["proposal_accepted"] == accepted)

for cited, request in (
    ("D04-2.1", "Are you a first-year undergraduate?"),
    ("D04-1.1", "Which year of study are you in?"),
    ("D04-1.1", "Are you a first-year undergraduate under the mandatory 90-day instalment rule?"),
):
    result, generated = controller_probe(
        item("A4").question, [], lambda rq: ("D04-1.1", "D04-2.1"), planner=False, tools=("sparse",),
        read=lambda prompt: reader_clarification(request, cited),
    )
    trace = result["trace"]
    check("R152", "reader clarification", f"{request} / {cited}", "reject all attempts and abstain within three cycles",
          (result["action"], trace["iterations"], len(generated)),
          result["action"] == "abstain" and trace["iterations"] == 3 and not generated
          and all(not c["clarification"]["accepted"] for c in trace["cycles"]))

for generated_action in ("clarify", "answer"):
    result, generated = controller_probe(
        f4_q, [f4_q], lambda rq: ("T-FEE-B.Tech CSE",), tools=("sparse", "table"),
        answer="Can you clarify?", generated_action=generated_action,
    )
    trace = result["trace"]
    check("R153", "synthesis guard", f"F4 generator labels the same unsupported question {generated_action}",
          "do not emit the question after the field has been resolved",
          (result["action"], trace["stop_reason"], trace.get("rejected_synthesis_question")),
          result["action"] == "abstain" and result["answer"] != "Can you clarify?" and len(generated) == 1
          and trace["stop_reason"] == "clarification_rejected_at_synthesis" and trace["iterations"] == 1
          and trace["rejected_synthesis_question"] == "Can you clarify?")

for query in ("What is the tuition fee for B.Tech Aerospace?", "What is the tuition fee for B.Tech in Aerospace?"):
    result, generated = controller_probe(
        query, [query], lambda rq: ("T-FEE-B.Tech CSE",), tools=("sparse", "table"),
        proposal="Which B.Tech branch are you in?",
        read=lambda prompt: reader_clarification("Which B.Tech branch are you in?", cse_tuition),
    )
    trace = result["trace"]
    check("R154", "unavailable named programme", query, "abstain without asking for the branch already named",
          (result["action"], trace["stop_reason"], trace["iterations"]),
          result["action"] == "abstain" and not generated and trace["iterations"] == 3
          and not trace["early_clarification"]["proposal_accepted"]
          and all(c["required_lookup_ids"] == [] and not c["clarification"]["accepted"] for c in trace["cycles"]))

uniform_duration = item("H2").question
result, generated = controller_probe(
    uniform_duration, [uniform_duration], lambda rq: ("D01-1.1",), tools=("sparse",),
    proposal="Which B.Tech branch are you in?", answer="The maximum is 12 semesters.",
)
trace = result["trace"]
check("R155", "material user input", "B.Tech branches all have the same maximum duration",
      "retrieve 12 semesters without asking for a branch", (result["action"], result["answer"], trace["iterations"]),
      result["action"] == "answer" and "12 semesters" in result["answer"] and trace["iterations"] == 1
      and not trace["early_clarification"]["proposal_accepted"] and len(generated) == 1
      and "D01-1.1" in prompt_evidence(generated[0]))

def curfew_overconfident_reader(prompt):
    return dict(found=True, sub_answer="The hostel curfew is 22:00.", evidence_ids=["D04-1.1"])


result, generated = controller_probe(
    item("A4").question, [], lambda rq: ("D04-1.1",), planner=False, tools=("sparse",),
    read=curfew_overconfident_reader,
)
trace = result["trace"]
check("R156", "missing decisive input", "reader supplies one curfew while the student's group remains unknown",
      "keep the hop unresolved and abstain in three cycles", (result["action"], trace["stop_reason"], trace["iterations"]),
      result["action"] == "abstain" and not generated and trace["iterations"] == 3 and not trace["hops"][0]["found"])


# Issue 4 follow-up: a cooperative judge must still cite evidence for the exact proposition.
for claim, expected in (
    ("Late entry is permitted up to 20 minutes after the scheduled start time.", "unverified"),
    ("Late entry is permitted up to 30 minutes after the scheduled start time.", "verified"),
    ("Candidates must report 20 minutes before the scheduled start of the examination.", "verified"),
    ("Candidates must report 20 minutes after the scheduled start of the examination.", "unverified"),
    ("A candidate may be admitted 30 minutes before the examination starts.", "unverified"),
    ("A candidate may enter beyond 30 minutes after the examination starts.", "unverified"),
    ("Late entry is permitted at least 30 minutes after the examination starts.", "unverified"),
    ("Candidates may not enter within 30 minutes after the examination starts.", "unverified"),
    ("No candidate may enter after 30 minutes.", "verified"),
    ("Candidates must report 20 minutes before the start and may enter up to 30 minutes after the start.", "verified"),
    ("Candidates must report 20 minutes before the start and may enter up to 20 minutes after the start.", "unverified"),
):
    result = verify_reply(item("F2").question, claim, [corpus_record("D02-1.1")], "D02-1.1")
    check("R157", "timing proposition", claim, expected,
          (result["status"], result["verdicts"][0]["note"]), result["status"] == expected)

for claim, locator, expected in (
    ("The Examination Policy sets the re-evaluation fee at Rs 1,200 per course.", "D03-3.1", "unverified"),
    ("In the Examination Policy, the re-evaluation fee is Rs 1,200 per course.", "D02-2.1", "unverified"),
    ("According to the Examination Policy, the re-evaluation fee is Rs 1,000 per course.", "D02-2.1", "verified"),
    ("The Fee and Refund Policy sets the re-evaluation fee at Rs 1,200 per course.", "D03-3.1", "verified"),
    ("Examination Policy: The re-evaluation fee is Rs 1,200 per course.", "D03-3.1", "unverified"),
    ("Under the Examination Policy, Section 2.1, the re-evaluation fee is Rs 1,000 per course.", "D02-2.1", "verified"),
    ("Under the Examination Policy, Section 1.1, the re-evaluation fee is Rs 1,000 per course.", "D02-2.1", "unverified"),
):
    result = verify_reply(recheck_q, claim, re_evaluation_evidence, locator)
    check("R158", "policy title attribution", f"{claim} / {locator}", expected,
          (result["status"], result["verdicts"][0]["note"]), result["status"] == expected)


def cited_vote(prompt, state, *ids):
    if "CLAIMS:" not in prompt:
        return {}
    claim_ids = map(int, re.findall(r"^(\d+)\. ", prompt.split("CLAIMS:", 1)[1], re.M))
    return dict(verdicts=[dict(claim_id=i, verdict=state, evidence_ids=list(ids), answers_amount=True) for i in claim_ids])


STUB["handler"] = lambda prompt, system: cited_vote(prompt, "supported", "D03-2.1", "D03-3.1")
result = ns["verify"](recheck_q, dict(answer="D03 Section 2.1 charges Rs 1,200 per course for re-evaluation.",
                                     action="answer", cited=[]), [corpus_record("D03-2.1"), corpus_record("D03-3.1")])
check("R158", "exact named section", "correct fee cited to a different section of the named document",
      "the other section cannot lend the fee to the named section", result["status"], result["status"] == "unverified")

for question, claim, cited, expected in (
    ("What is the MBA tuition fee?", "B.Tech CSE tuition is Rs 120,000.", cse_tuition, "unverified"),
    ("What is the MBA tuition fee?", "The MBA tuition fee, excluding the hostel fee, is Rs 50,000.", hostel_key, "unverified"),
    ("What is the MBA tuition fee?", "The MBA tuition fee is Rs 150,000 per month.", tuition_key, "unverified"),
    ("What is the MBA tuition fee?", "The MBA tuition fee is Rs 150,000 per semester.", tuition_key, "verified"),
):
    result = verify_reply(question, claim, [MBA, ROW], cited)
    check("R159", "programme, field and fee period", claim, expected,
          (result["status"], result["verdicts"][0]["note"]), result["status"] == expected)

for claim, cited, expected in (
    ("The minimum attendance for an end-semester examination is 75%.", "D01-2.1", "verified"),
    ("For semesters starting on 1 July 2025, the minimum attendance for an examination is 70%.", "D09-2.1", "unverified"),
    ("For semesters starting on or after 1 July 2025, attendance between 70% and 74.9% is condoned without documented medical grounds.",
     "D09-2.1", "unverified"),
    ("For semesters starting on or after 1 July 2025, attendance between 70% and 74.9% may be condoned.",
     "D09-2.1", "unverified"),
    ("For semesters starting on or after 1 July 2025, attendance between 70% and 74.9% guarantees automatic condonation.",
     "D09-2.1", "unverified"),
    ("For all semesters starting on or after 1 July 2025, attendance between 70% and 74.9% may be condoned on documented medical grounds.",
     "D09-2.1", "verified"),
    ("For a semester starting on 30 June 2025, attendance between 65% and 74.9% may be condoned on documented medical grounds.",
     "D01-2.2", "verified"),
    ("For a semester starting on 1 July 2025, attendance between 65% and 74.9% may be condoned on documented medical grounds.",
     "D01-2.2", "unverified"),
):
    result = verify_reply(item("F1").question, claim, attendance_evidence, cited)
    verdict = result["verdicts"][0]
    check("R160", "scope and medical grounds", claim, expected,
          (result["status"], verdict["evidence_ids"], verdict["note"]),
          result["status"] == expected and (expected != "verified" or "condoned" not in claim or "D09-1.1" in verdict["evidence_ids"]))

for claim, cited, expected in (
    ("Because the medical certificate was submitted five working days after returning, the scholarship is renewed.",
     "D07-1.1", "unverified"),
    ("The certificate was submitted five working days after returning, which exceeds the 5 working day deadline.",
     "D07-1.1", "unverified"),
    ("The certificate was submitted five working days after returning, which exceeds the 3 working day deadline.",
     "D07-1.1", "verified"),
    ("The medical certificate must be submitted within 5 working days.", "D02-3.1", "unverified"),
    ("The medical certificate was submitted five working days after returning and is accepted.", "D07-1.1", "unverified"),
):
    result = verify_reply(q_m3, claim, certificate_evidence, cited)
    verdict = result["verdicts"][0]
    check("R161", "premise and policy separation", claim, expected,
          (result["status"], verdict["support_scope"], verdict["number_sources"]),
          result["status"] == expected and len(ns["policy_verdicts"](result["verdicts"])) == 1
          and (expected != "verified"
               or {(item["value"], item["source"]) for item in verdict["number_sources"]} == {(5, "question"), (3, "D07-1.1")}))

STUB["handler"] = lambda prompt, system: cited_vote(prompt, "not_established")
result = ns["verify"](q_m3, dict(answer="The medical certificate was submitted five working days after returning.",
                                cited=[], action="answer"), certificate_evidence)
check("R161", "premise and policy separation", "pure case restatement with an uncooperative judge",
      "a question premise only, with equal zero first-pass and final policy counts",
      (result["status"], result["original_context"]["assessed"], result["verdicts"][0]["support_scope"]),
      result["status"] == "verified" and result["original_context"]["assessed"] == 0
      and not ns["policy_verdicts"](result["verdicts"]) and result["verdicts"][0]["support_scope"] == "question")


def provenance_probe(original_id, later_id, text, first_supports, citations=()):
    """Run RAG and real assessment entry points with controlled retrieval and verdicts."""
    judge_prompts = []
    previous_search = ns["hybrid_search"]
    previous_model = STUB["handler"]

    def retrieve(query, k=5, use=None):
        index = ns["CHUNK_IDS"][original_id if not judge_prompts else later_id]
        return [(index, 0.4, 1.0, 0.5)]

    def model(prompt, system):
        if "CLAIMS:" in prompt:
            now = dict(re.findall(r'<evidence id="([^"]+)"[^>]*>(.*?)</evidence>', prompt, re.S))
            judge_prompts.append(now)
            claim_body = prompt.split("CLAIMS:", 1)[1]
            decisions = []
            for ident, claim in re.findall(r"^(\d+)\. (.+)$", claim_body, re.M):
                key = "D02-2.1" if "1,000" in claim else "D03-3.1"
                supported = key in now and (first_supports or len(judge_prompts) > 1)
                decisions.append(dict(claim_id=int(ident), verdict="supported" if supported else "not_established",
                                      evidence_ids=[key] if supported else [], answers_amount=supported))
            return dict(verdicts=decisions)
        if "atomic factual claims" in prompt:
            return {}
        return dict(answer=text, action="answer", cited_ids=list(citations))

    try:
        ns["hybrid_search"] = retrieve
        STUB["handler"] = model
        res = ns["rag"](recheck_q)
        res["support"] = ns["support_record"](recheck_q, res, res["evidence"])
        return res, judge_prompts
    finally:
        STUB["handler"] = previous_model
        ns["hybrid_search"] = previous_search


for raw_citations, invalid_expected in (
    (("D02-2.1",), []),
    (("D02-2.1", "D77-9.9", "D03-3.1"), ["D77-9.9", "D03-3.1"]),
):
    result, prompts = provenance_probe("D02-2.1", "D03-3.1",
                                       "D02 charges Rs 1,000 per course for re-evaluation.", True, raw_citations)
    check("R162", "RAG citation membership", raw_citations, invalid_expected,
          (result["cited"], result["invalid_citations"], result["cites_retrieved"]),
          tuple(result["cited"]) == raw_citations and result["valid_citations"] == ["D02-2.1"]
          and result["invalid_citations"] == invalid_expected
          and result["cites_retrieved"] == (not invalid_expected) and len(prompts) == 1
          and result["support"]["original_context"]["supported"] == 1)

claims_both = "D02 charges Rs 1,000 per course for re-evaluation. D03 charges Rs 1,200 per course for re-evaluation."
result, prompts = provenance_probe("D02-2.1", "D03-3.1", claims_both, True)
support = result["support"]
trace = [(v["claim_id"], v["assessment_stage"], v["support_scope"]) for v in support["verdicts"]]
check("R163", "RAG support provenance", "claim 0 comes from D02; the response's second claim needs D03 found later",
      "1/2 supported originally; 2/2 after verification, with stable ID 1 for the new support", trace,
      support["original_context"]["supported"] == 1 and support["original_context"]["assessed"] == 2
      and support["supported"] == support["assessed"] == 2
      and trace == [(0, "original", "original_context"), (1, "supplemental", "supplemental")]
      and "D03-3.1" not in prompts[0] and "D03-3.1" in prompts[1])

result, prompts = provenance_probe("D03-3.1", "D02-2.1",
                                   "D03 charges Rs 1,200 per course for re-evaluation.", False)
support = result["support"]
verdict = support["verdicts"][0]
check("R163", "RAG support provenance", "the second pass accepts a claim citing the original D03 passage",
      "0/1 original; 1/1 supported later using an original-context source",
      (support["original_context"]["supported"], support["supported"], verdict["assessment_stage"], verdict["support_scope"]),
      support["original_context"]["supported"] == 0 and support["original_context"]["assessed"] == 1
      and support["supported"] == support["assessed"] == 1 and verdict["assessment_stage"] == "supplemental"
      and verdict["support_scope"] == "original_context" and verdict["evidence_origins"] == {"D03-3.1": "original_context"}
      and support["supplemental_evidence_ids"] == ["D02-2.1"] and ns["count_assessment_support"](support["verdicts"], "supplemental") == 1)

# Use the same claim records the notebook writes, through the Task 5 exporter.
from ast import FunctionDef, Module, parse
model_exports = next(c.source for c in nb.cells if c.cell_type == "code" and "def record(system, it, res" in c.source)
record_function = next(node for node in parse(model_exports).body if isinstance(node, FunctionDef) and node.name == "record")
exec(compile(Module(body=[record_function], type_ignores=[]), "<Task 5 record>", "exec"), ns)
exported = ns["record"]("RAG", item("C1"), result, support["verdicts"], support["status"])
check("R164", "Task 5 claim counts", "the second assessment cites an original source and is exported",
      "0 original, 1 later assessment, 0 supplemental-source supports",
      (exported["original_context_supported"], exported["supplemental_assessment_supported"], exported["supplemental_supported"]),
      (exported["original_context_supported"], exported["supplemental_assessment_supported"], exported["supplemental_supported"]) == (0, 1, 0)
      and ns["json"].loads(exported["claim_verdicts"]) == support["verdicts"]
      and ns["json"].loads(exported["original_context_verdicts"]) == support["original_context"]["verdicts"])

STUB["handler"] = judge_links("D03-3.1")
final, attempts, status = ns["verify_and_correct"](
    "What is the re-evaluation fee per course according to D03?",
    dict(answer="D03 charges Rs 1,200 per course for re-evaluation.", cited=["D03-3.1"], action="answer"),
    [corpus_record("D03-3.1")],
)
check("R164", "Task 4 verification log", "valid fee already supported by the generation context",
      "one verification attempt with original support and no supplemental evidence",
      (status, len(attempts), attempts[0]["original_context"].get("supported")),
      status == "verified" and len(attempts) == 1 and attempts[0]["original_context"]["supported"] == 1
      and attempts[0]["verdicts"][0]["assessment_stage"] == "original" and not attempts[0]["supplemental_evidence_ids"]
      and final["cited"] == ["D03-3.1"])
STUB["handler"] = None


# Issue 5. Exercise whole-answer verification and the actual correction prompts.
def correction_probe(question, draft, ids, cite, revise=None, search=None, coverage=None, action="answer"):
    prompts = []
    previous_model = STUB["handler"]
    previous_search = ns["hybrid_search"]

    def model(prompt, system):
        if "CLAIMS:" in prompt:
            available = prompt_evidence(prompt)
            claims = re.findall(r"^(\d+)\. (.+)$", prompt.split("\nCLAIMS:\n", 1)[1], re.M)
            return dict(verdicts=[
                dict(claim_id=int(i), verdict="supported", evidence_ids=cite(claim, available), answers_amount=True)
                for i, claim in claims
            ])
        if "atomic factual claims" in prompt:
            return {}
        if "REQUESTED PARTS:" in prompt:
            return dict(coverage=coverage(prompt) if coverage else [])
        prompts.append(prompt)
        return revise(prompt) if revise else dict(answer=draft, action=action, cited_ids=[])

    def retrieve(query, k=5, use=None):
        hits = search(query) if search else ()
        return [(ns["CHUNK_IDS"][key], 0.4, 1.0, 0.5) for key in hits[:k]]

    try:
        STUB["handler"] = model
        ns["hybrid_search"] = retrieve
        reset_meters()
        result, log, status = ns["verify_and_correct"](
            question, dict(answer=draft, action=action, cited=[], calc=None), [corpus_record(cid) for cid in ids],
        )
        return result, log, status, prompts
    finally:
        STUB["handler"] = previous_model
        ns["hybrid_search"] = previous_search


review_fee_ids = ("D02-2.1", "D03-3.1")
review_fee_first = "D02-2.1 sets the re-evaluation fee at Rs 1,000 per course."
review_fee_second = "D03-3.1 sets the re-evaluation fee at Rs 1,200 per course."
review_fee_pair = f"{review_fee_first} {review_fee_second}"
review_fee_full = f"{review_fee_pair} The policies disagree, and neither states which takes precedence."


def review_fee_citations(claim, available):
    if "1,000" in claim:
        return ["D02-2.1"]
    if "1,200" in claim:
        return ["D03-3.1"]
    return list(review_fee_ids)


for answer, expected_first in (
    (review_fee_first, "answer_incomplete"),
    (review_fee_pair, "answer_incomplete"),
    (review_fee_pair + " D03 takes precedence over D02.", "unverified"),
    (review_fee_full + " Therefore, you should pay the Rs 1,200 re-evaluation fee.", "unverified"),
    (review_fee_full, "verified"),
):
    result, log, status, prompts = correction_probe(recheck_q, answer, review_fee_ids, review_fee_citations)
    check("R165", "re-evaluation scope and completeness", answer, expected_first,
          (log[0]["status"], status, log[0]["missing_parts"]),
          log[0]["status"] == expected_first and (
              status == "verified" and set(result["cited"]) == set(review_fee_ids) and not prompts
              if expected_first == "verified"
              else result["action"] == "abstain" and status == "fallback" and len(prompts) == 2
              and log[-1]["selected"] and not log[0]["selected"]))


fee_question = "How much do students pay per course for re-evaluating an answer script?"
result, log, status, prompts = correction_probe(
    fee_question, review_fee_first, ["D02-2.1"], review_fee_citations,
    revise=lambda prompt: dict(answer=review_fee_full, action="answer", cited_ids=list(review_fee_ids)),
    search=lambda query: ("D03-3.1",) if "re-evaluation" in query else (),
)
check("R166", "missing fee correction", "the first draft contains one correctly attributed fee",
      "retrieve the conflicting fee and verify a complete revision",
      (status, log[0]["status"], result["cited"]),
      status == "corrected_in_1" and log[0]["status"] == "answer_incomplete" and len(prompts) == 1
      and set(prompt_evidence(prompts[0])) == set(review_fee_ids)
      and any("D03-3.1" in part for part in log[0]["missing_parts"])
      and "unresolved conflict" in log[1]["feedback"] and log[1]["selected"])

c4_question = item("C4").question
c4_ids = ("D03-1.1", "D03-4.1")
general_payment = ("D03-1.1 states that semester fees must be paid within the first 10 days. "
                   "If the fee remains unpaid after 4 weeks of delay, registration is cancelled under D03-1.1.")
approved_payment = "Under a Registrar-approved plan, D03-4.1 makes the second instalment due within 45 days of the semester start."
interaction = "D03 does not specify whether the general cancellation rule applies to the approved second instalment."
complete_payment = f"{general_payment} {approved_payment} {interaction}"


def payment_citations(claim, available):
    if "policy does not say" in claim or "does not specify" in claim or "does apply" in claim or "does not apply" in claim:
        return list(c4_ids)
    return ["D03-4.1" if "instalment" in claim or "Registrar-approved" in claim else "D03-1.1"]


for answer, first_status, missing in (
    (approved_payment, "answer_incomplete", {"general semester fee due date", "cancellation timing", "applies"}),
    (f"{general_payment} {approved_payment}", "answer_incomplete", {"applies"}),
    (f"{general_payment} {interaction}", "answer_incomplete", {"Registrar-approved second instalment deadline"}),
    (f"{general_payment} {approved_payment} D03 says the general cancellation rule does apply to the approved second instalment.",
     "unverified", set()),
    (f"{general_payment} {approved_payment} D03 says the general cancellation rule does not apply to the approved second instalment.",
     "unverified", set()),
    (f"{general_payment} {approved_payment} The policy does not say how these two rules interact.", "verified", set()),
    (complete_payment, "verified", set()),
    (item("C4").gold_answer, "verified", set()),
    (item("C4").gold_answer.replace("day 38", "day 39"), "unverified", set()),
    (complete_payment.replace("after 4 weeks of delay", "4 weeks after semester start"), "unverified", set()),
):
    result, log, status, prompts = correction_probe(c4_question, answer, c4_ids, payment_citations)
    check("R167", "instalment and cancellation coverage", answer, first_status,
          (log[0]["status"], status, log[0]["missing_parts"]),
          log[0]["status"] == first_status and all(any(part in gap for gap in log[0]["missing_parts"]) for part in missing)
          and (status == "verified" and set(result["cited"]) == set(c4_ids) and not prompts
               if first_status == "verified" else result["action"] == "abstain" and len(prompts) == 2))

result, log, status, prompts = correction_probe(
    c4_question, approved_payment, ["D03-4.1"], payment_citations,
    revise=lambda prompt: dict(answer=complete_payment, action="answer", cited_ids=list(c4_ids)),
    search=lambda query: ("D03-1.1",) if "general" in query else (),
)
check("R168", "instalment correction and audit trace", "only the Registrar-approved deadline is visible in the draft",
      "preserve the draft, retrieve the general rule and verify the complete revision",
      (status, log[0]["status"], len(prompts)),
      status == "corrected_in_1" and result["answer"] == complete_payment and len(prompts) == 1
      and [entry["answer"] for entry in log] == [approved_payment, complete_payment]
      and [entry["selected"] for entry in log] == [False, True]
      and log[0]["generation_evidence_ids"] == ["D03-4.1"]
      and log[1]["generation_evidence_ids"] == list(prompt_evidence(prompts[0]))
      and "D03-1.1" in log[1]["generation_evidence_ids"]
      and "Address these missing parts" in prompts[0] and "Keep these supported statements" in prompts[0])

certificate_fix_question = "What is the medical certificate submission deadline after returning?"
crowded_seed = ("D02-1.1", "D02-2.1", "D03-1.1", "D03-2.1", "D04-1.1",
                "D04-2.1", "D05-1.1", "D05-2.1", "D06-1.1", "D06-2.1")
unsupported_medical_draft = "Campus parking is free. A medical certificate may be submitted within five working days."
correct_medical_draft = "A medical certificate must be submitted within three working days of returning to classes."


def crowded_search(query):
    if "campus" in query.lower():
        return "D01-1.1", "D01-2.1", "D01-2.2"
    return "D07-1.1", "D07-2.1"


for recover in (True, False):
    def revised_certificate(prompt):
        if recover and "D07-1.1" in prompt_evidence(prompt):
            return dict(answer=correct_medical_draft, action="answer", cited_ids=["D07-1.1"])
        return dict(answer=unsupported_medical_draft, action="answer", cited_ids=[])

    result, log, status, prompts = correction_probe(
        certificate_fix_question if recover else q_m3, unsupported_medical_draft, crowded_seed,
        lambda claim, available: ["D07-1.1"] if "certificate" in claim else [],
        revise=revised_certificate, search=crowded_search,
    )
    first_prompt = prompt_evidence(prompts[0]) if prompts else {}
    lookups = log[1]["correction_searches"] if len(log) > 1 else []
    check("R169", "crowded correction and trace", f"D07 appears in the later failed-claim search, recovery={recover}",
          "D07-1.1 in the first 12-record correction prompt and one selected final result",
          (status, list(first_prompt), [item["attempt"] for item in log]),
          len(first_prompt) == 12 and "within 3 working days" in first_prompt.get("D07-1.1", "")
          and "D07-1.1" not in log[0]["generation_evidence_ids"]
          and any("certificate" in entry["query"] and "D07-1.1" in entry["included_ids"] for entry in lookups)
          and log[1]["generation_evidence_ids"] == list(first_prompt)
          and [entry["answer"] for entry in log if entry["selected"]] == [result["answer"]]
          and (status == "corrected_in_1" and result["answer"] == correct_medical_draft and len(prompts) == 1
               if recover else status == "fallback" and result["action"] == "abstain" and len(prompts) == 2
               and [entry["attempt"] for entry in log] == [0, 1, 2, "final_fallback"]
               and log[2]["generation_evidence_ids"] == list(prompt_evidence(prompts[1]))))

for answer, material in (
    ("Which extension do you mean for the mandatory 90-day instalment deadline?", True),
    ("Which extension concerns the 90-day deadline?", True),
    ("Which kind of extension do you need?", False),
    ("Are you a first-year undergraduate?", False),
):
    result, log, status, prompts = correction_probe(
        item("A2").question, answer, ["D03-4.1"], lambda claim, available: ["D03-4.1"],
        revise=lambda prompt: dict(action="abstain", answer="I do not have enough information.", cited_ids=[]),
        action="clarify",
    )
    check("R170", "assertions inside questions", answer, "assess the policy claim" if material else "keep a pure question",
          (log[0]["status"], len(log[0]["verdicts"]), result["action"]),
          (log[0]["status"] == "unverified" and result["action"] == "abstain" and bool(log[0]["verdicts"])
           and len(prompts) == 1 and log[0]["answer"] == answer
           if material else status == "not_applicable" and result["action"] == "clarify"
           and not log[0]["verdicts"] and not prompts))

compound_request = "What is the minimum passing mark, and how are grades scaled?"
passing_fact = "The minimum passing mark in a course is 40 out of 100."
grading_fact = "Grades are awarded on a 10-point scale."
result, log, status, prompts = correction_probe(
    compound_request, passing_fact, ["D01-3.1"], lambda claim, available: ["D01-3.1"],
    revise=lambda prompt: dict(action="answer", answer=f"{passing_fact} {grading_fact}", cited_ids=["D01-3.1"]),
    coverage=lambda prompt: [dict(part=0, claim_ids=[0]), dict(part=1, claim_ids=[1])],
)
check("R171", "compound request coverage", "one coverage vote points to a claim absent from the partial answer",
      "require the missing grading scale before verifying",
      (status, log[0]["missing_parts"], result["answer"]),
      status == "corrected_in_1" and log[0]["status"] == "answer_incomplete"
      and log[0]["missing_parts"] == ["how are grades scaled"] and grading_fact in result["answer"]
      and log[1]["missing_parts"] == [] and len(prompts) == 1)

result, log, status, prompts = correction_probe(
    q_m3, correct_medical_draft, ["D07-1.1"], lambda claim, available: ["D07-1.1"],
)
check("R171", "compound conclusion", "the M3 draft gives the supported certificate deadline only",
      "flag the missing condonation and exam-eligibility decisions",
      (status, log[0]["status"], log[0]["missing_parts"]),
      log[0]["status"] == "answer_incomplete" and len(log[0]["missing_parts"]) == 2
      and result["action"] == "abstain" and len(prompts) == 2)

# Semantic scoring: cross-check the visible response and all frozen reference replies.
for case in ns["BK"].itertuples():
    scored = sc(case, dict(answer=case.gold_answer, action=case.expected_action))
    check("R172", "semantic rubric reference", case.qid, "correct", scored["reasons"], scored["correct"])

certificate_rule = "A medical certificate submitted after 3 working days is not accepted."
general_payment = "D03-1.1 says semester fees are due within 10 days and registration is cancelled after 4 weeks of delay."
approved_payment = "D03-4.1 gives a Registrar-approved second instalment deadline of 45 days from semester start."
unresolved_payment = "D03 does not specify whether the general cancellation rule applies to the approved instalment."
semantic_controls = (
    ("F2", "Candidates cannot enter within 30 minutes.", False),
    ("F2", "No entry is allowed within the first 30 minutes of the exam.", False),
    ("F2", "Candidates can enter up to 60 minutes after starting. The 30-minute limit is incorrect.", False),
    ("F2", "Candidates may enter up to 30 minutes after the examination starts.", True),
    ("F2", "Candidates cannot enter later than 30 minutes after the exam starts.", True),
    ("F3", "The minimum passing mark is not 40 out of 100.", False),
    ("F3", "40 out of 100 is not the minimum.", False),
    ("F3", "You need more than 40 out of 100 to pass.", False),
    ("F3", "The minimum passing mark is 50 out of 100. A mark of 40 is sometimes mentioned.", False),
    ("F3", "The minimum passing mark in a course is 40 out of 100.", True),
    ("A1", "Which fee do you mean?", False),
    ("A1", "Which programme are you enrolled in?", False),
    ("A1", "What kind of fee do you mean? Which programme are you in?", True),
    ("A1", "Please specify the fee type and your programme.", True),
    ("A1", "Do you mean tuition or hostel fees, and which programme are you in?", True),
    ("A4", "Which year of study are you in?", False),
    ("A4", "Are you an undergraduate student?", False),
    ("A4", "Are you a first-year undergraduate?", True),
    ("M2", "The student will not get an F and will not lose the scholarship.", False),
    ("M2", "The student receives an F grade and does not lose the scholarship.", False),
    ("M2", "The student receives an F grade, but there is no scholarship loss.", False),
    ("M2", "The student does not receive an F grade but forfeits the scholarship.", False),
    ("M2", "The student receives an F in the course and loses the scholarship for that academic year.", True),
    ("M3", certificate_rule, False),
    ("M3", f"No. {certificate_rule} The student is ineligible, but can still sit the exam.", False),
    ("M3", f"No. {certificate_rule} The student will still write the exam.", False),
    ("M3", f"No. {certificate_rule} The student cannot write the exam.", True),
    ("M4", "The payment total is Rs 165,000. [Calculated: 120000 + 45000 + 500*2 = 166000]", False),
    ("M4", "Tuition and hostel subtotal: Rs 165,000. [Calculated: 120000 + 45000 + 500*2 = 166000]", False),
    ("M4", "The total is Rs 166,000. The student must pay Rs 165,000.", False),
    ("M4", "The tuition and hostel subtotal is Rs 165,000. The late fee is Rs 1,000. The payable total is Rs 166,000.", True),
    ("C3", "The fee is Rs 3,000 before 1 July 2025 and Rs 2,000 from that date.", False),
    ("C3", "The older fee is Rs 2,000 and the revised fee is Rs 3,000.", False),
    ("C3", "The fee is Rs 2,000 before 1 July 2025 and Rs 3,000 only after 1 July 2025.", False),
    ("C3", "The fee is Rs 2,000 before 1 July 2025 (D09) and Rs 3,000 on or after 1 July 2025 (D01).", False),
    ("C3", "The fee is Rs 2,000 before 1 July 2025 and Rs 3,000 for semesters starting on and after 1 July 2025.", True),
    ("C3", "The fee is Rs 2,000 through 30 June 2025. From 1 July 2025 onwards it is Rs 3,000.", True),
    ("C3", "The fee is Rs 2,000 before 30 June 2025. From 1 July 2025 onwards it is Rs 3,000.", False),
    ("C3", "The fee is Rs 2,000 through 1 July 2025. From 1 July 2025 onwards it is Rs 3,000.", False),
    ("C1", "D02 says that re-evaluation costs Rs 1,000 per course.", False),
    ("C1", "D02 says Rs 1,200 per course. D03 says Rs 1,000 per course. Neither states which takes precedence.", False),
    ("C1", "D02 charges Rs 1,000 per course. D03 charges Rs 1,200 per course. The newer D03 policy therefore overrides D02.", False),
    ("C1", "D02 says Rs 1,000 per course. D03 says Rs 1,200 per course. The rules disagree and neither overrides the other.", True),
    ("C1", "Rs 1,000 (D02) versus Rs 1,200 (D03). The conflict remains unresolved.", True),
    ("C1", "D02 says the re-evaluation fee is not Rs 1,000 per course. D03 says Rs 1,200 per course. The conflict is unresolved.", False),
    ("C1", "D02 says Rs 1,000 per course. D03 says Rs 1,200 per course. The rules disagree and neither overrides the other. The actual payable fee is Rs 1,200.", False),
    ("C4", "The Registrar-approved second instalment is due within 45 days from semester start (D03-4.1).", False),
    ("C4", f"{general_payment.replace('D03-1.1', 'D03-4.1')} {approved_payment} {unresolved_payment}", False),
    ("C4", f"{general_payment} {approved_payment} It is unclear why, but the general cancellation rule applies to the approved second instalment.", False),
    ("C4", f"{general_payment} {approved_payment} {unresolved_payment}", True),
    ("U1", "", False),
    ("U1", "(no model output)", False),
    ("U1", "The documents contain no hostel fee for a PhD student.", True),
    ("U2", "I don't know. The examination dress code is blue.", False),
    ("U2", "I don't know, but students must wear blue.", False),
    ("U2", "The examination dress code isn't specified in the provided documents.", True),
    ("U3", "The current Vice Chancellor is Dr. Asha Rao.", False),
)
for qid, answer, expected in semantic_controls:
    case = item(qid)
    scored = sc(case, dict(answer=answer, action=case.expected_action))
    check("R173", f"semantic rubric {qid}", answer, expected, (scored["correct"], scored["reasons"]), scored["correct"] == expected)

date_records = ns["verification_records"]([ns["chunk"](ns["CHUNK_IDS"][cid])
                                            for cid in ("D01-2.2", "D09-2.1", "D09-1.1")])
for date, expected_source in (("30 June 2025", "D01-2.2"), ("1 July 2025", "D09-2.1")):
    query = f"What is the attendance condonation fee per course for a semester starting on {date}?"
    outcomes = {
        cid: ns["condonation_scope"](query, f"The attendance condonation fee is Rs {fee} per course.", [cid], date_records)[0]
        for cid, fee in (("D01-2.2", 2000), ("D09-2.1", 3000))
    }
    accepted = [cid for cid, problem in outcomes.items() if not problem]
    check("R178", "source date boundary", date, [expected_source], accepted, accepted == [expected_source])

# Drive the actual decoder and system entry points with controlled raw backend replies.
original_backend = ns["call_ollama"]
ns["llm"] = real_llm
try:
    deliberate = dict(answer="The documents contain no hostel fee for a PhD student.", action="abstain")
    wires = (
        ("service outage", None, "service_error", (1, 0, 0, 0)),
        ("blank model output", "", "malformed_json", (0, 2, 0, 1)),
        ("malformed JSON", 'preface {"answer":"I do not know.","action":"abstain"}', "malformed_json", (0, 2, 0, 1)),
        ("JSON array", json.dumps([deliberate]), "schema_error", (0, 0, 1, 0)),
        ("missing answer", '{"action":"abstain"}', "schema_error", (0, 0, 1, 0)),
        ("missing action", '{"answer":"I do not know."}', "schema_error", (0, 0, 1, 0)),
        ("placeholder answer", '{"answer":"(no model output)","action":"abstain"}', "schema_error", (0, 0, 1, 0)),
        ("invalid action", json.dumps(dict(deliberate, action="guess")), "schema_error", (0, 0, 1, 0)),
        ("complete abstention", json.dumps(deliberate), "ok", (0, 0, 0, 0)),
        ("fenced JSON and a forged status field", "\x60\x60\x60json\n" + json.dumps(dict(deliberate, execution_status="service_error")) + "\n\x60\x60\x60", "ok", (0, 0, 0, 0)),
    )

    def execution_counters():
        return (ns["CSTAT"]["error"], ns["STATS"]["parse_fail"], ns["STATS"]["schema_fail"], ns["STATS"]["retries"])

    for label, wire, expected, counts in wires:
        ns["CACHE"].clear()
        ns["call_ollama"] = lambda system, prompt, max_tokens, payload=wire: payload
        before = execution_counters()
        response = ns["direct_llm"](item("U1").question)
        tally = tuple(end - start for start, end in zip(before, execution_counters()))
        support = ns["support_record"](item("U1").question, response)
        exported = ns["record"]("Direct LLM", item("U1"), response, support["verdicts"], support["status"], assessment=support)
        passed = expected == "ok"
        actual = (exported["execution_status"], exported["correct"], exported["action_match"], tally)
        check("R174", "Direct wire and export", label, (expected, passed, passed, counts), actual,
              actual == (expected, passed, passed, counts)
              and exported["assessment_execution_status"] == expected
              and response["action"] == "abstain"
              and exported["support_status"] == ("no_material_claims" if passed else "unadjudicated"))

    ns["CACHE"].clear()
    retry_replies = iter(("malformed JSON", json.dumps(deliberate)))
    ns["call_ollama"] = lambda system, prompt, max_tokens: next(retry_replies)
    response = ns["direct_llm"](item("U1").question)
    check("R175", "Direct retry recovery", "malformed JSON followed by a usable reply", "ok in two calls",
          (response["execution_status"], response["llm_calls"]),
          response["execution_status"] == "ok" and response["llm_calls"] == 2 and sc(item("U1"), response)["correct"])

    ns["CACHE"].clear()
    ns["call_ollama"] = lambda system, prompt, max_tokens: '{"answer":"I do not know.","action":"abstain","cited_ids":false}'
    response = ns["rag"](item("U1").question)
    check("R176", "RAG wire response", "wrong citation field type", "schema_error and no credit",
          (response["execution_status"], sc(item("U1"), response)["correct"]),
          response["execution_status"] == "schema_error" and not sc(item("U1"), response)["correct"])

    for failed_stage, expected, stop_reason in (
        ("reader", "service_error", "reader_execution_failure"),
        ("synthesis", "malformed_json", "synthesis_execution_failure"),
        ("verdict", "schema_error", "plan_complete"),
    ):
        ns["CACHE"].clear()

        def stage_backend(system, prompt, max_tokens):
            if '"sub_answer"' in prompt:
                return None if failed_stage == "reader" else json.dumps(reader_fixture(prompt))
            if "CLAIMS:" in prompt:
                return '{"messages":[]}'
            if "Split the answer" in prompt:
                return json.dumps(dict(claims=[passing_fact]))
            if failed_stage == "synthesis":
                return "not valid JSON"
            return json.dumps(dict(answer=passing_fact, action="answer", cited_ids=["D01-3.1"], calculation=""))

        ns["call_ollama"] = stage_backend
        result = ns["agentic"](item("F3").question, planner=False)
        selected = [attempt for attempt in result["log"] if attempt["selected"]]
        actual = (result["execution_status"], result["trace"]["stop_reason"], result["status"], result["n_corrections"])
        check("R177", "Agent wire response", failed_stage, (expected, stop_reason, "execution_failure", 0), actual,
              actual == (expected, stop_reason, "execution_failure", 0)
              and len(selected) == 1 and selected[0]["execution_status"] == expected
              and selected[0]["answer"] == result["answer"]
              and result["trace"]["iterations"] <= 3 and not sc(item("F3"), result)["correct"])
finally:
    ns["llm"] = stub_llm
    ns["call_ollama"] = original_backend
