"""Prompts live in files: one markdown file per prompt, each with a version number.

File format:
    ---
    name: risk_control_drafter
    version: 1
    ---
    ## system
    ...
    ## user
    ... {{placeholder}} ...

Bump `version` whenever the wording changes. The version is stored on every AI run and is
part of the cache key, so scores and logs can be traced to the exact prompt.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

PROMPT_DIR = Path(__file__).parent
_PLACEHOLDER = re.compile(r"\{\{(\w+)\}\}")


@dataclass(frozen=True)
class RenderedPrompt:
    name: str
    version: int
    system: str
    user: str


@dataclass(frozen=True)
class Prompt:
    name: str
    version: int
    system: str
    user: str

    def render(self, **variables: object) -> RenderedPrompt:
        def fill(template: str) -> str:
            missing = {m for m in _PLACEHOLDER.findall(template) if m not in variables}
            if missing:
                raise KeyError(f"prompt '{self.name}' is missing variables: {sorted(missing)}")
            return _PLACEHOLDER.sub(lambda m: str(variables[m.group(1)]), template)

        return RenderedPrompt(self.name, self.version, fill(self.system), fill(self.user))


def _parse(path: Path) -> Prompt:
    raw = path.read_text(encoding="utf-8")
    match = re.match(r"---\n(.*?)\n---\n(.*)", raw, re.DOTALL)
    if not match:
        raise ValueError(f"{path.name}: missing front matter")
    meta = dict(line.split(":", 1) for line in match.group(1).splitlines() if ":" in line)
    sections = re.split(r"^## (system|user)\s*$", match.group(2), flags=re.MULTILINE)
    parts = {sections[i]: sections[i + 1].strip() for i in range(1, len(sections) - 1, 2)}
    if set(parts) != {"system", "user"}:
        raise ValueError(f"{path.name}: needs '## system' and '## user' sections")
    return Prompt(meta["name"].strip(), int(meta["version"]), parts["system"], parts["user"])


class PromptStore:
    def __init__(self, directory: Path = PROMPT_DIR):
        self.directory = directory
        self._cache: dict[str, Prompt] = {}

    def get(self, name: str) -> Prompt:
        if name not in self._cache:
            self._cache[name] = _parse(self.directory / f"{name}.md")
        return self._cache[name]

    def all_names(self) -> list[str]:
        return sorted(p.stem for p in self.directory.glob("*.md"))
