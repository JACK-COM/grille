PIECE = grille
VERSION_FILE = src/grille/grille.py
# The WebFetch mod's tests run under Claude Code's own runner, pinned the same way.
CLAUDE_CODE = npx --yes @anthropic-ai/claude-code@2.1.330
include piece.mk
.PHONY: modtest

test: ## | Check the panoply-lib copies and the types, then run tests/, the install smoke check and the mod's tests
	../panoply-lib/sync.sh --check grille
	$(MYPY)
	python3 -m unittest discover -s tests -t .
	python3 src/grille/grille.py selftest
	$(CLAUDE_CODE) plugin test src/grille/claude-mod

modtest: ## | Run the WebFetch mod's tests (src/grille/claude-mod/hooks/register.test.ts)
	$(CLAUDE_CODE) plugin test src/grille/claude-mod
