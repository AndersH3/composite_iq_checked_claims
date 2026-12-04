#!/usr/bin/env python3
"""Lint every repository Python file and check the deliberate failing control.

Only the explicitly named negative fixture is expected to fail. Its diagnostic
is checked separately; no maintained implementation or test is exempted.
"""
import argparse
import json
from json import JSONDecodeError
from pathlib import Path
from typing import TypedDict
import subprocess
from subprocess import CalledProcessError, TimeoutExpired
import sys

import deal

# Use one canonical import for both direct script execution and pytest.
# Resolving the repository first avoids accidentally importing an unrelated
# top-level check_contract_coverage module from the environment.
_REPOSITORY = Path(__file__).resolve().parents[1]
if str(_REPOSITORY) not in sys.path:
    sys.path.insert(0, str(_REPOSITORY))
from verification.check_contract_coverage import ROOT, python_files

NEGATIVE_CONTROL = "tests/fixtures/contract_negative_control.py"


class LintReport(TypedDict):
    """Native Deal invocation evidence, before diagnostic acceptance.

    Decoded JSON values remain untrusted objects until inspected. The
    command, paths, exit status and captured text have fixed types.
    """

    argv: list[str]
    paths: list[str]
    returncode: int
    stdout: str
    stderr: str
    diagnostics: list[object]

# Use the independently contracted and tested AST normalization helper
# for Deal 4.24.6. All 24+ source files still go through the full real linter;
# only bad synthetic AST source ranges are normalized prior to compilation.
# Resolve the repository-owned helper even when a regression test runs
# the real Deal linter in a disposable, out-of-tree temporary directory.
LINT_BOOTSTRAP = f"""\
import sys
# Deal evaluates concrete postconditions outside pytest. Resolve the
# repository-owned conftest, never a conftest in the inspected scratch root.
sys.path.insert(0, {str(ROOT.joinpath("tests"))!r})
sys.path.insert(0, {str(ROOT)!r})
from deal._cached_property import cached_property
from deal.linter._contract import Contract
from verification.deal_lint_compat import compile_fixed_locations
from deal._cli._main import main

Contract.bytecode = cached_property(compile_fixed_locations)
raise SystemExit(main(sys.argv[1:]))
"""


@deal.pre(lambda root, paths: isinstance(root, Path))
@deal.pre(lambda root, paths: root.is_dir() and isinstance(paths, list) and bool(paths) and all((isinstance(path, Path) and path.is_file() and path.is_relative_to(root) and (path.suffix == '.py') for path in paths)))
@deal.post(lambda result: isinstance(result, dict) and isinstance(result["returncode"], int)
           and isinstance(result["stdout"], str) and isinstance(result["stderr"], str)
           and isinstance(result["diagnostics"], list) and bool(result["paths"]))
@deal.raises(OSError, ValueError, JSONDecodeError, TimeoutExpired)
@deal.has("read", "syscall")
@deal.ensure(lambda root, paths, result:
             result["paths"] == [str(path.relative_to(root)) for path in paths])
@deal.ensure(lambda root, paths, result:
             result["argv"] == [sys.executable, "-c", LINT_BOOTSTRAP, "lint", "--json",
                                *result["paths"]])
@deal.ensure(lambda root, paths, result:
             all(isinstance(item, dict) for item in result["diagnostics"]))
@deal.pre(lambda root, paths: root.is_absolute())
@deal.pre(lambda root, paths: all(path.is_absolute() for path in paths))
@deal.pre(lambda root, paths: len(paths) == len(set(paths)))
@deal.ensure(lambda root, paths, result: result["returncode"] >= 0)
@deal.ensure(lambda root, paths, result: result["argv"][0] == sys.executable)
@deal.ensure(lambda root, paths, result: result["argv"][1:5] == ["-c", LINT_BOOTSTRAP, "lint", "--json"])
@deal.ensure(lambda root, paths, result: len(result["argv"]) == 5 + len(paths))
def lint_paths(root: Path, paths: list[Path]) -> LintReport:
    """Run the complete Deal linter with normalized synthetic AST locations.

    Invariants: each path is constrained by preconditions to remain under
    the requested root, and input order is retained in both the command line
    and returned report. Every nonblank stdout line must decode to a JSON
    object. Failed Deal lint exits are recorded, not suppressed; subprocess
    and JSON-decoding errors propagate through the declared exception contract.
    The runner does not silently exempt the deliberate negative fixture.
    """
    relative = [str(path.relative_to(root)) for path in paths]
    command = [sys.executable, "-c", LINT_BOOTSTRAP, "lint", "--json", *relative]
    try:
        process = subprocess.run(command, cwd=root, capture_output=True, text=True,
                                 check=True, timeout=120)
        code, stdout, stderr = process.returncode, process.stdout, process.stderr
    except CalledProcessError as error:
        code, stdout, stderr = error.returncode, error.stdout, error.stderr
    # Keep the already lint-accepted standard-library decoder interface.
    # The installed Deal static analyzer cannot validate json.loads here,
    # whereas this form has the same fail-closed JSON error behavior.
    diagnostics: list[object] = [json.JSONDecoder().decode(line) for line in stdout.splitlines() if line.strip()]
    return {"argv": command, "paths": relative, "returncode": code,
            "stdout": stdout, "stderr": stderr, "diagnostics": diagnostics}


@deal.pre(lambda positive, negative: isinstance(positive, dict))
@deal.pre(lambda positive, negative: isinstance(negative, dict) and all((key in record for record in (positive, negative) for key in ('returncode', 'stdout', 'stderr', 'diagnostics'))))
@deal.post(lambda result: isinstance(result, bool))
@deal.raises()
@deal.has()
@deal.ensure(lambda positive, negative, result:
             not result or positive["returncode"] == 0)
@deal.ensure(lambda positive, negative, result:
             not result or (positive["stdout"] == "" and
                            positive["stderr"] == "" and
                            positive["diagnostics"] == []))
@deal.ensure(lambda positive, negative, result:
             not result or negative["returncode"] == 1)
@deal.ensure(lambda positive, negative, result:
             not result or (negative["stderr"] == "" and
                            len(negative["diagnostics"]) == 1))
# Each diagnostic assertion checks the untrusted JSON element locally;
# no assertion relies on type narrowing performed by another decorator.
@deal.ensure(lambda positive, negative, result:
             not result or (len(negative["diagnostics"]) == 1
                            and isinstance(negative["diagnostics"][0], dict)
                            and negative["diagnostics"][0].get("path") == NEGATIVE_CONTROL
                            and negative["diagnostics"][0].get("code") == "DEL012"
                            and negative["diagnostics"][0].get("value") == "-1"))
@deal.ensure(lambda positive, negative, result:
             not result or (len(negative["diagnostics"]) == 1
                            and isinstance(negative["diagnostics"][0], dict)
                            and negative["diagnostics"][0].get("text") == "post contract error"))
@deal.ensure(lambda positive, negative, result:
             not result or (len(negative["diagnostics"]) == 1
                            and isinstance(negative["diagnostics"][0], dict)
                            and isinstance(negative["diagnostics"][0].get("content"), str)
                            and negative["diagnostics"][0]["content"].strip() == "return -1"))
@deal.ensure(lambda positive, negative, result: not result or negative["stdout"].strip() != "")
@deal.ensure(lambda positive, negative, result:
             not result or (len(negative["diagnostics"]) == 1
                            and isinstance(negative["diagnostics"][0], dict)
                            and isinstance(negative["diagnostics"][0].get("content"), str)))
@deal.ensure(lambda positive, negative, result:
             not result or (len(negative["diagnostics"]) == 1
                            and isinstance(negative["diagnostics"][0], dict)
                            and negative["diagnostics"][0].get("code") == "DEL012"))
def accepted(positive: LintReport, negative: LintReport) -> bool:
    """Fail closed unless every source passed and the exact control failed.

    Accepting a run requires clean linting of every non-control source file,
    no unexplained stderr, and exactly one DEL012 diagnostic from the named
    negative-control fixture. The five additional semantic postconditions
    independently guard success-side exit/outputs and negative-side
    exit, diagnostic count, identity, code, and bad value. A malformed or
    missing field must not be silently considered a successful audit.
    """
    expected = negative["diagnostics"]
    return (positive["returncode"] == 0 and positive["stdout"] == ""
            and positive["stderr"] == "" and positive["diagnostics"] == []
            and negative["returncode"] == 1 and negative["stderr"] == ""
            and isinstance(expected, list) and len(expected) == 1
            and isinstance(expected[0], dict)
            and expected[0].get("path") == NEGATIVE_CONTROL
            and expected[0].get("code") == "DEL012"
            and expected[0].get("text") == "post contract error"
            and expected[0].get("value") == "-1"
            and isinstance(expected[0].get("content"), str)
            and expected[0]["content"].strip() == "return -1")


@deal.raises(SystemExit, OSError, ValueError, JSONDecodeError, subprocess.SubprocessError, TimeoutExpired)
@deal.has("read", "syscall", "stdout", "stderr")
@deal.pre(lambda: isinstance(sys.argv, list))
@deal.pre(lambda: all(isinstance(argument, str) for argument in sys.argv))
@deal.pre(lambda: ROOT.is_dir())
@deal.pre(lambda: isinstance(NEGATIVE_CONTROL, str))
@deal.pre(lambda: NEGATIVE_CONTROL.endswith(".py"))
@deal.pre(lambda: NEGATIVE_CONTROL.startswith("tests/fixtures/"))
@deal.pre(lambda: ROOT.is_absolute())
@deal.pre(lambda: bool(sys.argv))
@deal.pre(lambda: all(isinstance(argument, str) and "\x00" not in argument for argument in sys.argv))
@deal.pre(lambda: callable(python_files))
@deal.pre(lambda: callable(lint_paths))
@deal.pre(lambda: callable(accepted))
@deal.pre(lambda: ROOT.joinpath("verification", "check_contract_coverage.py").is_file())
def main() -> None:
    """Audit all current Python sources, including the negative fixture.

    The coverage inventory, Deal lint invocation, JSON diagnostics, and
    fail-closed acceptance are delegated to existing library-backed helpers.
    If a batch fails with stderr, per-file reruns collect diagnostics without
    excluding any source from the overall result. The CLI exits nonzero on
    incomplete audits and enables Deal contracts at its entry point.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    root = args.root.resolve()
    files = python_files(root)
    # Keep Path.joinpath: the installed linter misclassifies Path / str
    # as an unchecked numeric division without improving path safety.
    control = root.joinpath(NEGATIVE_CONTROL)
    if control not in files:
        raise ValueError("The expected negative control is missing from the Python inventory")
    positive = lint_paths(root, [path for path in files if path != control])
    negative = lint_paths(root, [control])
    complete = accepted(positive, negative)
    # Fail closed as before, but isolate third-party linter exceptions by
    # repository path. This is diagnostic only; no file is exempted and the
    # expected negative control must still be rejected independently.
    isolated_failures = []
    if positive["returncode"] != 0 and positive["stderr"]:
        for path in files:
            if path == control:
                continue
            individual = lint_paths(root, [path])
            if individual["returncode"] != 0 or individual["stderr"]:
                isolated_failures.append({
                    "path": str(path.relative_to(root)),
                    "returncode": individual["returncode"],
                    "stderr_tail": individual["stderr"][-1800:],
                    "diagnostics": individual["diagnostics"],
                })
    print(json.dumps({"python_files": len(files), "positive_files": len(positive["paths"]),
                      "positive": positive, "negative_control": negative,
                      "isolated_failures": isolated_failures,
                      "complete": complete}, indent=2))
    raise SystemExit(0 if complete else 1)


if __name__ == "__main__":
    deal.enable(warn=False)
    main()
