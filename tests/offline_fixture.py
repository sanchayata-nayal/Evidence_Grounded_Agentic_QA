"""Local fixtures for notebook control flow. None of their outputs are run evidence."""

import atexit
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path
from types import ModuleType
from unittest.mock import patch

import numpy as np
import requests


class FixtureEncoder:
    """Deterministic bag-of-words vectors, sufficient to exercise retrieval and routing."""

    def __init__(self, name):
        pass

    def encode(self, texts, normalize_embeddings=True):
        result = np.zeros((len(texts), 512), dtype=np.float32)
        for i, text in enumerate(texts):
            for token in re.findall(r"[a-z0-9]+", text.lower()):
                digest = hashlib.blake2b(token.encode(), digest_size=4).digest()
                result[i, int.from_bytes(digest, "big") % result.shape[1]] += 1
        if normalize_embeddings:
            result /= np.maximum(np.linalg.norm(result, axis=1, keepdims=True), 1e-8)
        return result


def prepare_workspace(root, run_id):
    temporary = tempfile.TemporaryDirectory(prefix="group12-fixture-")
    workspace = Path(temporary.name).resolve()
    previous = Path.cwd()

    def cleanup():
        os.chdir(previous)
        temporary.cleanup()

    atexit.register(cleanup)
    shutil.copytree(Path(root) / "data", workspace / "data")
    os.chdir(workspace)
    os.environ.update(NLP_RUN_ID=run_id, NLP_BACKEND="ollama", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    os.environ.pop("NLP_REPLAY_CACHE", None)
    mod = ModuleType("sentence_transformers")
    mod.SentenceTransformer = FixtureEncoder
    patch.dict(sys.modules, {"sentence_transformers": mod, "rank_bm25": None, "faiss": None}).start()
    patch.object(requests.sessions.Session, "request", side_effect=requests.ConnectionError("Offline test fixture")).start()
    return workspace


def reader_fixture(prompt, prefix=""):
    blocks = dict(re.findall(r'<evidence id="([^"]+)"[^>]*>(.*?)</evidence>', prompt, re.S))
    required = re.search(r"^Required lookup IDs: (\[.*\])$", prompt, re.M)
    policy = re.search(r"^Applicable policy excerpts: (\{.*\})$", prompt, re.M)
    if policy:
        for key, quote in json.loads(policy[1]).items():
            if key in blocks:
                return dict(sub_answer=quote, found=True, evidence_ids=[key])
    elif required:
        fields = json.loads(required[1])
        lookup_values = []
        for field in fields:
            match = re.search(r"=\s*(\d+)\s*$", blocks.get(field, ""))
            if match:
                lookup_values.append(dict(evidence_id=field, value=int(match[1])))
        if fields and len(lookup_values) == len(fields):
            finding = " ".join(blocks[field] for field in fields)
            return dict(sub_answer=f"{prefix} {finding}".strip(), found=True, evidence_ids=fields,
                        lookup_values=lookup_values, missing="", needs_clarification=False, clarification="")
    else:
        for evidence_id, content in blocks.items():
            if not evidence_id.startswith("T-LOOKUP-") and content.strip():
                return dict(sub_answer=f"{prefix} {content}".strip(), found=True, evidence_ids=[evidence_id],
                            missing="", needs_clarification=False, clarification="")
    return dict(sub_answer="", found=False, evidence_ids=[], missing="fixture evidence missing",
                needs_clarification=False, clarification="")
