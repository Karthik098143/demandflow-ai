from __future__ import annotations

from dataclasses import dataclass, field
import logging
from typing import Any, Callable, Dict, List, Optional
from sqlalchemy.orm import Session

from app.core.security import user_has_permission
from app.models.business import User

logger = logging.getLogger(__name__)


@dataclass
class ToolSpec:
    """Self-contained definition for an approved DemandFlow AI assistant tool."""

    name: str
    description: str
    parameters: Dict[str, Any]
    handler: Callable[[Session, User, Dict[str, Any]], Dict[str, Any]]
    required_permission: Optional[str] = None
    stage_label: str = "Querying DemandFlow business data..."
    validator: Optional[Callable[[Dict[str, Any]], Dict[str, Any]]] = None

    def to_gemini_declaration(self) -> Dict[str, Any]:
        return {
            "type": "function",
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
        }


class ToolRegistry:
    """Extensible registry enforcing allowlist, RBAC, argument validation, and error logging."""

    def __init__(self) -> None:
        self._tools: Dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        self._tools[spec.name] = spec

    def get(self, name: str) -> Optional[ToolSpec]:
        return self._tools.get(name)

    def list_names(self) -> List[str]:
        return list(self._tools.keys())

    def count(self) -> int:
        return len(self._tools)

    def declarations(self) -> List[Dict[str, Any]]:
        return [spec.to_gemini_declaration() for spec in self._tools.values()]

    def stage_for(self, name: str) -> str:
        spec = self._tools.get(name)
        return spec.stage_label if spec else "Analyzing business data..."

    def execute(
        self,
        db: Session,
        user: User,
        tool_name: str,
        raw_arguments: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        spec = self._tools.get(tool_name)
        if not spec:
            logger.warning("Rejected unapproved tool call '%s' by user_id=%s", tool_name, user.id)
            return {"error": f"Tool '{tool_name}' is not an approved DemandFlow ToolRegistry function."}

        if spec.required_permission and not user_has_permission(user, spec.required_permission):
            logger.warning(
                "Permission denied on tool '%s' for user_id=%s role=%s",
                tool_name,
                user.id,
                user.role,
            )
            return {
                "error": f"Permission denied: '{spec.required_permission}' is required to run '{tool_name}'."
            }

        args = raw_arguments if isinstance(raw_arguments, dict) else {}
        try:
            clean_args = spec.validator(args) if spec.validator else _sanitize_generic_args(args, spec.parameters)
            return spec.handler(db, user, clean_args)
        except ValueError as exc:
            logger.warning("Invalid tool arguments for '%s': %s", tool_name, exc)
            return {"error": f"Invalid arguments for '{tool_name}': {exc}"}
        except Exception as exc:
            logger.exception("Tool '%s' execution error: %s", tool_name, exc)
            return {"error": f"Tool '{tool_name}' encountered an execution error."}


def _sanitize_generic_args(args: Dict[str, Any], schema: Dict[str, Any]) -> Dict[str, Any]:
    """Allow only declared schema properties and bound string lengths safely."""
    allowed_props = schema.get("properties", {})
    cleaned: Dict[str, Any] = {}
    for key, val in args.items():
        if key not in allowed_props:
            continue
        if isinstance(val, str):
            cleaned[key] = val.strip()[:240]
        else:
            cleaned[key] = val
    return cleaned
