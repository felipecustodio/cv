"""Regression checks for the text comparison used in PDF CI."""

from contextlib import redirect_stdout
import io
from pathlib import Path
import sys
import unittest


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".github/scripts"))
from validate_pdf_text import ats_visible_text, compare_ats_fields, compare_text


class ValidatePdfTextTest(unittest.TestCase):
    def test_normalizes_wrapping_and_pypdf_punctuation_spacing(self):
        with redirect_stdout(io.StringIO()):
            self.assertTrue(compare_text(
                "Experiência\nMar. 2025\nAWS (S3, Lambda)",
                "Experiência Mar . 2025\nAWS (S3 , Lambda)",
                "pypdf",
                pypdf_spacing=True,
            ))

    def test_rejects_omitted_reordered_or_corrupted_text(self):
        expected = "Experiência\nBelvo\nSkills\nPython"
        for actual in ("Experiência\nSkills\nPython", "Skills\nPython\nExperiência\nBelvo",
                       "Experiencia\nBelvo\nSkills\nPython"):
            with self.subTest(actual=actual), redirect_stdout(io.StringIO()):
                self.assertFalse(compare_text(expected, actual, "reader"))

    def test_only_discards_trailing_known_pdf_link_annotations(self):
        url = "https://example.com/"
        lines = ["Experience", url, "Skills", "Python", f"{url} https://example.org/"]
        self.assertEqual(
            ats_visible_text(lines, {url, "https://example.org/"}),
            f"Experience\n{url}\nSkills\nPython",
        )
        self.assertEqual(ats_visible_text(lines, {url}), "\n".join(lines))

    def test_rejects_incorrect_employer_and_missing_skill(self):
        data = {
            "work": [{"name": "Belvo", "position": "Software Engineer"}],
            "skills": [{"name": "Cloud", "keywords": ["Google Cloud Platform", "BigQuery"]}],
        }
        role = {"employer": "Belvo", "title": "Software Engineer"}
        skills = ["Google Cloud Platform", "BigQuery"]
        with redirect_stdout(io.StringIO()):
            self.assertTrue(compare_ats_fields(data, "en", {"roles": [role], "skills": skills}))
            self.assertFalse(compare_ats_fields(
                data, "en", {"roles": [{**role, "employer": "Remote"}], "skills": skills}
            ))
            self.assertFalse(compare_ats_fields(data, "en", {"roles": [role], "skills": ["BigQuery"]}))


if __name__ == "__main__":
    unittest.main()
