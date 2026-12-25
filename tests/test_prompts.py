import pytest

from ai.common.models import Labels
from ai.prompts import PromptStore
from ai.safety.delimiters import PREAMBLE


def test_every_prompt_file_parses_and_has_a_version():
    store = PromptStore()
    names = store.all_names()
    assert len(names) >= 9
    for name in names:
        prompt = store.get(name)
        assert prompt.version >= 1 and prompt.system and prompt.user and prompt.name == name


def test_missing_variable_is_an_error():
    with pytest.raises(KeyError):
        PromptStore().get("risk_control_drafter").render(untrusted_notice="x")


def test_prompts_use_the_project_types_labels():
    labels = Labels(objective="Control area", risk="Exposure", control="Safeguard")
    rendered = PromptStore().get("risk_control_drafter").render(
        untrusted_notice=PREAMBLE, objective_block="x", existing_risks="-", existing_controls="-",
        **labels.prompt_vars(),
    )  # fmt: skip
    text = rendered.system + rendered.user
    assert "Control area" in text and "Exposure" in text and "Safeguard" in text
    assert (
        "Objective" not in text
        and "Risk" not in text
        and "Control " not in text.replace("Control area", "")
    )


def test_untrusted_notice_is_in_every_feature_prompt():
    store = PromptStore()
    for name in store.all_names():
        if name.startswith("judge_"):
            continue
        assert "{{untrusted_notice}}" in store.get(name).system, name
