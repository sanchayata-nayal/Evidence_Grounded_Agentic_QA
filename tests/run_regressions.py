"""Notebook definition-cell regressions using an offline model and encoder fixture."""
import os, sys, json, csv, types, re
import nbformat
from offline_fixture import prepare_workspace, reader_fixture

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, ROOT)
workspace = prepare_workspace(ROOT, "regression")
import build_nb
path, _ = build_nb.build(str(workspace / "regress_nb.ipynb")); nb = nbformat.read(path, 4)
ns = {"__name__": "regression"}
for c in nb.cells:
    if c.cell_type == "code" and "lib" in c.metadata.get("tags", []): exec(compile(c.source, "<lib cell>", "exec"), ns)
RES = []
def check(tid, method, inp, expected, actual, ok):
    RES.append(dict(id=tid, method=method, input=str(inp)[:90], expected=str(expected)[:80], actual=str(actual)[:100], status="PASS" if ok else "FAIL"))
def item(qid):
    import pandas as pd
    df = ns["BK"] if qid in set(ns["BK"].qid) else ns["HK"]; return next(df[df.qid == qid].itertuples())

# ---- stub model -------------------------------------------------------------------------------------------------------
STUB = {"calls": 0, "handler": None}
real_llm = ns["llm"]
def stub_llm(prompt, system="", max_tokens=350):
    STUB["calls"] += 1; ns["M"]["calls"] += 1; return STUB["handler"](prompt, system) if STUB["handler"] else {}
ns["llm"] = stub_llm

# R1 scorer acceptance (T1)
sc = ns["score_item"]
check("R01", "scorer", "F1: 'minimum is 65%, not 75%'", "fail", sc(item("F1"), dict(answer="The minimum attendance is 65%, not 75%.", action="answer"))["correct"], not sc(item("F1"), dict(answer="The minimum attendance is 65%, not 75%.", action="answer"))["correct"])
r = sc(item("C1"), dict(answer="Per D02 the fee is Rs 1200 and per D03 it is Rs 1000.", action="answer"))["correct"]; check("R02", "scorer", "C1 reversed source amounts", "fail", r, not r)
r = sc(item("A4"), dict(answer="The curfew is 22:00 or 23:00.", action="clarify"))["correct"]; check("R03", "scorer", "A4 labelled clarify, no question", "fail", r, not r)
r = sc(item("A4"), dict(answer="Are you a first-year undergraduate?", action="clarify"))["correct"]; check("R04", "scorer", "A4 focused question", "pass", r, r)
r = sc(item("C1"), dict(answer="D02 says Rs 1000 per course; D03 says Rs 1200 per course. The policies disagree and neither overrides the other.", action="answer"))["correct"]; check("R05", "scorer", "C1 correct attribution and unresolved conflict", "pass", r, r)

r = sc(item("A4"), dict(answer="Please tell me whether you are a first-year undergraduate.", action="clarify")); check("R04b", "scorer", "A4 imperative request", "pass", r, r["correct"])

# R2 table tool boundaries (T2)
tt = ns["tool_table"]
o = tt("What is the tuition fee for MBA?"); check("R06", "tool_table", "MBA tuition", "150000 row T-FEE-MBA", [(c["chunk_id"], c["text"][-8:]) for c in o], any(c["chunk_id"] == "T-FEE-MBA" and "150000" in c["text"] for c in o))
o = tt("What is the tuition fee for B.Tech Civil?"); check("R07", "tool_table", "B.Tech Civil", "single not_found, no other rows", [c["status"] for c in o], [c["status"] for c in o] == ["not_found"])
o = tt("What are the hostel fees for MBA and PhD students?"); check("R08", "tool_table", "MBA + PhD", "MBA row and a not_found note", [(c["chunk_id"], c["status"]) for c in o], any(c["chunk_id"] == "T-FEE-MBA" for c in o) and any(c["status"] == "not_found" for c in o))
o = tt("What is the maximum duration of the M.Tech programme?"); check("R09", "tool_table", "max duration M.Tech", "only max_duration field (8)", [(c["field"], c["text"][-3:]) for c in o], [c["field"] for c in o] == ["max_duration_semesters"] and "= 8" in o[0]["text"])
o = tt("What is the fee for B.Tech?"); check("R10", "tool_table", "generic B.Tech", "ambiguous_programme marker", [c["status"] for c in o][:2], any(c["status"] == "ambiguous_programme" for c in o))
o = tt("How much is the MBA fee?"); check("R11", "tool_table", "no fee field named", "field_not_specified marker", [c["status"] for c in o][-1:], any(c["status"] == "field_not_specified" for c in o))

# R3 slot rules (T2)
sl = ns["slot_check"]
curfew_question = sl(item("A4").question)
check("R12", "slot_check", "A4 question", "Are you a first-year undergraduate?", curfew_question,
      curfew_question == "Are you a first-year undergraduate?")
check("R13", "slot_check", "H6 penalty", "asks violation/policy", sl("What is the penalty?")[:30], "violation" in sl("What is the penalty?"))
check("R14", "slot_check", "second-year curfew", "no question", repr(sl("What is the hostel curfew for a second-year student?")), sl("What is the hostel curfew for a second-year student?") == "")
check("R15", "slot_check", "PhD credits", "no question (programme named)", repr(sl("What is the total credit requirement for a PhD programme?")), sl("What is the total credit requirement for a PhD programme?") == "")

# R4 calculator (T3)
rc = ns["run_calculation"]; ev = [dict(chunk_id="X", text="Refund 50% of tuition. MBA tuition Rs 150000.")]
r = rc("150000*0.5", "refund?", ev); check("R16", "calculator", "150000*0.5 with sources", "ok 75000", (r["status"], r["value"]), r["status"] == "ok" and r["value"] == 75000)
for e in ("2**3", "1/0", "True+1", "1e999", "999*3"):
    r = rc(e, "q", ev); check("R17", "calculator", e, "rejected", r["status"], r["status"] == "rejected")

# R5 validation helpers and service failures (T0)
check("R18", "as_bool", "'false' / 'False' / 'true'", "False False True", (ns["as_bool"]("false"), ns["as_bool"]("False"), ns["as_bool"]("true")), (ns["as_bool"]("false"), ns["as_bool"]("False"), ns["as_bool"]("true")) == (False, False, True))
STUB["handler"] = lambda p, s: dict(qtype="factual", tools=None, subquestions=None, clarification=None)
pl = ns["plan_query"]("What is the passing mark?"); check("R19", "plan_query", "null tools / subquestions", "defaults, no exception", (pl["tools"], pl["subquestions"]), pl["subquestions"] == ["What is the passing mark?"] and pl["clarification"] == "")
# R6 llm(): service failure and cache provenance
code_src = [c.source for c in nb.cells if c.cell_type == "code" and "def llm(" in c.source][0]; ns2 = dict(ns); exec(compile(code_src, "<llm>", "exec"), ns2)
ns2["call_ollama"] = lambda s, p, m, tries=3: None; ns2["CACHE"].clear(); r = ns2["llm"]("x"); check("R20", "llm", "service returns nothing", "{} and error counted", (r, ns2["CSTAT"]["error"]), r == {} and ns2["CSTAT"]["error"] >= 1)
ns2["call_ollama"] = lambda s, p, m, tries=3: "not json at all"; r = ns2["llm"]("y"); check("R21", "llm", "malformed JSON reply", "malformed_json after one retry", (r.status, ns2["STATS"]["retries"]), r.status == "malformed_json" and ns2["STATS"]["parse_fail"] == 2 and ns2["STATS"]["retries"] == 1)
k1 = ns2["cache_key"]("s", "p", 100); ns2["SEED"] = 7; k2 = ns2["cache_key"]("s", "p", 100); check("R22", "cache_key", "seed 42 vs 7", "different keys", (k1[:8], k2[:8]), k1 != k2)

# R7 evidence merge and dependent hops (T2)
mk = lambda n, tag: [dict(chunk_id=f"{tag}{i}", field="") for i in range(n)]
m = ns["merge_round_robin"]([mk(8, "A"), mk(3, "B")], 10); check("R23", "merge_round_robin", "8 early + 3 later candidates, limit 10", "later hop present", [c["chunk_id"] for c in m], any(c["chunk_id"].startswith("B") for c in m) and len(m) == 10)
STUB["calls"] = 0
def h_unresolved(prompt, system):
    if system == ns["PLAN_SYS"]: return dict(qtype="multihop", tools=["sparse"], subquestions=["refund rule for withdrawal", "tuition of MBA"], clarification="")
    if '"sub_answer"' in prompt:
        subquestion = prompt.split("QUESTION:", 1)[1].splitlines()[0]
        if "Which rule or rate" in subquestion:
            return reader_fixture(prompt)
        return dict(sub_answer="", found=False, missing="tuition", needs_clarification=False, clarification="")
    return dict(answer="A confident but unsupported answer", cited_ids=[], action="answer")
STUB["handler"] = h_unresolved; ns["reset"]()
r = ns["agent_core"]("A hard question about refund and tuition for MBA", planner=True)
check("R24", "agent_core", "second hop never resolved", "abstain after the first hop succeeds",
      (r["action"], r["trace"]["stop_reason"], r["trace"].get("unresolved_hop")),
      r["action"] == "abstain" and r["trace"]["stop_reason"] == "dependency_unresolved"
      and r["trace"].get("unresolved_hop") == 2)
STUB["handler"] = lambda p, s: dict(sub_answer="", found=False, missing="more", needs_clarification=False, clarification="") if '"sub_answer"' in p else (dict(qtype="factual", tools=["sparse"], subquestions=["one"], clarification="") if s == ns["PLAN_SYS"] else {})
r = ns["agent_core"]("What is the capital of Australia?", max_cycles=99); check("R25", "agent_core", "max_cycles=99, nothing found", "at most 3 cycles, abstain", (r["trace"]["iterations"], r["action"]), r["trace"]["iterations"] <= 3 and r["action"] == "abstain")
STUB["handler"] = None; r = ns["agent_core"]("What is the passing mark?"); check("R26", "agent_core", "model returns nothing at all", "no exception, abstain", r["action"], r["action"] in ("abstain",))

# R8 verifier (T3)
def h_noclaims(prompt, system):
    if "Split the answer" in prompt: return {}
    if "CLAIMS:" in prompt: return dict(verdicts=[dict(claim_id=0, verdict="supported", evidence_id="NOT-AN-ID"), dict(claim_id=99, verdict="supported", evidence_id="D01-3.1")])
    return {}
STUB["handler"] = h_noclaims; ns["reset"]()
v = ns["verify"]("What is the passing mark?", dict(answer="The minimum passing mark is 40 out of 100 for every course at the institute.", action="answer", cited=["D01-3.1"], calc=None))
check("R27", "verify", "empty extraction, bad citation id, claim id 99", "not verified; fallback claims used", (v["status"], v["claims_source"], [x["verdict"] for x in v["verdicts"]]), v["status"] != "verified" and v["claims_source"].startswith("literal_units"))
v = ns["verify"]("q", dict(answer="Please tell me more?", action="clarify", cited=[], calc=None)); check("R28", "verify", "clarification action", "not_applicable", v["status"], v["status"] == "not_applicable")
gen_calls = []
def h_bad(prompt, system):
    if "Split the answer" in prompt: return dict(claims=["The passing mark is 50 out of 100."])
    if "CLAIMS:" in prompt: return dict(verdicts=[dict(claim_id=0, verdict="contradicted", evidence_id="D01-3.1")])
    gen_calls.append(1); return dict(answer="The passing mark is 50 out of 100.", cited_ids=["D01-3.1"], action="answer")
STUB["handler"] = h_bad; ns["reset"]()
ev0 = [ns["chunk"](ns["CHUNK_IDS"]["D01-3.1"])]; fin, log, st = ns["verify_and_correct"]("What is the passing mark?", dict(answer="The passing mark is 50 out of 100.", action="answer", cited=["D01-3.1"], calc=None), ev0)
check("R29", "verify_and_correct", "claims stay contradicted", "exactly 2 corrections then abstain", (len(gen_calls), fin["action"], st), len(gen_calls) == 2 and fin["action"] == "abstain" and st == "fallback")

# R9 ablation isolation and draft cost (T4)
called = {"sparse": 0}
orig_sparse = ns["sparse_search"]; ns["sparse_search"] = lambda q, k=5: called.__setitem__("sparse", called["sparse"] + 1) or []
def h_flow(prompt, system):
    if system == ns["PLAN_SYS"]: return dict(qtype="factual", tools=["dense"], subquestions=["passing mark"], clarification="")
    if '"sub_answer"' in prompt: return reader_fixture(prompt)
    if "Split the answer" in prompt: return dict(claims=["The minimum passing mark in a course is 40 out of 100."])
    if "CLAIMS:" in prompt: return dict(verdicts=[dict(claim_id=0, verdict="supported", evidence_id="D01-3.1")])
    return dict(answer="The minimum passing mark in a course is 40 out of 100.", cited_ids=["D01-3.1"], action="answer", calculation="")
STUB["handler"] = h_flow; out = ns["agentic"]("What is the passing mark?", tools=("dense", "table"))
check("R30", "agentic dense-only", "BM25 must not be called at any stage", "0 sparse calls", called["sparse"], called["sparse"] == 0)
check("R31", "agentic draft cost", "original evidence is sufficient for verification",
      "same retrieval cost and more model calls after verification",
      (out["tools_draft"], out["tools"], out["calls_draft"], out["llm_calls"]),
      out["tools_draft"] == out["tools"] and out["calls_draft"] < out["llm_calls"]
      and out["final_verdicts"][0]["assessment_stage"] == "original")
ns["sparse_search"] = orig_sparse; check("R32", "ACTIVE_USE restored", "after dense-only run", "('sparse','dense')", ns["ACTIVE_USE"], tuple(ns["ACTIVE_USE"]) == ("sparse", "dense"))

exec(compile(open(os.path.join(HERE, "extra_cases.py"), encoding="utf-8").read(), "extra_cases.py", "exec"))
import pandas as pd
df = pd.DataFrame(RES); df.to_csv(os.path.join(HERE, "regression_results.csv"), index=False); print(df[["id", "method", "input", "expected", "actual", "status"]].to_string(max_colwidth=60)); print("\nPASS", (df.status == "PASS").sum(), "FAIL", (df.status == "FAIL").sum())
sys.exit(0 if (df.status == "PASS").all() else 1)
