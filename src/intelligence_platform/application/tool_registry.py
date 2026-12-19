from src.intelligence_platform.domain.contracts import ToolDefinition

class ToolRegistry:
    """Explicit allowlist; agents cannot invoke arbitrary code or URLs."""
    def __init__(self) -> None:
        self._definitions: dict[str, ToolDefinition] = {}

    def register(self, definition: ToolDefinition) -> None:
        name = definition.name.strip()
        if not name or name in self._definitions:
            raise ValueError("Nom d'outil vide ou déjà enregistré.")
        self._definitions[name] = definition

    def get(self, name: str) -> ToolDefinition | None:
        return self._definitions.get(name)

    def list_names(self) -> tuple[str, ...]:
        return tuple(sorted(self._definitions))
