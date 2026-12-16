CELLS = []
def md(s): CELLS.append(("md", s))
def lib(s): CELLS.append(("lib", s))
def run(s): CELLS.append(("run", s))

md(r'''# Evidence-Grounded Agentic Question Answering

**Domain.** Academic rules, fees, hostel and library notices of a fictional institute, Northgate Institute of Technology (NIT).

**Objective.** Build a question answering pipeline that plans, picks evidence tools, checks each claim against the evidence, and asks or abstains when the question or the evidence does not allow an answer. We compare it with a direct LLM and with plain RAG on one frozen benchmark.

**How this notebook is organised.** Section 0 sets up and records the environment. Tasks 1 to 5 each follow the same pattern: aim, implementation, input data, actual output, explanation and justification, inference, limitations, improvement. A final section holds the conclusion, the AI-use disclosure and references.

**Architecture in one line.** Question, then planner (LLM plus rules), then tools (BM25, dense search, table lookup, calculator), then reader, then claim verifier with at most two corrections, then answer, clarification or abstention.

**What is data and what is observed.** The NIT documents are synthetic. We wrote them so that conflicts, ambiguous questions and injected instructions exist on purpose. Everything that appears under an "Output" box was produced by the code in this notebook during the run recorded in the run manifest below. Numbers from earlier laptop runs are only quoted where they are labelled as historical.''')

md(r'''## 0. Setup, controls and run record

**Model and backend.** One local open-weight model for every system, with two interchangeable backends. `ollama`: a model served by Ollama (default `gemma4:latest`). `hf`: a Hugging Face Transformers model run inside Python (default `Qwen/Qwen2.5-1.5B-Instruct`, greedy decoding, no server needed). `NLP_BACKEND=auto` (the default) uses Ollama only if it is running and has the requested model, otherwise `hf`. The model is chosen by name (`NLP_MODEL`) and recorded with its digest or revision; the code never substitutes another model silently. **Encoder.** `sentence-transformers/all-MiniLM-L6-v2` (through `sentence-transformers` if installed, otherwise the same weights with mean pooling in `transformers`) for dense retrieval, with a FAISS inner product index (a NumPy index if FAISS is not installed). **Sparse retrieval.** BM25 (`rank_bm25`, or the same Okapi formula implemented in this notebook if the package is missing).

**Controls.** All systems use the same model, temperature 0 and seed 42. Each configuration has fixed prompts, retrieval settings and token limits. A fresh run starts with an empty cache, and each configuration has its own cache scope. Resuming the same run ID reuses its completed calls. The run record counts resumed and replayed calls separately.

**Run folder.** All outputs of one run go to `outputs/run_<RUN_ID>/`. The notebook runner writes the executed notebook to a temporary name and only gives it the final name after every cell ran, so an interrupted run cannot leave a half-finished file under the final name.''')

lib(r'''import os, re, json, time, math, hashlib, platform, itertools, statistics, warnings, subprocess, sys, datetime
import numpy as np, pandas as pd, requests
warnings.filterwarnings("ignore")
pd.set_option("display.max_colwidth", 70); pd.set_option("display.width", 200)

RUN_ID = os.environ.get("NLP_RUN_ID") or time.strftime("%Y%m%d-%H%M%S")
DATA = "data"; OUT = f"outputs/run_{RUN_ID}"; os.makedirs(OUT, exist_ok=True)
OLLAMA = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
HF_DEFAULT, OLLAMA_DEFAULT = "Qwen/Qwen2.5-1.5B-Instruct", "gemma4:latest"
def _ollama_has(model):
    try: return any(model in (m.get("name"), m.get("model")) for m in requests.get(f"{OLLAMA}/api/tags", timeout=3).json().get("models", []))
    except Exception: return False
BACKEND = os.environ.get("NLP_BACKEND", "auto").lower()
if BACKEND == "auto": BACKEND = "ollama" if _ollama_has(os.environ.get("NLP_MODEL") or OLLAMA_DEFAULT) else "hf"
assert BACKEND in ("ollama", "hf"), "NLP_BACKEND must be auto, ollama or hf"
MODEL = os.environ.get("NLP_MODEL") or (OLLAMA_DEFAULT if BACKEND == "ollama" else HF_DEFAULT)
ENCODER = "sentence-transformers/all-MiniLM-L6-v2"
SEED, TEMPERATURE = 42, 0
REPLAY_CACHE = os.environ.get("NLP_REPLAY_CACHE")      # path of a historical cache, only for deliberate replays
MANIFEST = dict(run_id=RUN_ID, started=datetime.datetime.now().isoformat(timespec="seconds"), backend=BACKEND, model=MODEL, encoder=ENCODER, seed=SEED,
                temperature=TEMPERATURE, replay_cache=REPLAY_CACHE, notes=[])

NEEDED = [f"{DATA}/corpus/D{i:02d}.md" for i in range(1, 11)] + [f"{DATA}/fee_schedule.csv", f"{DATA}/programme_credits.csv"]
def require_inputs():
    missing = [p for p in NEEDED if not os.path.exists(p)]
    if missing: raise FileNotFoundError(f"Missing input files: {missing}. Run the notebook from the submission folder (the one that contains data/).")

HF = {}
def hf_load():
    """Load the Hugging Face model once (downloaded on first use; needs internet or a local copy in the Hugging Face cache)."""
    if HF: return HF
    import torch, transformers
    dev = "cuda" if torch.cuda.is_available() else "cpu"; tok = transformers.AutoTokenizer.from_pretrained(MODEL)
    try: mod = transformers.AutoModelForCausalLM.from_pretrained(MODEL, dtype=torch.float16 if dev == "cuda" else torch.float32)
    except TypeError: mod = transformers.AutoModelForCausalLM.from_pretrained(MODEL, torch_dtype=torch.float16 if dev == "cuda" else torch.float32)
    mod.to(dev).eval(); HF.update(tok=tok, mod=mod, dev=dev); return HF

def model_info():
    if BACKEND == "hf":
        try: h = hf_load()
        except Exception as e: raise RuntimeError(f"Cannot load Hugging Face model {MODEL} ({type(e).__name__}: {str(e)[:150]}). Check internet access to huggingface.co or put the model in the local Hugging Face cache, or set NLP_MODEL to a smaller model (for example Qwen/Qwen2.5-0.5B-Instruct).")
        return dict(digest=str(getattr(h["mod"].config, "_commit_hash", None) or "not available"), size=sum(p.numel() for p in h["mod"].parameters()), device=h["dev"])
    try: tags = requests.get(f"{OLLAMA}/api/tags", timeout=10).json().get("models", [])
    except Exception as e:
        raise RuntimeError(f"Cannot reach Ollama at {OLLAMA} ({e}). Start the service (ollama serve) and run: ollama pull {MODEL}")
    hit = [m for m in tags if MODEL in (m.get("name"), m.get("model"))]
    if not hit: raise RuntimeError(f"Model {MODEL} is not installed. Installed: {[m.get('name') for m in tags]}. Run: ollama pull {MODEL}, or set NLP_MODEL to an installed model.")
    return hit[0]
''')

lib(r'''# --- helpers that make model/service output safe to use -----------------------------------------------------
def as_bool(x):
    if isinstance(x, str): return x.strip().lower() in ("true", "yes", "1")
    return bool(x) if isinstance(x, (bool, int)) else False
def as_str(x): return x if isinstance(x, str) else ("" if x is None else str(x))
def as_list(x, typ=str): return [v for v in x if isinstance(v, typ)] if isinstance(x, list) else []
class ModelFailure(dict):
    """An unsuccessful request with an empty payload and an out-of-band failure status."""

    def __init__(self, status):
        super().__init__()
        self.status = status

def parse_json(txt):
    fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", txt.strip(), re.I | re.S)
    return json.loads(fenced[1] if fenced else txt)

CACHE, CSTAT, DIAG, STATS = {}, dict(hit=0, miss=0, error=0, replay=0, resumed=0), [], dict(parse_fail=0, schema_fail=0, retries=0)

def model_status(payload, contract, valid):
    if isinstance(payload, ModelFailure):
        return payload.status
    if not isinstance(payload, dict) or not valid(payload):
        STATS["schema_fail"] += 1
        DIAG.append(f"{STAGE['name']}: invalid {contract} response contract")
        return "schema_error"
    return "ok"

REPLAY_KEYS, RESUME_KEYS = set(), set()
CACHE_F = f"{OUT}/llm_cache.json"
M = {}
CALL_LOG, STAGE = [], {"name": "agent"}
def reset(scope="diagnostic"):
    M.update(started=time.perf_counter(), calls=0, hit=0, resumed=0, replay=0, scope=scope)
    CALL_LOG.clear()

def lat():
    return time.perf_counter() - M["started"]

def response_cost():
    return dict(latency=lat(), tools=len(CALL_LOG), llm_calls=M["calls"], tool_log=list(CALL_LOG),
                cache_hits=M["hit"], cache_resumed=M["resumed"], cache_replayed=M["replay"])

def call_tool(name, function, *args):
    CALL_LOG.append((STAGE["name"], name))
    return function(*args)

reset()

def init_llm():
    """Validate model + inputs, record digest, load a historical cache only if replay was requested."""
    require_inputs(); info = model_info(); MANIFEST["model_digest"] = info.get("digest"); MANIFEST["model_size"] = info.get("size"); MANIFEST["llm_device"] = info.get("device", "ollama server")
    MANIFEST.update(latency_metric="end-to-end elapsed seconds", cache_policy="separate cache keys per system and configuration; reuse within a scope")
    if REPLAY_CACHE:
        CACHE.update(json.load(open(REPLAY_CACHE))); REPLAY_KEYS.update(CACHE); MANIFEST["notes"].append(f"REPLAY of historical cache {REPLAY_CACHE} ({len(CACHE)} entries); elapsed time includes cache response time")
    elif os.path.exists(CACHE_F):
        CACHE.update(json.load(open(CACHE_F))); RESUME_KEYS.update(CACHE); MANIFEST["notes"].append(f"RESUMED run {RUN_ID}: {len(CACHE)} calls finished by an earlier attempt of the same run id (same model and seed); their latencies were measured in that attempt")
    return info

def cache_key(system, prompt, max_tokens, legacy=False):
    fields = [MODEL, MANIFEST.get("model_digest"), SEED, TEMPERATURE, max_tokens, system, prompt]
    if BACKEND == "hf":
        fields.append("hf")
    if not legacy:
        fields.extend(("scoped-v1", M["scope"]))
    return hashlib.sha256(json.dumps(fields).encode()).hexdigest()

def call_hf(system, prompt, max_tokens, tries=2):
    """Greedy generation with the Hugging Face model. The system prompt is extended so that the model answers with one JSON object."""
    for t in range(tries):
        try:
            import torch
            h = hf_load(); tok, mod, dev = h["tok"], h["mod"], h["dev"]
            msgs = [{"role": "system", "content": (system + " " if system else "") + "Reply with ONE valid JSON object and nothing else."}, {"role": "user", "content": prompt}]
            text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True); enc = tok(text, return_tensors="pt").to(dev)
            with torch.no_grad(): out = mod.generate(**enc, max_new_tokens=max_tokens, do_sample=False, temperature=None, top_p=None, top_k=None, pad_token_id=tok.eos_token_id)
            return tok.decode(out[0][enc["input_ids"].shape[1]:], skip_special_tokens=True)
        except Exception as e: DIAG.append(f"hf generation failed ({type(e).__name__}): {str(e)[:100]}"); time.sleep(2)
    return None

def call_ollama(system, prompt, max_tokens, tries=3):
    body = {"model": MODEL, "system": system, "prompt": prompt, "stream": False, "think": False, "format": "json",
            "options": {"temperature": TEMPERATURE, "seed": SEED, "num_predict": max_tokens}}
    for t in range(tries):
        try:
            r = requests.post(f"{OLLAMA}/api/generate", json=body, timeout=900)
            r.raise_for_status()
            j = r.json()
            if isinstance(j, dict) and isinstance(j.get("response"), str): return j["response"]
            DIAG.append(f"bad response shape (HTTP {r.status_code}): {str(j)[:120]}")
        except Exception as e: DIAG.append(f"call failed ({type(e).__name__}): {str(e)[:100]}")
        time.sleep(2 * (t + 1))
    return None

def llm(prompt, system="", max_tokens=350):
    """Decode the wire reply and preserve the terminal failure category."""
    for attempt in range(2):
        p = prompt if attempt == 0 else prompt + "\nReturn ONLY valid JSON."
        key = cache_key(system, p, max_tokens)
        if key not in CACHE and REPLAY_CACHE:
            previous_key = cache_key(system, p, max_tokens, legacy=True)
            if previous_key in REPLAY_KEYS:
                key = previous_key
        M["calls"] += 1
        if key in CACHE:
            kind = "replay" if key in REPLAY_KEYS else ("resumed" if key in RESUME_KEYS else "hit")
            CSTAT[kind] += 1
            M[kind] += 1
        else:
            CSTAT["miss"] += 1
            t = time.perf_counter(); txt = (call_hf if BACKEND == "hf" else call_ollama)(system, p, max_tokens)
            if txt is None:
                CSTAT["error"] += 1
                return ModelFailure("service_error")
            CACHE[key] = {"text": txt, "latency": time.perf_counter() - t, "run_id": RUN_ID, "backend": BACKEND, "model": MODEL, "seed": SEED,
                          "scope": M["scope"], "request_preview": (system[:60] + " | " + p[:200])}
            temp_cache = CACHE_F + ".tmp"
            with open(temp_cache, "w", encoding="utf-8") as handle:
                json.dump(CACHE, handle)
            os.replace(temp_cache, CACHE_F)
        try:
            payload = parse_json(CACHE[key]["text"])
        except (ValueError, TypeError, AttributeError):
            STATS["parse_fail"] += 1
            DIAG.append(f"{STAGE['name']}: malformed model JSON")
            if attempt == 0:
                STATS["retries"] += 1
            continue
        status = model_status(payload, "JSON object", lambda obj: True)
        return payload if status == "ok" else ModelFailure(status)
    return ModelFailure("malformed_json")
''')

run(r'''import importlib.metadata as _md
from IPython.display import display, Image, HTML, Markdown
display(HTML("<style>@page{size:A4;margin:10mm} pre{white-space:pre-wrap!important;word-break:break-word!important;font-size:9px!important} "
             "table{font-size:9px!important;table-layout:auto!important} td,th{white-space:normal!important;word-break:break-word!important;max-width:240px!important;padding:2px 4px!important}</style>"))
INFO = init_llm()
def _v(name):
    try: return _md.version(name)
    except Exception: return "not installed (fallback used)"
import torch
MANIFEST.update(python=platform.python_version(), platform=platform.platform(), torch=torch.__version__, sentence_transformers=_v("sentence-transformers"),
                faiss=_v("faiss-cpu"), rank_bm25=_v("rank-bm25"), transformers=_v("transformers"), torch_cuda_visible=torch.cuda.is_available(),
                nvidia_smi=subprocess.run("nvidia-smi -L", shell=True, capture_output=True, text=True).stdout.strip() or "not available")
print(f"Run ID      : {RUN_ID}\nBackend     : {BACKEND}  (llm device: {MANIFEST['llm_device']})\nModel       : {MODEL}  digest/revision={str(MANIFEST['model_digest'])[:16]}...  (selected by name, never substituted)")
print(f"Encoder     : {ENCODER}\nControls    : temperature={TEMPERATURE} (greedy), seed={SEED}, max new tokens 200-400 per call, JSON reply, 1 retry on malformed JSON, bounded tries on service errors")
print(f"Python      : {MANIFEST['python']}  torch {MANIFEST['torch']}  transformers {MANIFEST['transformers']}  sentence-transformers {MANIFEST['sentence_transformers']}  faiss {MANIFEST['faiss']}  rank_bm25 {MANIFEST['rank_bm25']}")
print(f"Compute     : {MANIFEST['nvidia_smi']}  | torch sees CUDA: {MANIFEST['torch_cuda_visible']} (the encoder runs on CPU)")
print(f"Cache mode  : {'REPLAY of ' + REPLAY_CACHE if REPLAY_CACHE else ('RESUMED, ' + str(len(CACHE)) + ' calls already done by an earlier attempt of this run id' if CACHE else 'fresh run, empty cache')}  |  output folder: {OUT}")''')

md(r'''### Evidence of execution in the designated Remote Lab

This section is for the full-screen Remote Lab screenshots of Setup and Tasks 1 to 5. The cell below embeds every image found in `evidence/remote_lab/` so the screenshots appear in this notebook and in its PDF export. If the folder is empty the cell says so plainly and the run does not count as Remote Lab evidence.''')
run(r'''import glob
shots = sorted(glob.glob("evidence/remote_lab/*.png") + glob.glob("evidence/remote_lab/*.jpg"))
MANIFEST["remote_lab_screenshots"] = shots
print(len(shots), "screenshot(s) embedded below:" if shots else "screenshot(s) found. No Remote Lab evidence is attached to this run.")
for s in shots:
    print(s); display(Image(filename=s, width=1000))''')
