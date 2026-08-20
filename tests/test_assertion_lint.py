"""Each assertion-lint rule, exercised on a minimal snippet. No Docker, no network."""

import textwrap

import pytest

from taskgen.assertion_lint import RULE_GUIDANCE, guidance, lint_source


def rules(src: str) -> set[str]:
    return {f.rule for f in lint_source(textwrap.dedent(src))}


# --- a strong test trips nothing --------------------------------------------------------


def test_exact_output_equality_is_clean():
    src = """
    def test_ok():
        r = run("x")
        assert r.returncode == 0
        assert r.stdout == "the exact expected output line\\n"
    """
    assert rules(src) == set()


def test_stderr_and_exit_together_is_clean():
    src = """
    def test_err():
        r = run("--nope")
        assert r.returncode == 1
        assert r.stderr == "error: unknown option --nope\\n"
    """
    assert rules(src) == set()


# --- blocking rules ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "rule,src",
    [
        ("no_assertions", "def test_x():\n    run('a')\n"),
        ("pass_body", "def test_x():\n    pass\n"),
        ("trivially_true", "def test_x():\n    assert True\n"),
        ("sole_returncode", "def test_x():\n    r = run('a')\n    assert r.returncode == 0\n"),
        ("returncode_in_list", "def test_x():\n    r = run('a')\n    assert r.returncode in [0, 1]\n"),
        ("assertion_disjunction", "def test_x():\n    r = run('a')\n    assert r.stdout == 'a' or r.stdout == 'b'\n"),
        ("short_substring", "def test_x():\n    r = run('a')\n    assert '*' in r.stdout\n"),
        ("if_no_else", "def test_x():\n    r = run('a')\n    if r.stdout:\n        assert r.stdout == 'a'\n"),
        (
            "if_else_both_assert",
            "def test_x():\n    r = run('a')\n    if r.ok:\n        assert r.stdout == 'a'\n"
            "    else:\n        assert r.stdout == 'b'\n",
        ),
        (
            "try_except_swallow",
            "def test_x():\n    try:\n        r = run('a')\n        assert r.stdout == 'a'\n"
            "    except Exception:\n        pass\n",
        ),
        (
            "all_assertions_weak",
            "def test_x():\n    r = run('a')\n    assert r.returncode == 0\n    assert len(r.stdout) == 3\n",
        ),
        ("skips", "def test_x():\n    import pytest\n    pytest.skip('later')\n    assert run('a').stdout == 'a'\n"),
        ("wall_clock", "def test_x():\n    import time\n    assert run('a').stdout == str(time.time())\n"),
        (
            "unseeded_random",
            "def test_x():\n    import random\n    assert run(str(random.random())).stdout == 'a'\n",
        ),
        ("ambient_env", "def test_x():\n    import os\n    assert run('a').stdout == os.environ['X']\n"),
    ],
)
def test_rule_fires_and_blocks(rule, src):
    found = rules(src)
    assert rule in found, f"expected {rule}, got {found}"


@pytest.mark.parametrize(
    "rule,weak,sound",
    [
        (
            "relative_length_assertion",
            "def test_x():\n    header = out.read_text()\n    assert len(header) > 0\n",
            "def test_x():\n    header = out.read_text()\n    assert len(header.splitlines()) == 4\n",
        ),
        (
            "relative_length_assertion",
            "def test_x():\n    assert os.path.getsize(out) > 0\n",
            "def test_x():\n    assert out.read_bytes() == b'the exact expected bytes'\n",
        ),
        (
            "file_exists_no_content",
            "def test_x():\n    r = run('a')\n    assert r.returncode == 0\n    assert (tmp / 'o.c').exists()\n",
            "def test_x():\n    assert (tmp / 'o.c').exists()\n    body = (tmp / 'o.c').read_text()\n"
            "    assert 'a long generated preamble' in body\n",
        ),
        (
            "for_no_guard",
            "def test_x():\n    for line in run('a').stdout.splitlines():\n        assert 'expected fragment' in line\n",
            "def test_x():\n    lines = run('a').stdout.splitlines()\n    assert len(lines) == 3\n"
            "    for line in lines:\n        assert 'expected fragment' in line\n",
        ),
        (
            "any_all_no_guard",
            "def test_x():\n    assert all('expected fragment' in l for l in run('a').stdout.splitlines())\n",
            "def test_x():\n    lines = run('a').stdout.splitlines()\n    assert len(lines) == 3\n"
            "    assert all('expected fragment' in l for l in lines)\n",
        ),
        (
            "only_negative_assertions",
            "def test_x():\n    assert 'a traceback was printed' not in run('a').stderr\n",
            "def test_x():\n    r = run('a')\n    assert r.stdout == 'the exact expected output'\n"
            "    assert 'a traceback was printed' not in r.stderr\n",
        ),
    ],
)
def test_new_rule_fires_only_on_the_weak_form(rule, weak, sound):
    """A blocking rule that also fires on a sound test blocks a task and sends agents rewriting
    good tests, so each rule is pinned in both directions."""
    assert rule in rules(weak), f"{rule} did not fire on the weak form: {rules(weak)}"
    assert rule not in rules(sound), f"{rule} fired on a sound test"


@pytest.mark.parametrize(
    "why, sound",
    [
        # A literal iterable cannot be empty by surprise, so loop-only assertions are reachable.
        (
            "literal iterable",
            'def test_x():\n    for f in ("-h", "--help"):\n        assert run(f).stdout == "usage\\n"\n',
        ),
        # The file must NOT exist, so the rule's remedy — read it back — is impossible.
        ("negative existence", 'def test_x():\n    assert not (tmp / "out.c").exists()\n'),
        # `any([])` is False, so an empty iterable fails the test rather than passing it.
        (
            "any over lines",
            'def test_x():\n    assert any("a long expected fragment" in l for l in out.splitlines())\n',
        ),
    ],
)
def test_rules_stay_silent_on_these_sound_forms(why, sound):
    """These forms are sound, so no rule may fire on them."""
    assert rules(sound) == set(), f"{why}: {rules(sound)}"


def test_duplicate_bodies_flagged_across_tests():
    src = """
    def test_a():
        assert run("x").stdout == "same"
    def test_b():
        assert run("x").stdout == "same"
    """
    assert "duplicate_body" in rules(src)


def _rules_in_source() -> set[str]:
    """Every rule name the linter can raise, read out of the implementation."""
    import re
    from pathlib import Path

    from taskgen import assertion_lint

    src = Path(assertion_lint.__file__).read_text()
    structural = set(re.findall(r'Finding\(\s*[^,]+,\s*"([a-z_]+)"', src))
    # The fragment-driven rules raise `Finding(name, rule, why)` from a loop, so their
    # names live in the table rather than at the call site.
    return structural | {rule for _, rule, _ in assertion_lint.TEXT_RULES}


def test_every_rule_is_taught_to_the_agent():
    """Every rule the linter raises must have guidance in the test-creation prompt; a rule the
    agent is never told about can only be discovered by rejection."""
    missing = _rules_in_source() - set(RULE_GUIDANCE)
    assert not missing, f"rules with no guidance for the test-creation prompt: {sorted(missing)}"


def test_guidance_does_not_describe_rules_that_are_not_enforced():
    stale = set(RULE_GUIDANCE) - _rules_in_source()
    assert not stale, f"guidance for rules the linter no longer raises: {sorted(stale)}"


def test_rendered_guidance_carries_the_real_threshold():
    from taskgen.assertion_lint import MIN_SUBSTRING_CHARS

    assert f"at least {MIN_SUBSTRING_CHARS} characters" in guidance()


def test_a_test_expecting_the_authoring_path_is_blocked():
    """Programs print argv[0], and the authoring path is not the path the evaluator runs, so an
    expected value carrying it is blocked."""
    src = """
    def test_usage():
        r = run("--bad")
        assert r.stderr == "/work/taskgen-out/executable: two database arguments required\\n"
    """
    assert "authoring_path" in rules(src)


def test_the_same_path_under_the_runtime_prefix_is_clean():
    src = """
    def test_usage():
        r = run("--bad")
        assert r.stderr == "/workspace/executable: two database arguments required\\n"
    """
    assert rules(src) == set()


def test_a_redefined_test_name_is_blocked():
    """Python keeps only the last definition, so a redefined test name silently deletes the
    earlier test."""
    src = """
    def test_dupe():
        r = run("a")
        assert r.stdout == "first expected output\\n"

    def test_dupe():
        r = run("b")
        assert r.stdout == "second expected output\\n"
    """
    assert "duplicate_test_name" in rules(src)


def test_prompt_template_renders_the_rules():
    """The prompt must interpolate the linter's guidance rather than restate it."""
    from taskgen.config import PROMPTS_DIR

    template = (PROMPTS_DIR / "test-creation.md").read_text()
    assert "{assertion_rules}" in template


def test_an_unparseable_module_is_reported_not_raised():
    """A module that does not parse is reported as a finding, not raised: the stage exists to
    repair exactly that."""
    findings = lint_source("def test_x():\n    p = subprocess.run([EXE, r'BEGIN { print \"x\\f\" }'],\n")

    assert [f.rule for f in findings] == ["syntax_error"]
    assert "does not parse" in findings[0].detail
