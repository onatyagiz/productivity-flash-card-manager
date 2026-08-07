# Setting up the git-backed personal directory

The flashcards tool treats `~/.claude/personal/` (the directory containing
`taxonomy.toml` and the card/task Markdown files) as a git repository when
one exists: it pulls before every sync and auto-commits + pushes after any
write. Without a repository everything still works — git integration simply
stays off.

## One-time setup

```sh
cd ~/.claude/personal
git init
printf '*.bak\n' > .gitignore
git add -A
git commit -m "Initial import of personal knowledge files"
```

To share the repo with cloud jobs (e.g. a claude.ai cowork job that appends
flashcards from past conversations), add a **private** GitHub remote:

```sh
gh repo create claude-personal --private --source . --push
```

(or create the private repo in the GitHub UI and `git remote add origin …`,
then `git push -u origin HEAD`.)

## Day to day

Nothing. `flashcards sync` pulls first and commits/pushes the Imported-date
writebacks and any taxonomy edits afterwards; `flashcards decks add/remove`
commits its own change. A merge conflict aborts the operation with
instructions — resolve it in `~/.claude/personal`, commit, and rerun.
