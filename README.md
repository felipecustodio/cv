<p align="center">
  <img src="assets/banner.png" />
</p>

<p align="center">
    Powered by <a href="https://github.com/wtfjoke/setup-tectonic">wtfjoke/setup-tectonic</a>
</p>

# YAML-Driven Resume/CV Generator

A modern, automated system for maintaining both web and PDF versions of your professional resume from a single YAML source.

## Project Overview

This project uses a single YAML data source to generate localized LaTeX PDF resumes and HTML website versions. English is served at the root, while Brazilian Portuguese is served at `/pt-br/`. The LaTeX is compiled and rendered automatically via the setup-tectonic GitHub action, and deployed to the web via Vercel, hosted at [cv.felipecustodio.dev](https://cv.felipecustodio.dev).

The system also supports Overleaf git sync, allowing use of the Overleaf editor while syncing changes to the git repository.

## Features

- **Single Source of Truth**: Manage your resume data in one YAML file
- **Dual Output Formats**:
  - Professional PDF resume (LaTeX)
  - Modern HTML website
- **Localized Versions**: English and Brazilian Portuguese content, interface strings, dates, PDFs, and web pages are generated from `resume.yaml`
- **Automated Workflow**:
  - Update resume by simply editing the YAML file
  - Tests automatically run to validate changes
  - PDF and HTML outputs generated automatically
  - CI/CD pipeline for deployment
- **Extensible Design**: Easily customize HTML and LaTeX templates

## Project Structure

```
├── index.html          # HTML template/output
├── main.tex            # LaTeX template/output
├── layout.yaml         # Web and PDF layout settings
├── resume.yaml         # Source data (edit this file!)
├── resume.pdf          # Generated PDF output
├── pt-br/              # Brazilian Portuguese generated HTML, LaTeX, and PDF
├── assets/             # Static assets for website
└── tests/              # Testing suite
    ├── test_update_resume.py
    ├── test_integration.py
    └── test_regex_patterns.py
```

## Getting Started

### Prerequisites

- Python 3.10 with an active virtual environment
- LaTeX environment (for local PDF generation)
- Git

### Installation

1. Clone this repository:
   ```bash
   git clone https://github.com/felipecustodio/cv.git
   cd cv
   ```

2. Install Python dependencies:
   ```bash
   pip install -r requirements-dev.txt
   ```

## Usage

### Update Your Resume

1. Edit the `resume.yaml` file with updated information
2. Run the update script:
   ```bash
   python .github/scripts/update_resume.py
   ```
3. Your updates will be reflected in the generated English and Brazilian Portuguese HTML and LaTeX files

### Build and preview the website

Use Python 3.10.18 or a newer Python 3.10 patch. The static build uses only the Python standard library and local files.
It checks the installed design release, then replaces `dist/` with both HTML pages, their PDFs, logos, and design assets.

```sh
python scripts/update_design.py --verify
python scripts/build.py
python -m http.server 4173 --bind 127.0.0.1 --directory dist
```

Open `http://127.0.0.1:4173/` and `http://127.0.0.1:4173/pt-br/`.
Check the language selector, keyboard focus, theme, and PDF download on each page.
Keep all local links relative so both pages also work under `/cv/`.

The equivalent recipes are `just verify-design`, `just build`, and `just preview`.
Use `just generate` to refresh the templates and `just test` to run the Python tests.
On Windows, use Git Bash for the recipes or run the Python commands directly with `-X utf8`.

### Update the design system

The shared package supplies colors, fonts, icons, focus styles, buttons, and the theme switch.
Change shared styles in the design system. Keep the CV layout and its 680 px breakpoint in `layout.yaml`.

To install a published version, authenticate `gh` with access to the design repository.
The following example downloads an exact release from GitHub. Use the approved tag in place of `v1.0.0`.

```sh
python scripts/update_design.py v1.0.0 --dry-run
python scripts/update_design.py v1.0.0
```

`just update-design v1.0.0` runs the second command.
For an offline installation, use the verified lock and ZIP digest for the same release:

```sh
python scripts/update_design.py v1.0.0 --archive design-system-v1.0.0.zip --sha256 DIGEST --lock PATH_TO_VERIFIED_LOCK
```

Run the tests and the static build. Review `assets/design-system/`, `design.lock.json`, and `design.manifest.json` together.
The lock records the installed version. Never edit these files by hand.
To restore a previous release, repeat its installation command with `--rollback`, then verify and rebuild.

Before publication, use three approved local files to test a candidate:

```sh
python scripts/test_candidate.py design-system-v1.0.0.zip manifest.json SHA256SUMS
```

`just test-candidate` accepts the same three paths.
Serve the printed directory instead of `dist/`. Remove its temporary parent after testing.
The candidate leaves the checkout and release lock unchanged. The official build requires an installed release.

### Generate PDF Locally

To generate the PDF locally:

```bash
tectonic main.tex
(cd pt-br && tectonic main.tex)
```

The PDF build uses the [bundled Archivo fonts](assets/fonts/archivo/OFL.txt). The static font files come from the [Archivo project](https://github.com/Omnibus-Type/Archivo) and are included so Tectonic can use the same faces locally and in CI.

PDF graphics are bundled as PNGs in [assets/pdf](assets/pdf). A company or school logo uses the same filename stem as its website asset in `resume.yaml`. Contact and section icons come from [Phosphor Core v2.0.8](https://github.com/phosphor-icons/core/tree/v2.0.8) under the [MIT license](assets/pdf/phosphor/LICENSE.txt).

## GitHub Actions Workflow

**Validate Resume Generation** runs on pull requests and checks design updates on `main`.
It runs the tests, regenerates both languages twice, checks the committed files, builds the site, and validates PDF extraction.

**Update Resume from YAML** calls **Build PDF Resume** for source changes on `main`.
Both manual workflows use the same build. Changes to the design package alone never start the writer.
The build compares print inputs with the commit that last changed each PDF.
If an earlier run missed an update, the next build compiles and checks both PDFs before replacing either download.
One job verifies the output files and commits them only if `main` still points to the source commit.
If `main` changed during the build, run the workflow again on its new tip.
The last job checks the Vercel status for the final commit.

### PDF text and ATS checks

Poppler, pypdf, and [ATS Engine](https://github.com/VeriWorkly/ats-engine) read the English and Brazilian Portuguese PDFs on the CI runner. Their extracted text must match the localized content and reading order defined by `resume.yaml`. The check allows differences in wrapping and the spaces some readers insert around punctuation. The CI also requires ATS Engine to recover the contact fields, associate each job title with its employer in order, and include all listed technical skills.

To check the committed PDFs locally, install Poppler (including `pdftotext`) and Node.js 24, then run:

```bash
python -m pip install -r requirements.txt pypdf==6.21.4
npm ci --prefix .github/ats --ignore-scripts --no-audit --no-fund
python -X utf8 .github/scripts/validate_pdf_text.py --pdf-name resume.pdf
```

## Testing

Run all tests:

```bash
python -m unittest discover tests/
```

## Deployment

Vercel builds `dist/` from `main` with `python3 scripts/build.py`. The deployment needs neither Tectonic nor Node.js.
Check both languages and their PDFs at [the main site](https://www.felipecustodio.dev/cv/) and [the CV host](https://cv.felipecustodio.dev/).

## Customization

Edit [`layout.yaml`](layout.yaml) to adjust margins, spacing, typography, or the mobile breakpoint. The `web` section uses CSS values. The `pdf` section uses LaTeX dimensions and document options, and `pdf-locales` can override those values for a language. PDF margin adjustments are relative to the dimensions set by `fullpage`.

Run `python .github/scripts/update_resume.py` to apply the settings to both languages.
Run `tectonic main.tex` in each language directory, or use `just pdf` from the root.

### Customize HTML Template

Edit the `index.html` file, maintaining the comment markers that serve as placeholders for dynamically generated content.

### Customize LaTeX Template

Edit the `main.tex` file, maintaining the section markers that serve as placeholders for dynamically generated content.

## Acknowledgments

- [wtfjoke/setup-tectonic](https://github.com/wtfjoke/setup-tectonic) for LaTeX compilation
- Vercel for website hosting
