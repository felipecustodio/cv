"""Check that independent PDF readers recover the CV text from resume.yaml."""

import argparse
from difflib import SequenceMatcher
import json
from pathlib import Path
import re
import subprocess
from unicodedata import normalize

from update_resume import (
    build_degree_text,
    format_date,
    format_education_dates,
    get_locale_strings,
    get_locales,
    load_yaml_data,
    locale_directory,
    localize_resume_data,
)


ROOT = Path(__file__).resolve().parents[2]
ATS_CLI = ROOT / ".github/ats/node_modules/@veriworkly/ats-engine/dist/cli/index.js"


def expected_text(data, locale):
    """Construct the intended reading order directly from the localized source."""
    resume = localize_resume_data(data, locale)
    strings = get_locale_strings(data, locale)
    basics = resume["basics"]
    contacts = [f'{strings["email"]}: {basics["email"]}'] if basics.get("email") else []
    profiles = {profile["network"]: profile for profile in basics.get("profiles", [])}
    for network, prefix in (("GitHub", "github.com/"), ("LinkedIn", "linkedin.com/in/")):
        profile = profiles.get(network, {})
        if profile.get("url"):
            contacts.append(f'{strings[network.lower()]}: {prefix}{profile.get("username", "")}')

    lines = [
        basics.get("name", ""),
        basics.get("label", ""),
        " | ".join(contacts),
        basics["summary"],
        strings["experience"],
    ]
    for job in resume.get("work", []):
        dates = " - ".join(format_date(job.get(key), locale) for key in ("startDate", "endDate"))
        lines.extend([
            f'{job.get("name", "")} | {job.get("location", "")}',
            f'{job.get("position", "")} | {dates}',
            job.get("summary", ""),
            *job.get("highlights", []),
        ])

    lines.append(strings["education"])
    for education in resume.get("education", []):
        dates = format_education_dates(education, locale, " – ")
        lines.extend([
            education.get("institution", ""),
            f'{build_degree_text(education)} | {education.get("location", "")} | {dates}',
            *education.get("courses", []),
        ])

    lines.append(strings["skills"])
    for skill in resume.get("skills", []):
        lines.append(f'{skill["name"]}: {"; ".join(skill.get("keywords", []))}')
    return "\n".join(lines)


def tokens(text, *, pypdf_spacing=False):
    text = normalize("NFC", text)
    if pypdf_spacing:
        # Its coordinate-based reader can insert a space immediately before punctuation.
        text = re.sub(r"(?<=\w)[^\S\n]+(?=[.,;:](?:\s|$))", "", text)
    return text.split()


def ats_visible_text(lines, annotation_urls):
    """Drop only known annotation URLs that PDF.js appends after the page text."""
    lines = list(lines)
    while lines:
        words = lines[-1].split()
        if not words or not all(word in annotation_urls for word in words):
            break
        lines.pop()
    return "\n".join(lines)


def compare_text(expected, actual, label, *, pypdf_spacing=False):
    wanted = tokens(expected)
    found = tokens(actual, pypdf_spacing=pypdf_spacing)
    if wanted == found:
        print(f"{label}: text and reading order match resume.yaml")
        return True
    edits = SequenceMatcher(a=wanted, b=found, autojunk=False).get_opcodes()
    for tag, start, end, actual_start, actual_end in edits:
        if tag != "equal":
            before = " ".join(wanted[max(start - 4, 0):min(end + 4, len(wanted))])
            after = " ".join(found[max(actual_start - 4, 0):min(actual_end + 4, len(found))])
            print(f"{label}: mismatch near word {start + 1}\n  expected: {before}\n  extracted: {after}")
            return False


def compare_ats_fields(data, locale, parsed):
    """Require the checked ATS to associate each role with the correct employer."""
    resume = localize_resume_data(data, locale)
    expected_roles = [(job["name"], job["position"]) for job in resume.get("work", [])]
    parsed_roles = [(role.get("employer"), role.get("title")) for role in parsed.get("roles", [])]
    if parsed_roles != expected_roles:
        print(f"{locale} / ATS Engine: structured roles do not match resume.yaml")
        print(f"  expected: {expected_roles}\n  parsed:   {parsed_roles}")

    expected_skills = {
        keyword for skill in resume.get("skills", []) if not skill.get("_is_languages")
        for keyword in skill.get("keywords", [])
    }
    parsed_skills = {skill.casefold() for skill in parsed.get("skills", [])}
    missing_skills = sorted(skill for skill in expected_skills if skill.casefold() not in parsed_skills)
    if missing_skills:
        print(f"{locale} / ATS Engine: missing structured skills: {', '.join(missing_skills)}")
    if parsed_roles == expected_roles and not missing_skills:
        print(f"{locale} / ATS Engine: employers, titles and skills match resume.yaml")
        return True
    return False


def check_locale(data, locale, pdf):
    from pypdf import PdfReader

    expected = expected_text(data, locale)
    reader = PdfReader(pdf)
    annotation_urls = {
        str(action["/URI"])
        for page in reader.pages
        for annotation in page.get("/Annots", [])
        if "/URI" in (action := annotation.get_object().get("/A", {}))
    }
    poppler_text = subprocess.check_output(["pdftotext", "-enc", "UTF-8", str(pdf), "-"], encoding="utf-8")
    pypdf_text = "\n".join(page.extract_text() for page in reader.pages)
    language, _, region = locale.partition("-")
    command = ["node", str(ATS_CLI), "check", str(pdf), "--json", "--text", "--lang", language]
    if region:
        command.extend(["--region", region])
    ats_report = json.loads(subprocess.check_output(command, encoding="utf-8"))
    results = [
        compare_text(expected, poppler_text, f"{locale} / Poppler"),
        compare_text(expected, pypdf_text, f"{locale} / pypdf", pypdf_spacing=True),
        compare_text(expected, ats_visible_text(ats_report["lines"], annotation_urls), f"{locale} / ATS Engine"),
    ]

    parsed = ats_report["parsed"]
    for field in ("name", "email"):
        if parsed.get(field, "") != data["basics"].get(field, ""):
            print(f"{locale} / ATS Engine: structured {field} does not match resume.yaml")
            results.append(False)
    results.append(compare_ats_fields(data, locale, parsed))
    return all(results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf-name", default="main.pdf", help="PDF filename in each locale directory")
    args = parser.parse_args()
    data = load_yaml_data(ROOT / "resume.yaml")
    results = [
        check_locale(data, locale, ROOT / locale_directory(data, locale) / args.pdf_name)
        for locale in get_locales(data)
    ]
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
