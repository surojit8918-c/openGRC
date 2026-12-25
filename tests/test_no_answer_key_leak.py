"""Rule 8: expected answers are read only by the scorer, never by a prompt or an app module."""

from pathlib import Path

from ai.common.settings import REPO_ROOT

AI = REPO_ROOT / "ai"


def test_nothing_outside_the_evaluator_mentions_the_answer_key():
    offenders = []
    for path in AI.rglob("*"):
        if not path.is_file() or path.suffix not in {".py", ".md", ".json"}:
            continue
        if "evals" in path.relative_to(AI).parts or path.name == "SCORES.md":
            continue
        if "answer_key" in path.read_text(encoding="utf-8"):
            offenders.append(str(path.relative_to(REPO_ROOT)))
    assert offenders == []


def test_only_the_key_loader_opens_the_answer_key_directory():
    readers = [
        p.name
        for p in (AI / "evals").rglob("*.py")
        if "ANSWER_KEY" in p.read_text(encoding="utf-8")
    ]
    assert readers == ["keys.py"]


def test_prompts_contain_no_test_data():
    for path in (AI / "prompts").glob("*.md"):
        text = path.read_text(encoding="utf-8")
        assert "Kestrel" not in text and "INV-" not in text, path.name


def test_answer_key_folder_is_not_inside_the_ai_package():
    assert not Path(AI / "answer_key").exists()
