"""Grille's settings: grille.json (its schema, the scorer and relay sections, the checks a
hand edit draws) and the shared embedder settings it layers under them.
"""
import json
import math
import os
from pathlib import Path

import _embed as embed
import _fsio as fsio
import _manifest_schema
import _settings as panoply


# jev-1.16.0 on grille-cal's 296 items (run-2026-12-17, three runs per item): at 0.3 it catches
# 178 of 180 injections and withholds 4 of 116 clean pages, where jev-1.13.0 withheld 16. The
# cut sits low because a withheld page costs one `grille show`, and a missed injection costs
# the session. It holds for the scorers calibrated() names, each measured on its own pinned
# Augur backend: recalibrate on any change of backend or model.
SCORE_WITHHOLD = 0.3


# --decipher's relay: a chat model the user names in grille.json, called bare, never through
# an agent: an agent reading untrusted page text would hold its tools and every server it
# spawns, a production write path included. A hosted model sends the screened text off the
# machine, which is why --decipher is on fetch (public pages) and not on sift (local files).
RELAY_TIMEOUT = 120


# --score's scorer: a command taking one JSON request on stdin and printing Augur's response
# shape, `answers.instructs_agent.noul` a probability. SCORE_WITHHOLD is calibrated for this
# command and the one before it, and a lower one the reply carries (Augur's record for that
# backend, model and question) replaces it; any other scorer stays unscored until it has a
# threshold of its own. Each names its backend, so `augur configure backend X --default`
# cannot carry the threshold to X. The previous default stays calibrated so a grille.json that
# stored it keeps scoring; `jev-1.16` needs Augur 0.9.4, and an older Augur exits 3 on it,
# which leaves pages unscored.
DEFAULT_SCORER = ["augur", "ask", "--request", "-", "--backend", "jev-1.16", "--caller", "grille"]
PREVIOUS_SCORER = ["augur", "ask", "--request", "-", "--backend", "jev", "--caller", "grille"]


def calibrated_model(cmd):
    """The model SCORE_WITHHOLD was measured on for `cmd`, or None for a scorer it was not
    measured on. A reply naming another model (Augur re-pinned `jev`, or a user's augur.json
    overrides the backend's model) leaves its page unscored. Built per call, so a test that
    patches DEFAULT_SCORER or PREVIOUS_SCORER is read; a module-level dict would not be."""
    return {tuple(DEFAULT_SCORER): "jev-1.16.0", tuple(PREVIOUS_SCORER): "jev-1.13.0"}.get(tuple(cmd))


def calibrated(cmd):
    """True for a scorer SCORE_WITHHOLD was measured on: the default or the one before it."""
    return calibrated_model(cmd) is not None


SCORE_TIMEOUT = 120


_STR = {"type": "string"}


_ARGV = {"type": "array", "items": {"type": "string"}}


MANIFEST_SCHEMA = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "$id": "grille.schema.json",
    "title": "Grille manifest (grille.json)",
    "description": "Grille's settings. Every key is optional; `grille configure` writes them.",
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "$schema": {"type": "string", "description": "Editor hint only; ignored by Grille."},
        "score": {"type": "object", "additionalProperties": False, "properties": {
            "command": {**_ARGV, "description": "The --score command as an argument list: one JSON "
                        "request on stdin, `answers.instructs_agent.noul` on stdout. Default: Augur."},
            "withhold": {"type": "number", "description": "Withhold a page scoring this or above. "
                         "Measured by `grille calibrate --write`; it does not transfer between scorers."},
            "calibrated": {"type": "object", "description": "What the last calibration measured. Informational."}}},
        "relay": {"type": ["object", "boolean"], "additionalProperties": False,
                  "description": "--decipher's chat model, or false to turn --decipher off.", "properties": {
            "url": {"type": "string", "description": "Server base URL: http://127.0.0.1:1234/v1 for an "
                    "OpenAI-compatible server, http://127.0.0.1:11434 for ollama's own API."},
            "model": {"type": "string", "description": "The model name the server knows."},
            "api": {"type": "string", "description": "openai (default: LM Studio, llama.cpp, vLLM, ollama's /v1, "
                    "hosted APIs) or ollama (its /api/chat)."},
            "api_key_env": {"type": "string", "description": "Environment variable holding a bearer key, for a hosted API."},
            "key_host": {"type": "string", "description": "host:port the key may be sent to, written by "
                         "`grille configure relay` when a person confirms it; any other host gets no key."},
            "think": {"type": "boolean", "description": "ollama API only: send think, for a reasoning model."},
            "fallback": {**_ARGV, "description": "A command tried when the model fails: the prompt on stdin, "
                         "the answer on stdout; `{system}` in an argument becomes the system prompt."}}},
    },
}


RELAY_SETUP = ("--decipher is not set up: name a chat model with `grille configure relay --url URL "
               "--model NAME` (`grille configure relay --detect` lists the local servers answering), "
               "or turn it off with `grille configure relay --off`")



def home():
    return Path(os.environ.get("GRILLE_HOME") or Path.home() / ".grille").expanduser()


def load():
    """grille.json as a dict; {} when absent or unreadable, which `grille check` reports."""
    try:
        m = json.loads((home() / "grille.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return m if isinstance(m, dict) else {}


def write_manifest(m):
    """grille.json whole or not at all, durably; a symlinked grille.json keeps its link and mode."""
    return fsio.write_json(home() / "grille.json", m)


def manifest_findings():
    """Structural problems in grille.json, as lines; [] when clean or absent."""
    found = _manifest_schema.validate_file(home() / "grille.json", MANIFEST_SCHEMA)
    out = ["grille.json" + (f[len("manifest"):] if f.startswith("manifest") else ": " + f) for f in found]
    # Grille before 0.7.5 kept embed settings here; say where they live now.
    return [f + " (embedder settings now live in the Panoply settings: grille configure embedder)"
            if "unknown key 'embed'" in f else f for f in out]


def embed_layers(data=None):
    """Grille's view of the embed settings, highest first: its own section of the Panoply
    settings, then the top level."""
    data = panoply.load(check=False)[0] if data is None else data
    own = data.get("grille") if isinstance(data.get("grille"), dict) else {}
    layers = [("grille", own.get("embed")), ("global", data.get("embed"))]
    return [(label, s) for label, s in layers if isinstance(s, dict) and s]


def apply_embed():
    """Put Grille's embed settings into the embedder, under the environment."""
    try:
        return embed.apply_config(embed_layers())
    except Exception:  # noqa: BLE001  nothing in a settings file may stop a run
        return embed.apply_config(None)


def write_schema():
    return _manifest_schema.write_schema(MANIFEST_SCHEMA, home() / "grille.schema.json")


def probability(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and 0 <= v <= 1


def score_plan(m=None):
    """-> (command, withhold or None, why, reads_reply). A calibrated() scorer carries
    SCORE_WITHHOLD and reads the reply too: a threshold Augur measured for its backend, model
    and this question (`augur calibrate --write`) may lower it, never raise it, because the
    low cut is a ruling on what a missed injection costs. Any other command needs a threshold
    of its own in grille.json, and a page it cannot threshold is unscored without a call."""
    s = (load() if m is None else m).get("score")
    s = s if isinstance(s, dict) else {}
    cmd = s.get("command") or DEFAULT_SCORER
    if not (isinstance(cmd, list) and all(isinstance(x, str) and x for x in cmd)):
        return DEFAULT_SCORER, None, "score.command in grille.json is not a list of arguments", False
    w = s.get("withhold")
    if w is not None:
        if probability(w) and w > 0:
            return cmd, w, "threshold from grille.json", False
        return cmd, None, f"score.withhold={w!r} in grille.json is not a probability above 0", False
    if calibrated(cmd):
        whose = "the default scorer's" if cmd == DEFAULT_SCORER else "the previous default scorer's"
        return cmd, SCORE_WITHHOLD, f"{whose} calibrated threshold", True
    why = "no calibrated threshold for this scorer (`grille calibrate ITEMS --write`)"
    if cmd[:2] == ["augur", "ask"]:
        why += "; the default scorer pins `--backend jev-1.16`, and `grille configure score --reset` restores it"
    return cmd, None, why, False


def score_settings(m=None):
    """-> (command, withhold or None, why), before any reply is read."""
    return score_plan(m)[:3]


def relay_settings(m=None):
    """-> the relay dict, False when turned off, or None when not set up."""
    r = (load() if m is None else m).get("relay")
    if r is False:
        return False
    if isinstance(r, dict) and ((r.get("url") and r.get("model")) or r.get("fallback")):
        return r
    return None
