#!/usr/bin/env python3
import sys
import os
import unittest
import tempfile
import shutil
import yaml
import filecmp
import io
import contextlib
import importlib.util

# Add parent directory to path to import the update_resume module
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../.github/scripts')))

# Import the main function directly from the actual path
try:
    from .github.scripts.update_resume import main
except ImportError:
    # Alternative import path for running directly
    script_path = os.path.join(os.path.dirname(__file__), '..', '.github', 'scripts', 'update_resume.py')
    if os.path.exists(script_path):
        spec = importlib.util.spec_from_file_location("update_resume", script_path)
        update_resume = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(update_resume)
        main = update_resume.main
    else:
        print("Warning: Could not import update_resume.py")
        def main():
            print("Mock main function")

class TestIntegration(unittest.TestCase):
    def setUp(self):
        """Set up test environment with sample files."""
        # Save the original sys.argv
        self.original_argv = sys.argv

        # Create a temporary directory for test files
        self.test_dir = tempfile.mkdtemp()

        # Create .github/scripts directory structure in temp dir
        os.makedirs(os.path.join(self.test_dir, '.github', 'scripts'))

        # Sample YAML data
        self.yaml_data = {
            'basics': {
                'name': 'Integration Test',
                'label': 'Software Engineer',
                'email': 'integration@test.com',
                'url': 'https://test.com',
                'profiles': [
                    {
                        'network': 'GitHub',
                        'username': 'integration',
                        'url': 'https://github.com/integration'
                    },
                    {
                        'network': 'LinkedIn',
                        'username': 'integration',
                        'url': 'https://linkedin.com/in/integration'
                    }
                ]
            },
            'work': [
                {
                    'name': 'Integration Corp',
                    'url': 'https://integrationcorp.com',
                    'position': 'Test Engineer',
                    'location': 'Remote',
                    'startDate': '2023-01-01',
                    'endDate': '2025-04-30',
                    'summary': 'Integration testing',
                    'highlights': ['Wrote integration tests', 'Ensured system worked end-to-end']
                }
            ],
            'education': [
                {
                    'institution': 'Testing University',
                    'location': 'Test City',
                    'area': 'Testing',
                    'studyType': 'Master',
                    'startDate': '2020-01-01',
                    'endDate': '2022-12-31',
                    'courses': ['Advanced Testing']
                }
            ],
            'skills': [
                {
                    'name': 'Languages',
                    'keywords': ['Test Language (Native)']
                },
                {
                    'name': 'Skills and Tools',
                    'keywords': ['Testing', 'Integration', 'Python']
                }
            ]
        }

        # Create the files for testing
        self.yaml_path = os.path.join(self.test_dir, 'resume.yaml')
        with open(self.yaml_path, 'w') as f:
            yaml.dump(self.yaml_data, f)

        self.html_path = os.path.join(self.test_dir, 'index.html')
        shutil.copyfile(os.path.join(os.path.dirname(__file__), 'web_template.html'), self.html_path)

        self.tex_path = os.path.join(self.test_dir, 'main.tex')
        with open(self.tex_path, 'w') as f:
            f.write(r"""
            % PDF_LAYOUT:START
            \documentclass[letterpaper,10pt]{article}
            \def\ResumeLayoutTopMarginAdjustment{-.5in}
            % PDF_LAYOUT:END

            \begin{document}

            %----------HEADING-----------------
            % HEADER:START
            \begin{tabular*}{\textwidth}
                {l@{\extracolsep{\fill}}l@{\extracolsep{6pt}}r}
                \textbf{\LARGE Old Name} & Email: & \href{mailto:old@example.com}{old@example.com} \\
                {\large Old Label} & Github: & \href{https://github.com/old}{github.com/old} \\
                & LinkedIn: & \href{https://linkedin.com/in/old}{linkedin.com/in/old} \\
            \end{tabular*}
            % HEADER:END


            %-----------EXPERIENCE-----------------
            \section{Experience}

            % EXPERIENCE:START
            \resumeSubHeadingListStart
              \resumeSubheading
                  {Old Company}{Old Location}
                  {Old Position}{Jan. 2020 - Dec. 2022}
                  \resumeItemListStart
                    \resumeItemNoTitle
                        {Old Summary}
                  \resumeItemListEnd
            \resumeSubHeadingListEnd
            % EXPERIENCE:END

            %-----------EDUCATION-----------------
            \section{Education}
              % EDUCATION:START
              \resumeSubHeadingListStart
                \resumeSubheading
                  {Old University}{Old Location}
                  {Old Degree}{Jan. 2015 -- Dec. 2019}

                  \resumeItemListStart
                    \resumeSubItemNoBullet
                      {Old course}
                  \resumeItemListEnd
              \resumeSubHeadingListEnd
              % EDUCATION:END

            %-------- SKILLS------------
            \section{Skills \& Competencies}
              % SKILLS:START
              \resumeItemListStart
                 \resumeItem{Old Skills}{}
              \resumeItemListEnd
              % SKILLS:END

%-------------------------------------------
            \end{document}
            """)

        layout_path = os.path.join(self.test_dir, "layout.yaml")
        with open(layout_path, "w") as f:
            yaml.safe_dump({
                "web": {
                    "tokens": {"page-shell-padding": "2rem"},
                    "dark": {"background": "#101010"},
                    "mobile-breakpoint": "720px",
                },
                "pdf": {"PaperSize": "a4paper", "BaseFontSize": "11pt", "TopMarginAdjustment": "-0.25in"},
            }, f)

        # Make a copy of the script to the test directory
        self.script_path = os.path.join(self.test_dir, '.github', 'scripts', 'update_resume.py')
        original_script_path = os.path.join(os.path.dirname(__file__), '..', '.github', 'scripts', 'update_resume.py')
        if os.path.exists(original_script_path):
            shutil.copy(original_script_path, self.script_path)
        else:
            # Create a minimal version for testing if the original doesn't exist
            with open(self.script_path, 'w') as f:
                f.write("""
import yaml
import re
import os
from datetime import datetime

def format_date(date_str):
    if not date_str:
        return "Present"
    date_obj = datetime.strptime(date_str, "%Y-%m-%d")
    return date_obj.strftime("%b. %Y")

def load_yaml_data(file_path):
    with open(file_path, 'r') as file:
        data = yaml.safe_load(file)
    return data

def update_html_file(data, file_path):
    with open(file_path, 'r') as file:
        html_content = file.read()

    # Simple replacement for testing
    html_content = html_content.replace('Old content', 'Updated content')

    with open(file_path, 'w') as file:
        file.write(html_content)

def update_latex_file(data, file_path):
    with open(file_path, 'r') as file:
        latex_content = file.read()

    # Simple replacement for testing
    latex_content = latex_content.replace('Old', 'New')

    with open(file_path, 'w') as file:
        file.write(latex_content)

def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    repo_root = os.path.abspath(os.path.join(script_dir, '../..'))

    yaml_path = os.path.join(repo_root, 'resume.yaml')
    html_path = os.path.join(repo_root, 'index.html')
    tex_path = os.path.join(repo_root, 'main.tex')

    data = load_yaml_data(yaml_path)

    update_html_file(data, html_path)
    update_latex_file(data, tex_path)

    print("Updated HTML and LaTeX files successfully!")

if __name__ == "__main__":
    main()
                """)

        # Save file paths before and after modification
        self.html_before = os.path.join(self.test_dir, 'index.html.before')
        self.tex_before = os.path.join(self.test_dir, 'main.tex.before')
        shutil.copy(self.html_path, self.html_before)
        shutil.copy(self.tex_path, self.tex_before)

    def tearDown(self):
        """Clean up after tests."""
        # Restore original sys.argv
        sys.argv = self.original_argv

        # Remove temporary directory
        shutil.rmtree(self.test_dir)

    def capture_output(self, func, *args, **kwargs):
        """Capture stdout output from a function call."""
        captured_output = io.StringIO()
        with contextlib.redirect_stdout(captured_output):
            func(*args, **kwargs)
        return captured_output.getvalue()

    def test_main_function(self):
        """Test that the main function correctly updates both files."""
        # Change working directory to test directory
        original_cwd = os.getcwd()
        os.chdir(self.test_dir)

        try:
            # Monkey patch os.path.abspath to return test directory paths
            original_abspath = os.path.abspath
            def mock_abspath(path):
                if path.endswith('../..'):
                    return self.test_dir
                return original_abspath(path)

            os.path.abspath = mock_abspath

            # Run the main function
            output = self.capture_output(main)

            # Restore original abspath
            os.path.abspath = original_abspath

            # Check that the output indicates success
            self.assertIn("Updated HTML and LaTeX files successfully", output)

            # Check that files were modified
            self.assertFalse(filecmp.cmp(self.html_path, self.html_before), "HTML file should be modified")
            self.assertFalse(filecmp.cmp(self.tex_path, self.tex_before), "LaTeX file should be modified")

            # Check specific content in files
            with open(self.html_path, 'r') as f:
                html_content = f.read()
            self.assertIn("--page-shell-padding: 2rem;", html_content)
            self.assertIn("--background: #101010;", html_content)
            self.assertIn("@media (max-width: 720px)", html_content)
            self.assertNotIn("640px", html_content)
            self.assertNotIn('Old content', html_content)
            self.assertEqual(html_content.count("Integration Corp"), 1)
            self.assertEqual(html_content.count("Testing University"), 1)

            with open(self.tex_path, 'r') as f:
                tex_content = f.read()
            self.assertIn(r"\documentclass[a4paper,11pt]{article}", tex_content)
            self.assertIn(r"\def\ResumeLayoutTopMarginAdjustment{-0.25in}", tex_content)
            self.assertNotIn(r"\documentclass[letterpaper,10pt]", tex_content)
            self.assertNotIn('Old Name', tex_content)
            self.assertNotIn('Old Label', tex_content)
            self.assertEqual(tex_content.count(r"\section{Experience}"), 1)
            self.assertEqual(tex_content.count("Integration Corp"), 1)

        finally:
            # Change back to original directory
            os.chdir(original_cwd)

    def test_production_templates_sync(self):
        """Test that the generator runs successfully against the actual production templates in the repository."""
        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
        actual_yaml = os.path.join(base_dir, 'resume.yaml')
        actual_html = os.path.join(base_dir, 'index.html')
        actual_tex = os.path.join(base_dir, 'main.tex')
        actual_script = os.path.join(base_dir, '.github', 'scripts', 'update_resume.py')

        # Create temporary copies
        temp_html = os.path.join(self.test_dir, 'index.html')
        temp_tex = os.path.join(self.test_dir, 'main.tex')
        shutil.copy(actual_html, temp_html)
        shutil.copy(actual_tex, temp_tex)

        spec = importlib.util.spec_from_file_location("update_resume_prod", actual_script)
        prod_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(prod_module)

        data = prod_module.load_yaml_data(actual_yaml)

        try:
            # First pass
            prod_module.update_html_file(data, temp_html)
            prod_module.update_latex_file(data, temp_tex)
            
            with open(temp_html, 'r') as f:
                html_first = f.read()
            with open(temp_tex, 'r') as f:
                tex_first = f.read()

            # Second pass (verifies idempotency)
            prod_module.update_html_file(data, temp_html)
            prod_module.update_latex_file(data, temp_tex)

            with open(temp_html, 'r') as f:
                html_second = f.read()
            with open(temp_tex, 'r') as f:
                tex_second = f.read()
        except Exception as e:
            self.fail(f"Failed to generate output using actual production templates: {e}")

        # Verify idempotency
        self.assertEqual(html_first, html_second, "HTML generation should be idempotent (no duplicate sections on re-run)")
        self.assertEqual(tex_first, tex_second, "LaTeX generation should be idempotent (no duplicate sections on re-run)")

        # Verify comment markers exist and template replaced successfully
        self.assertIn("<!-- EXPERIENCE:START -->", html_first)
        self.assertIn("<!-- EDUCATION:START -->", html_first)
        self.assertIn("<!-- SKILLS:START -->", html_first)
        self.assertIn('href="#resume-content"', html_first)
        self.assertIn('id="resume-content" tabindex="-1"', html_first)
        self.assertIn('href="pt-br/"', html_first)
        self.assertIn('src="assets/belvo.svg" width="48" height="48" alt=""', html_first)
        self.assertIn("Skip to content", html_first)
        self.assertNotIn("UI:CURRICULUM_VITAE", html_first)

        self.assertIn("% HEADER:START", tex_first)
        self.assertIn("% EXPERIENCE:START", tex_first)
        self.assertIn("% EDUCATION:START", tex_first)
        self.assertIn("% SKILLS:START", tex_first)
        en_summary = data["basics"]["summary"]["en"]
        self.assertNotIn(en_summary, html_first)
        self.assertIn(r"\resumeSummary{" + en_summary + "}", tex_first)

        # Verify that the configured Brazilian Portuguese locale renders from the same templates.
        pt_dir = os.path.join(self.test_dir, "pt-br")
        os.makedirs(pt_dir)
        pt_html = os.path.join(pt_dir, "index.html")
        pt_tex = os.path.join(pt_dir, "main.tex")
        with open(actual_html, "r") as f:
            html_template = f.read()
        with open(actual_tex, "r") as f:
            tex_template = f.read()

        prod_module.update_html_file(data, pt_html, "pt-BR", "../", html_template)
        prod_module.update_latex_file(data, pt_tex, "pt-BR", tex_template)

        with open(pt_html, "r") as f:
            pt_html_content = f.read()
        with open(pt_tex, "r") as f:
            pt_tex_content = f.read()

        prod_module.update_html_file(data, pt_html, "pt-BR", "../", html_second)
        prod_module.update_latex_file(data, pt_tex, "pt-BR", tex_second)
        with open(pt_html, "r") as f:
            self.assertEqual(f.read(), pt_html_content)
        with open(pt_tex, "r") as f:
            self.assertEqual(f.read(), pt_tex_content)

        root = "https://www.felipecustodio.dev/cv/"
        for page, prefix, suffix, lang, switch in (
            (html_second, "", "", "en", "pt-br/"),
            (pt_html_content, "../", "pt-br/", "pt-BR", "../"),
        ):
            with self.subTest(locale=lang):
                self.assertIn(f'<link rel="canonical" href="{root}{suffix}">', page)
                for code, path in (("en", ""), ("pt-BR", "pt-br/"), ("x-default", "")):
                    self.assertEqual(page.count(f'rel="alternate" hreflang="{code}" href="{root}{path}"'), 1)
                self.assertIn('href="https://www.felipecustodio.dev/"', page)
                self.assertIn('href="https://www.felipecustodio.dev/blog/"', page)
                self.assertIn('href="resume.pdf" download=', page)
                self.assertIn(f'href="{switch}" lang=', page)
                self.assertEqual(page.count(f'href="./" lang="{lang}" aria-current="page"'), 1)
                self.assertIn('id="language-options">', page)
                self.assertIn('class="theme-toggle" type="button" hidden', page)
                strings = data["strings"][lang]
                for attr, key in (("label-dark", "darkMode"), ("label-light", "lightMode"),
                                  ("switch-dark", "switchToDarkMode"), ("switch-light", "switchToLightMode")):
                    self.assertIn(f'data-{attr}="{strings[key]}"', page)
                self.assertIn(f'aria-label="{strings["languageMenu"]}"', page)
                order = []
                for asset in ("theme.js", "tokens.css", "base.css", "components.css"):
                    local = f'"{prefix}assets/design-system/{asset}"'
                    self.assertEqual(page.count(local), 1)
                    order.append(page.index(local))
                self.assertEqual(order, sorted(order))
                self.assertLess(order[-1], page.index("<style>"))
                self.assertIn("@media (max-width: 680px)", page)
                self.assertNotIn("../../assets/", page)
                self.assertNotIn("localStorage", page)
                self.assertNotIn("--background:", page)
                self.assertRegex(page, r"/\* WEB_DARK_LAYOUT:START \*/\s*/\* WEB_DARK_LAYOUT:END \*/")

        self.assertIn('lang="pt-BR"', pt_html_content)
        self.assertIn("<title>Felipe Scrochio Cust", pt_html_content)
        self.assertIn("- CV</title>", pt_html_content)
        self.assertNotIn("UI:PAGE_TITLE", pt_html_content)
        self.assertIn("Experi", pt_html_content)
        self.assertIn('href="resume.pdf"', pt_html_content)
        self.assertIn('href="../"', pt_html_content)
        self.assertNotIn('src="../../assets/', pt_html_content)
        self.assertIn("Pular para o conteúdo", pt_html_content)
        self.assertIn('src="../assets/belvo.svg" width="48" height="48" alt=""', pt_html_content)
        self.assertIn(r'\resumeLogo{belvo}{\ResumeLayoutWorkLogoMaxWidth}', pt_tex_content)
        self.assertIn(r'\resumeLogo{logo-usp}{\ResumeLayoutEducationLogoMaxWidth}', pt_tex_content)
        self.assertIn(r'\texorpdfstring{\resumeSectionIcon{briefcase}}{}', pt_tex_content)
        self.assertIn(r"\section{Experi", pt_tex_content)
        self.assertIn("Presente", pt_tex_content)
        pt_summary = data["basics"]["summary"]["pt-BR"]
        self.assertNotIn(pt_summary, pt_html_content)
        self.assertIn(r"\resumeSummary{" + pt_summary + "}", pt_tex_content)
        self.assertNotIn(en_summary, pt_html_content)
        self.assertNotIn(en_summary, pt_tex_content)

if __name__ == '__main__':
    unittest.main()
