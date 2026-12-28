"""Prepare the isolated input and raw resources for the documentation site."""

from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
# old page name -> the page that replaced it; each old name stays served as a raw file
RENAMED = {"1_DATA_GENERATOR": "data-generator", "2_SPARK_GENERATOR": "spark-generator", "3_WRITING_FILES": "writing-files",
           "4_CONSTRAINTS": "keys", "5_RECIPES": "recipes", "comparison": "why",
           "BENCHMARKS": "benchmark"}
# head tags that give a shared link a title and a description; the site has no card image
SHARE_CARD = """{% extends "base.html" %}
{% block extrahead %}
{% if page and page.meta is defined %}
  <meta property="og:title" content="{{ (page.meta.title or page.title) | striptags | e }}">
  <meta property="og:description" content="{{ (page.meta.description or config.site_description) | e }}">
  <meta name="twitter:card" content="summary">
{% endif %}
{% endblock %}
"""


def tracked_files() -> list[Path]:
  """Return every tracked file needed to build documentation from an isolated tree."""
  result = subprocess.run(
      ["git", "ls-files", "-z"], cwd=ROOT, check=True, capture_output=True, text=False)
  return [Path(name.decode()) for name in result.stdout.split(b"\0") if name]


def copy_input(destination: Path) -> None:
  """Copy tracked project files to the isolated documentation build input."""
  for relative in tracked_files():
    source = ROOT / relative
    target = destination / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def write_text(path: Path, text: str) -> None:
  """Write UTF-8 text after creating its parent directory."""
  path.parent.mkdir(parents=True, exist_ok=True)
  path.write_text(text, encoding="utf-8")


def prepare(output: Path) -> None:
  """Create build input and public raw resources without changing repository sources."""
  if output.exists():
    raise ValueError(f"output already exists: {output}")

  input_root = output / "input"
  public_root = output / "public"
  copy_input(input_root)
  write_text(input_root / "docs" / "index.md", (input_root / "README.md").read_text(encoding="utf-8"))
  write_text(input_root / "overrides" / "main.html", SHARE_CARD)
  with (input_root / "mkdocs.yml").open("a", encoding="utf-8") as config:
    config.write("theme:\n  custom_dir: overrides\n")

  shutil.copytree(input_root / "docs", public_root / "docs")
  for old, new in RENAMED.items():
    shutil.copy2(public_root / "docs" / f"{new}.md", public_root / "docs" / f"{old}.md")
  shutil.copy2(public_root / "docs" / "benchmark.json", public_root / "benchmarks.json")
  shutil.copy2(public_root / "docs" / "benchmark.json", public_root / "docs" / "benchmarks.json")
  shutil.copy2(input_root / "rand_engine" / "llms.txt", public_root / "llms.txt")
  public_skill = public_root / "skills" / "rand-engine" / "SKILL.md"
  public_skill.parent.mkdir(parents=True, exist_ok=True)
  shutil.copy2(input_root / "skills" / "rand-engine" / "SKILL.md", public_skill)
  shutil.copytree(input_root / "rand_engine" / "cases", public_root / "rand_engine" / "cases")
  shutil.copy2(ROOT / "README.md", public_root / "README.md")


def main() -> int:
  """Parse the output path and prepare the documentation site input."""
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--output", type=Path, required=True)
  args = parser.parse_args()
  try:
    prepare(args.output)
  except (OSError, subprocess.CalledProcessError, ValueError) as error:
    parser.error(str(error))
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
