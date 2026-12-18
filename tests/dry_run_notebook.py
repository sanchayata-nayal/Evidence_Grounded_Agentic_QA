"""Execute every notebook cell and check the resulting tables with offline fixtures."""
import os, sys, re, shutil, subprocess
import nbformat
from offline_fixture import prepare_workspace, reader_fixture

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, ROOT)
service_outage = "--service-outage" in sys.argv
run_id = "dryrun-outage" if service_outage else "dryrun"
workspace = prepare_workspace(ROOT, run_id)
import build_nb
path, _ = build_nb.build(str(workspace / "dry_nb.ipynb")); nb = nbformat.read(path, 4); ns = {"__name__": "dry"}
def first_ids(prompt): return re.findall(r'<evidence id="([^"]+)"', prompt)
def fake(prompt, system="", max_tokens=350):
    ns["M"]["calls"] += 1
    if system == ns.get("PLAN_SYS"):
        q = prompt.split("QUERY:")[1].strip(); return dict(qtype="factual", tools=["sparse", "dense"], subquestions=[q], clarification="")
    if '"sub_answer"' in prompt: return reader_fixture(prompt)
    if "REQUESTED PARTS:" in prompt: return dict(coverage=[])
    if "atomic factual claims" in prompt:
        a = prompt.split("ANSWER:")[1].split("Split the answer")[0].strip(); return dict(claims=[x for x in re.split(r"(?<=[.!?])\s+", re.sub(r"\[Calculated:[^\]]*\]", "", a)) if len(x.split()) >= 3][:12])
    if "CLAIMS:" in prompt:
        ids = first_ids(prompt)
        claim_ids = map(int, re.findall(r"^(\d+)\. ", prompt.split("CLAIMS:", 1)[1], re.M))
        return dict(verdicts=[dict(claim_id=i, verdict="supported", evidence_id=(ids[0] if ids else ""),
                                   answers_amount=True) for i in claim_ids])
    ids = first_ids(prompt)
    if (ns.get("FMT_CALC") and ns["FMT_CALC"] in prompt
            and {"D03-2.1", "T-FEE-MBA|tuition_per_semester_inr"} <= set(ids)):
        m1 = ns["BK"].loc[ns["BK"].qid == "M1", "question"].iloc[0]
        if f"\nQUESTION: {m1}\n" in prompt:
            return dict(answer="75000", action="answer", calculation="150000 * 0.5", cited_ids=["D03-2.1"])
    if ids:
        txt = re.search(r">([^<]+)</evidence>", prompt).group(1); return dict(answer=txt, cited_ids=ids[:1], action="answer", calculation="")
    return dict(answer="I do not know.", action="abstain", confidence=0.1)
for i, c in enumerate(nb.cells):
    if c.cell_type != "code": continue
    src = c.source
    if "init_llm()" in src and "INFO = init_llm()" in src: src = src.replace("INFO = init_llm()", "INFO = dict(digest='dry', size=0); MANIFEST.update(model_digest='dry', llm_device='fake'); require_inputs()")
    try: exec(compile(src, f"<cell {i}>", "exec"), ns)
    except Exception as e:
        print(f"DRY RUN FAILED in cell {i}: {type(e).__name__}: {e}\n--- cell starts with: {src[:120]!r}"); raise
    if "def call_ollama" in src:
        if service_outage:
            ns["call_ollama"] = lambda system, prompt, max_tokens: None
        else:
            ns["llm"] = fake
(workspace / "tests").mkdir()
checker = workspace / "tests" / "recompute_metrics.py"
shutil.copy2(os.path.join(HERE, "recompute_metrics.py"), checker)
if not service_outage:
    refund_verdicts = ns["AG"]["M1"]["final_verdicts"]
    assert {v["assessment_stage"] for v in refund_verdicts} == {"structured_refund"}
subprocess.run([sys.executable, str(checker), run_id], check=True)
if service_outage:
    direct = ns["P"][ns["P"].system == "Direct LLM"]
    assert len(direct) == 20 and (direct.execution_status == "service_error").all()
    assert not direct[["correct", "action_match"]].any().any()
    assert set(ns["VT"].verdict) <= {"not_established"}
    for label in ("S7", "S8"):
        response = ns["SR"][label]["agent"]
        assert response["execution_status"] == "service_error" and not response["ok"]
    print("OUTAGE CHECK OK: 20 Direct failures and two stress-test failures retained with zero credit")
print("DRY RUN OK: all", sum(1 for c in nb.cells if c.cell_type == "code"), "code cells executed with offline fixtures")
