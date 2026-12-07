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

- Python 3.6+
- LaTeX environment (for local PDF generation)
- Git

### Installation

1. Clone this repository:
   ```bash
   git clone https://github.com/yourusername/cv.git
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

### Generate PDF Locally

To generate the PDF locally:

```bash
tectonic main.tex
tectonic pt-br/main.tex
```

The PDF build uses the [bundled Archivo fonts](assets/fonts/archivo/OFL.txt). The static font files come from the [Archivo project](https://github.com/Omnibus-Type/Archivo) and are included so Tectonic can use the same faces locally and in CI.

PDF graphics are bundled as PNGs in [assets/pdf](assets/pdf). A company or school logo uses the same filename stem as its website asset in `resume.yaml`. Contact and section icons come from [Phosphor Core v2.0.8](https://github.com/phosphor-icons/core/tree/v2.0.8) under the [MIT license](assets/pdf/phosphor/LICENSE.txt).

## GitHub Actions Workflow

This project uses two main GitHub Actions workflows:

1. **Validate Resume Generation**:
   - Triggered on pull requests that affect resume sources, templates, generator, or tests
   - Runs tests and regeneration checks
   - Fails if generated `index.html` and `main.tex` are out of sync with committed files
   - Checks PDF text and reading order against the source YAML in both languages

2. **Update Resume from YAML**:
   - Triggered when `resume.yaml` or `layout.yaml` changes
   - Runs tests to validate changes
   - Updates HTML and LaTeX files for every locale configured in `resume.yaml`
   - Commits changes back to the repository

3. **Build PDF Resume**:
   - Builds after the update workflow completes successfully
   - Compiles every localized LaTeX source to its matching PDF
   - Runs the same PDF text check before publishing the files
   - Commits the generated PDFs and makes them available as artifacts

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

The website is automatically deployed to Vercel when changes are pushed to the main branch.

## Customization

Edit [`layout.yaml`](layout.yaml) to adjust margins, spacing, typography, theme colors, or the mobile breakpoint. The `web` section uses CSS values. The `pdf` section uses LaTeX dimensions and document options, and `pdf-locales` can override those values for a language. PDF margin adjustments are relative to the dimensions set by `fullpage`.

Run `python .github/scripts/update_resume.py` to apply the settings to both languages. Run `tectonic main.tex` and `tectonic pt-br/main.tex` to compile the updated LaTeX sources.

### Customize HTML Template

Edit the `index.html` file, maintaining the comment markers that serve as placeholders for dynamically generated content.

### Customize LaTeX Template

Edit the `main.tex` file, maintaining the section markers that serve as placeholders for dynamically generated content.

## Acknowledgments

- [wtfjoke/setup-tectonic](https://github.com/wtfjoke/setup-tectonic) for LaTeX compilation
- Vercel for website hosting
