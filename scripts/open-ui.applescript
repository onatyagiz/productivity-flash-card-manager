-- Desktop shortcut for the Flashcards UI.
-- Prefix `:;` so an interactive zsh prompt (oh-my-zsh auto-update [Y/n])
-- cannot swallow the leading slash of the script path and turn it into a
-- relative `Users/...` command. Then exec bash without rc files so that
-- prompt never runs in the server window.
tell application "Terminal"
	activate
	do script ":; exec /bin/bash --noprofile --norc '/Users/yagizonat/Documents/Projects/productivity-flash-card-manager/scripts/open-ui.sh'"
end tell
