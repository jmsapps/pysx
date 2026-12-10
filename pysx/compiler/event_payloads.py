"""Resolve the payload an event attribute delivers to the callback it is given."""

from __future__ import annotations

import ast
from typing import TYPE_CHECKING

from pysx.components.schema import BINDING_ATTRS, is_custom_event, is_event, normalize_attr

if TYPE_CHECKING:
    from collections.abc import Iterable

    from .scope import Scope

ON_EVENT_IDENTITIES = frozenset(["pysx.on_event", "pysx.runtime.events.on_event"])

BROWSER_EVENT = "browser_event_payload"
NO_PAYLOAD = "no_event_payload"
VALUE_PAYLOAD = "value_event_payload"
BOUND_PAYLOAD = "bound_event_payload"
FORM_PAYLOAD = "form_event_payload"
VALIDITY_PAYLOAD = "validity_event_payload"
UNKNOWN_PAYLOAD = "unknown_event_payload"

PAYLOAD_CONTEXTS = frozenset(
    [
        BROWSER_EVENT,
        NO_PAYLOAD,
        VALUE_PAYLOAD,
        BOUND_PAYLOAD,
        FORM_PAYLOAD,
        VALIDITY_PAYLOAD,
        UNKNOWN_PAYLOAD,
    ]
)

_LEGACY_PAYLOADS = {
    "oninput": VALUE_PAYLOAD,
    "onchange": VALUE_PAYLOAD,
    "onsubmit": FORM_PAYLOAD,
    "onreset": FORM_PAYLOAD,
    "oninvalid": VALIDITY_PAYLOAD,
}
_BOUND_EVENTS = frozenset(["oninput", "onchange"])


def delivers_snapshot(value: ast.expr, scope: Scope) -> bool:
    """A handler built by ``on_event`` receives a decoded snapshot, however imported."""

    return isinstance(value, ast.Call) and scope.identity(value.func) in ON_EVENT_IDENTITIES


def has_binding(names: Iterable[object]) -> bool:
    """A bound control sends its binding value, so its edit events carry that instead."""
    bound = {normalize_attr(binding) for binding in BINDING_ATTRS}

    return any(isinstance(name, str) and normalize_attr(name) in bound for name in names)


def payload_context(
    name: str,
    value: ast.expr,
    scope: Scope,
    *,
    native: bool,
    bound: bool = False,
) -> str | None:
    """Name the projection context for an event attribute, or None when it is not one.

    A callback that is not built by ``on_event`` receives the legacy wire value, so
    the context follows what the browser actually sends rather than the snapshot
    shape. An application-defined event carries whatever its dispatcher chose, which
    no narrower type can claim.
    """

    if delivers_snapshot(value, scope):
        return BROWSER_EVENT

    if not native:
        return None

    if not is_event(name):
        return UNKNOWN_PAYLOAD if is_custom_event(name) else None
    normalized = normalize_attr(name)

    if bound and normalized in _BOUND_EVENTS:
        return BOUND_PAYLOAD

    return _LEGACY_PAYLOADS.get(normalized, NO_PAYLOAD)
