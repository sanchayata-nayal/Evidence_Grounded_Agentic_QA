# Evidence-Grounded Agentic QA

A Python notebook project comparing direct LLM, hybrid RAG, and agentic QA with evidence verification, bounded correction, and reproducible tests.

The corpus in `data/` describes a fictional institute. Hybrid retrieval combines BM25 and MiniLM embeddings. The agent can query structured fee and credit tables, plan dependent steps, verify claims against evidence, and retry within a fixed limit.

## Run the notebook

Install PyTorch for your platform, then install the Python dependencies:

```text
python -m pip install -r requirements.txt
python run_nb.py
```

The default backend uses a matching local Ollama model if available and otherwise uses Hugging Face Transformers. Set `NLP_BACKEND` and `NLP_MODEL` to select a backend and model. The model and encoder weights must be available locally or downloaded on first use. The notebook and run records are generated in the working directory.

## Run offline checks

```text
python tests/run_regressions.py
python tests/dry_run_notebook.py
python tests/dry_run_notebook.py --service-outage
```

These tests use deterministic fixtures to check the code and evaluation workflow. The authored notebook cells live in `nb_src/`. `python build_nb.py` creates an unexecuted notebook for inspection.

The automatic rubric checks the same 20 questions across systems. The run records distinguish a supported abstention from service errors, malformed JSON and invalid response fields. The review sheet includes the automatic verdict, reasons and execution status so reviewers can verify each answer against its evidence.

