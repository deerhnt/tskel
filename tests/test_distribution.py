"""Verify release archives and public documentation without changing the checkout."""

from email import message_from_bytes
from pathlib import Path
import re
import shutil
import tarfile
import zipfile

from build import ProjectBuilder
import pytest
from tskel.constant import VERSION


ROOT = Path(__file__).resolve().parents[1]
PUBLIC_DIRECTORIES = ("docs", "examples", "examples/basic", "skills")
DEVELOPMENT_DIRECTORY = "." + "dev"
GENERATED_OUTLINES = {".tskel.txt", ".tskel.puml", ".tskel.mmd", ".tskel.json"}


def test_wheel_ships_commands_and_report_template(release_archives: tuple[Path, Path]) -> None:
    with zipfile.ZipFile(release_archives[1]) as archive:
        entry_points, = (name for name in archive.namelist() if name.endswith("/entry_points.txt"))
        scripts = archive.read(entry_points).decode("utf-8")
        assert "tskel = tskel.cli:main" in scripts
        assert "tskel-report = tskel_report.cli:main" in scripts
        assert "tskel_report/templates/report.html" in archive.namelist()


@pytest.fixture(scope="module")
def release_archives(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    """Build both distributions in a disposable copy, rebuilding the wheel from the sdist."""
    staging = tmp_path_factory.mktemp("release")
    project = staging / "project"
    shutil.copytree(
        ROOT,
        project,
        ignore=shutil.ignore_patterns(
            DEVELOPMENT_DIRECTORY, ".git", "__pycache__", ".pytest_cache", "*.egg-info",
            "build", "dist", ".venv",
        ),
    )
    private = project / DEVELOPMENT_DIRECTORY
    private.mkdir()
    (private / "private.txt").write_text("Not for distribution.\n", encoding="utf-8")
    generated = project / "examples" / ".tskel" / "nested"
    generated.mkdir(parents=True, exist_ok=True)
    (generated / "partition.txt").write_text("Generated partition.\n", encoding="utf-8")
    (project / "examples" / ".tskel.txt").write_text("Generated outline.\n", encoding="utf-8")
    output = staging / "dist"
    source_archive = Path(ProjectBuilder(project).build("sdist", output))
    unpacked = staging / "unpacked"
    shutil.unpack_archive(str(source_archive), str(unpacked))
    source_root, = unpacked.iterdir()
    wheel = Path(ProjectBuilder(source_root).build("wheel", output))
    return source_archive, wheel


def test_distribution_version(release_archives: tuple[Path, Path]) -> None:
    with zipfile.ZipFile(release_archives[1]) as archive:
        metadata_path, = (name for name in archive.namelist() if name.endswith("/METADATA"))
        metadata = message_from_bytes(archive.read(metadata_path))
    assert metadata["Version"] == VERSION


# Package indexes receive the public README.
def test_distribution_description(release_archives: tuple[Path, Path]) -> None:
    with zipfile.ZipFile(release_archives[1]) as archive:
        metadata_path, = (name for name in archive.namelist() if name.endswith("/METADATA"))
        metadata = message_from_bytes(archive.read(metadata_path))
    assert metadata["Description-Content-Type"] == "text/markdown"
    assert "# tskel" in metadata.get_payload()


# SPDX metadata and license text ship together.
def test_distribution_license(release_archives: tuple[Path, Path]) -> None:
    with zipfile.ZipFile(release_archives[1]) as archive:
        metadata_path, = (name for name in archive.namelist() if name.endswith("/METADATA"))
        metadata = message_from_bytes(archive.read(metadata_path))
        licenses = [name for name in archive.namelist() if name.endswith("/LICENSE")]
        assert len(licenses) == 1
        assert b"MIT License" in archive.read(licenses[0])
    assert metadata["License-Expression"] == "MIT"
    assert metadata["License-File"] == "LICENSE"


# Private development files stay out of archives.
def test_distributions_exclude_checkout_files(release_archives: tuple[Path, Path]) -> None:
    with tarfile.open(release_archives[0]) as archive:
        source_names = [member.name for member in archive.getmembers()]
    with zipfile.ZipFile(release_archives[1]) as archive:
        wheel_names = archive.namelist()
    for name in source_names + wheel_names:
        parts = Path(name).parts
        assert {DEVELOPMENT_DIRECTORY, ".github", "tests", ".tskel", "__pycache__", ".pytest_cache"}.isdisjoint(parts)
        assert Path(name).name not in GENERATED_OUTLINES
        assert not name.endswith((".pyc", ".pyo"))


# The source archive keeps the public guides and runnable examples.
@pytest.mark.parametrize("directory", PUBLIC_DIRECTORIES)
def test_source_distribution_contains_public_files(
    release_archives: tuple[Path, Path], directory: str,
) -> None:
    expected = {
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / directory).rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
        and ".pytest_cache" not in path.parts and path.suffix not in {".pyc", ".pyo"}
        and ".tskel" not in path.parts and path.name not in GENERATED_OUTLINES
    }
    assert expected, f"Public directory contains no files: {directory}"
    with tarfile.open(release_archives[0]) as archive:
        packaged = {
            member.name.split("/", 1)[1]
            for member in archive.getmembers() if member.isfile()
        }
    assert expected <= packaged


# Public guides work from Git and the source archive.
@pytest.mark.parametrize("from_archive", [False, True], ids=["checkout", "source-archive"])
def test_public_documentation_links(
    from_archive: bool, tmp_path: Path, release_archives: tuple[Path, Path],
) -> None:
    root = ROOT
    if from_archive:
        shutil.unpack_archive(str(release_archives[0]), str(tmp_path))
        root, = tmp_path.iterdir()
    documents = [root / "README.md", root / "TESTING.md"]
    for directory in ("docs", "examples"):
        documents.extend((root / directory).rglob("*.md"))
    for document in documents:
        text = re.sub(r"(?ms)^```.*?^```[^\n]*", "", document.read_text(encoding="utf-8"))
        for target in re.findall(r"\[[^\]\n]+\]\(([^)\n]+)\)", text):
            if "://" in target or target.startswith("#"):
                continue
            path = target.split("#", 1)[0]
            assert DEVELOPMENT_DIRECTORY not in Path(path).parts, f"{document}: {target}"
            assert (document.parent / path).exists(), f"{document}: {target}"
