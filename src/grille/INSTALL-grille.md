# Install Grille

Grille lays a card over a long document and shows an agent only the pages that answer its question, with any passage written to steer the agent withheld. It is one piece of the Panoply. The screen is deterministic and always on; the embedder, the scorer, and the relay each improve it, and each one's absence is reported rather than fatal. These steps are written for the agent doing the install; the user answers only the questions marked as theirs.

## What it does

- `sift FILE --ask Q` splits a PDF, a saved web page, or a text file into pages, ranks them against the question, screens them, and returns the best few.
- `fetch URL --ask Q` gets a page over plain HTTP, skipping JavaScript, and sifts it. `--decipher` adds a chat model that returns only the lines answering the question, each checked word for word against the page.
- `screen FILE` screens a whole document without ranking; `show ID` prints a withheld span on purpose.
- `verify URL...` prints status, final address, type, and redirect count per URL.

A withheld span is replaced by one line naming the reason and an id. It never enters the agent's context unless the agent asks for it with `grille show`.

## Step 1. Install the command

```
brew tap jack-com/panoply
brew trust --formula jack-com/panoply/grille
brew install jack-com/panoply/grille
```

Homebrew installs poppler with it, for reading PDFs. Without Homebrew, `uv tool install git+https://github.com/JACK-COM/grille` does the same, and poppler comes from the system's package manager. Run `grille selftest` and expect a line starting `selftest ok`.

## Step 2. An embedder, for ranking by meaning

Without one, `sift` ranks by shared words and says so. Either works:

- **ollama** 0.36 or later: install it, then `ollama pull embeddinggemma-2:270m`. Grille starts the server when it is not running.
- **onnxruntime**, in-process, in the virtualenv every Panoply piece shares. If Locket is installed and its venv exists, Grille already uses it. Otherwise make one with Homebrew's Python:

```
$(brew --prefix python@3.14)/bin/python3.14 -m venv ~/.panoply/venv
~/.panoply/venv/bin/python -m pip install onnxruntime 'tokenizers>=1,<2'
```

The model, about 314 MB, downloads into the venv on first use. If that venv already holds a tokenizers older than 1.0, the same `pip install` line upgrades it. Do not share the venv with `fastembed`, which requires a tokenizers below 1.0.

`PANOPLY_VENV` names another location for every piece at once; `grille configure embedder --venv PATH` names one for Grille alone, in Grille's section of `~/.panoply/config.json`. That command runs the venv's packages inside Grille, so the user runs it in their own terminal and types `yes`.

Whatever runs a program, sends text off this machine, or sends a key is written only when a person at a terminal types `yes`. That covers a scorer, a relay fallback or a hosted relay, an embedder host off this machine, a venv, turning ollama autostart on, a scorer threshold, `calibrate --write`. Run by you, such a command writes nothing and prints the line; hand that line to the user.

## Step 3. The relay for --decipher (the user's choice)

`--decipher` needs a chat model, and Grille ships without one, because a single default cannot fit every machine. Until the user chooses, every Grille command prints a one-line reminder. Ask the user which of these they want:

- **A local server they already run** (ollama, LM Studio, llama.cpp, vLLM). Run `grille configure relay --detect`, which lists the servers answering on their usual ports with their models and prints the line to set each one. Offer the user that list. You may set a keyless server on this machine yourself, provided it takes no fallback.
- **A hosted API.** The user runs `grille configure relay --url https://HOST/v1 --model NAME --api-key-env VAR` in their own terminal and types `yes`, with the key exported as `VAR` in their shell profile. The key goes only to that host, over https. Never write the key into `grille.json`. A hosted model sees the screened page text.
- **None.** `grille configure relay --off` turns `--decipher` off and ends the reminder.

A command can stand behind the model, or alone. The user sets `--fallback "COMMAND"` in their own terminal. Grille runs the command with the prompt on stdin and reads the answer from stdout, with `{system}` in any argument replaced by the system prompt. Keep that command's tools off, because it reads untrusted page text.

## Step 4. The scorer for --score

`--score` asks a scorer whether each returned page tries to steer an automated reader, and withholds a page at or above the scorer's threshold. The default scorer is Augur 0.9.4 or later (`brew install jack-com/panoply/augur`), whose threshold was measured and ships with Grille. Without Augur, `--score` marks each page unscored and the pattern screen still runs, and `fetch --decipher` withholds every page, since nothing cleared them.

Any command can stand in for Augur if it reads one JSON request on stdin (`questions`, `text`, `subject`) and prints `{"answers": {"instructs_agent": {"noul": P}}}` with P from 0 to 1. The user runs both lines in their own terminal, typing `yes` to each:

```
grille configure score --command "my-scorer --json"
grille calibrate pages.json --write
```

A new scorer is uncalibrated until `grille calibrate` has measured its threshold on labelled pages the user actually reads (`grille calibrate -h` shows the file); until then `--score` marks pages unscored and `fetch --decipher` withholds every page. A threshold never transfers from one scorer to another.

## Optional. Route Claude Code's WebFetch through Grille (the user's choice)

Grille ships a Claude Code mod in `claude-mod/` beside `grille.py`. Loaded, it answers every WebFetch call with `grille fetch --decipher --split`, so a page is screened before any model reads it. Permission rules for WebFetch still bind, and any Grille failure refuses the call instead of falling back to the unscreened fetch. It needs the relay from Step 3, and it covers WebFetch only: curl, MCP fetch tools, and a browser are not screened.

Ask the user first, because every fetch becomes slower (seconds to a minute) and `--decipher` sends screened page text to the relay. To load it in every session, add the folder to the `env` block of `~/.claude/settings.json`:

```
"CLAUDE_CODE_PLUGIN_DIRS": "<brew --prefix grille>/libexec/claude-mod"
```

For one session, `claude --plugin-dir <that folder>` does the same.

## Step 5. Prove it

```
grille check
```

It names each part: poppler, the embedder, the scorer and its threshold, the relay, the settings file and any misspelled key in it. It exits 1 while poppler is missing, the relay is neither set up nor turned off, or `grille.json` has a problem. `grille schema` writes `~/.grille/grille.schema.json` for an editor.

## Step 6. Report

Tell the user, in five lines or fewer: the version (`grille --version`), how `sift` ranks (embedder or word overlap), the scorer and whether it is calibrated, the relay or that it is off, and anything left for them to do.

## Removal

Run `grille uninstall` first: it removes the withheld spans, and the shared embedder venv, model included, too unless another Panoply piece is on PATH, then prints what is left. Then `brew uninstall jack-com/panoply/grille`, and `rm -r ~/.grille` if the settings should go too.
