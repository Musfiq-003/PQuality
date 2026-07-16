"""PythonQualityAnalyzer — the plugin's end-to-end analyzer.

Produces a single JSON-serializable dict:

    {
      "project":    {name, root, is_python, package_manager, ...},
      "files":      [{path, sloc, functions, classes, imports}, ...],
      "functions":  [{qualified_name, file, line, params, complexity, ...}, ...],
      "classes":    [{qualified_name, file, line, methods, bases, ...}, ...],
      "imports":    {internal: [...], external: [...], stdlib: [...]},
      "complexity": {average, max, distribution, hotspots},
      "dependencies": {runtime: [...], dev: [...], from: "pyproject.toml"},
      "tests":      {files: [...], count, frameworks},
      "issues":     [{rule, severity, message, file, line, symbol}, ...],
      "stats":      {files, functions, classes, ...},
    }

Reuses:
  * ``engines.scanner.ProjectScanner``            – tree + language stats
  * ``engines.ast_parser.ASTParser`` (PythonParser) – functions/classes/imports
  * ``ast`` (stdlib)                              – complexity + smells

Standalone: no external tool binaries required. Runs synchronously; the
plugin exposes an async wrapper for the workflow engine.
"""
from __future__ import annotations

import ast
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from engines.ast_parser import ASTParser
from engines.scanner import ProjectScanner

STDLIB_MODULES = set(sys.stdlib_module_names)


# --------------------------------------------------------------------- helpers


@dataclass
class _Issue:
    rule: str
    severity: str          # "info" | "low" | "medium" | "high"
    message: str
    file: str
    line: int = 0
    symbol: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule": self.rule,
            "severity": self.severity,
            "message": self.message,
            "file": self.file,
            "line": self.line,
            "symbol": self.symbol,
        }


@dataclass
class _FileMetrics:
    path: str
    sloc: int = 0
    comment_lines: int = 0
    blank_lines: int = 0
    functions: list[str] = field(default_factory=list)
    classes: list[str] = field(default_factory=list)
    imports: list[str] = field(default_factory=list)


# ------------------------------------------------------------------- analyzer


class PythonQualityAnalyzer:
    """End-to-end Python project analyzer used by the Python plugin.

    Thresholds are tunable via ``config`` and default to conservative,
    industry-standard values.
    """

    def __init__(
        self,
        *,
        max_complexity: int = 10,
        max_function_length: int = 60,
        max_parameters: int = 5,
        max_nesting: int = 4,
        include_tests: bool = True,
        exclude: list[str] | None = None,
    ) -> None:
        self.max_complexity = max_complexity
        self.max_function_length = max_function_length
        self.max_parameters = max_parameters
        self.max_nesting = max_nesting
        self.include_tests = include_tests
        self.exclude = tuple(exclude or (
            "__pycache__", ".venv", "venv", ".git", "build",
            "dist", "node_modules", ".mypy_cache", ".pytest_cache",
            ".tox", ".ruff_cache",
        ))

    # --------------------------------------------------------------- public

    def analyze(self, path: str | Path) -> dict[str, Any]:
        root = Path(path).resolve()
        if not root.exists():
            raise FileNotFoundError(f"analysis root does not exist: {root}")
        if root.is_file():
            root = root.parent

        # 1. Scan project structure via existing scanner.
        scan = ProjectScanner(load_entry_points=False).scan(root)

        # 2. Enumerate python files (respecting exclusions).
        py_files = list(self._iter_python_files(root))

        # 3. Parse each file with the AST parser plugin registry.
        ast_parser = ASTParser(load_entry_points=False)
        parse_result = ast_parser.parse_paths(
            [*py_files], root=root
        )

        # 4. Walk each file with the stdlib ast for complexity & smells.
        file_metrics: dict[str, _FileMetrics] = {}
        function_rows: list[dict[str, Any]] = []
        class_rows: list[dict[str, Any]] = []
        issues: list[_Issue] = []
        cx_values: list[int] = []
        hotspots: list[dict[str, Any]] = []

        internal_packages = self._detect_internal_packages(root)

        # Fast lookup of ModuleInfo by rel path
        modules_by_path = {m.path: m for m in parse_result.modules}

        for py in py_files:
            rel = py.relative_to(root).as_posix()
            metrics = _FileMetrics(path=rel)
            file_metrics[rel] = metrics

            try:
                source = py.read_text(encoding="utf-8", errors="replace")
                tree = ast.parse(source, filename=str(py))
            except SyntaxError as exc:
                issues.append(_Issue(
                    rule="syntax-error", severity="high",
                    message=f"{exc.__class__.__name__}: {exc.msg}",
                    file=rel, line=exc.lineno or 0,
                ))
                continue

            self._line_stats(source, metrics)

            module = modules_by_path.get(rel)
            if module:
                metrics.functions = [f.name for f in module.functions]
                metrics.classes = [c.name for c in module.classes]
                metrics.imports = [self._import_key(i) for i in module.imports]

            visitor = _ComplexityVisitor(
                rel_path=rel,
                max_complexity=self.max_complexity,
                max_function_length=self.max_function_length,
                max_parameters=self.max_parameters,
                max_nesting=self.max_nesting,
            )
            visitor.visit(tree)

            for fn in visitor.functions:
                function_rows.append(fn)
                cx_values.append(fn["complexity"])
                if fn["complexity"] >= self.max_complexity:
                    hotspots.append(fn)
            for cl in visitor.classes:
                class_rows.append(cl)
            issues.extend(visitor.issues)

        # 5. Import analysis.
        imports_report = self._classify_imports(parse_result, internal_packages)

        # 6. Dependency analysis (pyproject/requirements).
        dependencies = self._read_dependencies(root, scan)

        # 7. Test discovery.
        tests = self._discover_tests(root, py_files)

        # 8. Complexity roll-up.
        complexity = self._complexity_summary(cx_values, hotspots)

        # 9. Project header + stats.
        project = {
            "name": root.name,
            "root": str(root),
            "language": "python",
            "is_python_project": bool(
                scan.stats.get("python_project", 0)
                or (root / "pyproject.toml").exists()
                or (root / "setup.py").exists()
            ),
            "package_manager": (
                (scan.model_dump().get("stats") or {}).get("package_manager")
            ),
        }

        return {
            "project": project,
            "files": [
                {
                    "path": m.path,
                    "sloc": m.sloc,
                    "comment_lines": m.comment_lines,
                    "blank_lines": m.blank_lines,
                    "functions": m.functions,
                    "classes": m.classes,
                    "imports": m.imports,
                }
                for m in file_metrics.values()
            ],
            "functions": function_rows,
            "classes": class_rows,
            "imports": imports_report,
            "complexity": complexity,
            "dependencies": dependencies,
            "tests": tests,
            "issues": [i.to_dict() for i in issues],
            "stats": {
                "files": len(file_metrics),
                "functions": len(function_rows),
                "classes": len(class_rows),
                "issues": len(issues),
                "sloc": sum(m.sloc for m in file_metrics.values()),
            },
        }

    # ---------------------------------------------------------- collection

    def _iter_python_files(self, root: Path):
        for p in root.rglob("*.py"):
            rel_parts = p.relative_to(root).parts
            if any(part in self.exclude for part in rel_parts):
                continue
            if not self.include_tests and _looks_like_test(p):
                continue
            yield p

    def _line_stats(self, source: str, metrics: _FileMetrics) -> None:
        for line in source.splitlines():
            stripped = line.strip()
            if not stripped:
                metrics.blank_lines += 1
            elif stripped.startswith("#"):
                metrics.comment_lines += 1
            else:
                metrics.sloc += 1

    def _detect_internal_packages(self, root: Path) -> set[str]:
        pkgs: set[str] = set()
        candidates = [root, root / "src"]
        for base in candidates:
            if not base.is_dir():
                continue
            for child in base.iterdir():
                if child.is_dir() and (child / "__init__.py").exists():
                    pkgs.add(child.name)
        return pkgs

    def _import_key(self, imp) -> str:
        base = imp.module or ""
        if imp.is_relative:
            return f".{base}"
        return base

    def _classify_imports(
        self, parse_result, internal: set[str]
    ) -> dict[str, list[dict[str, Any]]]:
        buckets: dict[str, dict[str, int]] = {
            "stdlib": {}, "internal": {}, "external": {}, "relative": {},
        }
        for module in parse_result.modules:
            for imp in module.imports:
                key = imp.module or ""
                top = key.split(".", 1)[0] if key else ""
                if imp.is_relative:
                    bucket = "relative"
                    label = key or f"level={imp.level}"
                elif not top:
                    bucket = "external"
                    label = "<unknown>"
                elif top in STDLIB_MODULES:
                    bucket = "stdlib"
                    label = top
                elif top in internal:
                    bucket = "internal"
                    label = top
                else:
                    bucket = "external"
                    label = top
                buckets[bucket][label] = buckets[bucket].get(label, 0) + 1

        return {
            bucket: [
                {"module": name, "count": count}
                for name, count in sorted(items.items(), key=lambda kv: (-kv[1], kv[0]))
            ]
            for bucket, items in buckets.items()
        }

    def _read_dependencies(self, root: Path, scan) -> dict[str, Any]:
        deps = {
            "runtime": [], "dev": [], "sources": [],
        }
        pyproject = root / "pyproject.toml"
        if pyproject.is_file():
            try:
                import tomllib
                data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                data = {}
            project = data.get("project") or {}
            for spec in project.get("dependencies") or []:
                deps["runtime"].append({"spec": spec})
            optional = project.get("optional-dependencies") or {}
            for group, items in optional.items():
                for spec in items:
                    deps["dev" if group in {"dev", "test", "tests"} else "runtime"].append(
                        {"spec": spec, "group": group}
                    )
            if project.get("dependencies") or project.get("optional-dependencies"):
                deps["sources"].append("pyproject.toml")

        req = root / "requirements.txt"
        if req.is_file():
            for line in req.read_text().splitlines():
                s = line.strip()
                if not s or s.startswith("#") or s.startswith("-"):
                    continue
                deps["runtime"].append({"spec": s})
            deps["sources"].append("requirements.txt")

        # Fall back to scanner-detected deps for other ecosystems / lockfiles.
        for d in scan.dependencies:
            if d.ecosystem != "pypi":
                continue
            bucket = "dev" if d.scope in {"dev", "peer", "optional"} else "runtime"
            entry = {"spec": d.name + (f"=={d.version}" if d.version else ""),
                     "source": d.source_file}
            if entry not in deps[bucket]:
                deps[bucket].append(entry)
            if d.source_file and d.source_file not in deps["sources"]:
                deps["sources"].append(d.source_file)

        return deps

    def _discover_tests(
        self, root: Path, py_files: list[Path]
    ) -> dict[str, Any]:
        test_files: list[str] = []
        frameworks: set[str] = set()
        test_count = 0

        for p in py_files:
            if not _looks_like_test(p):
                continue
            rel = p.relative_to(root).as_posix()
            test_files.append(rel)
            try:
                tree = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if node.name.startswith("test_"):
                        test_count += 1
                elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
                    for c in node.body:
                        if isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            if c.name.startswith("test_"):
                                test_count += 1
                elif isinstance(node, (ast.Import, ast.ImportFrom)):
                    mod = getattr(node, "module", "") or ""
                    names = mod.split(".", 1)[0] if mod else ""
                    if isinstance(node, ast.Import):
                        for a in node.names:
                            names = a.name.split(".", 1)[0]
                            if names in {"pytest", "unittest", "hypothesis", "nose"}:
                                frameworks.add(names)
                    elif names in {"pytest", "unittest", "hypothesis", "nose"}:
                        frameworks.add(names)

        if (root / "pytest.ini").exists() or (root / "conftest.py").exists():
            frameworks.add("pytest")
        if (root / "tox.ini").exists():
            frameworks.add("tox")

        return {
            "files": test_files,
            "count": test_count,
            "frameworks": sorted(frameworks),
        }

    def _complexity_summary(
        self, values: list[int], hotspots: list[dict[str, Any]]
    ) -> dict[str, Any]:
        if not values:
            return {
                "average": 0.0, "max": 0, "total_functions": 0,
                "distribution": {"low": 0, "medium": 0, "high": 0},
                "hotspots": [],
            }
        low = sum(1 for v in values if v <= 5)
        medium = sum(1 for v in values if 6 <= v <= 10)
        high = sum(1 for v in values if v > 10)
        hotspots_sorted = sorted(hotspots, key=lambda f: -f["complexity"])[:20]
        return {
            "average": round(sum(values) / len(values), 2),
            "max": max(values),
            "total_functions": len(values),
            "distribution": {"low": low, "medium": medium, "high": high},
            "hotspots": [
                {
                    "qualified_name": f["qualified_name"],
                    "file": f["file"],
                    "line": f["line"],
                    "complexity": f["complexity"],
                }
                for f in hotspots_sorted
            ],
        }


# ------------------------------------------------------------------- visitor


def _looks_like_test(path: Path) -> bool:
    name = path.name
    if name.startswith("test_") or name.endswith("_test.py"):
        return True
    parts = path.parts
    return "tests" in parts or "test" in parts


class _ComplexityVisitor(ast.NodeVisitor):
    """Computes cyclomatic complexity, function length, parameter count,
    nesting depth, and detects a small canonical set of code smells."""

    _BRANCHING = (
        ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With, ast.AsyncWith,
        ast.BoolOp, ast.IfExp, ast.comprehension, ast.ExceptHandler,
        ast.Assert, ast.Match, getattr(ast, "match_case", ast.AST),
    )

    def __init__(
        self, *, rel_path: str,
        max_complexity: int, max_function_length: int,
        max_parameters: int, max_nesting: int,
    ) -> None:
        self.rel_path = rel_path
        self.max_complexity = max_complexity
        self.max_function_length = max_function_length
        self.max_parameters = max_parameters
        self.max_nesting = max_nesting

        self.functions: list[dict[str, Any]] = []
        self.classes: list[dict[str, Any]] = []
        self.issues: list[_Issue] = []
        self._qualifier: list[str] = []

    # ------------------------------------------------------------ helpers

    def _cyclomatic(self, node: ast.AST) -> int:
        # Base 1; +1 for each branching construct; BoolOp adds len(values)-1.
        cx = 1
        for sub in ast.walk(node):
            if isinstance(sub, ast.BoolOp):
                cx += max(0, len(sub.values) - 1)
            elif isinstance(sub, self._BRANCHING) and not isinstance(sub, ast.BoolOp):
                cx += 1
        return cx

    def _max_nesting(self, node: ast.AST) -> int:
        max_depth = 0

        def walk(n: ast.AST, depth: int) -> None:
            nonlocal max_depth
            new_depth = depth
            if isinstance(n, (ast.If, ast.For, ast.AsyncFor, ast.While,
                              ast.Try, ast.With, ast.AsyncWith)):
                new_depth = depth + 1
                max_depth = max(max_depth, new_depth)
            for child in ast.iter_child_nodes(n):
                walk(child, new_depth)

        walk(node, 0)
        return max_depth

    def _function_length(self, node: ast.AST) -> int:
        start = getattr(node, "lineno", 0)
        end = getattr(node, "end_lineno", start) or start
        return max(0, end - start + 1)

    # ---------------------------------------------------------- traversal

    def visit_ClassDef(self, node: ast.ClassDef) -> None:  # noqa: N802
        qname = ".".join([*self._qualifier, node.name])
        methods: list[str] = []
        self._qualifier.append(node.name)
        try:
            for child in node.body:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    methods.append(child.name)
                self.visit(child)
        finally:
            self._qualifier.pop()

        base_names = [_expr_name(b) for b in node.bases]
        self.classes.append({
            "qualified_name": qname,
            "name": node.name,
            "file": self.rel_path,
            "line": node.lineno,
            "bases": base_names,
            "methods": methods,
            "method_count": len(methods),
            "docstring": ast.get_docstring(node),
        })
        if len(methods) > 20:
            self.issues.append(_Issue(
                rule="large-class", severity="medium",
                message=f"class {node.name} has {len(methods)} methods",
                file=self.rel_path, line=node.lineno, symbol=qname,
            ))
        if not ast.get_docstring(node) and not node.name.startswith("_"):
            self.issues.append(_Issue(
                rule="missing-class-docstring", severity="low",
                message=f"class {node.name} lacks a docstring",
                file=self.rel_path, line=node.lineno, symbol=qname,
            ))

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:  # noqa: N802
        self._visit_fn(node, is_async=False)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:  # noqa: N802
        self._visit_fn(node, is_async=True)

    def _visit_fn(
        self, node: ast.FunctionDef | ast.AsyncFunctionDef, *, is_async: bool
    ) -> None:
        qname = ".".join([*self._qualifier, node.name])
        cx = self._cyclomatic(node)
        length = self._function_length(node)
        nesting = self._max_nesting(node)
        params = _count_params(node.args)

        self.functions.append({
            "qualified_name": qname,
            "name": node.name,
            "file": self.rel_path,
            "line": node.lineno,
            "end_line": getattr(node, "end_lineno", node.lineno),
            "is_async": is_async,
            "is_method": bool(self._qualifier),
            "parameters": params,
            "length": length,
            "complexity": cx,
            "max_nesting": nesting,
            "docstring": ast.get_docstring(node),
        })

        if cx > self.max_complexity:
            self.issues.append(_Issue(
                rule="high-complexity", severity="high",
                message=f"cyclomatic complexity {cx} exceeds {self.max_complexity}",
                file=self.rel_path, line=node.lineno, symbol=qname,
            ))
        if length > self.max_function_length:
            self.issues.append(_Issue(
                rule="long-function", severity="medium",
                message=f"function is {length} lines (max {self.max_function_length})",
                file=self.rel_path, line=node.lineno, symbol=qname,
            ))
        if params > self.max_parameters:
            self.issues.append(_Issue(
                rule="too-many-parameters", severity="low",
                message=f"function takes {params} parameters (max {self.max_parameters})",
                file=self.rel_path, line=node.lineno, symbol=qname,
            ))
        if nesting > self.max_nesting:
            self.issues.append(_Issue(
                rule="deep-nesting", severity="medium",
                message=f"nesting depth {nesting} exceeds {self.max_nesting}",
                file=self.rel_path, line=node.lineno, symbol=qname,
            ))
        if not ast.get_docstring(node) and not node.name.startswith("_"):
            self.issues.append(_Issue(
                rule="missing-docstring", severity="info",
                message=f"public function {node.name} lacks a docstring",
                file=self.rel_path, line=node.lineno, symbol=qname,
            ))

        # descend for nested classes/functions
        self._qualifier.append(node.name)
        try:
            for child in node.body:
                self.visit(child)
        finally:
            self._qualifier.pop()


def _count_params(args: ast.arguments) -> int:
    return (
        len(args.posonlyargs or [])
        + len(args.args or [])
        + len(args.kwonlyargs or [])
        + (1 if args.vararg else 0)
        + (1 if args.kwarg else 0)
    )


def _expr_name(node: ast.expr) -> str:
    try:
        return ast.unparse(node)
    except Exception:  # noqa: BLE001
        return getattr(node, "id", "") or ""
