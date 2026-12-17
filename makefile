PIECE = grille
VERSION_FILE = src/grille/grille.py
# The WebFetch mod's tests run under Claude Code's own runner, pinned the same way. This is
# the one pin: the pre-commit hook and CI run `make modtest`, and `make modpin` raises it.
CLAUDE_CODE_VERSION = 2.1.351
include piece.mk
.PHONY: modtest modpin

test: ## | Check the panoply-lib copies and the types, then run tests/, the install smoke check and the mod's tests
	../panoply-lib/sync.sh --check grille
	$(MYPY)
	python3 -m unittest discover -s tests -t .
	python3 src/grille/grille.py selftest
	$(MAKE) modtest

modtest: ## | Run the WebFetch mod's tests (src/grille/claude-mod/hooks/register.test.ts)
	npx --yes @anthropic-ai/claude-code@$(CLAUDE_CODE_VERSION) plugin test src/grille/claude-mod

modpin: ## | Raise the Claude Code pin to the installed version, once the mod's tests pass on it
	V=$$(claude --version | cut -d' ' -f1) && test -n "$$V" && $(MAKE) modtest CLAUDE_CODE_VERSION=$$V && \
	perl -pi -e "s/^CLAUDE_CODE_VERSION = .*/CLAUDE_CODE_VERSION = $$V/" makefile && \
	grep -qx "CLAUDE_CODE_VERSION = $$V" makefile && echo "pinned $$V"
