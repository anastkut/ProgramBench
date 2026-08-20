"""Static assertion-quality linter: the paper's Table 8 rules plus determinism rules of ours.

Table 8 grades rules HIGH ("tests likely to pass trivially incorrect implementations") and MED
("weak but not necessarily vacuous"). Only HIGH blocks `qc.gate_assertion_quality`; MED is
repair feedback for the test-creator loop, which is what the paper's own grading asks for.
"""

import ast
from dataclasses import dataclass

# Shortest `assert "..." in output` literal that still distinguishes this program's output
# from any plausible wrong implementation.
MIN_SUBSTRING_CHARS = 15

# Attribute/name fragments that indicate an assertion inspects real program output rather
# than just its exit status.
_OUTPUT_HINTS = ("stdout", "stderr", "output", "read_text", "read_bytes", "readlines")

# Attribute fragments that indicate an assertion read a file's bytes rather than only its
# existence. `getsize` is deliberately absent: a size is not content.
_FILE_CONTENT_HINTS = ("read_text", "read_bytes", "readlines", "read()")

# Tests are authored against a build under /work but evaluated against the copy at
# /workspace/executable. A program that prints argv[0] therefore produces different output in
# the two places, so the authoring path must never appear in an expected value.
AUTHORING_PATH = "/work/taskgen-out"
RUNTIME_PATH = "/workspace/executable"

# Rules raised by the presence of a source fragment rather than by assertion structure:
# (fragment, rule, why). Declared here so the rule names are enumerable.
TEXT_RULES: tuple[tuple[str, str, str], ...] = (
    (AUTHORING_PATH, "authoring_path", f"expects {AUTHORING_PATH!r}, which the evaluator never uses"),
    ("pytest.skip", "skips", "skips instead of asserting"),
    ("time.time", "wall_clock", "depends on wall-clock time"),
    ("datetime.now", "wall_clock", "depends on wall-clock time"),
    ("os.environ", "ambient_env", "reads ambient environment state"),
)

# rule -> what a test author must do to satisfy it. `guidance()` renders these into the
# test-creator prompt, advisory rules included, so a rule added here is taught to the agent.
RULE_GUIDANCE: dict[str, str] = {
    "short_substring": (
        f"A substring literal must be at least {MIN_SUBSTRING_CHARS} characters. "
        '`assert "t1:" in out` is rejected — short literals match almost any output, '
        "so a wrong program would pass. Assert a longer program-specific fragment, or slice to "
        'the part under test and compare it with `==`: `assert out.splitlines()[1] == "CREATE TABLE t1(a);"`.'
    ),
    "whole_stdout_equality": (
        "Never compare a whole multi-line stdout/stderr with `==`. Everything the program "
        "happens to print — a banner, a version string, a progress line — becomes a condition "
        "of the assertion, so a solver that gets the behavior right still fails. Slice to the "
        "part under test (`out.splitlines()[2]`) and compare that in full."
    ),
    "assertion_disjunction": "No `assert A or B` — a disjunction accepts either outcome. Assert the one real result.",
    "trivially_true": "Never assert a constant, or a disjunction containing one; it holds for every program.",
    "returncode_in_list": (
        "No `assert p.returncode in [0, 1]` — that launders a non-zero exit. Assert one exact value."
    ),
    "sole_returncode": (
        "At least one assertion must inspect real output (stdout/stderr/a written file). "
        "A test that only checks the exit status passes any program that does not crash."
    ),
    "all_assertions_weak": (
        "Assertions that only check exit status, `len(...)` or `.isdigit()` verify no content. "
        "Pin the actual bytes the program produced."
    ),
    "relative_length_assertion": (
        "No inequality on a size — `assert len(header) > 0`, `assert getsize(f) > 0`. A program that "
        "writes one wrong byte passes it. Read the value and compare the part under test with `==`, "
        "or assert an exact count: `assert len(out.splitlines()) == 4`."
    ),
    "file_exists_no_content": (
        "Asserting a file exists does not check what is in it — a program that creates the path and "
        "writes nothing passes. Read the file back and assert its content."
    ),
    "for_no_guard": (
        "Do not put every assertion inside a loop: an empty iterable runs none of them and the test "
        "passes. Assert the item count first (`assert len(lines) == 3`), then loop."
    ),
    "any_all_no_guard": (
        "`all(...)` over an empty iterable is True, so it verifies nothing. Assert the iterable's "
        "exact length first (`assert len(lines) == 4`), or compare the value itself."
    ),
    "only_negative_assertions": (
        "Assertions that only say what the output is not (`not in`, `!=`) pass a program that prints "
        "nothing. At least one assertion must state what the output is."
    ),
    "no_assertions": "Every test must assert something.",
    "pass_body": "No test body may be just `pass`.",
    "duplicate_body": (
        "No two tests may share an identical body. If a case is already covered, do not restate it "
        "under a new name — write a different case or leave it out."
    ),
    "syntax_error": (
        "Every module must be valid Python. When a test embeds a program containing backslashes "
        "or quotes, use a raw triple-quoted string (r'''...''') and re-read the file after writing "
        "it — an unterminated string silently costs the whole module."
    ),
    "duplicate_test_name": (
        "No two tests in a module may share a name. Python keeps only the last definition, so the "
        "earlier one is silently deleted and never runs — give every test a distinct name."
    ),
    "authoring_path": (
        f"Never write {AUTHORING_PATH!r} into an expected value. The evaluator runs the program as "
        f"`{RUNTIME_PATH}` and many programs print that path back in usage and error text, so a test "
        f"that expects the authoring path fails the moment it is packaged. Write `{RUNTIME_PATH}` "
        "literally, exactly as the program prints it."
    ),
    "if_no_else": (
        "No `assert` inside an `if` without an `else` — when the condition is false the test "
        "silently passes without checking anything."
    ),
    "if_else_both_assert": (
        "Do not assert in both branches of an if/else; accepting two outcomes means the behavior is not pinned down."
    ),
    "try_except_swallow": "No `try`/`except` that swallows a failure, and no skips.",
    "unseeded_random": (
        "No unseeded randomness, wall-clock time, or environment-dependent values — tests must be "
        "deterministic across runs."
    ),
    "wall_clock": "No `time.time()` or `datetime.now()` in a test — the same run must produce the same result.",
    "ambient_env": ("No reading `os.environ` beyond `TASKGEN_EXECUTABLE` — a test must not depend on ambient state."),
    "skips": "Never call `pytest.skip`. A skipped test verifies nothing; write a real case or leave it out.",
}


# Table 8 MED, plus our own over-specification rule. Reported and repaired by the creator loop;
# never gate-blocking.
ADVISORY = frozenset(
    {
        "relative_length_assertion",
        "file_exists_no_content",
        "for_no_guard",
        "any_all_no_guard",
        "only_negative_assertions",
        "whole_stdout_equality",
    }
)


def guidance() -> str:
    """The blocking rules as agent-facing instructions, for injection into a prompt."""
    return "\n".join(f"- {RULE_GUIDANCE[rule]}" for rule in sorted(RULE_GUIDANCE))


@dataclass(frozen=True)
class Finding:
    test: str
    rule: str
    detail: str

    def __str__(self) -> str:
        return f"{self.test}: {self.rule} — {self.detail}"


def _mentions(node: ast.AST, *fragments: str) -> bool:
    text = ast.unparse(node)
    return any(f in text for f in fragments)


def _is_returncode_only(test: ast.expr) -> bool:
    return _mentions(test, "returncode") and not _mentions(test, *_OUTPUT_HINTS)


def _is_weak_value(test: ast.expr) -> bool:
    """The assertion only inspects exit status, length, or digit-ness — never content."""
    return _is_returncode_only(test) or _mentions(test, "len(", ".isdigit(")


def _asserts(func: ast.AST) -> list[ast.Assert]:
    return [n for n in ast.walk(func) if isinstance(n, ast.Assert)]


def _is_any_all(test: ast.expr) -> bool:
    node = test.operand if isinstance(test, ast.UnaryOp) else test
    return isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("any", "all")


def _analyze_assert(test: ast.expr, name: str) -> list[Finding]:
    findings: list[Finding] = []
    if isinstance(test, ast.Constant) and bool(test.value):
        findings.append(Finding(name, "trivially_true", "assertion is a truthy constant"))
    if isinstance(test, ast.BoolOp) and isinstance(test.op, ast.Or):
        if any(isinstance(v, ast.Constant) and bool(v.value) for v in test.values):
            findings.append(Finding(name, "trivially_true", "disjunction with a truthy constant"))
        else:
            findings.append(Finding(name, "assertion_disjunction", "`assert A or B` accepts either outcome"))
    if isinstance(test, ast.Compare) and len(test.ops) == 1:
        op, right = test.ops[0], test.comparators[0]
        if (
            isinstance(op, ast.In)
            and _mentions(test.left, "returncode")
            and isinstance(right, ast.List | ast.Tuple | ast.Set)
        ):
            findings.append(Finding(name, "returncode_in_list", "launders non-zero exit codes"))
        # Two newlines means the literal spans output lines beyond a trailing one, so it is the
        # program's whole output rather than the field the test is named for.
        if isinstance(op, ast.Eq) and _mentions(test.left, "stdout", "stderr"):
            if isinstance(right, ast.Constant) and isinstance(right.value, str) and right.value.count("\n") > 1:
                findings.append(Finding(name, "whole_stdout_equality", f"compares {right.value.count(chr(10))} lines"))
        # A bound on a size holds for every output of that size, whatever bytes are in it.
        if isinstance(op, ast.Gt | ast.GtE | ast.Lt | ast.LtE) and _mentions(test.left, "len(", "getsize(", "st_size"):
            findings.append(Finding(name, "relative_length_assertion", "a size bound verifies no content"))
        lit = test.left.value if isinstance(test.left, ast.Constant) else None
        if isinstance(op, ast.In) and isinstance(lit, str) and len(lit) < MIN_SUBSTRING_CHARS:
            findings.append(Finding(name, "short_substring", f"substring {lit!r} < {MIN_SUBSTRING_CHARS} chars"))
    return findings


def lint_function(func: ast.FunctionDef) -> list[Finding]:
    name = func.name
    findings: list[Finding] = []
    asserts = _asserts(func)
    body = [n for n in func.body if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))]

    if body and all(isinstance(n, ast.Pass) for n in body):
        return [Finding(name, "pass_body", "test body is just `pass`")]
    if not asserts:
        return [Finding(name, "no_assertions", "test makes no assertions")]

    tests = [a.test for a in asserts]
    for t in tests:
        findings += _analyze_assert(t, name)

    if all(_is_returncode_only(t) for t in tests):
        findings.append(Finding(name, "sole_returncode", "every assertion only checks the exit status"))
    elif all(_is_weak_value(t) for t in tests):
        findings.append(Finding(name, "all_assertions_weak", "assertions only check exit status / length / isdigit"))
    if all(isinstance(t, ast.Compare) and all(isinstance(o, ast.NotIn | ast.NotEq) for o in t.ops) for t in tests):
        findings.append(Finding(name, "only_negative_assertions", "only says what the output is not"))
    # `all` only: `any([])` is False, so an empty iterable fails the test instead of passing it.
    if any(_is_any_all(t) and _mentions(t, "all(") for t in tests) and not any(_mentions(t, "len(") for t in tests):
        findings.append(Finding(name, "any_all_no_guard", "all() with no non-empty guard"))
    # Guarded at function scope, not assert scope: the read is usually bound to a name first.
    # `not p.exists()` is exempt — the file must not exist, so there is nothing to read back.
    positive_exists = [t for t in tests if _mentions(t, ".exists(", "isfile(") and not isinstance(t, ast.UnaryOp)]
    if positive_exists and not _mentions(func, *_FILE_CONTENT_HINTS):
        findings.append(Finding(name, "file_exists_no_content", "asserts a file exists without reading it"))
    # Assertions reachable only through a loop run zero times — unless the iterable is a literal,
    # which cannot be empty by surprise.
    loops = [n for n in ast.walk(func) if isinstance(n, ast.For)]
    looped = {id(a) for n in loops for a in _asserts(n)}
    if (
        looped
        and len(looped) == len(asserts)
        and not all(isinstance(n.iter, ast.List | ast.Tuple | ast.Set) for n in loops)
    ):
        findings.append(Finding(name, "for_no_guard", "every assertion is inside a loop"))

    # Structural rules over the function body.
    for node in ast.walk(func):
        if isinstance(node, ast.If):
            body_asserts = any(isinstance(n, ast.Assert) for n in ast.walk(ast.Module(body=node.body, type_ignores=[])))
            else_asserts = any(
                isinstance(n, ast.Assert) for n in ast.walk(ast.Module(body=node.orelse, type_ignores=[]))
            )
            if body_asserts and not node.orelse:
                findings.append(Finding(name, "if_no_else", "assert in an if with no else silently passes when false"))
            elif body_asserts and else_asserts:
                findings.append(Finding(name, "if_else_both_assert", "both branches assert — suggests nondeterminism"))
        if isinstance(node, ast.ExceptHandler):
            handler = [n for n in node.body if not isinstance(n, ast.Pass)]
            if not any(isinstance(n, ast.Assert | ast.Raise) for n in handler):
                findings.append(Finding(name, "try_except_swallow", "except handler swallows failures"))

    # Determinism rules (ours, not the paper's).
    for frag, rule, why in TEXT_RULES:
        if _mentions(func, frag):
            findings.append(Finding(name, rule, why))
    if _mentions(func, "random.") and not _mentions(func, "random.seed"):
        findings.append(Finding(name, "unseeded_random", "uses unseeded randomness"))

    # De-duplicate (a rule may fire on several asserts).
    seen, unique = set(), []
    for f in findings:
        if (f.rule, f.detail) not in seen:
            seen.add((f.rule, f.detail))
            unique.append(f)
    return unique


def lint_source(source: str) -> list[Finding]:
    """All findings across the test functions in one source string, including duplicates.

    A module that does not parse is reported as a `syntax_error` finding, never raised, so it
    reaches the creator loop as a repair item.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return [Finding("<module>", "syntax_error", f"does not parse: {exc.msg} (line {exc.lineno})")]
    funcs = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]
    findings: list[Finding] = []
    bodies: dict[str, str] = {}
    seen_names: set[str] = set()
    for func in funcs:
        findings += lint_function(func)
        key = ast.dump(ast.Module(body=func.body, type_ignores=[]))
        if key in bodies:
            findings.append(Finding(func.name, "duplicate_body", f"identical to {bodies[key]}"))
        else:
            bodies[key] = func.name
        # A redefinition shadows the earlier test: pytest collects one, the other never runs.
        if func.name in seen_names:
            findings.append(Finding(func.name, "duplicate_test_name", "redefined; the earlier test never runs"))
        seen_names.add(func.name)
    return findings
