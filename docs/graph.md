# Feature graph

Generated from the feature files under `docs/features/` by `python3 .claude/skills/features/index.py`. Do not edit by hand. An arrow reads "must be done before".

```mermaid
flowchart LR
  F_001["F-001 Baseline under the template<br/>auto, done"]:::done
  F_005["F-005 Corrections<br/>auto, not started"]
  F_008["F-008 Review flagged cards in a Claude Code session<br/>human_test, awaiting human"]:::awaiting
  F_002["F-002 Second source file on Google Drive<br/>human_test, not started"]
  F_006["F-006 Paste inbox<br/>human_test, not started"]
  F_003["F-003 Cards from other assistants<br/>human_test, not started"]
  F_004["F-004 Chat capture from claude.ai<br/>human_test, not started"]
  F_007["F-007 Design review of shipped screens<br/>human_test, not started"]
  F_001 --> F_005
  F_001 --> F_008
  F_001 --> F_002
  F_005 --> F_002
  F_006 --> F_002
  F_008 --> F_002
  F_001 --> F_006
  F_005 --> F_006
  F_001 --> F_003
  F_006 --> F_003
  F_001 --> F_004
  F_006 --> F_004
  F_001 --> F_007
  F_005 --> F_007
  F_008 --> F_007
  classDef done fill:#cfc
  classDef progress fill:#ffc
  classDef awaiting fill:#ccf
  classDef blocked fill:#fcc
```
