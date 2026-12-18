"""Run and save one live M1 trace using the coursework agent definitions."""

import datetime
import hashlib
import json
import os
from pathlib import Path
import tempfile

import nbformat

import build_nb

root = Path(__file__).resolve().parent
os.chdir(root)
os.environ.setdefault("NLP_RUN_ID", datetime.datetime.now().strftime("m1_demo_%Y%m%d_%H%M%S"))
if os.environ.get("NLP_REPLAY_CACHE"):
    raise SystemExit("Unset NLP_REPLAY_CACHE for the live demonstration.")
run_dir = root / "outputs" / f"run_{os.environ['NLP_RUN_ID']}"
if run_dir.exists():
    raise SystemExit(f"Run folder already exists. Choose a fresh NLP_RUN_ID: {run_dir}")

with tempfile.TemporaryDirectory() as directory:
    notebook, _ = build_nb.build(str(Path(directory) / "definitions.ipynb"))
    cells = nbformat.read(notebook, as_version=4).cells
scope = {"__name__": "m1_demo"}
for cell in cells:
    if cell.cell_type == "code" and "lib" in cell.metadata.get("tags", []):
        exec(compile(cell.source, "<coursework definitions>", "exec"), scope)

scope["init_llm"]()
question = scope["BK"].set_index("qid").loc["M1", "question"]
result = scope["agentic"](question)
scope["show_trace"](question, result)
for entry in result["log"]:
    print("Verification", entry["attempt"], entry["status"], entry.get("note", ""))
trace = result["trace"]
cycles = trace["cycles"]
calc = result.get("calc") or {}
policy = "D03-2.1"
tuition = "T-FEE-MBA|tuition_per_semester_inr"
first = next((c for c in cycles if c["hop"] == 1 and c["found"]), None)
second = next((c for c in cycles if c["hop"] == 2 and c["found"]), None)
checks = {
    "dependent_plan": trace["stop_reason"] == "plan_complete" and first is not None and second is not None
    and first["cycle"] < second["cycle"] and second["depends_on"] == 1,
    "policy_and_tuition": first is not None and second is not None
    and policy in first["finding_evidence_ids"] and tuition in second["finding_evidence_ids"]
    and second["finding_origin"] == "structured_table"
    and first["finding"] in second["retrieval_query"],
    "calculator": calc.get("status") == "ok" and calc.get("value") == 75000
    and calc.get("withdrawal_refund", {}).get("rate_percent") == 50,
    "verified_answer": result["action"] == "answer"
    and result["status"] in ("verified", "corrected_in_1", "corrected_in_2")
    and {policy, tuition} <= set(result["cited"])
    and scope["stated_final_amounts"](result["answer"], "refund") == {75000},
    "bounded": trace["iterations"] <= 3 and result["n_corrections"] <= 2,
}
selected = next((entry for entry in result["log"] if entry.get("selected")), {})
verification_method = selected.get("claims_source", "none")
print("Refund verification:", verification_method)
output = run_dir / "task3_m1_demo_trace.json"
with output.open("x", encoding="utf-8") as file:
    json.dump(
        {"run": scope["MANIFEST"], "verification_method": verification_method, "source_sha256": {
            source.name: hashlib.sha256(source.read_bytes()).hexdigest()
            for source in sorted((root / "nb_src").glob("s[0-5]_*.py"))
        }, "dataset_sha256": {
            source.relative_to(root).as_posix(): hashlib.sha256(source.read_bytes()).hexdigest()
            for source in sorted((root / "data").rglob("*")) if source.is_file()
        }, "question": question, "result": result, "checks": checks},
        file, indent=2, ensure_ascii=False, default=str,
    )
print("Checks:", checks)
print("Saved trace:", output)
raise SystemExit(0 if all(checks.values()) else 1)
