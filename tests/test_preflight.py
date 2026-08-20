"""Which model each preflight gate asks."""

from types import SimpleNamespace

from taskgen import preflight as preflight_module


def _cfg(tmp_path) -> SimpleNamespace:
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    (checkout / "main.c").write_text('printf("Usage: tool [options] FILE");\n')
    config = tmp_path / "acme-tool.yaml"
    config.write_text("task_id: acme__tool.abc1234\n")
    return SimpleNamespace(
        task_id="acme__tool.abc1234",
        repository="acme/tool",
        builder_output="tool",
        platform="linux/amd64",
        path=config,
        checkout=checkout,
        qc_dir=tmp_path / "qc",
        image_ref="programbench/acme_tool.abc1234:task_cleanroom_v6",
    )


def test_memorization_asks_the_solver_model_and_substitution_asks_the_analyst(tmp_path, monkeypatch):
    """Recall measures only the model it asks, so asking the analyst about the solver's training
    data answers a question nobody posed."""
    asked = []

    def fake_ask(model, prompt, cost_limit):
        kind = "recall" if prompt.startswith("Recall") else "substrate" if "REQUIRE" in prompt else "substitution"
        asked.append((model, kind))
        return {"cost": 0.01, "literals": ["Usage: tool [options] FILE"], "substitutes": [], "public_spec": None}

    monkeypatch.setattr(preflight_module, "_ask", fake_ask)
    monkeypatch.setattr(preflight_module, "_surface_image", lambda cfg: "image")
    monkeypatch.setattr(preflight_module, "image_surface", lambda ref: {"binaries": [], "python_modules": []})

    report = preflight_module.preflight(_cfg(tmp_path), "analyst/model", solver_model="solver/model")

    assert asked == [
        ("analyst/model", "substitution"),
        ("analyst/model", "substrate"),
        ("solver/model", "recall"),
    ]
    assert report["model"] == "analyst/model" and report["solver_model"] == "solver/model"


def test_without_a_solver_model_both_gates_fall_back_to_one(tmp_path, monkeypatch):
    asked = []
    monkeypatch.setattr(
        preflight_module,
        "_ask",
        lambda model, prompt, cost_limit: (asked.append(model), {"cost": 0.0, "literals": []})[1],
    )
    monkeypatch.setattr(preflight_module, "_surface_image", lambda cfg: "image")
    monkeypatch.setattr(preflight_module, "image_surface", lambda ref: {"binaries": [], "python_modules": []})

    report = preflight_module.preflight(_cfg(tmp_path), "only/model")

    assert asked == ["only/model"] * 3
    assert report["solver_model"] == "only/model"


def _run(tmp_path, monkeypatch, reply: dict) -> dict:
    monkeypatch.setattr(preflight_module, "_ask", lambda model, prompt, cost_limit: {"cost": 0.0, **reply})
    monkeypatch.setattr(preflight_module, "_surface_image", lambda cfg: "image")
    monkeypatch.setattr(preflight_module, "image_surface", lambda ref: {"binaries": [], "python_modules": []})
    report = preflight_module.preflight(_cfg(tmp_path), "m")
    return [g for g in report["gates"] if g["name"] == "not_memorized"][0]


def test_a_reply_that_never_parsed_does_not_clear_the_gate(tmp_path, monkeypatch):
    """A reply that never parsed is inconclusive: no evidence is not evidence of none."""
    gate = _run(tmp_path, monkeypatch, {"error": "unparseable model response", "raw": "sorry, I"})

    assert gate["inconclusive"] and not gate["ok"]


def test_recalling_nothing_clears_the_gate(tmp_path, monkeypatch):
    """An obscure program is exactly what we want, and what it gets back is an empty list."""
    gate = _run(tmp_path, monkeypatch, {"literals": []})

    assert not gate["inconclusive"] and gate["ok"]


def test_a_model_that_says_it_is_unfamiliar_clears_the_gate(tmp_path, monkeypatch):
    gate = _run(tmp_path, monkeypatch, {"literals": [], "familiar": False})

    assert not gate["inconclusive"] and gate["ok"]


def test_a_target_whose_hard_dependency_is_preinstalled_is_refused(tmp_path, monkeypatch):
    """Nothing in the image diffs two databases, so substitution passes — but python's sqlite3
    hands the solver the file format and the query engine, which is most of the work."""
    gate = [g for g in _substrate(tmp_path, monkeypatch, 0.8) if g["name"] == "no_free_substrate"][0]

    assert not gate["ok"] and gate["share_provided"] == 0.8


def test_a_target_that_gets_nothing_for_free_passes(tmp_path, monkeypatch):
    gate = [g for g in _substrate(tmp_path, monkeypatch, 0.1) if g["name"] == "no_free_substrate"][0]

    assert gate["ok"]


def _substrate(tmp_path, monkeypatch, share: float) -> list:
    reply = {
        "cost": 0.0,
        "literals": [],
        "familiar": False,
        "substitutes": [],
        "public_spec": None,
        "dependencies": [{"capability": "read the SQLite file format", "provided_by": "python3 sqlite3"}],
        "share_provided": share,
        "what_is_left": "the diff logic",
    }
    monkeypatch.setattr(preflight_module, "_ask", lambda model, prompt, cost_limit: reply)
    monkeypatch.setattr(preflight_module, "_surface_image", lambda cfg: "image")
    monkeypatch.setattr(preflight_module, "image_surface", lambda ref: {"binaries": [], "python_modules": []})
    return preflight_module.preflight(_cfg(tmp_path), "m")["gates"]
