CELLS = []
def md(s): CELLS.append(("md", s))
def lib(s): CELLS.append(("lib", s))
def run(s): CELLS.append(("run", s))
def obs(s): CELLS.append(("obs", s))

md(r'''# Task 3: Agentic planning, tool selection and bounded multi-step reasoning

**Aim.** A decision layer that classifies the query, picks tools (sparse search, dense search, a structured table lookup, and a calculator), splits multi-hop questions into dependent sub-questions, loops at most three times, and asks or abstains instead of guessing. Every decision is written to a trace.

**Control flow.**
```
PLAN       planner (LLM) -> qtype, tools, <=3 sub-questions, optional clarification
           ask early only when a known policy distinguishes between the possible user inputs
           reject generic or redundant proposals and continue with the original request
           dependency rules set required subgoals for a rule plus a table amount, a penalty plus its effect on a benefit,
           or a medical attendance decision that needs dated condonation rules, documentation and exam eligibility
hops = [required hop 1, required hop 2 (depends on hop 1), ...]          at most 3 cycles in total (2 if "unanswerable")
for cycle in 1..3:
    hop i = first hop that is not resolved yet                          a hop starts only when the hop it depends on is resolved
    query = sub-question + the finding of hop i-1 (+ what is still missing after a failed attempt)
    RETRIEVE run the hop's tools; after a failed attempt also try the retriever not used yet
    MERGE    this hop's results are interleaved by rank
    READ     verify the reader's passage or exact table entries against evidence retrieved for this hop
    if unresolved and current evidence supports a specific missing user input -> CLARIFY, no answer is generated
    if found: i = i + 1;  stop when every required hop is resolved   (stop reason plan_complete)
if a required hop is unresolved after the cycle cap -> ABSTAIN (dependency_unresolved), no answer is generated
SYNTHESISE keep accepted source records first, fill remaining space by rank, and draft with the checked calculator
```
**Why this is more than a longer RAG prompt.** The agent changes its retrieval query using what it already found (hop 2 includes the result of hop 1), it can stop before retrieving anything to ask for a missing detail, it retries with another retriever when nothing is found, it reads exact values from a table, and it computes amounts with a tool instead of leaving arithmetic to the generator.

**Required hops.** A multi-hop plan needs at least two distinct steps. The controller also recognises dependencies from the request when the planner classifies it as factual. Each step must resolve before the next one starts. The controller checks for a passage that establishes the specific policy needed in supported rule categories. For fee and credit lookups it checks the exact programme, field and value, including when the table and text retrievers run together. A table result of `not_found` leaves the lookup unresolved. The generator receives the accepted evidence first, with interleaved retrieval results filling the rest of the ten-record budget.

**Clarification.** A question is useful when the missing input changes which rule or amount applies. D04 §1.1 distinguishes first-year undergraduates from other hostel residents, so asking only the year can leave the curfew unresolved. The controller checks the original request before asking. It uses known policy references for an early question and asks during a dependent step only when the reader cites evidence retrieved for that step. For a refund, the rule can be resolved before the student's programme is needed to look up tuition. The trace records the question, missing input, step and supporting source IDs. If the user wants an institutional deadline, the agent retrieves the deadline and abstains within the cycle cap when it remains unavailable.

**Refund calculations.** For a tuition withdrawal amount, the tool reads the refund bands in D03 §2.1 and selects a band from the time stated relative to the semester start. It validates the formula using the tuition field for the named programme. The tool records the selected rate and source IDs. It rejects a calculation when the period or programme is unresolved.

For a tuition refund reply, Task 4 can recompute the displayed amount from the two accepted records. In the separate Prayogshala M1 run, the agent used the 50% withdrawal rule and the ₹150,000 MBA tuition to verify a ₹75,000 refund in two cycles. The README links that trace. The full benchmark reports its own results below.

**Tool contract.** Each tool takes a text query and returns evidence records `{chunk_id, doc_id, text, score}`. The table tool also returns a `status` (`ok`, `not_found`, `ambiguous_programme`, `no_programme_named`, `field_not_specified`) and uses the real row IDs of the table chunks (for example `T-FEE-MBA`), so the verifier can resolve every citation. **Routing.** The controller adds `table` for amount, credit or duration lookups. Use `sparse` for exact terms and numbers and `dense` for paraphrases.''')

lib(r'''COLMAP = [("fee", "tuition_per_semester_inr", r"tuition"), ("fee", "hostel_fee_per_semester_inr", r"hostel"), ("fee", "mess_per_month_inr", r"\bmess"), ("fee", "caution_deposit_inr", r"caution|deposit"),
          ("cred", "total_credits", r"credit"), ("cred", "max_duration_semesters", r"\b(maximum|max|longest|at most)\b"), ("cred", "duration_semesters", r"duration|semesters|how long")]
TABLE_TRIGGER = (r"tuition|hostel|\bmess|caution|deposit|credit|semesters|duration", r"fee|cost|pay|charge|how much|total|credit|duration|semesters|refund")
TABLES = {"fee": ("T-FEE", fee), "cred": ("T-CRED", cred)}
STATED_BTECH_BRANCH = re.compile(
    r"(?i:\bb\.?\s?tech)(?:\s*\([a-zA-Z][a-zA-Z -]+\)"
    r"|\s+(?i:in)\s+(?!(?i:year|semester|(?:first|second|third|fourth|fifth)[- ]year)\b)[a-zA-Z-]+(?: [a-zA-Z-]+){0,2}"
    r"|\s+(?!(?i:programme|program|degree|course|students?|fees?|tuition|credits?|duration|branch)\b)"
    r"[A-Z][A-Za-z-]+(?: [A-Z][A-Za-z-]+)*(?=\s*[?.!]*$))"
)

def _rec(tab, prog, col, val, status="ok"):
    pre, df = TABLES[tab]
    value = val.item() if isinstance(val, np.generic) else val
    return dict(chunk_id=f"{pre}-{prog}", doc_id=pre, version="table", date="n/a", score=1.0, field=col,
                value=value, status=status, text=f"{pre} row {prog}: {col} = {val}")
def _marker(status, text): return dict(chunk_id=f"T-LOOKUP-{status.upper()}", doc_id="T-LOOKUP", version="table", date="n/a", score=1.0, field="", status=status, text=text)

def table_columns(question):
    cols = [(table, col) for table, col, pattern in COLMAP if re.search(pattern, question, re.I)]
    if ("cred", "max_duration_semesters") in cols:
        # "Maximum" can modify an unrelated quantity, such as a deadline in working days.
        duration = ("cred", "duration_semesters")
        maximum = ("cred", "max_duration_semesters")
        cols.remove(duration if duration in cols else maximum)
    return cols

def unlisted_btech_branch(question):
    """An explicit branch outside the table is different from an unspecified branch."""
    return any(not resolve_programmes(label[0])[0] for label in STATED_BTECH_BRANCH.finditer(question))

def required_lookup_ids(question, programme_context=None):
    context = programme_context or question
    programmes, unknown, _ = resolve_programmes(context)
    if unknown or unlisted_btech_branch(context):
        return []
    return [f"{TABLES[table][0]}-{programme}|{field}" for table, field in table_columns(question) for programme in programmes]

def named_table_request(question, programme_context):
    """Recognise a requested table value, including one for an unavailable programme."""
    programmes, unknown, _ = resolve_programmes(programme_context)
    columns = table_columns(question)
    if not (programmes or unknown or unlisted_btech_branch(programme_context)) or not columns:
        return False
    if re.search(r"\b(?:deadline|due date|eligibility|procedure|process|waiver|percentage)\b", question, re.I):
        return False
    lookup_command = re.match(r"\s*(?:find|look up|retrieve|list|compare)\b", question, re.I)
    if any(table == "fee" for table, _ in columns):
        return bool(asks_for_money(question) or lookup_command)
    return bool(lookup_command or re.search(
        r"\b(?:what|how (?:long|many))\b[^?]*\b(?:credits?|duration|semesters?|programme|program)\b", question, re.I
    ))

def indexed_lookup_fields(evidence, lookup_ids):
    """Preserve field-level checks when only indexed table rows are available."""
    fields = []
    for key, row in verification_records(evidence).items():
        if key not in lookup_ids:
            continue
        amount = re.search(rf"({AMOUNT})(?: credits| semesters)?\.$", row["text"])
        if amount:
            value = float(amount[1].replace(",", ""))
            programme = row["chunk_id"].removeprefix(row["doc_id"] + "-")
            fields.append(dict(row, value=value, text=f"{row['doc_id']} row {programme}: {row['field']} = {value:g}"))
    return fields

def tool_table(q):
    """Structured lookup over fee_schedule.csv / programme_credits.csv. Returns row-level records with a status for every special case."""
    known, unknown, generic = resolve_programmes(q); cols = table_columns(q)
    out, status_note = [], "ok"
    if not cols:
        cols = [("fee", c) for c in ("tuition_per_semester_inr", "hostel_fee_per_semester_inr", "mess_per_month_inr", "caution_deposit_inr")]; status_note = "field_not_specified"
    if unknown and not known:
        return [_marker("not_found", f"NOT_FOUND: programme {unknown} is not in the tables. Available programmes: {', '.join(fee.programme)}.")]
    progs = known
    if not progs:
        progs = [p for p in fee.programme if p.startswith("B.Tech")] if generic else list(fee.programme)
        out.append(_marker("ambiguous_programme" if generic else "no_programme_named",
                   "AMBIGUOUS_PROGRAMME: B.Tech has several branches with different values, the question does not name one." if generic else "NO_PROGRAMME_NAMED: values differ by programme and the question names none."))
    for t, c in cols:
        pre, df = TABLES[t]
        for p in progs:
            row = df[df.programme == p]
            if len(row): out.append(_rec(t, p, c, row.iloc[0][c]))
    if status_note == "field_not_specified": out.append(_marker("field_not_specified", "FIELD_NOT_SPECIFIED: no fee field named, all fee fields of the matched rows are listed."))
    if unknown and known: out.append(_marker("not_found", f"NOT_FOUND: programme {unknown} is not in the tables (the other named programmes were found)."))
    return out

def tool_sparse(q, k=4): return [dict(chunk(i), score=s, field="", status="ok") for i, s in sparse_search(q, k)]
def tool_dense(q, k=4): return [dict(chunk(i), score=s, field="", status="ok") for i, s in dense_search(q, k)]
TOOLS = {"sparse": tool_sparse, "dense": tool_dense, "table": tool_table}
def merge_round_robin(lists, limit=10):
    out, seen = [], set()
    for rank in range(max((len(l) for l in lists), default=0)):
        for l in lists:
            if rank < len(l) and ekey(l[rank]) not in seen: seen.add(ekey(l[rank])); out.append(l[rank])
            if len(out) >= limit: return out
    return out

def run_tool(name, q, flags):
    try: res = call_tool(name, TOOLS[name], q)
    except Exception as e: DIAG.append(f"tool {name} failed: {e}"); res = []
    for c in res:
        c["text"], f = sanitise(c["text"]); flags += [(c["chunk_id"], x) for x in f]
    return res

RULE_WORDS = r"refund|withdraw|late|penalt|waiver|waive|discount|percent|%|instalment"
STATUS_WORDS = r"scholar|hosteller|probation|merit"
EVENT_WORDS = r"guilty|offen[cs]e|misconduct|plagiaris|malpractice|backlog|violation|caught"
OFFENCE_RANK = re.compile(
    r"\b(first|second|third|1st|2nd|3rd)\s+(?:(?:academic integrity|academic misconduct)\s+)?offen[cs]e\b", re.I
)

def chain_template(q):
    """Choose required subgoals from the policy relationships in the request."""
    ql = q.lower()
    text_tools = ["sparse", "dense"]
    if (re.search(r"\battendance\b", ql) and re.search(r"\b(?:medical|certificate)\b", ql)
            and re.search(r"\bcondon\w*|\b(?:sit|write|take|appear for|eligible for)\b[^?]*\bexam\w*\b", ql)
            and (SEMESTER_START.search(q) or re.search(r"\b(?:exam\w*|working days?|certificate)\b", ql))):
        return [
            dict(sub="Which attendance condonation range applies on documented medical grounds? Find the circular that supersedes the earlier regulation for semesters starting on or after its effective date.",
                 tools=text_tools, requirement="condonation"),
            dict(sub="What is the medical certificate submission deadline after returning, and are late certificates accepted?",
                 tools=text_tools, requirement="certificate"),
            dict(sub="What minimum course attendance is required to be eligible for the end-semester examination?",
                 tools=text_tools, requirement="exam_attendance"),
        ]
    deposit_refund = bool(re.search(r"\bcaution deposit\b", ql) and re.search(r"refund|get back|reimburs", ql))
    rule_and_amount = (re.search(TABLE_TRIGGER[0], ql) and re.search(RULE_WORDS, ql)
                       and re.search(r"how much|total|amount|refund", ql))
    if deposit_refund or rule_and_amount:
        fields = requested_fee_fields(q)
        requirement = None
        if "tuition" in fields and re.search(r"withdraw|refund", ql):
            requirement = "withdrawal_rate" if requests_tuition_refund_amount(q, fields) or withdrawal_periods(q) else "withdrawal_schedule"
        elif requests_late_payment_total(q, fields):
            requirement = "late_fee"
        elif deposit_refund:
            requirement = "deposit"
        return [dict(sub=f"Which rule or rate applies to this situation? {q}", tools=text_tools, requirement=requirement),
                dict(sub=f"Which programme values are needed from the table? {q}", tools=["table"], requirement="table")]
    if "scholar" in ql and (rank := OFFENCE_RANK.search(q)):
        return [
            dict(sub=f"What is the course penalty for a {rank[1]} academic integrity offence?",
                 tools=text_tools, requirement="offence_penalty"),
            dict(sub="How does a finding of academic misconduct affect the scholarship for that academic year?",
                 tools=text_tools, requirement="scholarship_loss"),
        ]
    if re.search(STATUS_WORDS, ql) and re.search(EVENT_WORDS, ql):
        return [dict(sub=f"What is the consequence of the event itself under the rules? {q}", tools=text_tools),
                dict(sub=f"How does that consequence affect the person's status or benefit? {q}", tools=text_tools)]
    return None

PLAN_SYS = ("You are the planner of a question answering agent for NIT university regulations (exams, attendance, fees, refunds, hostel, scholarships, integrity, leave, probation, library). "
 "Return JSON: {\"qtype\": \"factual\"|\"multihop\"|\"ambiguous\"|\"unanswerable\", \"tools\": subset of [\"sparse\",\"dense\",\"table\"], \"subquestions\": [1-3 short sub-questions in dependency order], \"clarification\": string}. "
 "ambiguous = the user has omitted a choice or circumstance that changes the answer, for example which fee or programme, or whether they are a first-year undergraduate. Ask one focused question in clarification and use no subquestions. Look up policy values and deadlines. For all other qtypes clarification must be empty. "
 "multihop = needs facts from at least two documents, or a rule (percentage, rate, penalty) plus an amount from the fee/credit table that must be combined into a final number; give 2-3 sub-questions where later ones depend on earlier answers and every sub-question can be answered from the documents. "
 "unanswerable = clearly not about NIT academic rules, fees, hostel or library (general knowledge, people, placements). factual = one rule lookup (one sub-question). "
 "'table' gives programme fee and credit numbers; 'sparse' is best for exact terms and numbers; 'dense' for paraphrased wording.")
def plan_query(q):
    p = llm(f"QUERY: {q}", PLAN_SYS, 250)
    types = ("factual", "multihop", "ambiguous", "unanswerable")
    status = model_status(p, "planner", lambda reply: reply.get("qtype") in types
                          and isinstance(reply.get("tools"), list) and isinstance(reply.get("subquestions"), list))
    if status != "ok":
        return dict(qtype="factual", tools=[], subquestions=[q], clarification="",
                    source="planner_failed_default_plan", execution_status=status)
    return dict(qtype=p["qtype"], tools=[t for t in as_list(p.get("tools")) if t in TOOLS],
                subquestions=as_list(p.get("subquestions"))[:3] or [q], clarification=as_str(p.get("clarification")),
                source="planner", execution_status=status)

STEP_SYS = SYS + " Answer only the sub-question."
POLICY_PASSAGES = {
    "condonation": rf"\b(?:Attendance condonation is now possible only between|A student with attendance between) "
                   rf"{AMOUNT}\s*% and {AMOUNT}\s*%[^.]*\bdocumented medical grounds\.",
    "certificate": CERTIFICATE_RULE,
    "exam_attendance": rf"\bA student must have a minimum of {AMOUNT}\s*% attendance\b[^.]*\beligible\b[^.]*\bexamination\b[^.]*\.",
    "scholarship_loss": r"\b(?:a|any) (?:scholar|student) (?:who )?is found guilty of academic misconduct\b[^.]*"
                        r"\b(?:loses|forfeits) (?:the|their) scholarship\b[^.]*\.",
    "late_fee": rf"\bA late fee of Rs\.?\s*{AMOUNT}\s+per week\b[^.]*\bcharged for up to \d+ weeks?\.",
    "deposit": r"\bThe caution deposit is refundable in full\b[^.]*\bafter\b[^.]*\bno-dues certificate\b[^.]*\.",
}
OFFENCE_ORDINALS = {"1st": "first", "2nd": "second", "3rd": "third"}

def policy_quotes(requirement, question, records):
    """Get the passages that establish this subgoal and any retrieved scope evidence."""
    pattern = POLICY_PASSAGES.get(requirement)
    if requirement == "offence_penalty":
        ordinal = OFFENCE_RANK.search(question)[1].lower()
        ordinal = OFFENCE_ORDINALS.get(ordinal, ordinal)
        pattern = rf"\bFor a {ordinal} offence\b[^.]+\."
    quotes = {}
    for key, record in records.items():
        scope_ids = []
        if requirement == "withdrawal_rate":
            rule, _ = withdrawal_rule(question, [record])
            if not rule:
                continue
            quote = rule["rate_clause"]
        else:
            match = (WITHDRAWAL_POLICY.search(record["text"]) if requirement == "withdrawal_schedule"
                     else re.search(pattern, record["text"], re.I))
            if not match:
                continue
            quote = match[0].strip()
            if requirement == "condonation":
                problem, scope_ids = condonation_scope(question, quote, [key], records)
                if problem or not scope_ids:
                    continue
        quotes[key] = dict(quote=quote, scope_ids=scope_ids)
    return quotes

def lookup_reply_matches(answer, fields):
    """Keep the reader's prose consistent with its structured values."""
    programmes, unknown, _ = resolve_programmes(answer)
    programmes_in_fields = {c["chunk_id"].removeprefix(c["doc_id"] + "-") for c in fields}
    if unknown or set(programmes) - programmes_in_fields:
        return False
    credit_units = {"total_credits": "credit", "duration_semesters": "semester", "max_duration_semesters": "semester"}
    # The structured payload supplies the values. Any accompanying numeric prose must agree with it.
    for statement in reply_units(answer.replace("_", " ")):
        columns = {column for _, column in table_columns(statement)}
        matching = [c for c in fields if not columns or c["field"] in columns]
        if columns - {c["field"] for c in matching}:
            return False
        if amount_periods(statement) - set().union(*(amount_periods(c["field"].replace("_", " ")) for c in matching)):
            return False
        if re.search(rf"\b(?:not|never)\s+(?:(?:Rs\.?|INR|₹)\s*)?{AMOUNT}", statement, re.I):
            return False
        for value, unit in quantities(statement):
            if not any(value == c["value"] and unit in ("number", credit_units.get(c["field"], "rupees")) for c in matching):
                return False
    return True

def matches_withdrawal_finding(answer, rule):
    """Check a reader paraphrase against the retrieved rule for this withdrawal."""
    schedule = rule["withdrawal_schedule"]
    expected = rule["rate_percent"]
    for period in withdrawal_periods(answer):
        band = withdrawal_band_for_period(period, schedule["cutoff_days"])
        if schedule["rates"].get(band) != expected:
            return False
    rates = {value for value, unit in quantities(answer) if unit == "percent"}
    if expected == 0 and not rates:
        return bool(re.search(r"\bno (?:tuition (?:fee )?)?refund\b", answer, re.I))
    return (rates == {expected} and bool(re.search(r"\brefund\w*\b", answer, re.I))
            and not re.search(r"\b(?:not|never|no|cannot|can't|won't|without)\b", answer, re.I))


def step_read(subq, evid, prior, lookup_ids=None, user_question=None, requirement=None, dependent=False,
              use_table_value=False):
    records = {ekey(c).rstrip("|"): c for c in evid if c.get("status", "ok") == "ok" and c["text"].strip()}
    if use_table_value and lookup_ids and len(lookup_ids) == 1:
        key = lookup_ids[0]
        row = records.get(key, {})
        value = row.get("value")
        if (row.get("field") == "tuition_per_semester_inr"
                and type(value) in (int, float) and math.isfinite(value) and value >= 0):
            return dict(sub_answer="", finding=row["text"], found=True, evidence_ids=[key],
                        clarification_evidence_ids=[], missing="", needs_clar=False, clar="",
                        execution_status="ok", finding_origin="structured_table")
    extra = f"ORIGINAL REQUEST: {user_question}\n" if user_question and user_question != subq else ""
    if prior:
        extra += "EARLIER FINDINGS: " + " | ".join(prior) + "\n"
    pr = build_prompt(subq, evid, extra).replace(FMT, "")
    fmt = '{"sub_answer": string, "found": boolean, "evidence_ids": [string], "missing": string, "needs_clarification": boolean, "clarification": string'
    lookup_instructions = ""
    if lookup_ids is not None:
        fmt += ', "lookup_values": [{"evidence_id": string, "value": number}]'
        lookup_instructions = (
            f"\nRequired lookup IDs: {json.dumps(lookup_ids)}\n"
            "For a table lookup, copy each requested numeric value and its exact field-specific evidence ID into lookup_values. "
            "Cite the same IDs in evidence_ids. Set found to false when a required field is missing. "
        )
    quotes = None
    if requirement and requirement != "table":
        quotes = policy_quotes(requirement, user_question, records)
        allowed = {key: value["quote"] for key, value in quotes.items()}
        lookup_instructions += (
            f"\nApplicable policy excerpts: {json.dumps(allowed)}\n"
            "For this hop copy one applicable excerpt verbatim into sub_answer, including any conditions, "
            "and cite its exact evidence ID. Set found to false if no excerpt answers this hop. "
        )
    elif dependent and lookup_ids is None:
        lookup_instructions += " Copy a passage that directly answers this hop from its current evidence and cite its ID. "
    r = llm(pr + lookup_instructions + f"Return JSON: {fmt}" + "}. "
            "When found is true, give a nonempty finding supported by the named evidence IDs. Copy enough of the specific evidence wording or value to identify the finding. "
            "Set needs_clarification to true only if the current evidence shows that the step depends on a specific user detail absent from the original request. In that case set found to false, ask one focused question, and cite the current evidence that shows why the detail is needed. Ask when a student did something if that changes the result. Retrieve the policy deadline or amount from evidence. "
            "If the evidence itself is missing, leave needs_clarification false. Do not ask about an older rule a newer document supersedes.", STEP_SYS, 300)
    status = model_status(r, "evidence reader", lambda reply: type(reply.get("found")) is bool
                          and (not reply["found"] or (has_reply_text(reply.get("sub_answer"))
                               and isinstance(reply.get("evidence_ids"), list)))
                          and (not as_bool(reply.get("needs_clarification"))
                               or (has_reply_text(reply.get("clarification")) and isinstance(reply.get("evidence_ids"), list))))
    if status != "ok":
        return dict(sub_answer="", finding="", found=False, evidence_ids=[], clarification_evidence_ids=[],
                    missing="A usable response from the evidence reader.", needs_clar=False, clar="", execution_status=status)
    answer = r["sub_answer"].strip() if isinstance(r.get("sub_answer"), str) else ""
    cited_ids = set(as_list(r.get("evidence_ids"))).intersection(records)
    missing = as_str(r.get("missing")).strip()
    finding = answer
    if quotes is not None:
        key = next((key for key, option in quotes.items() if key in cited_ids
                    and " ".join(answer.split()).rstrip(".").casefold()
                    == " ".join(option["quote"].split()).rstrip(".").casefold()), None)
        if key is None and requirement == "withdrawal_rate":
            for candidate in quotes:
                if candidate in cited_ids:
                    rule, _ = withdrawal_rule(user_question, [records[candidate]])
                    if rule is not None and matches_withdrawal_finding(answer, rule):
                        key = candidate
                        break
        grounded = [key, *quotes[key]["scope_ids"]] if key else []
        finding = " ".join([quotes[key]["quote"], *(records[c]["text"] for c in grounded[1:])]) if key else ""
        if not key:
            missing = f"A cited policy passage establishing the {requirement.replace('_', ' ')} for this hop."
    elif lookup_ids is None:
        words = set(toks(answer))
        grounded = sorted(key for key in cited_ids if words.intersection(toks(records[key]["text"])))
        if dependent:
            terms = set(toks(subq)) - {"find", "give", "rule", "policy", "required", "apply", "applie", "student"}
            grounded = [key for key in grounded if answer and answer.casefold() in records[key]["text"].casefold()
                        and words.intersection(terms)]
    else:
        expected = {key: records[key]["value"] for key in lookup_ids if key in records and "value" in records[key]}
        proposed = as_list(r.get("lookup_values"), dict)
        stated = {entry["evidence_id"]: entry["value"] for entry in proposed
                  if isinstance(entry.get("evidence_id"), str) and type(entry.get("value")) in (int, float)}
        valid = (bool(expected) and len(expected) == len(lookup_ids) == len(proposed)
                 and stated == expected and expected.keys() <= cited_ids
                 and lookup_reply_matches(answer, [records[key] for key in expected]))
        grounded = list(expected) if valid else []
        finding = ". ".join(records[key]["text"] for key in grounded)
        if not valid:
            missing = "The exact numeric values and evidence IDs for the requested programme fields."
    found = as_bool(r.get("found")) and bool(answer) and bool(grounded)
    return dict(sub_answer=answer, finding=finding if found else "", found=found, evidence_ids=grounded,
                clarification_evidence_ids=sorted(cited_ids), missing=missing,
                needs_clar=as_bool(r.get("needs_clarification")), clar=as_str(r.get("clarification")).strip(),
                execution_status=status, finding_origin="reader")


FIRST_YEAR = r"(?:first|1st)[- ]year"
UG_LEVEL = r"(?:undergrad(?:uate)?|ug|bachelor'?s)"
CURFEW = r"\bcurfew\b|\b(?:back|return(?:ing)?) (?:in|to|at) (?:(?:the|my) )?hostel\b"
PROG_TAIL = r"(?: (?:are you (?:enrolled in|in|asking about|studying|pursuing)|do you (?:mean|study)|you (?:are (?:enrolled )?in|study)))?"

CLARIFICATION_QUESTIONS = {
    "curfew_group": ("Are you a first-year undergraduate?", rf"(?:are you|whether you are|if you are) (?:a )?{FIRST_YEAR} {UG_LEVEL}(?: student)?"),
    "study_level": ("Are you an undergraduate?", rf"(?:are you|whether you are|if you are) (?:an? )?{UG_LEVEL}(?: student)?|(?:which|what) (?:is your )?(?:level of study|study level)"),
    "study_year": ("Are you in your first year?", rf"(?:are you|whether you are|if you are) in (?:your |the )?{FIRST_YEAR}|(?:which|what) year(?: of study)? (?:are you in|you are in)"),
    "programme": ("Which programme are you enrolled in?", rf"(?:which|what) (?:is your )?(?:program(?:me)?(?: of study)?|degree|course of study){PROG_TAIL}|your (?:program(?:me)?|degree)"),
    "branch": ("Which B.Tech branch are you in?", rf"(?:which|what) (?:(?:b\.?\s?tech )?branch|branch of b\.?\s?tech){PROG_TAIL}"),
    "fee_type": ("Which fee do you mean?", r"(?:which|what) (?:fee(?: type)?|type of fee)(?: (?:do you mean|are you asking about|you mean))?"),
    "fee_and_programme": ("Which fee and programme are you asking about?", r"(?:which|what) fee and (?:which |what )?program(?:me)?(?: (?:are you asking about|do you mean|you mean))?"),
    "deadline_topic": ("Which deadline do you mean?", r"(?:which|what) (?:deadline|due date)(?: (?:do you mean|are you asking about|you mean))?|what is the deadline for"),
    "penalty_topic": ("Which violation do you mean?", r"(?:which|what) (?:violation|offen[cs]e|penalty|policy)(?: (?:do you mean|are you asking about|you mean))?|what is the penalty for"),
    "extension_topic": ("What kind of extension do you need?", r"(?:which|what) (?:(?:kind|type) of )?extension(?: (?:do you (?:need|mean)|are you (?:asking about|requesting)|you need))?"),
    "application_topic": ("What are you applying for?", r"what (?:are you applying for|you are applying for)|which application(?: (?:do you mean|are you asking about))?"),
    "refund_item": ("Which payment are you asking about getting refunded?", r"(?:which|what) (?:payment|fee|deposit|refund)(?: (?:are you (?:asking about(?: getting refunded)?|requesting)|do you mean|you mean))?"),
    "withdrawal_timing": ("When did you withdraw relative to the semester start?", r"when (?:did you withdraw|you withdrew)(?: relative to (?:the )?(?:start of (?:the )?semester|semester start))?|how many days after (?:the )?semester start(?:ed)? did you withdraw"),
    "certificate_delay": ("How many working days after you returned did you submit the medical certificate?", r"(?:when (?:did you submit|you submitted)|how many working days after (?:you returned|returning) did you submit) (?:your |the )?medical certificate"),
    "semester_start": ("When did your semester start?", r"when (?:did (?:your|the) semester (?:start|begin)|(?:your|the) semester (?:started|began))|what (?:is|was) (?:your|the) semester start date"),
}
TOPIC_CLARIFICATIONS = {
    "deadline_topic": (r"(?:(?:when|what) (?:is|was) )?(?:the )?(?:deadline|due date)", ("D02-2.1", "D03-1.1", "D07-1.1")),
    "penalty_topic": (r"(?:(?:what (?:is|are)|what's) )?(?:the )?(?:penalt(?:y|ies)|punishment)", ("D06-2.1", "D03-1.1", "D04-4.1")),
    "extension_topic": (r"(?:can|may|could) (?:i|we) (?:get|request|apply for) (?:an|a) extension", ("D03-4.1", "D07-3.1")),
    "application_topic": (r"how (?:many days|long) (?:do i have|is allowed) to apply", ("D02-2.1", "D02-3.1", "D07-3.1")),
    "refund_item": (r"how much (?:money )?(?:will|can|do) (?:i|we) get back|(?:can|do) i get a refund", ("D03-2.1", "D03-2.2")),
}
CURFEW_DETAILS = {"curfew_group", "study_level", "study_year"}
TABLE_DETAILS = {"programme", "branch", "fee_type", "fee_and_programme"}
PER_PROGRAMME = r"\b(?:each|per|by|depending on the)\s+program(?:me)?s?\b"

def clarification_columns(question, subquestion=""):
    return table_columns(question) or table_columns(subquestion) or [(t, f) for t, f, _ in COLMAP if t == "fee"]

def curfew_detail(question, programmes, generic):
    """The early curfew applies only when both the year and level conditions hold."""
    if re.search(r"\b(?:all|both|each|different) (?:groups|students|years|curfews)\b", question, re.I):
        return ""
    if re.search(r"\b(?:not (?:in (?:my|the) )?(?:a |an )?(?:first[- ]year|undergrad\w*|ug)|"
                 r"(?:second|third|fourth|fifth|[2-5](?:nd|rd|th))[- ]year|year [2-5]|"
                 r"postgrad\w*|pg|master'?s|doctoral|ph\.?d|senior)\b", question, re.I):
        return ""
    if any(p in ("MBA", "M.Tech") for p in programmes):
        return ""
    first = bool(re.search(rf"\b{FIRST_YEAR}\b|\byear 1\b", question, re.I))
    undergraduate = generic or any(p.startswith("B.Tech") for p in programmes) or bool(re.search(rf"\b{UG_LEVEL}\b", question, re.I))
    if first:
        return "" if undergraduate else "study_level"
    return "study_year" if undergraduate else "curfew_group"

def missing_user_detail(question, subquestion="", requirement=None, table_only=False):
    """Identify the input that could change this step's answer."""
    programmes, unknown, generic = resolve_programmes(question)
    if not table_only:
        if requirement == "withdrawal_rate":
            return "" if withdrawal_periods(question) else "withdrawal_timing"
        if requirement == "condonation":
            return "" if SEMESTER_START.search(question) else "semester_start"
        if requirement == "certificate" or re.search(r"\bmedical[- ]certificate\b", question, re.I):
            case_outcome = requirement == "certificate" or re.search(
                r"\b(?:on time|in time|too late|still (?:be )?accept\w*|valid|can (?:my|the|a) certificate)\b", question, re.I)
            delay_given = re.search(rf"\b{COUNT}\s+{DAY_COUNT}\s+(?:after|from)\b", question, re.I)
            return "certificate_delay" if case_outcome and not delay_given else ""
        if requirement:
            return ""
        if re.search(CURFEW, question, re.I):
            return curfew_detail(question, programmes, generic)
        plain_question = " ".join(question.rstrip("?!. ").split())
        for detail, (pattern, _) in TOPIC_CLARIFICATIONS.items():
            if re.fullmatch(pattern, plain_question, re.I):
                return detail
        fee_question = re.fullmatch(r"(?:what (?:is|are)|what's|how much (?:is|are)) (?:the )?fees?(?: for (.+))?",
                                    plain_question, re.I)
        if fee_question and (not fee_question[1] or programmes or generic) and not table_columns(question):
            if unknown or unlisted_btech_branch(question):
                return ""
            if programmes or generic:
                return "fee_type"
            return "fee_and_programme"

    if programmes or unknown or unlisted_btech_branch(question):
        return ""
    columns = table_columns(question) or table_columns(subquestion)
    table_request = table_only or (
        columns and (asks_for_money(question) or re.search(r"\b(?:how (?:many|long)|what (?:is|are))\b", question, re.I)
                     and any(t == "cred" for t, _ in columns))
        and not re.search(r"\b(?:deadline|due date|policy|conditions?|eligibility|percentage)\b", question, re.I)
    )
    if not table_request:
        return ""
    for table, column in columns:
        _, data = TABLES[table]
        choices = data[data.programme.str.startswith("B.Tech")] if generic else data
        if choices[column].nunique() > 1:
            return "branch" if generic else "programme"
    return ""

def matches_clarification(detail, request):
    """Accept one request for the missing input, using a whole-question match."""
    if not detail or not asks_for_detail(request) or not is_fact_free_reply(request) or len(reply_units(request)) != 1:
        return False
    wording = " ".join(request.strip().rstrip("?.!").split())
    wording = re.sub(r"^(?:please )?(?:(?:could|can|would) you (?:please )?)?(?:tell me|specify|confirm|clarify) ", "", wording, flags=re.I)
    return bool(re.fullmatch(CLARIFICATION_QUESTIONS[detail][1], wording, re.I))

def slot_check(question, detail=None):
    detail = missing_user_detail(question) if detail is None else detail
    if detail in CURFEW_DETAILS or detail in TOPIC_CLARIFICATIONS or detail in TABLE_DETAILS:
        return CLARIFICATION_QUESTIONS[detail][0]
    return ""

def clarification_sources(detail, question, subquestion, evidence):
    """Return records showing why the requested choice or circumstance matters."""
    records = {ekey(c).rstrip("|"): c for c in evidence if c.get("status", "ok") == "ok"}
    if detail in CURFEW_DETAILS:
        return [key for key, c in records.items() if re.search(rf"\bcurfew\b[^.]*\b{FIRST_YEAR} {UG_LEVEL}\b[^.]*\bother students\b", c["text"], re.I)
                and len({value for value, unit in quantities(c["text"]) if unit == "time"}) >= 2]
    if detail in TOPIC_CLARIFICATIONS:
        _, alternatives = TOPIC_CLARIFICATIONS[detail]
        present = [key for key in alternatives if key in records]
        return present if len(present) >= 2 else []
    if detail in {"fee_type", "fee_and_programme"}:
        return [key for key, c in records.items() if not c.get("field")
                and (c["doc_id"] == "T-FEE" or re.search(r"\bfee schedule\b", c["text"], re.I))
                and re.search(r"\btuition\b", c["text"], re.I) and re.search(r"\bhostel\b", c["text"], re.I)]
    if detail in {"programme", "branch"}:
        columns = clarification_columns(question, subquestion)
        targets = {(TABLES[table][0], field) for table, field in columns}
        docs = {doc for doc, _ in targets}
        field_patterns = [pattern for table, field, pattern in COLMAP if (table, field) in columns]
        return [key for key, c in records.items()
                if (c["doc_id"], c.get("field")) in targets or (c["doc_id"] in docs and not c.get("field"))
                or (re.search(PER_PROGRAMME, c["text"], re.I)
                    and any(re.search(pattern, c["text"], re.I) for pattern in field_patterns))]
    if detail == "withdrawal_timing":
        return [key for key, c in records.items() if WITHDRAWAL_POLICY.search(c["text"])]
    if detail == "certificate_delay":
        return [key for key, c in records.items() if re.search(POLICY_PASSAGES["certificate"], c["text"], re.I)]
    if detail == "semester_start":
        return [key for key, c in records.items() if SEMESTER_START.search(c["text"]) and re.search(r"\bsupersedes\b", c["text"], re.I)]
    return []

def early_clarification_sources(question, detail):
    """Known policy references for an early slot check, with no retrieval call."""
    if detail in CURFEW_DETAILS:
        keys = ["D04-1.1"]
    elif detail in TOPIC_CLARIFICATIONS:
        _, keys = TOPIC_CLARIFICATIONS[detail]
    elif detail in {"fee_type", "fee_and_programme"}:
        keys = ["D03-5.1"]
    elif detail in {"programme", "branch"}:
        keys = ["D03-5.1"]
        for table, field in clarification_columns(question):
            prefix, data = TABLES[table]
            if detail == "branch":
                data = data[data.programme.str.startswith("B.Tech")]
            keys.extend(f"{prefix}-{p}" for p in data.drop_duplicates(field).programme.iloc[:2])
    else:
        return []
    references = [chunk(CHUNK_IDS[key]) for key in dict.fromkeys(keys) if key in CHUNK_IDS]
    return clarification_sources(detail, question, "", references)
''')

lib(r'''import ast, operator as _op
_OPS = {ast.Add: _op.add, ast.Sub: _op.sub, ast.Mult: _op.mul, ast.Div: _op.truediv, ast.USub: _op.neg}
def safe_calc(expr):
    """Calculator tool: + - * / over int/float literals through the AST. Rejects booleans, other operators, division by zero and non-finite results."""
    def ev(n):
        if isinstance(n, ast.Expression): return ev(n.body)
        if isinstance(n, ast.Constant) and type(n.value) in (int, float) and math.isfinite(n.value): return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS: return _OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS: return _OPS[type(n.op)](ev(n.operand))
        raise ValueError("unsupported expression")
    v = ev(ast.parse(expr.replace(",", "").replace("%", "/100").strip(), mode="eval"))
    if type(v) not in (int, float) or not math.isfinite(v): raise ValueError("non-finite result")
    return v

# ---- operand facts: every number must be tied to a source record, a field or label, and a unit
FIELD_PAT = [("tuition", r"tuition per semester Rs (\d+)|tuition_per_semester_inr = (\d+)"), ("hostel", r"hostel fee per semester Rs (\d+)|hostel_fee_per_semester_inr = (\d+)"),
             ("mess", r"mess charge per month Rs (\d+)|mess_per_month_inr = (\d+)"), ("caution", r"caution deposit Rs (\d+)|caution_deposit_inr = (\d+)")]
ASKED_FIELD = [("tuition", r"\btuition\b"), ("hostel", r"\bhostel\b"), ("mess", r"\bmess\b"), ("caution", r"\b(?:caution|deposit)\b")]

def requested_fee_fields(question):
    return [label for label, pattern in ASKED_FIELD if re.search(pattern, question, re.I)]

def requests_late_payment_total(question, fields):
    if not fields or not re.search(r"\b(?:late|overdue|delay(?:ed)?|after (?:the )?due date)\b", question, re.I):
        return False
    if re.search(r"\b(?:on time|no delay|not late|without (?:a |the )?late fee)\b", question, re.I):
        return False
    surcharge_only = re.match(
        r"\s*(?:what(?:'s| is)|how much is|calculate)\s+(?:the\s+)?(?:total\s+)?(?:late|overdue)\s+(?:fee|charge)\b",
        question, re.I,
    )
    return not surcharge_only and (len(fields) > 1 or bool(re.search(r"\b(?:total|combined|amount due|amount payable)\b", question, re.I)))

def programme_fees(question, fields, evidence):
    """Read only the requested fields from one identified programme's retrieved row."""
    programmes, unknown, generic = resolve_programmes(question)
    if len(programmes) != 1 or unknown or generic:
        return None, "the calculation needs one identified programme"
    fee_source = f"T-FEE-{programmes[0]}"
    fee_text = " ".join(c["text"] for c in evidence if c["chunk_id"] == fee_source and c.get("status", "ok") == "ok").replace(",", "")
    amounts = {}
    for field, pattern in FIELD_PAT:
        if field in fields:
            values = {int(value) for match in re.findall(pattern, fee_text) for value in match if value}
            if len(values) != 1:
                return None, f"the retrieved fee row does not establish one {field} amount for {programmes[0]}"
            amounts[field] = values.pop()
    return dict(fee_source=fee_source, fee_amounts=amounts), ""

def late_payment_details(question, fields, evidence):
    """Read the requested fee components and D03 Section 1.1 from the retrieved evidence."""
    fees, reason = programme_fees(question, fields, evidence)
    if fees is None:
        return None, reason
    policy_source = "D03-1.1"
    policy_text = " ".join(c["text"] for c in evidence if c["chunk_id"] == policy_source)
    weekly_rate = re.search(rf"\blate fee of Rs\.?\s*({AMOUNT})\s+per week\b", policy_text, re.I)
    week_limit = re.search(r"\bup to (\d+)\s+weeks?\b", policy_text, re.I)
    if not (weekly_rate and week_limit):
        return None, "the retrieved late-fee policy must state the weekly charge and payment window"

    delays = re.findall(r"\b(\d+(?:\.\d+)?)\s*[- ]?\s*(days?|weeks?)\b", question, re.I)
    if len(delays) != 1:
        return None, "the question must specify one payment delay in days or weeks"
    duration, unit = delays[0]
    delay_in_weeks = float(duration) / (7 if unit.lower().startswith("day") else 1)
    billable_weeks = math.ceil(delay_in_weeks)
    if billable_weeks > int(week_limit[1]):
        return None, "the delay exceeds the payment window and the policy cancels registration"

    charge = float(weekly_rate[1].replace(",", "")) * billable_weeks
    return dict(fees, policy_source=policy_source, billable_weeks=billable_weeks,
                weekly_rate=float(weekly_rate[1].replace(",", "")), late_fee=charge,
                total=sum(fees["fee_amounts"].values()) + charge), ""


WITHDRAWAL_POLICY = re.compile(
    rf"\bOn withdrawal before the semester starts,\s*({AMOUNT})\s*%\s+of the tuition fee is refunded\.\s*"
    rf"On withdrawal within the first (\d+) days of the semester,\s*({AMOUNT})\s*%\s+of the tuition fee is refunded\.\s*"
    r"No refund is given for withdrawal after (\d+) days\b", re.I,
)
SEMESTER_ORIGIN = r"(?:the\s+)?(?:semester (?:starts?|started|begins?|began)|(?:start|beginning) of (?:the\s+)?semester)"

def requests_tuition_refund_amount(question, fields):
    if "tuition" not in fields or not re.search(r"\b(?:refund\w*|reimburs\w*|get back)\b", question, re.I):
        return False
    if re.search(r"\b(?:(?:what|which)\s+(?:is the\s+)?(?:tuition\s+)?(?:refund\s+)?(?:percentage|rate)|how many percent|in percent(?:age)? terms)\b", question, re.I):
        return False
    if re.search(r"\b(?:how much|what amount|calculate|compute)\b", question, re.I):
        return True
    if re.search(r"\b(?:policy|rules?|rates?|percentage|deadlines?|eligibility|process)\b", question, re.I):
        return False
    return asks_for_money(question) or bool(re.search(r"\bwhat\b[^.!?]{0,45}\b(?:tuition refund|refund amount)\b", question, re.I))

def withdrawal_periods(question):
    """Find the specified day or day range relative to semester start."""
    periods = set()
    if re.search(rf"\b(?:before|prior to)\s+{SEMESTER_ORIGIN}\b", question, re.I):
        periods.add((-1, -1))
    if re.search(rf"\b(?:at|on the day(?: that)?)\s+{SEMESTER_ORIGIN}\b", question, re.I):
        periods.add((0, 0))
    duration = re.compile(
        rf"\b(?P<bound>(?:within|after)\s+(?:the first\s+)?|(?:the\s+)?first\s+)?(?P<count>{COUNT})[-\s]+(?P<unit>days?|weeks?)\s+"
        rf"(?:(?:after|since)\s+{SEMESTER_ORIGIN}|(?:of|into)\s+(?:the\s+)?semester)\b", re.I,
    )
    day_number = re.compile(rf"\bon day\s+({COUNT})\s+of\s+(?:the\s+)?semester\b", re.I)
    for match in duration.finditer(question):
        count = match["count"].lower()
        days = NUMBER_WORDS[count] if count in NUMBER_WORDS else float(count.replace(",", ""))
        days *= 7 if match["unit"].lower().startswith("week") else 1
        bound = (match["bound"] or "").lower()
        if bound.startswith("after"):
            periods.add((math.nextafter(days, math.inf), math.inf))
        else:
            periods.add((0 if bound else days, days))
    for match in day_number.finditer(question):
        count = match[1].lower()
        day = NUMBER_WORDS[count] if count in NUMBER_WORDS else float(count.replace(",", ""))
        periods.add((day, day))
    return periods

def withdrawal_band_for_period(period, cutoff):
    first, last = period
    if last < 0:
        return "before_start"
    if 0 <= first and last <= cutoff:
        return "within_window"
    if first > cutoff:
        return "after_window"
    return None

def withdrawal_rule(question, evidence):
    """Identify the applicable withdrawal band from the retrieved rule and the request."""
    source = "D03-2.1"
    terms = {m.groups(): m[0] for c in evidence if c["chunk_id"] == source and c.get("status", "ok") == "ok"
             for m in WITHDRAWAL_POLICY.finditer(c["text"])}
    if len(terms) != 1:
        return None, "the retrieved withdrawal policy must establish one set of tuition refund bands"
    (before, window, within, no_refund_after), passage = next(iter(terms.items()))
    before_rate, within_rate = (float(rate.replace(",", "")) for rate in (before, within))
    if int(window) != int(no_refund_after) or not all(0 <= rate <= 100 for rate in (before_rate, within_rate)):
        return None, "the retrieved withdrawal policy has inconsistent tuition refund bands"
    periods = withdrawal_periods(question)
    if len(periods) != 1:
        return None, "specify when the withdrawal happens relative to the semester start"
    cutoff = int(window)
    band = withdrawal_band_for_period(periods.pop(), cutoff)
    if band is None:
        return None, "the stated withdrawal period spans two tuition refund bands"
    rates = dict(before_start=before_rate, within_window=within_rate, after_window=0)
    band_label = dict(before_start="before semester start", within_window=f"first {cutoff} days of the semester",
                      after_window=f"after day {cutoff}")[band]
    clauses = re.split(r"\.\s+", passage)
    return dict(policy_source=source, withdrawal_band=band_label, rate_percent=rates[band],
                withdrawal_schedule=dict(cutoff_days=cutoff, rates=rates),
                rate_clause=clauses[list(rates).index(band)].rstrip(".") + "."), ""

def withdrawal_refund_details(question, evidence):
    """Apply the retrieved D03 withdrawal band to the requested programme's tuition."""
    rule, reason = withdrawal_rule(question, evidence)
    if rule is None:
        return None, reason
    fees, reason = programme_fees(question, ["tuition"], evidence)
    if fees is None:
        return None, reason
    total = fees["fee_amounts"]["tuition"] * rule["rate_percent"] / 100
    rule.pop("rate_clause")
    return dict(fees, **rule, total=total), ""

def U(**kw): return tuple(sorted((k, v) for k, v in kw.items() if v))

def refund_operand_facts(value, rule):
    """Allow tuition from the selected row and the applicable refund rate."""
    out = []
    if value == rule["fee_amounts"]["tuition"]:
        out.append((U(Rs=1), "tuition", rule["fee_source"]))
    rate = rule["rate_percent"]
    if value == rate / 100:
        out.append((U(), "percent as fraction", rule["policy_source"]))
    if value == rate:
        out.append((U(pct=1), "percent", rule["policy_source"]))
    if value == 100:
        out.append((U(), "constant 100", "constant"))
    return out

def operand_facts(val, question, evid):
    """Candidate (unit, label, source) readings of one operand. Units: Rs, Rs per week, percentage points (pct), fraction, count, constants."""
    out = []; same = lambda x: abs(float(x) - val) < 1e-9 * max(1, abs(val))
    for c in evid:
        t = c["text"].replace(",", "")
        for label, pat in FIELD_PAT:
            for m in re.finditer(pat, t):
                g = next((x for x in m.groups() if x), None)
                if g and same(g): out.append((U(Rs=1), label, c["chunk_id"]))
        for m in re.finditer(r"Rs\.? ?(\d+(?:\.\d+)?)( per (week|day|month))?", t):
            if same(m.group(1)): out.append((U(Rs=1, **({m.group(3): -1} if m.group(3) else {})), "amount", c["chunk_id"]))
        for m in re.finditer(r"(\d+(?:\.\d+)?)\s?%", t):
            p = float(m.group(1))
            if same(p): out.append((U(pct=1), "percent", c["chunk_id"]))
            if abs(p / 100 - val) < 1e-9: out.append((U(), "percent as fraction", c["chunk_id"]))
        for m in re.finditer(r"(\d+)\s+(weeks?|days?|months?)", t):
            if same(m.group(1)): out.append((U(**{m.group(2).rstrip("s"): 1}), "count", c["chunk_id"]))
    for m in re.finditer(r"(\d+)\s+(weeks?|days?|months?)", question):
        if same(m.group(1)): out.append((U(**{m.group(2).rstrip("s"): 1}), "count from the question", "question"))
    if same(100): out.append((U(), "constant 100", "constant"))
    return out
def _dfs_consts(n):
    if isinstance(n, ast.Constant): yield n.value
    elif isinstance(n, ast.UnaryOp): yield from _dfs_consts(n.operand)
    elif isinstance(n, ast.BinOp): yield from _dfs_consts(n.left); yield from _dfs_consts(n.right)
def _unit_eval(n, pick, it):
    if isinstance(n, ast.Expression): return _unit_eval(n.body, pick, it)
    if isinstance(n, ast.Constant): return pick[next(it)]
    if isinstance(n, ast.UnaryOp): return _unit_eval(n.operand, pick, it)
    a = _unit_eval(n.left, pick, it); b = _unit_eval(n.right, pick, it)
    if a is None or b is None: return None
    da, db = dict(a[0]), dict(b[0])
    if isinstance(n.op, (ast.Add, ast.Sub)): return (a[0], None) if a[0] == b[0] else None
    sign = 1 if isinstance(n.op, ast.Mult) else -1; r = dict(da)
    for k, v in db.items(): r[k] = r.get(k, 0) + sign * v
    if sign == -1 and b[1] == "constant 100" and r.get("pct", 0) > 0: r["pct"] -= 1
    return (U(**r), None)
def run_calculation(expr, question, evid):
    """Validate a calculation against its sources: operands come from the evidence or the question, the units combine to an amount in Rs,
    and every requested money field is used. Apply the retrieved policy to late-payment totals and tuition refunds."""
    rec = dict(expression=expr, status="rejected", value=None, operands=[], sources={}, readings=[])
    try:
        tree = ast.parse(expr.replace(",", "").replace("%", "/100").strip(), mode="eval"); ops = list(_dfs_consts(tree.body)); val = safe_calc(expr)
    except Exception as e: rec["reason"] = f"invalid expression: {e}"; return rec
    rec["operands"] = ops
    asked = requested_fee_fields(question)
    late_payment, refund = None, None
    if requests_tuition_refund_amount(question, asked):
        if asked != ["tuition"]:
            rec["reason"] = "the withdrawal percentage applies to tuition only"
            return rec
        refund, reason = withdrawal_refund_details(question, evid)
        if refund is None:
            rec["reason"] = reason
            return rec
        rec["withdrawal_refund"] = refund
        if round(val, 2) != round(refund["total"], 2):
            rec["reason"] = f"the applicable {refund['rate_percent']:g}% tuition refund is Rs {refund['total']:g}"
            return rec
    elif requests_late_payment_total(question, asked):
        late_payment, why = late_payment_details(question, asked, evid)
        if late_payment is None:
            rec["reason"] = why
            return rec
        rec["late_payment"] = late_payment
        if round(val, 2) != round(late_payment["total"], 2):
            rec["reason"] = (f"the late-payment total is Rs {late_payment['total']:g}, including "
                             f"Rs {late_payment['late_fee']:g} for {late_payment['billable_weeks']} billable week(s)")
            return rec

    zero_refund = refund is not None and refund["rate_percent"] == 0 and val == 0 and isinstance(tree.body, ast.Constant)
    if zero_refund:
        facts = [[(U(Rs=1), "no refund", refund["policy_source"])]]
    elif refund:
        facts = [refund_operand_facts(o, refund) for o in ops]
    else:
        facts = [operand_facts(o, question, evid) for o in ops]
    if late_payment:
        for operand, readings in zip(ops, facts):
            if operand == late_payment["billable_weeks"]:
                readings.insert(0, (U(week=1), "billable weeks from the question", "question"))
    if any(not fs for fs in facts): rec["reason"] = f"operand(s) {[o for o, fs in zip(ops, facts) if not fs]} not found in the evidence or the question"; return rec
    best = None
    for pick in itertools.product(*[fs[:6] for fs in facts]):
        res = _unit_eval(tree, [(p[0], p[1]) for p in pick], iter(range(len(pick))))
        if res is None or res[0] != U(Rs=1): continue
        if not zero_refund and any(lab not in {p[1] for p in pick} for lab in asked): continue
        if refund and not any(p[2] == refund["policy_source"] for p in pick):
            continue
        if late_payment:
            if any((U(Rs=1), field, late_payment["fee_source"]) not in pick for field in asked):
                continue
            if late_payment["billable_weeks"] and (U(Rs=1, week=-1), "amount", late_payment["policy_source"]) not in pick:
                continue
        best = pick; break
    if best is None: rec["reason"] = f"no reading of the operands from their source fields gives an amount in Rs using the fields named in the question {asked}"; return rec
    rec.update(status="ok", value=int(val) if float(val).is_integer() else round(val, 2), readings=[dict(operand=o, unit=dict(p[0]), field=p[1], source=p[2]) for o, p in zip(ops, best)],
               sources={str(o): [p[2]] for o, p in zip(ops, best)}); return rec

FMT_CALC = ('Return JSON: {"answer": string, "cited_ids": [string], "action": "answer"|"abstain", "calculation": string}. '
            'In "calculation" put ONE arithmetic expression (digits and + - * / ( ) only, e.g. 150000*0.5) that gives the final amount requested, using values from the evidence or the question. '
            'For tuition withdrawal, apply the rate for the stated timing and programme. Enter "0" if the policy gives no tuition refund. '
            'State the final payable total or tuition refund with currency in the answer itself. Leave calculation empty for other lookups or non-answers.')

def generate(q, evid, prior=(), feedback="", strict=False, calc=False):
    extra = ("EARLIER FINDINGS: " + " | ".join(prior) + "\n" if prior else "") + feedback
    sysm = SYS + (" Be strict: include only statements that are directly stated in the evidence (or simple arithmetic on it); otherwise abstain." if strict else "")
    r = llm(build_prompt(q, evid, extra, FMT_CALC if calc else None), sysm, 400)
    reply = answer_payload(r)
    if reply["execution_status"] != "ok":
        return dict(reply, cited=[], calc=None)
    act, ans = reply["action"], reply["answer"]
    # Clarification is decided before synthesis by the planner or the unresolved hop.
    if act == "clarify" or (asks_for_detail(ans) and is_fact_free_reply(ans) and len(reply_units(ans)) == 1):
        return dict(answer=NO_HOP_ANSWER, action="abstain", cited=[], calc=None, rejected_clarification=ans)
    expr = as_str(r.get("calculation")) if calc and act == "answer" else ""; crec = None
    if expr.strip() == "0" or (re.search(r"\d", expr) and re.search(r"[-+*/%]", expr)):
        crec = call_tool("calculator", run_calculation, expr, q, evid)
        if crec["status"] == "ok" and crec.get("withdrawal_refund"):
            bare_amount = re.fullmatch(rf"(?:Rs\.?|INR|₹)?\s*({AMOUNT})\.?", ans, re.I)
            if bare_amount and float(bare_amount[1].replace(",", "")) == crec["value"]:
                ans = f"The tuition refund is Rs {bare_amount[1]}."
        if crec["status"] == "ok" and crec["value"] in rs_amounts(ans) and not shown_calculation(ans, crec):
            ans += f" [Calculated: {expr} = {crec['value']}]"
    return dict(answer=ans, cited=as_list(r.get("cited_ids")), action=act, calc=crec, execution_status="ok")
''')

lib(r'''def agent_core(q, planner=True, tools=("sparse", "dense", "table"), max_cycles=3):
    """Plan -> (retrieve -> read) per required hop, in order -> synthesise. A hop starts only when the hop it depends on is resolved.
    Hard cap of 3 planning/retrieval cycles. Verification is added in Task 4."""
    STAGE["name"] = "agent"
    max_cycles = max(1, min(int(max_cycles), 3))
    trace = dict(query=q, cycles=[], sanitiser_flags=[], notes=[], hops=[], generator_evidence=[], generator_findings=[])
    named_lookup = named_table_request(q, q)
    plan = plan_query(q) if planner else dict(qtype="factual", tools=list(tools), subquestions=[q], clarification="", source="fixed routing (planner, slot rules and dependency templates disabled)")
    trace["plan"] = plan
    chain = chain_template(q) if planner else None
    if planner:
        proposed = plan["clarification"].strip()
        detail = missing_user_detail(q) if not chain else ""
        default_request = slot_check(q, detail)
        proposal_valid = matches_clarification(detail, proposed)
        ask = default_request or (proposed if proposal_valid else "")
        sources = early_clarification_sources(q, detail) if ask else []
        if proposed or ask:
            trace["early_clarification"] = dict(proposed_question=proposed, missing_input=detail or None,
                                                proposal_accepted=bool(proposal_valid and sources),
                                                deferred_to_hops=bool(proposed and chain), supporting_ids=sources)
        if sources:
            trace.update(stop_reason="clarification_requested" if proposal_valid else "clarification_slot_rule",
                         iterations=0, clarification_question=ask, clarification_input=detail, clarification_hop=None,
                         clarification_evidence_ids=sources)
            return dict(answer=ask, action="clarify", cited=[], evidence=[], trace=trace, calc=None)
        if plan["qtype"] == "ambiguous" or (plan["qtype"] == "factual" and proposed):
            plan.update(planner_qtype=plan["qtype"], qtype="factual", subquestions=[q],
                        source=plan["source"] + " + continue after clarification check")
    distinct_steps = {}
    for subquestion in plan["subquestions"]:
        key = " ".join(subquestion.strip().rstrip("?.!").casefold().split())
        if key:
            distinct_steps.setdefault(key, subquestion.strip())
    plan["subquestions"] = list(distinct_steps.values())[:3]
    plan["tools"] = [t for t in plan["tools"] if t in tools]
    uses_table = named_lookup or (re.search(TABLE_TRIGGER[0], q, re.I) and re.search(TABLE_TRIGGER[1], q, re.I))
    if uses_table and "table" in tools and "table" not in plan["tools"]:
        plan["tools"].append("table")
    if not [t for t in plan["tools"] if t != "table"]: plan["tools"] += [t for t in ("sparse", "dense") if t in tools]
    incomplete_plan = plan["qtype"] == "multihop" and len(plan["subquestions"]) < 2
    if incomplete_plan:
        chain = None
    if chain:
        plan.setdefault("planner_qtype", plan["qtype"])
        plan.update(subquestions=[h["sub"] for h in chain],
                    hop_tools=[h["tools"] for h in chain], qtype="multihop",
                    source=plan["source"] + " + dependency template")
    if incomplete_plan:
        trace.update(stop_reason="incomplete_multihop_plan", iterations=0)
        trace["notes"].append("A multi-hop answer requires at least two distinct, nonempty sub-questions.")
        return dict(answer=NO_HOP_ANSWER, action="abstain", cited=[], evidence=[], trace=trace, calc=None)
    cap = min(2 if plan["qtype"] == "unanswerable" else 3, max_cycles); subs = plan["subquestions"][:3] or [q]; hop_tools = (plan.get("hop_tools") or [None] * 3)
    hops = [dict(hop=i + 1, subquestion=sq, required=True, depends_on=(i if i else None),
                 tools=hop_tools[i], requirement=chain[i].get("requirement") if chain else None,
                 found=False, finding="", attempts=0, evidence_ids=[]) for i, sq in enumerate(subs)]
    per_hop = [[] for _ in hops]; accepted = {}; step = dict(found=False, missing=""); i = 0
    for cyc in range(1, cap + 1):
        h = hops[i]; prev = hops[i - 1]["finding"] if i else ""
        rq = h["subquestion"] + (" " + prev if prev else "") + (" " + step["missing"] if h["attempts"] and step.get("missing") else "")
        base = [t for t in (h["tools"] or plan["tools"]) if t in tools] or [t for t in plan["tools"] if t in tools]; cyc_tools = list(base)
        if h["attempts"] > 0: cyc_tools += [t for t in ("sparse", "dense") if t in tools and t not in cyc_tools]
        lookup_question = q if len(hops) == 1 or h["requirement"] == "table" else h["subquestion"]
        table_only = h["requirement"] == "table" or base == ["table"]
        detail = missing_user_detail(q, h["subquestion"], h["requirement"], table_only=table_only)
        lookup = (table_only or (not h["requirement"] and named_table_request(lookup_question, q))
                  or (len(hops) == 1 and detail in TABLE_DETAILS))
        lookup_ids = required_lookup_ids(lookup_question, q) if lookup else None
        lists, used = [], []
        for t in cyc_tools:
            tool_query = rq
            if t == "table" and named_lookup and len(hops) == 1:
                tool_query = q
            elif t == "table" and q not in rq:
                tool_query = f"{rq} Original request: {q}"
            res = run_tool(t, tool_query, trace["sanitiser_flags"]); lists.append(res)
            used.append(dict(tool=t, input=tool_query, output=[ekey(c).rstrip("|") for c in res], statuses=sorted({c.get("status", "ok") for c in res})))
        if (lookup or named_lookup) and any(u["tool"] == "table" and "not_found" in u["statuses"] for u in used):
            lookup_ids = []
        per_hop[i] = merge_round_robin([merge_round_robin(lists, 8), per_hop[i]], 8)
        if lookup_ids and "table" not in cyc_tools:
            indexed = indexed_lookup_fields(per_hop[i], lookup_ids)
            per_hop[i] = merge_round_robin([indexed + per_hop[i]], 8)
        read_ev = per_hop[i]
        prior = [x["finding"] for x in hops[:i]]
        use_table_value = (h["requirement"] == "table" and i > 0
                           and hops[i - 1]["requirement"] == "withdrawal_rate"
                           and requests_tuition_refund_amount(q, requested_fee_fields(q))
                           and any(tool["tool"] == "table" and tool["output"] == lookup_ids
                                   and tool["statuses"] == ["ok"] for tool in used))
        step = step_read(h["subquestion"], read_ev, prior, lookup_ids, user_question=q,
                         requirement=h["requirement"], dependent=len(hops) > 1,
                         use_table_value=use_table_value)
        needs_input = detail and clarification_sources(detail, q, h["subquestion"], read_ev)
        repeated_finding = any(toks(candidate) == toks(finding) for candidate in (step["finding"], step["sub_answer"])
                               if candidate for finding in prior)
        h["attempts"] += 1
        h["found"] = step["found"] and not repeated_finding and not needs_input
        h["finding"] = step["finding"] if h["found"] else ""
        h["evidence_ids"] = step["evidence_ids"] if h["found"] else []
        if h["found"]:
            records = {ekey(c).rstrip("|"): c for c in read_ev}
            for cid in h["evidence_ids"]:
                accepted.setdefault(cid, records[cid])
        if repeated_finding:
            step["missing"] = "A distinct finding that answers this step instead of repeating an earlier finding."
        elif needs_input:
            step["missing"] = "A user input is needed for this step. " + CLARIFICATION_QUESTIONS[detail][0]
        elif not h["found"] and not step["missing"]:
            step["missing"] = "A nonempty finding supported by evidence from this hop."
        finding_origin = step.get("finding_origin", "reader")
        trace["cycles"].append(dict(cycle=cyc, hop=h["hop"], required=h["required"], depends_on=h["depends_on"], attempt=h["attempts"], subquestion=h["subquestion"], requirement=h["requirement"], retrieval_query=rq, tools=used,
                                    evidence_sent_to_reader=[ekey(c).rstrip("|") for c in read_ev] if finding_origin == "reader" else [],
                                    sub_answer=step["sub_answer"], found=h["found"], missing=step["missing"], finding_origin=finding_origin,
                                    finding=h["finding"], finding_evidence_ids=h["evidence_ids"], required_lookup_ids=lookup_ids,
                                    execution_status=step["execution_status"]))
        if step["needs_clar"]:
            cited_current = [c for c in per_hop[i] if ekey(c).rstrip("|") in step["clarification_evidence_ids"]]
            valid_request = not h["found"] and matches_clarification(detail, step["clar"])
            sources = clarification_sources(detail, q, h["subquestion"], cited_current) if valid_request else []
            trace["cycles"][-1]["clarification"] = dict(question=step["clar"], missing_input=detail or None,
                                                       cited_ids=step["clarification_evidence_ids"],
                                                       supporting_ids=sources, accepted=bool(sources))
            if sources:
                trace.update(stop_reason="clarification_after_evidence", iterations=len(trace["cycles"]), hops=hops,
                             clarification_question=step["clar"], clarification_input=detail, clarification_hop=h["hop"],
                             clarification_evidence_ids=sources)
                return dict(answer=step["clar"], action="clarify", cited=[], evidence=read_ev, trace=trace, calc=None)
        if h["found"]: i += 1
        if i == len(hops): break
    complete = i == len(hops); trace.update(iterations=len(trace["cycles"]), hops=hops)
    candidates = merge_round_robin(per_hop, 10)
    if not complete:
        trace.update(stop_reason="dependency_unresolved" if len(hops) > 1 else "max_cycles_reached_evidence_insufficient",
                     unresolved_hop=hops[i]["hop"])
        if step["execution_status"] != "ok":
            trace.update(stop_reason="reader_execution_failure", execution_status=step["execution_status"])
            return dict(failed_answer(step["execution_status"]), cited=[], evidence=candidates, trace=trace, calc=None)
        return dict(answer=NO_HOP_ANSWER, action="abstain", cited=[], evidence=candidates, trace=trace, calc=None)
    if len(accepted) > 10:
        trace["stop_reason"] = "synthesis_evidence_limit"
        return dict(answer=NO_HOP_ANSWER, action="abstain", cited=[], evidence=candidates, trace=trace, calc=None)
    extra_evidence = [c for c in candidates if ekey(c).rstrip("|") not in accepted]
    final_ev = (list(accepted.values()) + extra_evidence)[:10]
    findings = [h["finding"] for h in hops] if len(hops) > 1 else []
    trace.update(stop_reason="plan_complete", generator_evidence=[ekey(c).rstrip("|") for c in final_ev],
                 generator_findings=findings)
    g = generate(q, final_ev, findings, calc=True)
    if g.get("execution_status", "ok") != "ok":
        trace.update(stop_reason="synthesis_execution_failure", execution_status=g["execution_status"])
    if "rejected_clarification" in g:
        trace.update(stop_reason="clarification_rejected_at_synthesis", rejected_synthesis_question=g.pop("rejected_clarification"))
    g.update(evidence=final_ev, trace=trace); return g

def show_trace(q, r):
    t = r["trace"]; print("=" * 100); print("QUERY :", q); print("CLASS :", t["plan"]["qtype"], f"(from {t['plan'].get('source')})", "| required hops:", [h["subquestion"][:70] for h in t.get("hops", [])] or t["plan"]["subquestions"], "| tools:", t["plan"]["tools"])
    for c in t["cycles"]:
        print(f"  cycle {c['cycle']} (hop {c['hop']}, required={c['required']}, depends on hop {c['depends_on']}, attempt {c['attempt']}): {c['subquestion'][:90]!r}"); print(f"    retrieval query: {c['retrieval_query'][:150]!r}")
        for u in c["tools"]: print(f"    tool {u['tool']:6s} status={u['statuses']} -> {u['output']}")
        if c.get("finding_origin") == "structured_table":
            print("    accepted the exact tuition field directly from the structured table result")
        else:
            print(f"    evidence sent to reader: {c['evidence_sent_to_reader']}"); print(f"    reader: found={c['found']} sub_answer={c['sub_answer'][:140]!r}")
        if c["found"]:
            print(f"    accepted finding: {c['finding']} | evidence: {c['finding_evidence_ids']}")
        if c["required_lookup_ids"] is not None:
            print(f"    lookup targets: {c['required_lookup_ids']} | accepted source fields: {c['finding_evidence_ids']}")
        if clarification := c.get("clarification"):
            print(f"    clarification accepted={clarification['accepted']}: {clarification['question']!r} | supporting evidence: {clarification['supporting_ids']}")
    for note in t["notes"]: print("PLAN NOTE:", note)
    if t.get("clarification_question"):
        print("CLARIFICATION:", t["clarification_question"], "| missing input:", t["clarification_input"],
              "| hop:", t["clarification_hop"], "| policy references:", t["clarification_evidence_ids"])
    print("ITERATIONS:", t["iterations"], "| STOP:", t["stop_reason"], "| evidence sent to generator:", t.get("generator_evidence"), "| sanitiser removed:", t["sanitiser_flags"][:2])
    print("ANSWER:", r["action"], "|", r["answer"][:260], "| calc:", r.get("calc") and (r["calc"].get("status"), r["calc"].get("value")))
''')

run(r'''# Table tool: the special cases are shown with their status so the reader can see what the tool really returned.
for qq in ["What is the tuition fee for MBA?", "What is the tuition fee for B.Tech Civil?", "What are the hostel fees for MBA and PhD students?", "What is the maximum duration of the M.Tech programme?",
           "What is the fee for B.Tech?", "How much is the MBA fee?"]:
    out = tool_table(qq); print(f"{qq!r}\n   ->", [(c["chunk_id"], c["field"], c["status"]) for c in out][:6], "...\n")''')

run(r'''# Representative traces (agent without the verifier): table lookup, single hop, dependent multi-hop, clarification, conflict, out of scope, unknown programme
DEMO = {}
for qid in ["F4", "F2", "M1", "M2", "M3", "M4", "A3", "A4", "C1", "C4", "U3", "U1"]:
    q = BK.set_index("qid").question[qid]; reset(); DEMO[qid] = agent_core(q); show_trace(f"[{qid}] " + q, DEMO[qid])
reset(); DEMO["H3"] = agent_core(HK.set_index("qid").question["H3"]); show_trace("[H3, held-out multi-hop] " + HK.set_index("qid").question["H3"], DEMO["H3"])
for tag, qq in [("X1", "What is the tuition fee for B.Tech Civil?"), ("X2", "What is the hostel fee for MBA and PhD students?")]:
    reset(); DEMO[tag] = agent_core(qq); show_trace(f"[{tag}] " + qq, DEMO[tag])
json.dump({k: v["trace"] for k, v in DEMO.items()}, open(f"{OUT}/task3_traces.json", "w"), indent=1, default=str)''')

obs(r'''stops = pd.Series([v["trace"]["stop_reason"] for v in DEMO.values()]).value_counts().to_dict()
ok_demo = {q: is_correct(item(q), result) for q, result in DEMO.items() if q in set(BK.qid) | set(HK.qid)}
good = [q for q, v in ok_demo.items() if v]; bad = [q for q, v in ok_demo.items() if not v]
multi = {q: [c["found"] for c in DEMO[q]["trace"]["cycles"]] for q in ("M1", "M2", "M3", "M4", "H3") if q in DEMO}
nh = {q: len(DEMO[q]["trace"].get("hops", [])) for q in DEMO}
display(Markdown(f"""**Observed in this run.** {len(DEMO)} complete traces are printed above (benchmark items, the held-out multi-hop item H3, and two programme edge cases X1 and X2). Stop reasons over these traces: {stops}. Draft answers (before verification) judged by the Task 2 rubric: correct {good}, not correct {bad}. Hop results of the dependent questions (found per cycle): {multi}.

**Reading the traces.** The hop counts in this run were {nh}. A hop starts after its predecessor resolves and uses that finding in retrieval. The tuition refund needs the applicable withdrawal rule and the student's programme fee. The medical attendance case needs the applicable condonation rule, certificate deadline and exam attendance requirement. The trace shows the exact evidence IDs for each accepted finding and the IDs sent to synthesis. `clarification_after_evidence` records the missing user input and its evidence. `dependency_unresolved` records an abstention at the cycle limit. The table calls for X1 (B.Tech Civil) and X2 (MBA and PhD) report `not_found` for an unavailable programme.

**Where planning helps and where it costs.** Planning helps for questions that need a table value and a rule, and for questions that must be clarified before any retrieval. It adds LLM calls (planner, one reader call per hop, synthesis), which a single RAG call does not need for a single fact lookup. The slot rules and the planner can misroute a question, and a wrong route gives a wrong behaviour.

**Limitations.** The small model still plans queries outside the policy dependencies recognised by the controller. Those plans can miss a required step. The passage and clarification checks cover the wording and decision inputs of this corpus. They may miss a new policy condition or unfamiliar phrasing. Retrieval must still surface the relevant sections within the cycle cap. **Improvement.** Test the router and these checks on held-out wording and revised policies with human-reviewed decisions."""))''')
