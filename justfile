set shell := ["sh", "-cu"]
set windows-shell := ["sh", "-cu"]

python := env("PYTHON", "python")

default:
    @just --list

install:
    "{{python}}" -m pip install -r requirements-dev.txt

generate:
    "{{python}}" -X utf8 .github/scripts/update_resume.py

test:
    "{{python}}" -X utf8 -m unittest discover tests/

update-design tag:
    "{{python}}" scripts/update_design.py "{{tag}}"

verify-design:
    "{{python}}" scripts/update_design.py --verify

test-candidate archive manifest checksums:
    @"{{python}}" scripts/test_candidate.py "{{archive}}" "{{manifest}}" "{{checksums}}"

build:
    "{{python}}" scripts/build.py

pdf:
    tectonic main.tex
    cd pt-br && tectonic main.tex

check: generate test build

preview port="4173": build
    "{{python}}" -m http.server {{port}} --bind 127.0.0.1 --directory dist
