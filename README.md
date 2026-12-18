# Evidence-Grounded Agentic QA

Group 12 compares a direct LLM, hybrid retrieval-augmented generation (RAG), and an evidence-checking agent on the same set of questions. The fictional policy documents, fee schedule and programme credit table are in `data/`.

## Saved Prayogshala runs

| Purpose | Source revision | Saved run | Evidence |
|---|---|---|---|
| Submitted full benchmark | `7e0d35f` | `group12_full_20261218_222955` | Executed notebook, completed review and `outputs/run_group12_full_20261218_222955/` |
| Earlier full benchmark | `65b3059` | `group12_lab_rerun` | Earlier run archive |
| Earlier M1 follow-up, final answer abstained | `b25cdb2` | `group12_m1_demo_20261217_041318` | Earlier M1 trace in `evidence/agent_execution/` |
| Separate M1 follow-up, final answer verified | Exact-field experiment | `group12_m1_exact_field_20261218_220640` | [Isolated trace with source hashes](group12_m1_exact_field_20261218_220640_trace.json) |

The submitted full run used the frozen v4 question set, hash `b8ff2d74f4f4e778`. In that run, M1 used the withdrawal rule in D03 §2.1 and the MBA tuition field to verify ₹150,000 × 50% = ₹75,000 in two dependent cycles with zero corrections. The completed review records 0/20 for Direct LLM, 4/20 for RAG and 12/20 for Agentic Verified.

## Recorded lab environment

| Setting | Value in the benchmark manifest |
|---|---|
| Environment | Prayogshala `ml_env`, Python `3.10.19` |
| Framework | PyTorch `2.9.0+cu128`, Transformers `4.57.1` |
| Compute and backend | CPU, CUDA unavailable, Hugging Face (`hf`) |
| Generator | `Qwen/Qwen2.5-1.5B-Instruct` at `989aa7980e4cf806f80c7fef2b1adb7bc71aa306` |
| Encoder | `sentence-transformers/all-MiniLM-L6-v2` at `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` |
| Decoding | Temperature `0`, seed `42`, no replay cache |

The lab run used the built-in BM25 implementation and NumPy index. It loaded MiniLM through Transformers. Keep `rank-bm25`, `faiss-cpu` and `sentence-transformers` absent to select those same code paths. The model and encoder revisions are recorded in `outputs/run_group12_full_20261218_222955/run_manifest.json`.

## Virtual Lab setup

To reproduce the submitted benchmark, use a fresh Prayogshala checkout at `7e0d35f` with a copy of `requirements_lab.txt` in the project directory. The exact-field refund check runs through the standard agent entry point.

Activate the existing `ml_env` in Prayogshala. PyTorch and the common notebook packages come from that environment. Use the lab requirements for the recorded Transformers version. The separate `requirements.txt` contains the broader development dependencies.

Set up the environment from the project directory.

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
```

Save the resulting `NLP_Assignment1_PS1.ipynb` and the complete `outputs/run_<RUN_ID>/` directory together. The new run produces its own automatic comparison and review worksheet for the generated replies.

For a one-question M1 run in the same environment, choose a different fresh run ID and run `python -u run_m1_demo.py`. It writes `task3_m1_demo_trace.json` with source and dataset hashes and exits successfully when all five checks pass.

## Inspect results from the saved run

Use `NLP_Assignment1_PS1_Review_With_Evidence.ipynb` to read the executed cells, reviewed results and nine embedded lab screenshots. The `outputs/run_group12_full_20261218_222955/` folder contains the prompts, chunk provenance, benchmark and held-out inputs, traces, correction logs and metric tables. The completed `review_sheet_60_outputs_group12_full_20261218_222955_reviewed.csv` records all 60 decisions, including the fresh verdict for M1. `Task1_Gold_Reference_Addendum_A1-A4.csv` supplies source labels for the four clarification questions.

To check the automatic summaries, place the saved run folder under `outputs/` in a checkout with `tests/recompute_metrics.py` at revision `c5cfe21` and run the read-only checker from the project directory.

```bash
python -B tests/recompute_metrics.py group12_full_20261218_222955
```

The checker used during lab execution flagged `structured_refund` as an unknown assessment stage. The later check at `c5cfe21` recognised that stage and reported the following result from the saved records.

```text
recomputed 6 systems from 120 records: ALL METRICS AGREE
```

## Development checks

```text
python tests/run_regressions.py
python tests/dry_run_notebook.py
python tests/dry_run_notebook.py --service-outage
```

These tests use deterministic fixtures. The authored notebook cells live in `nb_src/`, and `python build_nb.py` creates an unexecuted notebook for inspection.

