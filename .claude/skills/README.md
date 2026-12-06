# Project skills

What goes where, in one rule each:

- A one-sentence rule is a line in `CLAUDE.md`.
- A function with its own context, model and tool set is an agent in `.claude/agents/`: the planner, the implementer and the evaluator, and no more. A role is a document under `docs/`, not an agent.
- A repeatable procedure with a script, or a format that needs explaining every time, is a skill here.

A skill is a folder with a `SKILL.md`: frontmatter with `name` and `description`, then the procedure. The description is what makes Claude pick it, so it names the situations and the trigger phrases, not just the topic. Supporting scripts sit in the same folder and are called through `${CLAUDE_SKILL_DIR}`.

Two skills ship with the template: `features`, the feature file shape and the index script that renders `docs/tasks.md`, and `overnight`, the contract for unattended work inside one session, local or cloud. The first skill worth writing in any project: how to start the app, run its tests and run one test, with the exact commands, what a healthy start looks like, and where the logs are. The built-in `run` skill looks for a project skill like that before guessing.
