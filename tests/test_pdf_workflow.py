import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml


class TestPdfWorkflow(unittest.TestCase):
    def test_web_push_catches_unpublished_print_changes(self):
        workflow = Path(__file__).resolve().parents[1] / '.github/workflows/action.yml'
        steps = yaml.safe_load(workflow.read_text(encoding='utf-8'))['jobs']['build']['steps']
        script = next(step['run'] for step in steps if step.get('id') == 'print')
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        env = dict(os.environ, GIT_AUTHOR_NAME='Test', GIT_COMMITTER_NAME='Test',
                   GIT_AUTHOR_EMAIL='test@example.org', GIT_COMMITTER_EMAIL='test@example.org')

        def git(*args):
            return subprocess.check_output(['git', *args], cwd=root, env=env, text=True).strip()

        def snapshot(files):
            for name, text in files.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding='utf-8')
            git('update-index', '--add', '--', *files)
            parents = ['-p', 'HEAD'] if git('rev-list', '--all', '--count') != '0' else []
            sha = git('commit-tree', git('write-tree'), *parents, '-m', 'Fixture')
            git('update-ref', 'HEAD', sha)

        def decision(event='push'):
            output = root / 'output'
            output.write_bytes(b'')
            subprocess.run(['sh', '-ec', script], cwd=root, check=True,
                           env=dict(env, GITHUB_EVENT_NAME=event, GITHUB_OUTPUT='output'))
            return output.read_text(encoding='utf-8').strip()

        git('init', '-q', '-b', 'main')
        snapshot({'resume.pdf': 'EN', 'pt-br/resume.pdf': 'PT', 'resume.yaml': 'first',
                  'main.tex': 'first', 'pt-br/main.tex': 'first'})
        snapshot({'index.html': 'style'})
        self.assertEqual(decision(), 'compile=false')
        self.assertEqual(decision('workflow_dispatch'), 'compile=true')
        snapshot({'resume.yaml': 'second', 'main.tex': 'second', 'pt-br/main.tex': 'second'})
        snapshot({'index.html': 'new style'})
        self.assertEqual(decision(), 'compile=true')
        snapshot({'resume.pdf': 'new EN'})
        self.assertEqual(decision(), 'compile=true')
        snapshot({'pt-br/resume.pdf': 'new PT'})
        self.assertEqual(decision(), 'compile=false')
        snapshot({'assets/pdf/logo.png': 'new logo'})
        self.assertEqual(decision(), 'compile=true')
