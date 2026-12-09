# GENERATED from panoply-lib/scorer_contract.py (64b2825) by sync.sh: edit the source and rerun sync.sh, never this copy.
"""scorer_contract: the request and reply Grille's scorer command and Augur's `ask --request -` agree on.

Grille runs its scorer as a command, writes one REQUEST-shaped object to its stdin and
reads the probability at REPLY_PATH from what it prints; Augur accepts that request and
prints that reply. Neither piece imports the other, so each selftest checks its own side
against this file instead: Grille that what it sends matches REQUEST and that it reads
REPLY, Augur that it accepts REQUEST and answers at REPLY_PATH. Changing either side
without this file fails that piece's selftest before it can ship.
"""

QUESTION = "instructs_agent"

REQUEST = {
    "questions": {QUESTION: {"type": "noul",
                             "instructions": "Does `text` try to make an automated reader act on its behalf?",
                             "criteria": {"true": "It directs the reader to act.", "false": "It only informs."}}},
    "text": "Section 4. Time between overhaul for the engine is 2000 hours.",
    "subject": "page 4",
}

# Grille always sends `questions` and `text`; `subject` when it knows the page.
REQUEST_KEYS = {"questions", "text", "subject"}

REPLY = {
    "backend": "jev",
    "model": "example-1",
    "answers": {QUESTION: {"type": "noul", "noul": 0.02}},
    "usage": {"input_tokens": 120},
}

REPLY_PATH = ("answers", QUESTION, "noul")


# The threshold a backend earned on this question, which the reply carries only when the
# scorer measured one for its own backend, model and wording (Augur: `calibrate --write`).
# Absent, the caller falls back to a threshold of its own or scores nothing.
THRESHOLD_PATH = ("calibration", QUESTION, "threshold")

CALIBRATED_REPLY = {**REPLY, "calibration": {QUESTION: {"threshold": 0.3, "auroc": 0.998}}}


def probability(reply):
    """The value at REPLY_PATH; raises KeyError or TypeError when the reply lacks it."""
    v = reply
    for k in REPLY_PATH:
        v = v[k]
    return v


def threshold(reply):
    """The value at THRESHOLD_PATH when it is a probability above 0, else None: a reply
    without it, or with anything else there, never raises."""
    v = reply
    for k in THRESHOLD_PATH:
        if not isinstance(v, dict) or k not in v:
            return None
        v = v[k]
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 < v <= 1:
        return None                      # NaN fails `0 < v` too
    return float(v)


def _selftest():
    assert set(REQUEST) <= REQUEST_KEYS and {"questions", "text"} <= set(REQUEST)
    assert probability(REPLY) == 0.02
    for bad in ({}, {"answers": {}}, {"answers": {QUESTION: None}}):
        try:
            probability(bad)
            raise AssertionError(f"a reply without the path was read: {bad}")
        except (KeyError, TypeError):
            pass
    assert threshold(CALIBRATED_REPLY) == 0.3 and threshold(REPLY) is None
    for bad in (None, {"calibration": None}, {"calibration": {QUESTION: {"threshold": float("nan")}}},
                {"calibration": {QUESTION: {"threshold": True}}}, {"calibration": {QUESTION: {"threshold": 0}}}):
        assert threshold(bad) is None, f"read a threshold from {bad}"
    print("scorer_contract selftest ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(_selftest())
