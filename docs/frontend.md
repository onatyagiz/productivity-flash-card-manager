# Frontend

<!-- template:doc-rules -->
*Two rules for this document. Facts have one home: cite another document by name and ID rather than restating it. No open lists live here: status and next steps belong in `docs/tasks.md`, and an OPEN marker sits inline where its topic is.*
<!-- /template:doc-rules -->

## What this document covers
*The boundary with `docs/design.md` (what it looks like) and `docs/product.md` (what it does and says). This document holds how the client is built and where things surface.*

## Stack on the client
*Framework, routing, styling, state. Each a closed decision, matching `CLAUDE.md`, Stack.*

## The navigation model
*The tabs or routes, the cold-open path, how screens are reached and dismissed. One dismiss pattern, named.*

## Surfacing patterns
*The two or three ways a result or a failure is shown (a sheet, an inline state, navigation as the answer), each named once so cases can refer to them.*

## Failure case surfacing
*A table: case ID from `docs/product.md`, where it surfaces, which pattern. The copy is taken from the product document, not repeated here.*

## The flows
*One subsection per flow, screen by screen, naming each screen by its inventory number.*

## Permissions and platform requirements
*Camera, notifications, sign-in providers, and the purpose strings the stores require, each pointing at the rule in `docs/release.md` that demands it.*

## Tests
*Where the client tests live, what each file covers, and how a screen's behaviour is asserted: what it renders, the strings from `docs/product.md` as written, and where a case surfaces. A screen's test is written before the screen, from its design and its cases.*

## Stage notes
*One subsection per stage: what the frontend rows of that stage deliver, and anything a screen needs from the backend that is not yet specified there.*
