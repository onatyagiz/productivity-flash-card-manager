# Testing

<!-- template:doc-rules -->
*Two rules for this document. Facts have one home: cite another document by name and ID rather than restating it. No open lists live here: status and next steps belong in `docs/tasks.md`, and an OPEN marker sits inline where its topic is.*
<!-- /template:doc-rules -->

## How work is checked
*Every task follows the Red, green, refactor cycle in `CLAUDE.md`, Working conventions; it is not restated here. This section holds what is specific to this project: the commands in `CLAUDE.md`, Stack, the test framework, where tests live per layer (cite `docs/backend.md`, Tests, and `docs/frontend.md`, Tests), and what counts as evidence that a Done when line holds. A task is done when its Done when line has been seen to hold and this check has run. The evaluator reports with the evidence and does not fix.*

## Gates
*One line per stage pointing at its gate in `docs/tasks.md`, and the evidence that closes it.*

## Sample data
*The fixtures and seed data used in checks, where they live, and which environment they may touch.*

## The cases as a checklist
*Every case ID from `docs/product.md`, one line each, with how it is exercised and the expected result.*

## Stage checklists
*One subsection per stage: the steps, in order, that prove the gate.*
