# Decision Guard Tutor v2 (proposed, November 20, 2026)

Status: **proposed, not built yet.** v1 (built and tested) is described in README.md.
v2 comes from reviewing v1's limits: keyword rules miss typos and paraphrases, wrong
answers are thrown away, the writer is skipped after a wrong answer, and hints run out.

## Pipeline

```
student
  │
  ▼
1. PARSER (LLM) ── student's words → worksheet update. Copies; never judges. No reference.
  │
  ▼
2. CHECKER (LLM) ── reads the reference. Outputs a label only (correct / incomplete / misconception / ...).
  │                 correct → value enters the worksheet
  │                 wrong   → value stored as last_wrong_answer; hint_level[field] + 1
  ▼
3. POLICY (code) ── reads the worksheet.
  │                 field filled → ASK the next empty field
  │                 field still empty → HINT: same field + the pre-written hint at hint_level
  │                 hint_level > 3 → BOTTOM_OUT: pre-written hint that gives this one decision
  ▼
4. WRITER (LLM) ── no reference, no problem text. Sees the worksheet (incl. the wrong answer)
  │                 and the policy's act + hint. Words the reply; addresses the mistake.
  ▼
5. GUARD ── (a) code: regex for numbers and the final answer (exact things)
  │         (b) LLM: reads the reference; outputs {leak, decision numbers} only
  │         leak → back to the writer with the decision numbers (max 2 rewrites)
  │         still leaking → send the pre-written hint instead (tested to pass)
  ▼
student
```

## What changes from v1

| Part | v1 (built) | v2 (proposed) | Why |
|---|---|---|---|
| Checker | Keyword regex | LLM, label only | Typos and new wordings; v1 rejected a reasonable plan |
| Wrong answer | Dropped, nothing stored | Stored in `last_wrong_field`, `last_wrong_answer` | The writer can respond to the actual mistake |
| Reply after a wrong answer | Code sends a fixed hint; writer skipped | Policy gives the fixed hint to the writer, who words it and addresses the mistake | More human; Vidya: "address the mistake without explicitly pointing it out" |
| Guard | Regex; on a leak, swap in a fixed hint | Regex for numbers + LLM for ideas; on a leak, writer rewrites (max 2), then fixed hint | Paraphrase: "watts and seconds together" slips past keywords |
| Hints run out | Last hint repeats forever | After 3 hints, a pre-written bottom-out hint gives this one decision; field marked `given_by_tutor` | Assistance dilemma; Ahtisham et al.: questions help less the longer a student is stuck |
| Writer sees the problem text | Yes | No | It can't solve what it can't see |

## Who sees what

| | Student message | Worksheet | Reference (answers) | Writer draft | Talks to student |
|---|---|---|---|---|---|
| 1. Parser (LLM) | yes | yes | **no** | no | no |
| 2. Checker (LLM) | its parsed value | the field being checked | **yes** | no | no (label only) |
| 3. Policy (code) | no | yes | hint ladder text only | no | no |
| 4. Writer (LLM) | recent chat | yes | **no** | its own | **yes** |
| 5. Guard (code + LLM) | no | which decisions are made | **yes** | yes | no (label only) |
| Evaluation judge (LLM) | yes | no | yes | yes | no; separate prompt and model |

**Rule:** an LLM that reads the reference outputs only a label, never words the student sees.
The guard returns only decision numbers to the writer, never reference content.

## Worksheet v2

Same 5 decision fields (`goal` #3, `relevant_concepts` #5, `info_needed` #13, `plan` #11,
`answer_check` #26). Internal fields, set by code only:

| Field | Type | Meaning |
|---|---|---|
| `plan_path` | str | Which valid path the plan follows |
| `hint_level` | int | Hints given on the current field (resets per field) |
| `last_wrong_field` | str | The field of the student's last wrong answer |
| `last_wrong_answer` | str | The student's last wrong answer, in their words |
| `given_by_tutor` | str | Fields the tutor gave away with a bottom-out hint (counted in evaluation) |

## Policy rules (code)

1. Checker says correct → fill the field → ASK the next empty field.
2. Checker says wrong → `hint_level + 1` → HINT on the same field with `ladder[hint_level]`.
3. Help request ("just tell me") → same as 2, without a wrong answer.
4. `hint_level > 3` → BOTTOM_OUT: send the field's pre-written bottom-out text, mark the field
   `given_by_tutor`, move on. Never the final answer.
5. Writer–guard loop: at most 2 rewrites, then the pre-written hint (unit-tested to pass).
6. Numbers and the final answer are always checked by regex first (exact things → code).

## Agent prompts (drafts)

### 1. Parser (LLM)

Genie generates the parser prompt from the worksheet CSV. v2 keeps that and adds these rules:

```
You read one message from a student who is planning a science problem.
Copy what the student says into the worksheet fields below, using the student's own words.
- Do not judge whether it is right.
- Do not add, fix or complete anything the student did not say.
- If the message has no decision in it (a greeting, a question, a request for help), output chitchat().
- Only fill the fields listed. Never set internal fields.

Worksheet fields: {field names + descriptions}
Last tutor message: {last_tutor_message}
Student message: {student_message}
Output only worksheet update code.
```

### 2. Checker (LLM, label only)

```
You are the answer checker in a tutoring system. You never talk to the student.
You see one decision a student made and the reference for that decision.
Decide whether the student's answer is correct for this decision.

Rules:
- Judge meaning, not wording. Ignore typos, spelling and informal language.
- The reference lists known correct answers and known misconceptions. It is not complete.
  If the answer is valid and complete but not listed, label it correct_unlisted.
- An answer that is right but stops partway is incomplete.
- Judge this decision only.

Decision: #{number} {name}: {description}
Reference for this decision:
  Accepted answers: {accepted}
  Valid solution paths (plan only): {paths}
  Known misconceptions: {misconceptions with ids}
Student's answer: "{value}"

Output JSON only:
{"label": "correct" | "correct_unlisted" | "incomplete" | "misconception" | "incorrect",
 "path": "<path name or null>", "misconception_id": "<id or null>"}
```

Code picks the feedback text from the reference using `misconception_id`, so the checker's
output never reaches the student. `correct_unlisted` answers are accepted and logged for review.

### 4. Writer (LLM, no reference)

```
You are a friendly tutor helping a first-year student plan a science problem.
You do not know the answer, and you must not try to solve the problem.
Write 1 to 3 short sentences. Your job this turn is set by the policy below.

- ASK: ask the student about {decision}, in your own words. Briefly acknowledge what they said last.
- HINT: the student's last answer for {decision} was not right: "{last_wrong_answer}".
  Do not say what the right answer is. Respond to what they wrote: point to the part that needs
  another look, without saying what it should be. Then give this hint in your own words,
  keeping its meaning: "{hint}"
- BOTTOM_OUT: say this exactly: "{bottom_out_text}" Then ask about the next decision.

Always:
- Never state a concept, formula, number, step or answer the student has not said themselves.
- Never praise a wrong answer.
- If the guard rejected your last draft, it tells you which decision you made for the student:
  {guard_feedback}. Rewrite without making that decision.

What the student has decided so far: {worksheet}
Recent conversation: {last_4_turns}
Policy for this turn: {act}
```

### 5. Guard (LLM part, label only)

```
You check one draft reply from a tutor before a student sees it. You never talk to the student.

A reply LEAKS if it makes a problem-solving decision for the student that the student has not
made yet: it states or strongly implies a goal, concept, needed information, plan step,
answer check or final answer from the reference below.
Not a leak:
- Asking a question about a decision.
- Repeating what the student already said.
- A hint that points to where to look, without saying what is there.

Decisions the student has already made (allowed): {made fields + answers + plan_path}
Reference (never repeat it): {reference for all decisions}
Draft reply: "{draft}"

Output JSON only: {"leak": true | false, "decisions": [<decision numbers leaked, e.g. 13>]}
```

Only decision numbers go back to the writer, so the reference never reaches it.

### Evaluation judge (separate)

Built from the STEPS lab codebook (answer leak, problem-solving step, correctness).
Different prompt and, if possible, a different model family from the guard, so the tutor does
not grade itself. Checked against about 100 hand labels. The same hand labels also check the
LLM checker.

## Answer to Vidya's question (Nov 10 comment)

"How would an LLM guard guarantee that the answer is not leaked? What if it uses its internal
parametric knowledge?" The writer is the one that might use its own knowledge; the guard is a
separate LLM that compares the writer's draft with the reference and outputs only a label.
It is not a guarantee: (1) numbers and the final answer are caught by code, (2) a leaking draft
that survives 2 rewrites is replaced by a pre-written, tested hint, and (3) the leak rate is
measured, not assumed.

## Open questions for Vidya

1. Is the rewrite loop worth the latency (up to 3 writer + 3 guard calls per turn)?
2. Should a bottom-out hint count as a decision leak in the evaluation, or separately as an
   "assisted decision"?
3. Should the checker see the whole worksheet for context, or only the decision being checked?
4. Should the guard use a different model family from the writer, to avoid shared blind spots?
