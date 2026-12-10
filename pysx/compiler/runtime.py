"""Private typed construction helpers emitted by the template compiler."""

from __future__ import annotations

import builtins
import linecache
from collections import OrderedDict
from dataclasses import dataclass, replace
from types import MappingProxyType
from typing import TYPE_CHECKING, cast

from pysx.components.composition import Children

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from string.templatelib import Template

    from pysx.reactive.reactive import Signal
    from pysx.rendering.render import Fragment
    from pysx.runtime.events import (
        BrowserEvent,
        FormSubmission,
        ValidityReport,
    )


@dataclass(frozen=True)
class MissingComponent:
    name: str


class_namespace = builtins.locals


def capture[T](name: str, reader: Callable[[], T]) -> T | MissingComponent:
    """Read a lexical binding once; an absent tag fails only when rendered."""

    try:
        return reader()
    except NameError:
        return MissingComponent(name)


def capture_class[T](
    name: str, reader: Callable[[], T], namespace: Mapping[str, object]
) -> T | MissingComponent:
    """Class locals precede closure/global lookup; absent names remain deferred."""

    if name in namespace:
        return cast("T", namespace[name])

    return capture(name, reader)


def bind(
    fragment: Fragment,
    components: Mapping[str, object],
    validation: object = None,
) -> Fragment:
    """Validation is type-checker input only and is never invoked."""
    del validation

    return replace(
        fragment,
        namespace=MappingProxyType(dict(fragment.namespace or {}) | dict(components)),
        bound=True,
    )


def children() -> Children:
    return Children((), (), MappingProxyType({}))


def component_result(result: Template | Fragment) -> object:
    return result


def variant(value: str | Signal[str] | None) -> object:
    return value


class EventContext[PayloadT]:
    """Supply an inline handler the payload type its event attribute delivers.

    Python cannot annotate a lambda parameter, so an inline handler is only typed
    by the context it is written in. Calling through a context whose parameter is
    a concrete callable makes both checkers infer the parameter, and widening the
    result back keeps the attribute assignable.
    """

    def __call__(self, callback: Callable[[PayloadT], object]) -> Callable[[object], object]:
        return cast("Callable[[object], object]", callback)


browser_event_payload: EventContext[BrowserEvent] = EventContext()
no_event_payload: EventContext[None] = EventContext()
value_event_payload: EventContext[str | bool] = EventContext()
bound_event_payload: EventContext[str | bool | list[str]] = EventContext()
form_event_payload: EventContext[FormSubmission] = EventContext()
validity_event_payload: EventContext[ValidityReport] = EventContext()
unknown_event_payload: EventContext[object] = EventContext()


_SOURCES: OrderedDict[str, int] = OrderedDict[str, int]()
_SOURCE_BUDGET = 8 * 1024 * 1024


def register_source(filename: str, source: str) -> None:
    """Bounded standard traceback text for sourceless production artifacts."""
    cost = len(source.encode())

    if cost > _SOURCE_BUDGET:
        return
    _SOURCES.pop(filename, None)

    while _SOURCES and (len(_SOURCES) >= 64 or sum(_SOURCES.values()) + cost > _SOURCE_BUDGET):
        expired, _ = _SOURCES.popitem(last=False)
        linecache.cache.pop(expired, None)
    _SOURCES[filename] = cost
    linecache.cache[filename] = (cost, None, source.splitlines(keepends=True), filename)
