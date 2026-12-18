# Evidence-Grounded Agentic QA

Group 12 compares a direct LLM, hybrid retrieval-augmented generation (RAG), and an evidence-checking agent on the same set of questions. The fictional policy documents, fee schedule and programme credit table are in `data/`.

## Saved Prayogshala runs

| Purpose | Source revision | Saved run | Evidence |
|---|---|---|---|
| Official benchmark and all reported comparison scores | `65b3059` | `group12_lab_rerun` | Executed notebook and `outputs/run_group12_lab_rerun/` in the saved run archive |
| M1 follow-up, final answer abstained | `b25cdb2` | `group12_m1_demo_20261217_041318` | `evidence/agent_execution/task3_m1_demo_trace.json` in the submission evidence |
| M1 follow-up, final answer verified | Exact-field verification | `group12_m1_exact_field_20261218_220640` | [Live trace with source hashes](group12_m1_exact_field_20261218_220640_trace.json) |

The benchmark used the frozen v4 question set, hash `b8ff2d74f4f4e778`. In the successful M1 follow-up, the second hop used the first hop's finding and read the exact MBA tuition field. The verifier checked ₹150,000 × 50% and accepted ₹75,000 in two cycles with zero corrections. The reported benchmark scores come from `group12_lab_rerun`. The M1 follow-up is a separate trace.

## Recorded lab environment

| Setting | Value in the benchmark manifest |
|---|---|
| Environment | Prayogshala `ml_env`, Python `3.10.19` |
| Framework | PyTorch `2.9.0+cu128`, Transformers `4.57.1` |
| Compute and backend | CPU, CUDA unavailable, Hugging Face (`hf`) |
| Generator | `Qwen/Qwen2.5-1.5B-Instruct` at `989aa7980e4cf806f80c7fef2b1adb7bc71aa306` |
| Encoder | `sentence-transformers/all-MiniLM-L6-v2` at `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` |
| Decoding | Temperature `0`, seed `42`, no replay cache |

The lab run used the built-in BM25 implementation and NumPy index. It loaded MiniLM through Transformers. Keep `rank-bm25`, `faiss-cpu` and `sentence-transformers` absent to select those same code paths. The model and encoder revisions are recorded in `outputs/run_group12_lab_rerun/run_manifest.json`.

## Virtual Lab setup

Use a fresh checkout on Prayogshala for a new full run. The exact-field refund check runs through the standard agent entry point. To reproduce the archived benchmark, use revision `65b3059` in its own checkout with a copy of `requirements_lab.txt`.

Activate the existing `ml_env` in Prayogshala. PyTorch and the common notebook packages come from that environment. Use the lab requirements for the recorded Transformers version. The separate `requirements.txt` contains the broader development dependencies.

From the project directory, with the handover's `requirements_lab.txt` available:

```bash
conda activate ml_env
GROUP12_LAB_LIBS="$HOME/workspace/group12-lab-pylibs"
python -m pip install --target "$GROUP12_LAB_LIBS" -r requirements_lab.txt
export PYTHONPATH="$GROUP12_LAB_LIBS${PYTHONPATH:+:$PYTHONPATH}"
export HF_HOME="$HOME/workspace/hf_cache"
python -m ipykernel install --prefix "$HOME/workspace/group12-jupyter" --name python3
export JUPYTER_PATH="$HOME/workspace/group12-jupyter/share/jupyter${JUPYTER_PATH:+:$JUPYTER_PATH}"
```

Use the cached model and encoder snapshots at the revisions above. If the lab downloads weights by model name, check the recorded revisions before comparing a new run with the benchmark. The lab image supplies the other imports, including NumPy, pandas, Matplotlib, requests, IPython, ipykernel, nbformat and nbclient. The requirements file pins the recorded Transformers version and relies on the lab image for these remaining packages.

Run all tasks from the project directory in the new checkout. A fresh run ID gives the execution its own output folder.

```bash
export NLP_BACKEND=hf
export NLP_MODEL=Qwen/Qwen2.5-1.5B-Instruct
export NLP_RUN_ID="group12_full_$(date +%Y%m%d_%H%M%S)"
unset NLP_REPLAY_CACHE
python -u run_nb.py
python tests/recompute_metrics.py "$NLP_RUN_ID"
```

Save the resulting `NLP_Assignment1_PS1.ipynb` and the complete `outputs/run_<RUN_ID>/` directory together. The new run produces its own automatic comparison and review worksheet for the generated replies.

For a one-question M1 run in the same environment, choose a different fresh run ID and run `python -u run_m1_demo.py`. It writes `task3_m1_demo_trace.json` with source and dataset hashes and exits successfully when all five checks pass.

## Inspect results from the saved run

Use the submitted `NLP_Assignment1_PS1_Review_With_Evidence.ipynb` to read the executed cells, reviewed results and lab screenshots. The accompanying raw run folder contains the prompts, chunk provenance, benchmark and held-out inputs, traces, correction logs, and metric tables. The completed `review_sheet_60_outputs_group12_reviewed.csv` contains the final human decisions. `Task1_Gold_Reference_Addendum_A1-A4.csv` supplies source labels for the four clarification questions while preserving the original benchmark file.

With `outputs/run_group12_lab_rerun/` in the project directory, `python tests/recompute_metrics.py group12_lab_rerun` checks the automatic summaries against the saved per-item records without calling a model.

## Development checks

```text
python tests/run_regressions.py
python tests/dry_run_notebook.py
python tests/dry_run_notebook.py --service-outage
```

These tests use deterministic fixtures. The authored notebook cells live in `nb_src/`, and `python build_nb.py` creates an unexecuted notebook for inspection.

