import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.build import ROOT, build, publish, stage_pages


class TestDistribution(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name).resolve()
        self.stage = self.root / "stage"
        self.design = self.stage / "assets/design-system"
        self.design.mkdir(parents=True)
        self.tokens = self.design / "tokens.css"
        self.tokens.write_text(":root { --background: white; }", encoding="utf-8")
        self.output = self.root / "dist"
        self.output.mkdir()
        (self.output / "index.html").write_bytes(b"previous")

    def test_stage_only_copies_runtime_files(self):
        stage_pages(ROOT, self.stage)
        for locale in ("", "pt-br"):
            for name in ("resume.pdf", "index.html"):
                self.assertEqual((self.stage / locale / name).read_bytes(), (ROOT / locale / name).read_bytes())
        self.assertEqual(
            {file.relative_to(self.stage).as_posix() for file in self.stage.rglob("*") if file.is_file()},
            {"index.html", "resume.pdf", "pt-br/index.html", "pt-br/resume.pdf",
             "assets/belvo.svg", "assets/zyte-favicon.svg", "assets/birdie-logo.svg",
             "assets/monks-logo.svg", "assets/logo-usp.svg", "assets/design-system/tokens.css"},
        )

    def test_shared_token_cannot_return_in_local_layout(self):
        self.tokens.write_text(":root { --page-shell-padding: 0; }", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "--page-shell-padding"):
            stage_pages(ROOT, self.stage)

    def test_unlocked_candidate_cannot_replace_official_site(self):
        shutil.copytree(self.design, self.root / "assets/design-system")
        with self.assertRaises((ValueError, OSError)):
            build(self.root)
        self.assertEqual((self.output / "index.html").read_bytes(), b"previous")

    def test_failed_rename_restores_previous_site(self):
        replace = Path.replace

        def fail_second_rename(source, target):
            if source == self.stage:
                raise PermissionError("busy")
            return replace(source, target)

        with patch.object(Path, "replace", fail_second_rename):
            with self.assertRaisesRegex(PermissionError, "busy"):
                publish(self.stage, self.output, self.root / "previous")
        self.assertEqual((self.output / "index.html").read_bytes(), b"previous")
