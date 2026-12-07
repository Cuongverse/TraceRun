import hashlib
import json
from typing import Any


class ToolCache:
    def __init__(self) -> None:
        self._store: dict[str, Any] = {}
        self.hits: int = 0
        self.misses: int = 0

    @staticmethod
    def make_key(tool_name: str, args: dict[str, Any]) -> str:
        payload = json.dumps({"tool": tool_name, "args": args}, sort_keys=True, default=str)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def get(self, tool_name: str, args: dict[str, Any]) -> tuple[bool, Any]:
        key = self.make_key(tool_name, args)
        if (key in self._store):
            self.hits += 1
            return (True, self._store[key])
        self.misses += 1
        return (False, None)

    def set(self, tool_name: str, args: dict[str, Any], value: Any) -> None:
        self._store[self.make_key(tool_name, args)] = value

    def invalidate(self) -> None:
        self._store.clear()