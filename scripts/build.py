import argparse
import re
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

if __package__:
    from .update_design import verify_installed
else:
    from update_design import verify_installed


ROOT = Path(__file__).resolve().parents[1]
PUBLIC_FILES = (
    "index.html",
    "resume.pdf",
    "pt-br/index.html",
    "pt-br/resume.pdf",
    "assets/belvo.svg",
    "assets/zyte-favicon.svg",
    "assets/birdie-logo.svg",
    "assets/monks-logo.svg",
    "assets/logo-usp.svg",
)
DESIGN = "assets/design-system"


def stage_pages(root, stage):
    declarations = re.compile(r"(--[\w-]+)\s*:")
    shared = set(declarations.findall((stage / DESIGN / "tokens.css").read_text(encoding="utf-8")))
    for name in PUBLIC_FILES:
        source = root / name
        if source.resolve(strict=True) != source:
            raise ValueError(f"Expected a regular file: {name}")
        if source.suffix == ".html":
            page = source.read_text(encoding="utf-8")
            conflicts = shared.intersection(declarations.findall(page))
            if conflicts:
                raise ValueError(f"Shared tokens in {name}: {sorted(conflicts)}")
        target = stage / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)


def publish(stage, output, previous):
    if output.exists():
        output.replace(previous)
    try:
        stage.replace(output)
    except OSError:
        if previous.exists():
            previous.replace(output)
        raise


def build(root=ROOT):
    verify_installed(root)
    with TemporaryDirectory(prefix=".dist-", dir=root) as work:
        stage = Path(work) / "site"
        shutil.copytree(root / DESIGN, stage / DESIGN, symlinks=True)
        metadata = ("design.lock.json", "design.manifest.json")
        for name in metadata:
            shutil.copyfile(root / name, stage / name)
        verify_installed(stage)
        for name in metadata:
            (stage / name).unlink()
        stage_pages(root, stage)
        publish(stage, root / "dist", Path(work) / "previous")
    return root / "dist"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build the CV from the verified local design release.")
    parser.parse_args()
    try:
        build()
    except (ValueError, OSError) as error:
        parser.error(str(error))
