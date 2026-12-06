# Backend

<!-- template:doc-rules -->
*Two rules for this document. Facts have one home: cite another document by name and ID rather than restating it. No open lists live here: status and next steps belong in `docs/tasks.md`, and an OPEN marker sits inline where its topic is.*
<!-- /template:doc-rules -->

## The data model
*The tables or collections, their keys, and the relationships. A diagram or a table, not prose.*

## The invariants
*The rules enforced in the database, not in the app, and why each one is there. These are the rules the product depends on; name them in the same words `docs/product.md` uses.*

## Write paths
*Each action the app can take: what it checks, what it writes, and why it is safe to send twice.*

## Auth, and account deletion
*Providers, what is stored about a user, and exactly what deletion removes, in the order it happens.*

## Environments
*The environments, what each is for, and the rule about which one agents may touch.*

## Keys and secrets
*Which keys may ship in the client, which never leave the server, and where each is kept.*

## Local stack
*How the backend runs on the development machine, and the rule that everything is proved there before it touches a shared environment.*

## Tests
*Where the tests live, what each file covers, and how the local stack is brought up for them, since a test of an invariant or a write path runs against the database. The test command and the one-test command are in `CLAUDE.md`, Stack.*

## Stage notes
*One subsection per stage: what the backend rows of that stage deliver.*
