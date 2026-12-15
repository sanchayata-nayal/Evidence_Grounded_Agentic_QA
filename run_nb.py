"""Builds and executes the notebook. The executed file is written under a temporary name and only renamed to the final name after every cell ran.
Usage: python run_nb.py            (fresh run, empty cache)
       NLP_REPLAY_CACHE=<file> python run_nb.py   (deliberate replay of a historical cache, marked in the run record)"""
import os, sys, tempfile, time, traceback
import nbformat
from nbclient import NotebookClient
import build_nb

HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)
FINAL = "NLP_Assignment1_PS1.ipynb"; TMP = f"NLP_Assignment1_PS1.running_{time.strftime('%Y%m%d-%H%M%S')}.ipynb"
os.environ.setdefault("NLP_RUN_ID", time.strftime("%Y%m%d-%H%M%S"))
with tempfile.TemporaryDirectory(prefix="group12-notebook-") as build_dir:
    src, _ = build_nb.build(os.path.join(build_dir, "source.ipynb"))
    nb = nbformat.read(src, as_version=4)
client = NotebookClient(nb, timeout=14400, kernel_name="python3", allow_errors=False, resources={"metadata": {"path": HERE}})
try:
    client.execute()
except Exception:
    nbformat.write(nb, TMP.replace(".ipynb", ".FAILED.ipynb")); traceback.print_exc(); print("FAILED: partial notebook saved as", TMP.replace(".ipynb", ".FAILED.ipynb"), "; the final notebook was not touched."); sys.exit(1)
nbformat.write(nb, TMP); os.replace(TMP, FINAL); print("done:", FINAL, "run id", os.environ["NLP_RUN_ID"])
