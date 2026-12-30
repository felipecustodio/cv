import argparse
import shutil
import tempfile
from pathlib import Path

from build import ROOT, stage_pages
from update_design import mount_candidate


def main():
    parser = argparse.ArgumentParser(description="Build an isolated CV with a verified design candidate.")
    parser.add_argument("archive", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("checksums", type=Path)
    args = parser.parse_args()
    work = Path(tempfile.mkdtemp(prefix="cv-candidate-")).resolve()
    dist = work / "dist"
    try:
        dist.mkdir()
        mount_candidate(args.archive, args.manifest, args.checksums, dist)
        stage_pages(ROOT, dist)
    except (ValueError, OSError) as error:
        shutil.rmtree(work)
        parser.error(str(error))
    print(dist)


if __name__ == "__main__":
    main()
