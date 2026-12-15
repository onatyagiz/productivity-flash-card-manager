"""The static control panel assets.

Switching tabs sets the `hidden` attribute on a panel, but the panels also carry
`.stack`, which declares `display: flex`. Any author rule beats the browser's
built-in `[hidden] { display: none }`, so the stylesheet has to win that fight
explicitly — otherwise every panel stays on screen at once and the tabs look
like they do nothing.
"""

from __future__ import annotations

import re

from flashcards.webui.server import STATIC_DIR

CSS = (STATIC_DIR / "app.css").read_text(encoding="utf-8")
INDEX = (STATIC_DIR / "index.html").read_text(encoding="utf-8")


def rule_body(css: str, selector: str) -> str | None:
    """The declaration block for a selector, whether alone or in a group.

    Comments are stripped first: prose about CSS tends to contain braces.
    """
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    for match in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        if selector in (s.strip() for s in match.group(1).split(",")):
            return match.group(2)
    return None


def declaration(body: str, name: str) -> str:
    for decl in body.split(";"):
        prop, _, value = decl.partition(":")
        if prop.strip() == name:
            return value.strip()
    return ""


# ----------------------------------------------------- taxonomy UI elements

def test_config_panel_has_taxonomy_fields():
    assert 'id="tax"' in INDEX, "config panel needs a taxonomy_file input"
    assert 'id="unkcat"' in INDEX, "config panel needs an unknown_category select"
    assert 'id="btn-browse-tax"' in INDEX, "taxonomy_file needs a Browse… button"


def test_decks_panel_has_proposed_and_categories_sections():
    assert 'id="proposed-list"' in INDEX
    assert 'id="category-list"' in INDEX


# ------------------------------------------------------------- the hidden bug

def test_stack_sets_a_display_that_would_survive_the_hidden_attribute():
    """Guards the premise of the test below: panels are flex containers."""
    body = rule_body(CSS, ".stack")
    assert body is not None, ".stack rule went missing"
    assert declaration(body, "display") == "flex"


def test_stylesheet_hides_elements_carrying_the_hidden_attribute():
    body = rule_body(CSS, "[hidden]")
    assert body is not None, (
        "no [hidden] rule: panels keep .stack's display:flex and every tab "
        "panel renders at once"
    )
    assert declaration(body, "display").startswith("none")


def test_hidden_outranks_the_stack_display():
    """Equal specificity would let whichever rule comes last win, so the
    override is pinned with !important rather than relying on source order."""
    body = rule_body(CSS, "[hidden]")
    assert body is not None
    assert "!important" in declaration(body, "display")


# ----------------------------------------------------------- markup wiring

def test_every_tab_targets_an_existing_panel():
    targets = re.findall(r'data-tab="([^"]+)"', INDEX)
    assert targets, "no tabs found in index.html"

    ids = set(re.findall(r'<section[^>]*\bid="([^"]+)"', INDEX))
    assert set(targets) <= ids, f"tabs point at missing panels: {set(targets) - ids}"


def test_run_output_keeps_its_line_breaks():
    """The banner shows reformat diffs and SKIP lists; default white-space
    collapses them into one unreadable paragraph."""
    body = rule_body(CSS, ".banner__detail")
    assert body is not None, ".banner__detail rule went missing"
    assert declaration(body, "white-space") in ("pre-wrap", "pre-line", "pre")


def test_reformat_is_wired_up_and_clickable():
    """`data-run` is what app.js binds to; `disabled` would leave it inert."""
    tag = re.search(r'<button[^>]*data-run="reformat"[^>]*>', INDEX)
    assert tag is not None, "no reformat button in index.html"
    assert "disabled" not in tag.group(0)


def test_every_run_button_names_a_command_the_server_accepts():
    from flashcards.webui.server import RUN_COMMANDS

    commands = set(re.findall(r'data-run="([^"]+)"', INDEX))
    assert commands, "no run buttons found in index.html"
    assert commands <= RUN_COMMANDS, f"unknown commands: {commands - RUN_COMMANDS}"


def test_only_the_selected_tab_panel_starts_visible():
    sections = re.findall(
        r'<section[^>]*\bid="(config|decks|review|logs)"[^>]*>', INDEX)
    assert set(sections) == {"config", "decks", "review", "logs"}

    visible = [
        sid
        for sid, tag in (
            (s, re.search(rf'<section[^>]*\bid="{s}"[^>]*>', INDEX).group(0))
            for s in sections
        )
        if "hidden" not in tag
    ]
    assert visible == ["config"], f"expected only config open on load, got {visible}"


# ----------------------------------------------------- move-cards panel (M5)

JS = (STATIC_DIR / "app.js").read_text(encoding="utf-8")


def test_decks_panel_has_move_cards_elements():
    assert 'id="mig-from"' in INDEX, "needs a From-deck select"
    assert 'id="mig-to"' in INDEX, "needs a To-deck select"
    assert 'id="btn-mig-preview"' in INDEX, "needs a Preview button"
    assert 'id="btn-mig-apply"' in INDEX, "needs an Apply button"


def test_move_cards_result_starts_hidden():
    tag = re.search(r'<div[^>]*\bid="mig-plan"[^>]*>', INDEX)
    assert tag is not None, "needs a preview-result container"
    assert "hidden" in tag.group(0), "apply must be unreachable before a preview"


def test_app_js_calls_the_migrate_endpoints():
    assert "/api/migrate/decks" in JS
    assert "/api/migrate/plan" in JS
    assert "/api/migrate/apply" in JS


def test_app_js_picks_toml_for_taxonomy_browse():
    assert "btn-browse-tax" in JS
    assert 'kind: "toml"' in JS


def test_anki_down_state_offers_start_anki():
    """With Anki unreachable the form is useless — the down-state block must
    offer the existing start-anki run instead of a dead pair of selects."""
    tag = re.search(r'<div[^>]*\bid="mig-anki-down"[^>]*>', INDEX)
    assert tag is not None, "mig-anki-down must be a container, not a bare <p>"
    assert "hidden" in tag.group(0)
    block = re.search(r'<div[^>]*\bid="mig-anki-down".*?</div>', INDEX, re.DOTALL)
    assert 'data-run="start-anki"' in block.group(0), \
        "down-state needs a Start Anki button"


def test_migrate_form_is_toggleable():
    """JS hides the form while Anki is down, so it needs a wrapper id."""
    assert 'id="mig-form"' in INDEX


def test_run_completion_refreshes_migrate_dropdowns():
    """After any run (notably start-anki) the deck lists must be re-fetched —
    otherwise the dropdowns stay dead until a full page reload."""
    body = re.search(r"async function pollStatus\(\)\s*\{(.*?)\n  \}", JS, re.DOTALL)
    assert body is not None
    assert "refreshMigrate(" in body.group(1)


# ----------------------------------------------------- review tab (flagged cards)

def test_review_tab_and_panel_exist():
    assert 'data-tab="review"' in INDEX
    assert 'id="review"' in INDEX
    assert 'id="btn-review-save"' in INDEX
    assert 'id="btn-review-clear"' in INDEX
    assert 'id="review-q"' in INDEX
    assert 'id="review-a"' in INDEX
    assert 'id="review-list"' in INDEX
    for gone in ("review-filters", "data-review-filter", "review-classify",
                 "btn-review-split", "btn-review-prereq", "btn-review-rewrite"):
        assert gone not in INDEX


def test_review_anki_down_offers_start_anki():
    tag = re.search(r'<div[^>]*\bid="review-anki-down"[^>]*>', INDEX)
    assert tag is not None
    assert "hidden" in tag.group(0)
    block = re.search(r'<div[^>]*\bid="review-anki-down".*?</div>', INDEX, re.DOTALL)
    assert 'data-run="start-anki"' in block.group(0)


def test_app_js_calls_the_review_endpoints():
    assert "/api/review/flags" in JS
    assert "/api/review/rewrite" in JS
    assert "/api/review/clear-flag" in JS
    for gone in ("/api/review/classify", "reviewFilter", "None in this filter.",
                 "reviewKindFor", "CLASSIFY_FLAGS", "card.flag_label ="):
        assert gone not in JS


def test_run_completion_refreshes_review_list():
    body = re.search(r"async function pollStatus\(\)\s*\{(.*?)\n  \}", JS, re.DOTALL)
    assert body is not None
    assert "refreshReview(" in body.group(1)


# ------------------------------------------------- review tab LLM proposals

def test_review_editor_has_propose_elements():
    assert 'id="review-guidance"' in INDEX, "needs a guidance input"
    assert 'id="review-model"' in INDEX, "needs a model picker"
    editor = INDEX[INDEX.index('id="review-editor"'):INDEX.index('id="review-drafts"')]
    assert 'id="btn-review-propose"' not in editor
    for kind, label in (("rewrite", "Propose rewrite"), ("prereq", "Propose prereqs"),
                        ("split", "Propose split")):
        found = re.findall(
            r'<button[^>]*data-propose-kind="%s"[^>]*>([^<]*)</button>' % kind, editor)
        assert found == [label], f"needs exactly one {label} button"
    assert len(re.findall(r"<button[^>]*data-propose-kind=", editor)) == 3


def test_each_propose_button_posts_its_own_kind():
    assert re.search(r"proposeReview\(\s*\w+\.dataset\.proposeKind\s*\)", JS)
    body = re.search(r"async function proposeReview\(kind\)\s*\{(.*?)\n  \}", JS, re.DOTALL)
    assert body is not None
    text = body.group(1)
    assert re.search(r'api\("POST", "/api/review/propose", \{\s*(kind,|kind:\s*kind)', text)
    assert ".flag" not in text
    assert "[data-propose-kind]" in text
    assert "disabled = true" in text
    assert "Proposing…" in text
    assert '"#btn-review-propose"' not in JS


def test_app_js_calls_the_propose_endpoint():
    assert "/api/review/propose" in JS
    assert "review-model" in JS
    assert "review-guidance" in JS


def test_selecting_a_card_clears_the_previous_guidance():
    body = re.search(r"function selectReviewCard\([^)]*\)\s*\{(.*?)\n  \}",
                     JS, re.DOTALL)
    assert body is not None
    assert 'review-guidance' in body.group(1), \
        "guidance from the previous card must not leak into the next one"


# ------------------------------------------------ drafts panel (prereq/split)

def test_review_panel_has_drafts_elements():
    assert 'id="review-drafts"' in INDEX
    assert 'id="review-drafts-list"' in INDEX
    assert 'id="btn-draft-add"' in INDEX, "needs an Add card button"
    assert 'id="btn-drafts-accept"' in INDEX
    assert 'id="btn-drafts-cancel"' in INDEX


def test_drafts_panel_starts_hidden():
    tag = re.search(r'<div[^>]*\bid="review-drafts"[^>]*>', INDEX)
    assert tag is not None
    assert "hidden" in tag.group(0)


def test_app_js_calls_the_accept_endpoints():
    assert "/api/review/accept-prereqs" in JS
    assert "/api/review/accept-split" in JS


def fn_body(name: str) -> str:
    match = re.search(r"(?:async )?function %s\([^)]*\)\s*\{(.*?)\n  \}" % name,
                      JS, re.DOTALL)
    assert match is not None, f"{name} not found"
    return match.group(1)


def test_review_replaces_ask_no_confirmation():
    assert "confirm(" not in fn_body("saveReviewRewrite")
    assert "confirm(" not in fn_body("acceptReviewDrafts")
    assert '$("#btn-review-save").addEventListener("click", () => saveReviewRewrite())' in JS
    assert '$("#btn-drafts-accept").addEventListener("click", () => acceptReviewDrafts())' in JS
    assert "permanently deletes the original card" not in JS


def api_call_object(path: str) -> str:
    match = re.search(r'api\("POST", "%s", \{(.*?)\}\)' % re.escape(path), JS, re.DOTALL)
    assert match is not None, f"no literal api call to {path}"
    assert len(re.findall(re.escape(f'"{path}"'), JS)) == 1
    return match.group(1)


def test_review_writes_send_old_front():
    for path in ("/api/review/rewrite", "/api/review/accept-prereqs",
                 "/api/review/accept-split"):
        assert "old_front:" in api_call_object(path), path


def test_drafts_have_no_category_and_accept_needs_q_a_and_deck():
    for gone in ('draftField("Category"', "draft.category", "c.category", "card.category"):
        assert gone not in JS, gone
    body = fn_body("syncDraftAccept")
    for needed in ("question.trim()", "answer.trim()", "deck.trim()"):
        assert needed in body
    assert "category" not in body.lower()
    review = INDEX[INDEX.index('id="review"'):INDEX.index('id="logs"')]
    assert "category" not in review.lower()


def test_prereq_drafts_say_when_no_draft_keeps_the_original_question():
    assert ("No draft keeps the original question \u2014 its content is lost "
            "unless a draft carries it.") in JS
    body = fn_body("syncDraftAccept")
    for needed in ("review-drafts-question-hint", "reviewOldFront", '"prereq"',
                   ".trim().toLowerCase()"):
        assert needed in body, needed
    tag = re.search(r'<p[^>]*\bid="review-drafts-question-hint"[^>]*>', INDEX)
    assert tag is not None
    assert "hidden" in tag.group(0)
    assert (INDEX.index('id="review-drafts"') < tag.start()
            < INDEX.index('id="review-anki-down"'))


def test_review_tab_copy_follows_r4_r9_and_l2():
    for text in ("Proposed split \u2014 replaces the original card",
                 "Proposed prerequisite cards \u2014 replace the original card",
                 "Accepting deletes the original note from Anki.",
                 "Anki-only \u2014 Save rewrite adds the rewritten card to the notes "
                 "file and deletes this note."):
        assert text in JS, text
    assert "`Replace original with ${drafts.cards.length} card(s)`" in fn_body("syncDraftAccept")
    for gone in ("Anki-only \u2014 save writes Anki, not Markdown.", "the original stays",
                 "(after a confirm)", "Accepted cards are added as pending", "Add ${"):
        assert gone not in JS, gone


# ---------------------------------------------------- config tab LLM keys

def test_config_panel_has_llm_key_elements():
    assert 'id="llmkeys"' in INDEX, "needs a keys-file path input"
    assert 'id="btn-browse-llmkeys"' in INDEX, "needs a Browse button"
    assert 'id="key-anthropic"' in INDEX
    assert 'id="key-openai"' in INDEX
    assert 'id="key-gemini"' in INDEX
    assert 'id="btn-keys-save"' in INDEX, "needs a Save keys button"
    assert 'id="btn-llm-test"' in INDEX, "needs a Test connection button"


def test_key_inputs_are_password_fields():
    for pid in ("key-anthropic", "key-openai", "key-gemini"):
        tag = re.search(rf'<input[^>]*\bid="{pid}"[^>]*>', INDEX)
        assert tag is not None
        assert 'type="password"' in tag.group(0), "keys must not echo on screen"


def test_app_js_calls_the_llm_key_endpoints():
    assert "/api/llm/keys" in JS
    assert "/api/llm/ping" in JS
    assert 'kind: "env"' in JS
