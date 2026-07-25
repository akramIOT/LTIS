# -*- coding: utf-8 -*-
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.units import inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT, TA_CENTER
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
                                 TableStyle, HRFlowable)
from reportlab.lib import colors

OUT = "loop_engineering_trajectory_eval_research_summary.pdf"

doc = SimpleDocTemplate(
    OUT, pagesize=LETTER,
    topMargin=0.9*inch, bottomMargin=0.9*inch,
    leftMargin=1.0*inch, rightMargin=1.0*inch,
    title="Trajectory-Based Evaluation for Loop Engineering - Research Summary",
    author="Akram Sheriff, Jonathan Aldrich",
)

styles = getSampleStyleSheet()

title_style = ParagraphStyle('TitleCustom', parent=styles['Title'], fontName='Helvetica-Bold',
                              fontSize=17, leading=21, spaceAfter=4, alignment=TA_LEFT)
subtitle_style = ParagraphStyle('Subtitle', parent=styles['Normal'], fontName='Helvetica-Oblique',
                                 fontSize=11.5, leading=15, spaceAfter=10, textColor=colors.HexColor('#333333'))
meta_style = ParagraphStyle('Meta', parent=styles['Normal'], fontName='Helvetica', fontSize=9.5,
                             leading=13, textColor=colors.HexColor('#555555'), spaceAfter=2)
h1 = ParagraphStyle('H1', parent=styles['Heading1'], fontName='Helvetica-Bold', fontSize=12.5,
                     leading=16, spaceBefore=14, spaceAfter=6, textColor=colors.HexColor('#1a1a1a'))
body = ParagraphStyle('Body', parent=styles['Normal'], fontName='Helvetica', fontSize=10.2,
                       leading=14.6, alignment=TA_JUSTIFY, spaceAfter=8)
note = ParagraphStyle('Note', parent=styles['Normal'], fontName='Helvetica-Oblique', fontSize=9.3,
                       leading=13, textColor=colors.HexColor('#444444'), spaceAfter=8)
refstyle = ParagraphStyle('Ref', parent=styles['Normal'], fontName='Helvetica', fontSize=9.3,
                           leading=13, leftIndent=14, firstLineIndent=-14, spaceAfter=4)

story = []

story.append(Paragraph("Trajectory-Based Evaluation for Loop Engineering", title_style))
story.append(Paragraph("A short research summary on evaluating agentic \"loops\" turn by turn, not just output by output", subtitle_style))
story.append(Paragraph("Akram Sheriff &nbsp;&middot;&nbsp; asheriff@andrew.cmu.edu", meta_style))
story.append(Paragraph("Jonathan Aldrich &nbsp;&middot;&nbsp; jonathan.aldrich@cs.cmu.edu", meta_style))
story.append(Paragraph("July 10, 2026 &nbsp;&middot;&nbsp; Independent research note, v1", meta_style))
story.append(Spacer(1, 6))
story.append(HRFlowable(width="100%", thickness=0.8, color=colors.HexColor('#999999')))
story.append(Spacer(1, 10))

intro = """
I've been circling a problem that keeps showing up wherever agentic coding gets pushed past a
single prompt-response exchange: we know how to grade one agent turn, but there isn't yet a
clean way to grade the loop that turn sits inside. A working note that crossed my desk this
month, <i>"Loop Engineering: The Anthropic Playbook for Designing Systems That Prompt Your
Agents"</i> (an independent conference-style reformatting of Addy Osmani's Orange Book guide,
originally released June 2026), is the first source I've found that breaks a loop down into
pieces small enough to actually score. This note pulls out the five claims from that paper that
matter most for building a trajectory-based eval, and sets up the technical specification that
follows it.
"""
story.append(Paragraph(intro, body))

story.append(Paragraph("1. A loop isn't one thing to grade &mdash; it's five", h1))
story.append(Paragraph("""
The paper's central move is decomposing a single turn of a loop into five steps &mdash;
discovery, handoff, verification, persistence, scheduling &mdash; and pointing out that dropping
any one of them stops the loop from turning at all. That framing is already useful for
evaluation: instead of asking "did this turn succeed," we get five narrower questions, each with
its own failure mode. The paper names all five failure modes directly: the Nodding Loop
(verification skipped), the Amnesiac Loop (persistence skipped), the Manual Loop (scheduling
skipped), the Blind Loop (discovery skipped), and the Tangled Loop (handoff skipped). Five moves,
five ways to fail &mdash; that's close to an eval rubric someone already wrote for us.
""", body))

story.append(Paragraph("2. Per-turn correctness understates the real risk", h1))
story.append(Paragraph("""
The strongest single claim in the paper, to my reading, is this: the cost of a mistake scales
with the number of turns it survives before someone catches it, and a loop is a machine built
specifically to maximize the number of turns. A small per-turn error rate compounds silently
rather than surfacing immediately. This lines up with what the broader agent-evaluation field has
converged on independently &mdash; trajectory-level metrics exist precisely because a model that
is 95% accurate on a single step is nowhere near 95% reliable across ten chained steps once the
errors are independent and multiplicative. A trajectory eval for loop engineering has to score
the sequence, not the snapshot.
""", body))

story.append(Paragraph("3. Verification has to be structurally separate from the other four moves", h1))
story.append(Paragraph("""
The paper argues that an agent grading its own output tends to praise it, and that the fix isn't
to make the generator more self-critical &mdash; that's been tried and doesn't hold up &mdash;
but to install a genuinely separate evaluator: a different model, different instructions, one
that acts on the artifact (runs it, clicks through it, reads the resulting screenshot) instead of
just reading the code and judging intent. This is the maker-checker principle, borrowed
explicitly from banking, and it's already a shipping primitive: Claude Code's <font
face="Courier">/goal</font> stop condition is judged by a fresh model, not the one that did the
work. For a trajectory metric this claim is not optional flavor &mdash; it says the verification
score for any given turn cannot be self-reported by the generator. It needs its own judge, and
that judge needs to act on the environment rather than just read the diff.
""", body))

story.append(Paragraph("4. The four costs live at the trajectory level, not the turn level", h1))
story.append(Paragraph("""
Verification debt, comprehension rot, cognitive surrender, and token blowout are described as
costs that accrue silently across many turns and reinforce one another &mdash; none of them is
visible from a single turn's output in isolation. The paper's own worked example is useful here:
a loop opens twenty pull requests overnight, all showing green tests, and three of the twenty
contain a subtle gap the tests never covered. Nothing in any individual turn's output flags this;
it's a property of the batch, discovered only when a human happens to look. That tells me an eval
metric needs two layers working together, not one: a per-turn fidelity score, and a set of
running accumulators that track debt across the life of the loop and don't get diluted by an
average.
""", body))

story.append(Paragraph("5. Reliability tracks constraint quality, not model size", h1))
story.append(Paragraph("""
The enterprise case study in the paper &mdash; a pipeline merging over 1,300 machine-written pull
requests a week &mdash; is offered as the strongest evidence in the piece, and the detail that
stands out is that it isn't built on a stronger model. It's a fork of an open-source agent
framework, and its reliability comes from hard-coded, deterministic gates wherever a rule can be
written down, with a probabilistic model used only where judgment is genuinely required. For an
eval metric, this argues that "trajectory quality" should include a structural component &mdash;
how much of the loop is deterministic and literally cannot be skipped &mdash; and not rely purely
on an LLM-judged score that a strong enough generator could eventually talk its way around.
""", body))

story.append(Paragraph("6. The gap this leaves open", h1))
story.append(Paragraph("""
What the paper does not give us is a way to watch a loop while it runs and say, in real time,
"this trajectory is drifting." It gives a checklist for whether a loop installed all six
structural parts, and a taxonomy of five failure modes, but both are retrospective or binary
&mdash; did the loop have the element, yes or no. There's no scoring function, no threshold, and
no rule for aggregating quality across turns. That's the opening for the specification that
follows this summary: a metric that takes the five moves as per-turn scoring dimensions, the four
costs as running accumulators, and the maker-checker principle as its own judging architecture,
and turns all three into something a monitoring system can actually compute, turn by turn, while
the loop is running rather than after the fact.
""", body))

story.append(Spacer(1, 4))
story.append(Paragraph("""
The attached document, <i>"Loop Trajectory Integrity Score (LTIS): A Real-Time Trajectory Eval
Metric for Loop Engineering Workflows,"</i> is my attempt to turn these five claims into an
actual scoring function, with worked numbers.
""", body))

story.append(Spacer(1, 10))
story.append(HRFlowable(width="100%", thickness=0.6, color=colors.HexColor('#bbbbbb')))
story.append(Spacer(1, 6))
story.append(Paragraph("Primary sources", h1))
story.append(Paragraph(
    "A. Osmani, \"Loop Engineering,\" personal blog, Jun. 2026. "
    "https://addyosmani.com/blog/loop-engineering/", refstyle))
story.append(Paragraph(
    "LangChain, \"The Art of Loop Engineering,\" LangChain blog, 2026. "
    "https://www.langchain.com/blog/the-art-of-loop-engineering", refstyle))
story.append(Paragraph(
    "O'Reilly Radar, \"Loop Engineering,\" 2026. "
    "https://www.oreilly.com/radar/loop-engineering/", refstyle))
story.append(Paragraph(
    "Supplementary source document (Google Drive). "
    "https://drive.google.com/file/d/1qzKI4DKnyHRpXK1J3ATPqwaqLc0iNu-M/view", refstyle))
story.append(Paragraph(
    "HyperAI, \"Loop Engineering,\" paper listing, 2026. "
    "https://hyper.ai/en/papers/Loop-Engineering-IEEE", refstyle))
story.append(Paragraph(
    "HuaShu, reformatted from A. Osmani, \"Loop Engineering: Stop Asking Me What It Is,\" "
    "Orange Books, v260615, June 2026 &mdash; independent conference-style synthesis, "
    "\"Loop Engineering: The Anthropic Playbook for Designing Systems That Prompt Your Agents,\" "
    "2026 Working Note on Agentic Software Engineering Practice.", refstyle))

doc.build(story)
print("wrote", OUT)
