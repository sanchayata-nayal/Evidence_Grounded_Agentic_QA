"""Assembles NLP_Assignment1_PS1.ipynb (unexecuted) from nb_src/*.py. Source of truth for the notebook: edit nb_src, then rebuild and execute with run_nb.py."""
import os, sys, importlib
import nbformat
from nbformat.v4 import new_notebook, new_markdown_cell, new_code_cell

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "nb_src"))
MODULES = ["s0_setup", "s1_task1", "s2_task2", "s3_task3", "s4_task4", "s5_task5"]

def build(out=None):
    cells = []
    for m in MODULES:
        mod = importlib.import_module(m)
        for kind, text in mod.CELLS:
            if kind == "md": cells.append(new_markdown_cell(text))
            else:
                c = new_code_cell(text.rstrip("\n")); c.metadata["tags"] = {"lib": ["lib"], "run": ["run"], "obs": ["observation"]}[kind]; cells.append(c)
    nb = new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}})
    out = out or os.path.join(HERE, "NLP_Assignment1_PS1.unexecuted.ipynb"); nbformat.write(nb, out); return out, len(cells)

if __name__ == "__main__":
    p, n = build(); print("built", p, n, "cells")
