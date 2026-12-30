"""Work out the order in which legacy files should be migrated.

A file must be migrated after the files it imports, so that its tests run
against dependencies that already work on Python 3.

Usage: python -m src.analyzer sample_legacy_repo
"""

import ast
import re
import sys
import tokenize
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

# Matches "import a, b as c" and "from a.b import c" at the start of a statement.
IMPORT_PATTERN = re.compile(
    r"^\s*(?:import\s+(?P<modules>.+)|from\s+\.*(?P<source>[\w.]*)\s*import\s+(?P<names>.+))"
)


class CircularImportError(Exception):
    """Raised when files import each other, so no correct order exists."""


def find_imports(source_code: str) -> set[str]:
    """Return the top-level name of every module the code imports."""
    try:
        tree = ast.parse(source_code)
    except SyntaxError:
        # Python 3 cannot parse Python 2 syntax such as: print "hi"
        return _find_imports_in_text(source_code)
    return _find_imports_in_tree(tree)


def _find_imports_in_tree(tree: ast.Module) -> set[str]:
    """Collect imports from code that Python 3 can parse."""
    modules = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            # "from . import a" has no module name, so the imported names count.
            modules += [node.module] if node.module else [a.name for a in node.names]
    return {module.split(".")[0] for module in modules}


def _find_imports_in_text(source_code: str) -> set[str]:
    """Collect imports line by line from code that Python 3 cannot parse.

    Known limits: it misses an import on the same line as its "if" or "try",
    and it counts a line inside a docstring that looks like an import.
    """
    modules = []
    # Join lines that end in a backslash, so a long import becomes one line.
    for line in source_code.replace("\\\n", " ").splitlines():
        code = line.split("#")[0]
        for statement in code.split(";"):
            match = IMPORT_PATTERN.match(statement)
            if not match:
                continue
            if match["source"]:
                modules.append(match["source"])
            else:
                names = (match["modules"] or match["names"]).strip("() ")
                # Keep the first word of each part, so "a as b" gives "a".
                modules += [part.split()[0] for part in names.split(",") if part.strip()]
    return {module.split(".")[0] for module in modules}


def build_dependency_graph(folder: str | Path) -> dict[str, list[str]]:
    """Map each legacy file name to the files in the same folder it imports."""
    folder = Path(folder)
    if not folder.is_dir():
        raise NotADirectoryError(f"Not a folder: {folder}")

    # Tests are read-only and never migrated (SEC-01).
    paths = {p.stem: p for p in sorted(folder.glob("*.py")) if not p.name.startswith("test_")}

    graph = {}
    for module, path in paths.items():
        # tokenize.open respects encoding comments such as "coding: latin-1".
        with tokenize.open(path) as file:
            imports = find_imports(file.read())
        # Keeping only names in `paths` drops the standard library and packages.
        local = sorted(name for name in imports if name in paths and name != module)
        graph[path.name] = [paths[name].name for name in local]
    return graph


def sort_by_dependency(graph: dict[str, list[str]]) -> list[str]:
    """Return the file names with every file after the files it imports."""
    try:
        return list(TopologicalSorter(graph).static_order())
    except CycleError as error:
        # graphlib lists the cycle from dependency to importer; reverse it so
        # that "a -> b" reads as "a imports b".
        cycle = " -> ".join(reversed(error.args[1]))
        raise CircularImportError(f"Circular import: {cycle}") from error


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python -m src.analyzer <folder>", file=sys.stderr)
        return 2
    try:
        graph = build_dependency_graph(sys.argv[1])
        order = sort_by_dependency(graph)
    except (CircularImportError, NotADirectoryError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    print(f"Migration order for {sys.argv[1]}:")
    for position, name in enumerate(order, start=1):
        needs = f" (needs {', '.join(graph[name])})" if graph[name] else ""
        print(f"  {position}. {name}{needs}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
