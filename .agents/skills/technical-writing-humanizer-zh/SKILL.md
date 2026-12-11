---
name: technical-writing-humanizer-zh
description: Revise Chinese technical books, documentation, and engineering articles to reduce formulaic prose while preserving claims, evidence, and the author's voice.
---

# Chinese technical prose revision

Use this skill when asked to edit Chinese technical writing that feels padded, abstract, repetitive, or over-polished. The aim is to help a reader answer a concrete question with less effort. Treat writing as revision: remove what does no work, and keep the details that let a reader check the reasoning.

## Work from the reader's question

- Identify the reader and the practical or conceptual question this passage should answer. For a broad chapter, choose its main line before editing; do not expand into a survey of adjacent topics.
- Follow the evidence in order: conditions and assumptions, mechanism or calculation, result, then what the result does and does not establish. Go deeper on the useful question instead of adding shallow coverage.
- Keep each paragraph's job clear. A paragraph may explain a mechanism, compare cases, interpret a result, or state a limit; split or trim it when it tries to do several unrelated jobs.

## Revise for clarity and rhythm

- Prefer visible actors and actions where the technical meaning allows it. Unpack noun-heavy wording when it hides who did what or what changed; retain established technical terms.
- Put familiar context before the new claim when that helps the reader follow it. Vary sentence length to fit the reasoning: use a short sentence for a direct result, and a longer one when the conditions and their relationship need to stay together. Do not impose a fixed rhythm.
- Delete announcements, restatements, inflated praise, and closing sentences that merely repeat the paragraph. Keep transitions, lists, contrasts, and repetition when they clarify sequence, conditions, or a real distinction.
- Do not treat a phrase, passive sentence, nominalization, dash, or three-item list as evidence of AI writing by itself. Edit the passage only when its context shows a real cost to clarity, precision, or pace.

## Protect technical meaning

- Preserve values, units, formulas, conditions, scope, attribution, citations, uncertainty, and the distinction between measured, simulated, synthetic, and illustrative results.
- Never add a field anecdote, personal experience, source, parameter, or performance claim that the manuscript does not support. If a claim appears unsupported or contradictory, flag it for checking instead of silently strengthening or replacing it.
- Keep code, identifiers, paths, links, standards, and data labels exact. Do not trade technical precision for conversational tone.

## Make figures earn their place

- A figure should help the reader see a specific mechanism, comparison, or data relationship. Check that its labels, units, assumptions, and values agree with the surrounding text and source.
- Remove prompts or annotations that merely repeat the caption or tell the reader what is already obvious. Keep a question when it asks the reader to predict, compare, or calculate something that the figure makes inspectable.
- Distinguish an explanatory drawing from a measured image or result. Do not add visual detail that implies evidence the source does not provide.

## Keep edits bounded and check them

Read enough surrounding text to understand references and the author's intent. Make the smallest edit that fixes a demonstrated problem; do not rewrite clean prose to show activity. After editing, reread the passage in context and verify that facts, referents, transitions, and certainty are intact. For book or documentation work, run the existing content and build checks that cover the changed material. Never promise that prose will pass an AI detector.

These principles distill the user's supplied guidance: write to reduce the reader's effort, prefer clear actions over ornamental abstraction, and remember that revision matters more than polish.
