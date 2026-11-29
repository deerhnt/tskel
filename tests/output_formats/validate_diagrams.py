"""Validate real generated diagrams with pinned external rendering tools.

Examples:
    python tests/output_formats/validate_diagrams.py --output-dir ./output/diagrams --plantuml-jar ./tools/plantuml.jar
    python tests/output_formats/validate_diagrams.py --output-dir ./output/diagrams --plantuml-jar ./tools/plantuml.jar --java java --mmdc ./tools/node_modules/.bin/mmdc --puppeteer-config ./tools/puppeteer.json
"""

import argparse
from pathlib import Path
import subprocess
import sys

PROJECT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(PROJECT / "src"), str(PROJECT / "tests")]

from test_output_formats import FIXTURES, GRAMMAR_CASES
from tskel import GeneratorConfig, create_generator
from tskel.language_handlers import LANGUAGE_STYLES, STYLE_NAMES
from tskel.relation.relation_models import CLASS_RELATION_KINDS, RelationConfigure


def _generate_sources(root: Path) -> list[Path]:
    """Write syntax probes and return their source paths without executing them."""
    sources = root / "sources"
    sources.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for extension, source, *_rest in GRAMMAR_CASES:
        path = sources / f"source.{extension}"
        path.write_bytes(source.encode())
        paths.append(path)
    paths.extend(sorted((FIXTURES / "sources").iterdir()))
    return paths


def _write_diagrams(root: Path) -> tuple[list[Path], list[str]]:
    """Generate ordinary, empty and segmented diagrams from real source files."""
    plantuml: list[Path] = []
    mermaid: list[str] = []
    relation = RelationConfigure(enable=True, class_kinds=CLASS_RELATION_KINDS)
    for path in _generate_sources(root):
        for output_format, extension in (("plantuml", "puml"), ("mermaid", "mmd")):
            output = create_generator(GeneratorConfig(format=output_format, enable_comment=True, relation=relation)).generate([str(path)])
            _write_case(root / f"{path.stem}_{path.suffix[1:]}.{extension}", output, plantuml, mermaid)
    for output_format, extension in (("plantuml", "puml"), ("mermaid", "mmd")):
        output = create_generator(GeneratorConfig(format=output_format, enable_comment=True, relation=relation)).generate([str(PROJECT / "src/tskel")])
        _write_case(root / f"project.{extension}", output, plantuml, mermaid)
    _write_segments(root, plantuml, mermaid, relation)
    _write_styles(root, plantuml, mermaid, relation)
    return plantuml, mermaid


def _write_styles(root: Path, plantuml: list[Path], mermaid: list[str], relation: RelationConfigure) -> None:
    """Validate every native parser style plus every forced style on a shared model."""
    cases = [(path, LANGUAGE_STYLES[path.suffix[1:]], "native")
             for path in sorted((root / "sources").iterdir())]
    cases.extend((FIXTURES / "sources/demo.py", style, "forced") for style in STYLE_NAMES if style != "auto")
    for source, style, mode in cases:
        for output_format, extension in (("plantuml", "puml"), ("mermaid", "mmd")):
            output = create_generator(GeneratorConfig(format=output_format, style=style, enable_comment=True,
                                      relation=relation)).generate([str(source)])
            _write_case(root / f"{mode}_{style}.{extension}", output, plantuml, mermaid)


def _write_case(path: Path, output: str, plantuml: list[Path], mermaid: list[str]) -> None:
    """Persist each generated document and collect the corresponding validator input."""
    path.write_bytes(output.encode())
    if path.suffix == ".puml":
        plantuml.append(path)
    else:
        mermaid.append(f"```mermaid\n{output}\n```")


def _write_segments(root: Path, plantuml: list[Path], mermaid: list[str], relation: RelationConfigure) -> None:
    """Include cross-partition edges, a root partition and the overview index in validation."""
    sources = root / "segments"
    (sources / "nested").mkdir(parents=True, exist_ok=True)
    (sources / "repo.js").write_text("export class Repo {}", encoding="utf-8")
    (sources / "nested/client.js").write_text(
        'import {Repo} from "../repo.js"; class Client { run() { new Repo(); } }', encoding="utf-8",
    )
    for output_format, extension in (("plantuml", "puml"), ("mermaid", "mmd")):
        result = create_generator(GeneratorConfig(enable_comment=False, format=output_format, relation=relation)).generate_with_report([str(sources)], segment=1)
        _write_case(root / f"overview.{extension}", result.document, plantuml, mermaid)
        for partition in result.partitions:
            _write_case(root / partition.relative_path, partition.document, plantuml, mermaid)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--plantuml-jar", type=Path, required=True)
    parser.add_argument("--java", default="java")
    parser.add_argument("--mmdc", default="mmdc")
    parser.add_argument("--puppeteer-config")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    plantuml, mermaid = _write_diagrams(args.output_dir)
    subprocess.run([args.java, "-jar", str(args.plantuml_jar), "-charset", "UTF-8", "-checkonly", *map(str, plantuml)], check=True)
    markdown = args.output_dir / "diagrams.md"
    markdown.write_bytes("\n\n".join(mermaid).encode())
    command = [args.mmdc, "-i", str(markdown), "-o", str(args.output_dir / "rendered.md")]
    if args.puppeteer_config:
        command.extend(["-p", args.puppeteer_config])
    subprocess.run(command, check=True)
    print(f"Validated {len(plantuml)} PlantUML and {len(mermaid)} Mermaid diagrams.")


if __name__ == "__main__":
    main()
