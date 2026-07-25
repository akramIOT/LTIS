# -*- coding: utf-8 -*-
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.units import inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT, TA_CENTER
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
                                 TableStyle, HRFlowable, KeepTogether)
from reportlab.lib import colors

OUT = "LTIS_trajectory_eval_technical_specification.pdf"

doc = SimpleDocTemplate(
    OUT, pagesize=LETTER,
    topMargin=0.85*inch, bottomMargin=0.85*inch,
    leftMargin=0.9*inch, rightMargin=0.9*inch,
    title="Loop Trajectory Integrity Score (LTIS) - Technical Specification",
    author="Akram Sheriff, Jonathan Aldrich",
)

styles = getSampleStyleSheet()

title_style = ParagraphStyle('TitleCustom', parent=styles['Title'], fontName='Helvetica-Bold',
                              fontSize=16.5, leading=20, spaceAfter=4, alignment=TA_LEFT)
subtitle_style = ParagraphStyle('Subtitle', parent=styles['Normal'], fontName='Helvetica-Oblique',
                                 fontSize=11, leading=14.5, spaceAfter=10, textColor=colors.HexColor('#333333'))
meta_style = ParagraphStyle('Meta', parent=styles['Normal'], fontName='Helvetica', fontSize=9.3,
                             leading=12.5, textColor=colors.HexColor('#555555'), spaceAfter=2)
h1 = ParagraphStyle('H1', parent=styles['Heading1'], fontName='Helvetica-Bold', fontSize=12.5,
                     leading=16, spaceBefore=15, spaceAfter=6, textColor=colors.HexColor('#1a1a1a'))
h2 = ParagraphStyle('H2', parent=styles['Heading2'], fontName='Helvetica-Bold', fontSize=10.6,
                     leading=13.5, spaceBefore=8, spaceAfter=4, textColor=colors.HexColor('#2a2a2a'))
body = ParagraphStyle('Body', parent=styles['Normal'], fontName='Helvetica', fontSize=9.9,
                       leading=14.1, alignment=TA_JUSTIFY, spaceAfter=7)
formula = ParagraphStyle('Formula', parent=styles['Normal'], fontName='Courier', fontSize=9.3,
                          leading=13.5, spaceBefore=4, spaceAfter=8, leftIndent=14,
                          textColor=colors.HexColor('#111111'), backColor=colors.HexColor('#f4f4f4'))
tablecell = ParagraphStyle('TCell', parent=styles['Normal'], fontName='Helvetica', fontSize=8.7, leading=11.5)
tablehead = ParagraphStyle('THead', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=8.9,
                            leading=11.5, textColor=colors.white)
refstyle = ParagraphStyle('Ref', parent=styles['Normal'], fontName='Helvetica', fontSize=9.1,
                           leading=12.8, leftIndent=14, firstLineIndent=-14, spaceAfter=4)
notep = ParagraphStyle('NoteP', parent=styles['Normal'], fontName='Helvetica-Oblique', fontSize=9.1,
                        leading=13, textColor=colors.HexColor('#444444'), spaceAfter=8)

def cell(text, head=False):
    return Paragraph(text, tablehead if head else tablecell)

def make_table(rows, colWidths, headerBg='#2f3e46'):
    t = Table(rows, colWidths=colWidths, repeatRows=1)
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor(headerBg)),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#bbbbbb')),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f6f6f6')]),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 5),
        ('RIGHTPADDING', (0,0), (-1,-1), 5),
    ]))
    return t

story = []

# ---------- Header ----------
story.append(Paragraph("Loop Trajectory Integrity Score (LTIS)", title_style))
story.append(Paragraph("A real-time, trajectory-based evaluation metric for loop engineering workflows &mdash; Technical Specification v0.1 (draft for review)", subtitle_style))
story.append(Paragraph("Akram Sheriff &nbsp;&middot;&nbsp; asheriff@andrew.cmu.edu", meta_style))
story.append(Paragraph("Jonathan Aldrich &nbsp;&middot;&nbsp; jonathan.aldrich@cs.cmu.edu", meta_style))
story.append(Paragraph("July 10, 2026", meta_style))
story.append(Spacer(1, 6))
story.append(HRFlowable(width="100%", thickness=0.8, color=colors.HexColor('#999999')))
story.append(Spacer(1, 10))

# ---------- Abstract ----------
story.append(Paragraph("Abstract", h1))
story.append(Paragraph("""
This specification proposes LTIS, a metric for scoring an agentic "loop" &mdash; a system that
discovers work, does it, verifies it, persists it, and reschedules itself without a human in the
inner cycle &mdash; while it is running, not after the fact. The design follows directly from the
research summary that accompanies this document: a loop's unit of work is a turn built from five
moves, per-turn correctness compounds silently across many turns, verification cannot be
self-reported by the agent that did the work, and the loop's real risks (verification debt,
comprehension rot, cognitive surrender, token blowout) live at the trajectory level rather than
the turn level. LTIS is a two-layer metric: a per-turn integrity score built from five weighted
move scores, and four running debt accumulators that persist across the loop's lifetime. I give
the scoring formulas, the anti-pattern detectors, a real-time computation architecture, and a
worked numerical example using the twenty-pull-request scenario described in the source paper.
""", body))

# ---------- 1. Motivation ----------
story.append(Paragraph("1. Motivation and Scope", h1))
story.append(Paragraph("""
Existing agent-trajectory evaluation practice &mdash; exact-match and in-order match against a
reference trajectory, step-level precision/recall of tool calls, geometric-mean LLM-judge scoring
across a (state, action) sequence &mdash; is built for tasks with a known-good reference
trajectory and a defined end. A loop engineering workflow has neither: it runs indefinitely, its
"correct" trajectory is not known in advance because the discovery step is supposed to find new
work each time, and its failure modes are structural (a move silently dropped) rather than purely
behavioral (a wrong tool call). LTIS borrows the step-scoring and geometric-mean ideas from
general trajectory eval, but replaces the reference-trajectory comparison with the five-move
structure the source paper already defines, and adds a debt-accumulation layer for risks that
only exist across many turns.
""", body))
story.append(Paragraph("""
Scope: this specification covers scoring and real-time alerting for a single running loop. It
does not cover offline benchmark construction, cross-loop comparison, or reward shaping for
training a generator or evaluator model &mdash; those are natural follow-on work, noted in
Section 10.
""", body))

# ---------- 2. Terminology ----------
story.append(Paragraph("2. Terminology", h1))
story.append(Paragraph("Terms below are used as defined in the source working note and adopted as-is for this specification.", body))
term_rows = [
    [cell("Term", True), cell("Meaning", True)],
    [cell("Loop"), cell("A system that discovers, does, verifies, persists, and reschedules work without a human in the inner cycle.")],
    [cell("Turn"), cell("One pass through the five moves; the unit LTIS scores.")],
    [cell("Trajectory"), cell("The ordered sequence of turns a loop has executed since its last reset or human review checkpoint.")],
    [cell("Generator"), cell("The agent that produces work (writes code, drafts a fix).")],
    [cell("Evaluator"), cell("A structurally separate agent/model instance that judges the generator's output; never the same instance.")],
    [cell("Move"), cell("One of five steps in a turn: discovery, handoff, verification, persistence, scheduling.")],
]
story.append(make_table(term_rows, colWidths=[1.15*inch, 4.75*inch]))
story.append(Spacer(1, 8))

# ---------- 3. Design principles ----------
story.append(Paragraph("3. Design Principles", h1))
story.append(Paragraph("Four principles carried directly from the source paper's claims constrain the design below.", body))
dp_rows = [
    [cell("#", True), cell("Principle", True), cell("Source claim it operationalizes", True)],
    [cell("P1"), cell("Score five move dimensions per turn, not one pass/fail outcome."), cell("A loop fails when any one of five moves is skipped or done badly.")],
    [cell("P2"), cell("Aggregate with a geometric mean, weighted toward verification."), cell("Verification is the easiest move to cut and the least affordable to skip.")],
    [cell("P3"), cell("Verification score must come from a model instance distinct from the generator, and must act on the artifact, not just read it."), cell("An agent grading its own work defaults to praise; tuning a separate evaluator to be skeptical is far more tractable.")],
    [cell("P4"), cell("Track four debt accumulators separately from the per-turn score, on a rolling window that does not get diluted by an average."), cell("Verification debt, comprehension rot, cognitive surrender, and token blowout accrue silently and reinforce one another across many turns.")],
]
story.append(make_table(dp_rows, colWidths=[0.4*inch, 2.15*inch, 3.35*inch]))
story.append(Spacer(1, 8))

# ---------- 4. Metric architecture ----------
story.append(Paragraph("4. Metric Architecture", h1))
story.append(Paragraph("4.1 Per-turn move scores", h2))
story.append(Paragraph("""
Each completed turn t produces five raw scores in the range 0 to 1, each computed by the
evaluator, never self-reported by the generator:
""", body))
move_rows = [
    [cell("Score", True), cell("Move", True), cell("What it measures / how it's computed", True)],
    [cell("D_t"), cell("Discovery"), cell("Precision of surfaced work against a sampled ground truth from the same signal sources the loop reads (CI failures, issue tracker, recent commits). Penalized for missed high-priority items and for re-surfacing already-tracked work.")],
    [cell("H_t"), cell("Handoff"), cell("1.0 if the turn's work landed in its own isolated worktree with zero cross-write collisions; degraded per detected collision when agents ran concurrently.")],
    [cell("V_t"), cell("Verification"), cell("Pass rate on the evaluator's checklist: did it run (not just read), were tests executed with real output, were skipped edge cases caught, does behavior match the ticket. Computed only by the separate evaluator instance.")],
    [cell("P_t"), cell("Persistence"), cell("1.0 if state was durably written outside the context window (state file, board, ticket) and is readable next turn without re-derivation; penalized for any silent context-only memory.")],
    [cell("S_t"), cell("Scheduling"), cell("1.0 if the turn was triggered by a standing automation (timer or event) rather than a human manually re-invoking the loop.")],
]
story.append(make_table(move_rows, colWidths=[0.55*inch, 0.9*inch, 4.45*inch]))
story.append(Spacer(1, 8))

story.append(Paragraph("4.2 Turn Integrity Score (TIS)", h2))
story.append(Paragraph("""
The five move scores combine into a single per-turn score using a weighted geometric mean. The
geometric mean is chosen deliberately over an arithmetic mean: it collapses toward zero when any
one dimension collapses, which is the direct scoring analogue of "drop any one of the five moves
and the loop does not turn." Verification carries double weight, consistent with Principle P2.
""", body))
story.append(Paragraph(
    "TIS(t) = [ D_t &middot; H_t &middot; V_t&sup2; &middot; P_t &middot; S_t ] ^ (1/6)",
    formula))
story.append(Paragraph("""
(Weights wD=wH=wP=wS=1, wV=2, sum of weights = 6; general form allows re-weighting per
deployment.)
""", notep))

story.append(Paragraph("4.3 Trajectory Integrity Score (LTIS)", h2))
story.append(Paragraph("""
Turn scores roll up into a trajectory-level score over a window of N turns using exponential
decay, so recent turns dominate but the score is not a simple snapshot of the last turn either:
""", body))
story.append(Paragraph(
    "LTIS(N) = [ &sum; &lambda;^(N-t) &middot; TIS(t) ] / [ &sum; &lambda;^(N-t) ],  t = 1..N,  0 &lt; &lambda; &lt; 1",
    formula))
story.append(Paragraph("""
A consecutive-failure multiplier is applied on top of the rolling average to model compounding
risk directly (Principle from the source claim that mistake cost scales with turns survived): if
TIS(t) falls below a floor for k consecutive turns, LTIS(N) is multiplied by 0.9^k before being
reported or alerted on. This keeps a short, sharp run of bad turns from being smoothed away by
otherwise-healthy history.
""", body))

# ---------- 5. Debt accumulators ----------
story.append(Paragraph("5. Debt Accumulators", h1))
story.append(Paragraph("""
These four counters are maintained separately from TIS/LTIS, reset only by an explicit human
review action (never by the loop itself), and are the primary alerting signal &mdash; Section 9
shows a worked case where LTIS alone stays deceptively healthy while an accumulator crosses its
threshold.
""", body))
debt_rows = [
    [cell("Accumulator", True), cell("Definition", True), cell("Default trigger", True)],
    [cell("VDI &mdash; Verification Debt Index"), cell("Running ratio of persisted/merged turns with V_t below the verification floor, over total persisted turns since last human sample-read."), cell("&gt; 0.05")],
    [cell("CRI &mdash; Comprehension Rot Index"), cell("Turns (or diff volume) elapsed since the last recorded human sample-read-and-explain event, normalized against a target cadence."), cell("&gt; 1.5&times; target cadence")],
    [cell("CSI &mdash; Cognitive Surrender Index"), cell("Fraction of the last N persisted outputs that reached persistence/scheduling without passing the human review checkpoint."), cell("&gt; 0.9 sustained")],
    [cell("TBI &mdash; Token Blowout Index"), cell("Running spend (tokens, turns, retries) as a fraction of declared per-run, daily, and max-retry caps."), cell("&ge; 1.0 on any cap")],
]
story.append(make_table(debt_rows, colWidths=[1.65*inch, 3.55*inch, 1.2*inch]))
story.append(Spacer(1, 6))
story.append(Paragraph("""
The four accumulators are coupled, not independent, mirroring the reinforcing cycle described in
the source paper: a rising CSI tightens (lowers) the required CRI sampling cadence, and a rising
VDI lowers the score threshold that gates a turn's persistence, so debt in one dimension makes the
system more cautious about the others rather than treating each as an isolated dial.
""", body))

# ---------- 6. Anti-pattern detectors ----------
story.append(Paragraph("6. Anti-Pattern Detectors", h1))
story.append(Paragraph("""
Each of the five named failure modes maps to one move score staying below a floor for k
consecutive turns, plus one structural check that fires regardless of score. Default floor = 0.6,
k = 2.
""", body))
ap_rows = [
    [cell("Flag", True), cell("Trigger", True)],
    [cell("Blind Loop"), cell("D_t &lt; floor for k consecutive turns.")],
    [cell("Tangled Loop"), cell("H_t &lt; floor for k consecutive turns; weighted worse when concurrent agent count &gt; 1.")],
    [cell("Nodding Loop"), cell("V_t &lt; floor for k turns, OR verification traced to the same model instance as the generator (auto-flag, score irrelevant).")],
    [cell("Amnesiac Loop"), cell("P_t &lt; floor for k turns, OR the state file's hash is unchanged across turns despite generator activity.")],
    [cell("Manual Loop"), cell("S_t = 0 (human-triggered, not scheduler-triggered) for more than 20% of a rolling 10-turn window.")],
]
story.append(make_table(ap_rows, colWidths=[1.3*inch, 5.1*inch]))
story.append(Spacer(1, 8))

# ---------- 7. Pipeline ----------
story.append(Paragraph("7. Real-Time Computation Pipeline", h1))
story.append(Paragraph("""
A structurally separate evaluator service &mdash; a fresh model instance per turn, matching the
maker-checker pattern &mdash; subscribes to the loop's own connectors (MCP) and to its worktree
diffs and state file, rather than reading a self-report from the generator. It acts on the
artifact directly: opens the page, runs the tests, diffs the state file hash, checks the ticket
&mdash; before forming a judgment. Deterministic gates (linters, test runners, schema checks) are
evaluated first and contribute hard 0/1 components into V_t before any model-based judgment runs,
following the pattern that reliability in the strongest production loop cited in the source paper
comes from the quality of its constraints, not the size of its model. Scores and accumulators are
written to a store external to the loop's own memory, so the loop cannot, even indirectly, rewrite
its own evaluation history.
""", body))

# ---------- 8. Thresholds ----------
story.append(Paragraph("8. Thresholds, Alerting, and the Human Checkpoint", h1))
th_rows = [
    [cell("Condition", True), cell("Action", True)],
    [cell("Any move score &lt; 0.6 for 2 consecutive turns"), cell("Raise the corresponding anti-pattern flag; notify review inbox.")],
    [cell("LTIS(N) &lt; 0.5, or any anti-pattern flag raised"), cell("Pause scheduling &mdash; do not open the next worktree &mdash; until a human clears the flag.")],
    [cell("TBI &ge; 1.0 on any declared cap"), cell("Hard stop, independent of every other score; non-negotiable ceiling.")],
    [cell("VDI &gt; 0.05 or CRI past target cadence"), cell("Force the next available turn's output into the human sample-read queue rather than waiting for the regular cadence.")],
]
story.append(make_table(th_rows, colWidths=[2.7*inch, 3.7*inch]))
story.append(Spacer(1, 6))
story.append(Paragraph("""
This turns "keep one door open" from a discipline someone has to remember into an automatic
circuit breaker: the pause condition does not depend on a human noticing the loop drifting, it
depends on the human clearing an already-raised flag.
""", body))

# ---------- 9. Worked example ----------
story.append(Paragraph("9. Worked Example", h1))
story.append(Paragraph("""
Reusing the source paper's own scenario: a loop opens twenty pull requests overnight, all showing
green tests; three of the twenty contain a subtle gap the tests never covered.
""", body))
story.append(Paragraph("Without a structurally separate evaluator (Nodding Loop pattern):", h2))
story.append(Paragraph("""
The generator self-reports V_t &approx; 0.95 across all twenty turns &mdash; it wrote the code and
confidently believes its own tests are sufficient. LTIS(20) reads roughly 0.95: healthy. VDI stays
at 0 because nothing in the pipeline is positioned to disagree with the generator. This is the
Nodding Loop failure exactly as the source paper describes it, and it shows why Principle P3 (an
independently-instanced evaluator, not merely a differently-worded prompt) is load-bearing rather
than a nice-to-have.
""", body))
story.append(Paragraph("With a separate evaluator acting on the artifacts:", h2))
story.append(Paragraph("""
The evaluator runs the actual tests and checks the edge cases the generator skipped. The 17 clean
turns score approximately D=0.95, H=0.95, V=0.95, P=0.95, S=1.0, giving TIS &approx; 0.96 each.
The 3 turns with hidden gaps score approximately D=0.90, H=0.90, V=0.30, P=0.90, S=1.0:
""", body))
story.append(Paragraph(
    "TIS = [0.90 &middot; 0.90 &middot; 0.30&sup2; &middot; 0.90 &middot; 1.00] ^ (1/6) &approx; 0.64",
    formula))
story.append(Paragraph("""
A simple (non-decayed) average over the 20 turns gives LTIS(20) &approx; (17&times;0.96 +
3&times;0.64) / 20 &approx; 0.91 &mdash; still reading as broadly healthy at the trajectory-score
level, because three bad turns are diluted across seventeen good ones. This is precisely why the
specification does not rely on LTIS in isolation: VDI, computed as 3/20 = 0.15, crosses its 0.05
default threshold and fires the review-queue trigger well before the aggregate score would ever
raise it, and well before a human's next scheduled morning sample-read would have caught it
unassisted.
""", body))

# ---------- 10. Validation plan ----------
story.append(Paragraph("10. Validation Plan and Open Questions", h1))
story.append(Paragraph("""
Proposed validation: back-test the metric against the three loops described in the source paper
(the morning triage loop, the enterprise pull-request pipeline, and a reconstructed Nodding Loop
failure) to check whether LTIS and its accumulators would have raised a flag before the human in
each case study did. Separately, measure inter-rater reliability between the evaluator's V_t and
a second, independent human read of a sampled pull request, which operationalizes the "read a
sample, always" discipline from the source paper as a check on the metric itself, not only on the
loop. Open questions going into that validation: the default weight of 2 on verification and the
0.6/0.05/0.9 thresholds above are starting points, not tuned values; the discovery score's
"sampled ground truth" needs a concrete sampling protocol before D_t is trustworthy at low sample
sizes; and the coupling rule between accumulators in Section 5 is currently a fixed multiplier
rather than something learned from data.
""", body))

# ---------- 11. Limitations ----------
story.append(Paragraph("11. Limitations", h1))
story.append(Paragraph("""
The evaluator can, in principle, be gamed if it and the generator end up sharing hidden state or
running on the same base model without genuine instruction diversity &mdash; the source paper
flags this same risk for the maker-checker pattern generally, and this specification inherits it
rather than solving it. The metric is only as good as what the connectors actually expose; a loop
whose MCP connectors under-report ground truth will under-report discovery and verification
scores no matter how the formulas are tuned. Finally, every numeric default in this document
(weights, floors, decay rate, window size) is a reasonable starting point drawn from the source
paper's qualitative claims, not yet an empirically fitted value.
""", body))

# ---------- 12. References ----------
story.append(Paragraph("12. References", h1))
refs = [
    "A. Osmani, “Loop Engineering,” personal blog, Jun. 2026. https://addyosmani.com/blog/loop-engineering/",
    "LangChain, “The Art of Loop Engineering,” LangChain blog, 2026. https://www.langchain.com/blog/the-art-of-loop-engineering",
    "O’Reilly Radar, “Loop Engineering,” 2026. https://www.oreilly.com/radar/loop-engineering/",
    "Supplementary source document (Google Drive). https://drive.google.com/file/d/1qzKI4DKnyHRpXK1J3ATPqwaqLc0iNu-M/view",
    "HyperAI, “Loop Engineering,” paper listing, 2026. https://hyper.ai/en/papers/Loop-Engineering-IEEE",
    "HuaShu, reformatted from A. Osmani, “Loop Engineering: Stop Asking Me What It Is,” Orange Books, v260615, Jun. 2026 — synthesized as “Loop Engineering: The Anthropic Playbook for Designing Systems That Prompt Your Agents,” 2026 Working Note on Agentic Software Engineering Practice. (Primary source for all five-move, six-part, anti-pattern, and four-cost claims referenced throughout this specification.)",
    "A. Sheriff, “Trajectory-Based Evaluation for Loop Engineering: A Research Summary,” Jul. 2026. (Companion document to this specification.)",
    "General industry practice on agent trajectory evaluation — step-wise (state, action) judging with geometric-mean aggregation, and trajectory match metrics including exact/in-order match and step-level precision/recall — referenced here as established context for Sections 4 and 1, not as a specific tool endorsement.",
]
for i, r in enumerate(refs, 1):
    story.append(Paragraph(f"[{i}] {r}", refstyle))

doc.build(story)
print("wrote", OUT)
