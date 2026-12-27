"""Grille's embed settings: its own section, the global one, and the environment."""
import contextlib
import io
import json
import os
import unittest
from unittest import mock
from pathlib import Path

from tests.harness import GrilleCase
from grille import main
import _embed as embed
import _settings as panoply
from grillelib.config import apply_embed


class EmbedderTest(GrilleCase):
    """Grille's own embed section over the global one, under the environment, and
    refused foreign flags."""

    def test_a_link_planted_at_the_lock_is_refused_without_a_traceback(self):
        with contextlib.ExitStack() as stack:
            stack.enter_context(embed.settings(**{n: getattr(embed, n) for n in ("MODEL", "OLLAMA", "AUTOSTART", "VENV")}))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            cfg = panoply.path()
            cfg.parent.mkdir(parents=True, exist_ok=True)
            victim = cfg.parent / "victim"
            victim.write_text("keep")
            cfg.with_name(cfg.name + ".lock").symlink_to(victim)
            with self.assertRaises(SystemExit) as e:
                main(["configure", "embedder", "--no-autostart"])
            self.assertIn("grille: not written", str(e.exception.code))
            self.assertEqual(victim.read_text(), "keep")

    def test_check_reports_the_embedder_sift_falls_back_to(self):
        """Settings sift cannot read fall back to the shipped ones; check must say the same."""
        out = io.StringIO()
        with contextlib.ExitStack() as stack:
            stack.enter_context(embed.settings(**{n: getattr(embed, n) for n in ("MODEL", "OLLAMA", "AUTOSTART", "VENV")}))
            stack.enter_context(contextlib.redirect_stdout(out))
            stack.enter_context(mock.patch("grillelib.config.embed_layers", side_effect=ValueError("bad settings")))
            stack.enter_context(mock.patch.object(embed, "resolve_backend", return_value=("onnx", "m")))
            main(["check"])
        self.assertIn("embedder: onnx (m)", out.getvalue())
        self.assertNotIn("none reachable", out.getvalue())

    def test_check_names_the_command_that_repairs_the_virtualenv(self):
        """The one line a person gets when the venv's packages are too old, command included."""
        out = io.StringIO()
        fix = "/Users/someone/.panoply/venv/bin/python -m pip install 'tokenizers>=1,<2'"
        with embed.settings(_ACTIVE=None, AUTOSTART=False, OLLAMA="http://127.0.0.1:1", VENV=Path(self.d)), \
                mock.patch.object(embed, "onnx_status", return_value=(False, fix)), \
                mock.patch("grillelib.admin.config.apply_embed", return_value={}), contextlib.redirect_stdout(out):
            main(["check"])
        self.assertIn(fix, out.getvalue())

    def test_embed_settings(self):
        """Every layer of the embed settings, end to end."""
        with contextlib.ExitStack() as stack:
            stack.enter_context(embed.settings(**{n: getattr(embed, n) for n in ("MODEL", "OLLAMA", "AUTOSTART", "VENV")}))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
            cfg = panoply.path()
            cfg.parent.mkdir(parents=True, exist_ok=True)
            # an unreadable shared file: nothing is overwritten
            cfg.write_text('{"embed": {"model": "x",}}')
            try:
                main(["configure", "embedder", "--model", "m-all"])
                self.fail("a write over an unreadable file went ahead")
            except SystemExit as e:
                self.assertIn("--reset", str(e.code), e.code)
            cfg.unlink()
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(main(["migrate"]), 0)
            self.assertEqual(out.getvalue(), "migrate: nothing pending\n")
            main(["configure", "embedder", "--model", "m-old"])
            main(["configure", "embedder", "--model", "m-all", "--global"])
            self.assertEqual(panoply.load()[0], {"embed": {"model": "m-all"}, "grille": {"embed": {"model": "m-old"}}}, panoply.load())
            main(["configure", "embedder", "--model", "m-own", "--no-autostart"])
            got = apply_embed()
            self.assertTrue(got["model"] == ("m-own", "grille") and got["venv"][1] != "grille", got)
            main(["configure", "embedder", "--autostart", "default"])
            self.assertNotIn("autostart", panoply.load()[0]["grille"]["embed"], "--autostart default did not clear it")
            os.environ["PANOPLY_VENV"] = "/env/v"
            try:
                self.assertEqual(apply_embed()["venv"], (Path("/env/v"), "env PANOPLY_VENV"), "grille's venv beat the environment")
            finally:
                del os.environ["PANOPLY_VENV"]
            main(["configure", "embedder", "--model", "default"])
            self.assertEqual(apply_embed()["model"], ("m-all", "global"))
            cfg.write_text(json.dumps({**panoply.load()[0], "locket": {"embd": {}}}))
            main(["configure", "embedder", "--reset"])      # another piece's typo blocks nothing
            self.assertEqual(panoply.load()[0], {"embed": {"model": "m-all"}, "locket": {"embd": {}}}, panoply.load())
            for argv, flag in ((["embedder", "--withhold", "0.4"], "--withhold"), (["relay", "--global"], "--global"),
                               (["score", "--model", "x"], "--model")):
                try:
                    main(["configure", *argv])
                    self.fail(f"{flag} was ignored")
                except SystemExit as e:
                    self.assertIn(flag, str(e.code), e.code)
            cfg.unlink()


if __name__ == "__main__":
    unittest.main()
