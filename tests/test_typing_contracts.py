"""Strict checker fixtures; intentional invalid programs remain text until execution."""

import subprocess
import sys
from pathlib import Path

import pytest

from pysx.tooling.quality import lint_project, type_project

ROOT = Path(__file__).resolve().parents[1]


def reports(output: str, fragment: str) -> bool:
    """Match a path a checker printed back.

    Windows checkers report a lowercased drive letter, so an exact substring test
    against the fixture path fails there for a report that is otherwise correct.
    """

    if sys.platform == "win32":
        return fragment.casefold() in output.casefold()

    return fragment in output


@pytest.mark.parametrize("checker", ["mypy", "pyright"])
@pytest.mark.parametrize("valid", [True, False])
def test_stable_api_types(tmp_path: Path, checker: str, valid: bool) -> None:
    source = ROOT / "tests/typing" / f"stable_api_{'valid' if valid else 'invalid'}.txt"
    fixture = tmp_path / "stable_api.py"
    fixture.write_text(source.read_text())
    args = [sys.executable, "-m", checker]

    if checker == "mypy":
        args.append("--strict")
    result = subprocess.run(
        [*args, str(fixture)], cwd=ROOT, capture_output=True, text=True, timeout=60, check=False
    )
    output = result.stdout + result.stderr
    assert result.returncode == (0 if valid else 1), output

    if not valid:
        assert reports(output, f"{fixture}:3:"), output
        assert "set" in output, output
        assert "int" in output, output
        assert ("str" if checker == "mypy" else "Literal['wrong']") in output, output
        assert ("[arg-type]" if checker == "mypy" else "reportArgumentType") in output


@pytest.mark.parametrize("checker", ["mypy", "pyright"])
@pytest.mark.parametrize("valid", [True, False])
def test_resident_protocol_generation_types(tmp_path: Path, checker: str, valid: bool) -> None:
    source = (
        "from typing import assert_type\nfrom pysx.tooling.lsp.backend import Stamp\n"
        "stamp = Stamp(1, 2)\nassert_type(stamp.generation, int)\n"
        "assert_type(stamp.backend, int)\nstamp.require_current(Stamp(1, 2))\n"
        if valid
        else (ROOT / "tests/typing/resident_protocol_invalid.txt").read_text()
    )
    fixture = tmp_path / "resident_protocol.py"
    fixture.write_text(source)
    args = [sys.executable, "-m", checker]

    if checker == "mypy":
        args += ["--strict"]
    result = subprocess.run(
        [*args, str(fixture)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    output = result.stdout + result.stderr
    assert result.returncode == (0 if valid else 1), output

    if not valid:
        assert "Stamp" in output
        assert "unchanged document version" in output or '"str"' in output


@pytest.mark.parametrize("checker", ["mypy", "pyright"])
@pytest.mark.parametrize("valid", [True, False])
def test_owner_routing_types(tmp_path: Path, checker: str, valid: bool) -> None:
    source = (
        "from pathlib import Path\n"
        "from typing import assert_type\n"
        "from pysx import (DurableApplication, Fragment, Signal, SQLiteOwnershipStore, "
        "OwnershipStore, StateCodec, native)\n"
        "from pysx.runtime.wire import JSONValue\n"
        "def decode(value: JSONValue) -> int:\n"
        "    if isinstance(value, int):\n        return value\n    raise ValueError\n"
        "def page(state: Signal[int]) -> Fragment:\n    return native.Div(state)\n"
        "host = DurableApplication(page, initial=lambda: 0, "
        "codec=StateCodec[int](lambda value: value, decode), "
        "store=SQLiteOwnershipStore(Path('state.sqlite3')), application='app')\n"
        "assert_type(host, DurableApplication[int])\n"
        "assert_type(host.backend, OwnershipStore)\n"
        if valid
        else (ROOT / "tests/typing/owner_routing_invalid.txt").read_text()
    )
    fixture = tmp_path / "owner_routing.py"
    fixture.write_text(source)
    args = [sys.executable, "-m", checker]

    if checker == "mypy":
        args += ["--strict"]
    result = subprocess.run(
        [*args, str(fixture)], cwd=ROOT, capture_output=True, text=True, timeout=60, check=False
    )
    output = result.stdout + result.stderr
    assert result.returncode == (0 if valid else 1), output

    if not valid:
        assert "str" in output
        assert "int" in output


@pytest.mark.parametrize("checker", ["mypy", "pyright"])
@pytest.mark.parametrize("valid", [True, False])
def test_explicit_state_types(tmp_path: Path, checker: str, valid: bool) -> None:
    source = (
        "from typing import assert_type\n"
        "from pysx import (DurableSession, Fragment, Signal, StateCodec, StateIdentity, "
        "MemoryStateStore, native)\n"
        "from pysx.runtime.wire import JSONValue\n"
        "def decode(value: JSONValue) -> int:\n"
        "    if isinstance(value, int):\n        return value\n    raise ValueError\n"
        "codec = StateCodec[int](lambda value: value, decode)\n"
        "assert_type(codec.loads(b'1'), int)\n"
        "def app(state: Signal[int]) -> Fragment:\n    return native.Div(state)\n"
        "session = DurableSession(app, initial=lambda: 0, codec=codec, "
        "store=MemoryStateStore(), identity=StateIdentity('app', 's', 'p', 'b'))\n"
        "assert_type(session, DurableSession[int])\n"
        "assert_type(session.state, Signal[int])\n"
        if valid
        else (ROOT / "tests/typing/explicit_state_invalid.txt").read_text()
    )
    fixture = tmp_path / "explicit_state.py"
    fixture.write_text(source)
    args = [sys.executable, "-m", checker]

    if checker == "mypy":
        args += ["--strict"]
    result = subprocess.run(
        [*args, str(fixture)], cwd=ROOT, capture_output=True, text=True, timeout=60, check=False
    )
    output = result.stdout + result.stderr
    assert result.returncode == (0 if valid else 1), output

    if not valid:
        assert "str" in output
        assert "int" in output


@pytest.mark.parametrize("checker", ["mypy", "pyright"])
@pytest.mark.parametrize("valid", [True, False])
def test_serialized_async_types(tmp_path: Path, checker: str, valid: bool) -> None:
    source = (
        (
            "from typing import assert_type\n"
            "from pysx import Resource, ResourceState, push, resource\n"
            "async def load() -> int:\n    return 1\n"
            "value = resource('load', load)\n"
            "assert_type(value, Resource[int])\n"
            "assert_type(value(), ResourceState[int])\n"
            "assert_type(value().value, int | None)\n"
            "async def update() -> None:\n    assert_type(await push(lambda: 1), int)\n"
        )
        if valid
        else (ROOT / "tests/typing/serialized_async_invalid.txt").read_text()
    )
    fixture = tmp_path / "serialized_async.py"
    fixture.write_text(source)
    args = [sys.executable, "-m", checker]

    if checker == "mypy":
        args += ["--strict"]
    result = subprocess.run(
        [*args, str(fixture)], cwd=ROOT, capture_output=True, text=True, timeout=60, check=False
    )
    output = result.stdout + result.stderr
    assert result.returncode == (0 if valid else 1), output

    if not valid:
        assert "Awaitable" in output
        assert ("str" if checker == "mypy" else "wrong value") in output


@pytest.mark.parametrize("checker", ["mypy", "pyright"])
@pytest.mark.parametrize("valid", [True, False])
def test_pysx_12_st_1_route_state_types(tmp_path: Path, checker: str, valid: bool) -> None:
    source = (
        "from collections.abc import Mapping\n"
        "from typing import assert_type\n"
        "from pysx import (Children, Fragment, Link, Location, NavigationEvent,\n"
        "    Route, Router, RouteState, pysx)\n"
        "def page(state: RouteState) -> Fragment:\n"
        "    assert_type(state.params(), Mapping[str, str])\n"
        "    assert_type(state.location(), Location)\n"
        "    return pysx(t'p: {state.params}')\n"
    )

    if valid:
        source += (
            "router = Router([Route('/users/:id', page)])\n"
            "assert_type(router.view(), Fragment)\n"
            "assert_type(router.path(), str)\n"
            "assert_type(router.query(), tuple[tuple[str, str], ...])\n"
            "def cancel(event: NavigationEvent) -> None:\n    event.cancel_navigation()\n"
            "assert_type(Link('Next', router=router, href='/next', on_navigate=cancel), Fragment)\n"
            "def panel(children: Children) -> Fragment:\n"
            "    return Link(router=router, href='/next', children=children)\n"
        )
    else:
        source += (
            "def wrong(state: RouteState) -> int:\n    return 1\n"
            "Route('/bad', wrong)\nRouter([], initial=123)\n"
        )
    fixture = tmp_path / "route_state.py"
    fixture.write_text(source)
    args = [sys.executable, "-m", checker]

    if checker == "mypy":
        args += ["--strict"]
    result = subprocess.run(
        [*args, str(fixture)], cwd=ROOT, capture_output=True, text=True, timeout=60, check=False
    )
    output = result.stdout + result.stderr
    assert result.returncode == (0 if valid else 1), output

    if not valid:
        assert "int" in output
        assert "str" in output


@pytest.mark.parametrize("checker", ["mypy", "pyright"])
@pytest.mark.parametrize("valid", [True, False])
def test_inline_helper_types(tmp_path: Path, checker: str, valid: bool) -> None:
    source = (
        "from pysx import Each, Fragment, each, each_indexed, pysx, signal, when\n"
        "from typing import assert_type\n"
        "def row(value: int) -> Fragment:\n    return pysx(t'p: {value}')\n"
        "def indexed(index: int, value: int) -> Fragment:\n"
        "    return pysx(t'p: {index} {value}')\n"
        "values = signal([1, 2])\n"
    )

    if valid:
        source += (
            "assert_type(each(values, row, key=str), Each[int])\n"
            "assert_type(each([1, 2], row, key=str), Each[int])\n"
            "assert_type(each_indexed(values, indexed, key=str), Each[tuple[int, int]])\n"
            "assert_type(each_indexed([1, 2], indexed, key=str), Each[tuple[int, int]])\n"
            "flag = signal(True)\n"
            "when(conditions=[(flag, lambda: row(1)), (False, lambda: row(2))], "
            "default=lambda: row(3))\n"
            "when(conditions=[(lambda: flag(), lambda: row(1))])\n"
        )
    else:
        source += (
            "each(values, lambda value: 'bad', key=str)\n"
            "each(values, row, key=lambda value: 1.5)\n"
            "each_indexed(values, row, key=str)\n"
            "when(conditions=[(signal(1), lambda: row(1))])\n"
            "when(conditions=[(True, lambda: 'bad')])\n"
            "when([(True, lambda: row(1))])\n"
        )
    fixture = tmp_path / "inline_helper_contract.py"
    fixture.write_text(source)
    args = [sys.executable, "-m", checker]

    if checker == "mypy":
        args += ["--strict"]
    result = subprocess.run(
        [*args, str(fixture)], cwd=ROOT, capture_output=True, text=True, timeout=60, check=False
    )
    output = result.stdout + result.stderr
    assert result.returncode == (0 if valid else 1), output

    if not valid:
        assert "Fragment" in output
        assert "bool" in output
        assert "float" in output


@pytest.mark.parametrize("checker", ["mypy", "pyright"])
@pytest.mark.parametrize("valid", [True, False])
def test_branches_loops_types(tmp_path: Path, checker: str, valid: bool) -> None:
    source = "from pysx import Binding, Deferred, defer, defer2, bounded_while\n"
    source += "from typing import assert_type\nrow = Binding[int]('row')\n"

    if valid:
        source += "name = Binding[str]('name')\n"
        source += "assert_type(defer(row, lambda n: n + 1), Deferred[int])\n"
        source += "assert_type(defer2(row, name, lambda n, s: s * n), Deferred[str])\n"
        source += "assert_type(bounded_while(lambda: False, lambda: 1), tuple[int, ...])\n"
    else:
        source += "def wrong(value: str) -> str:\n    return value.upper()\n"
        source += "defer(row, wrong)\nbounded_while(lambda: 'wrong', lambda: 1)\n"
    fixture = tmp_path / "bindings_contract.py"
    fixture.write_text(source)
    args = [sys.executable, "-m", checker]

    if checker == "mypy":
        args += ["--strict"]
    result = subprocess.run(
        [*args, str(fixture)], cwd=ROOT, capture_output=True, text=True, timeout=60, check=False
    )
    output = result.stdout + result.stderr
    assert result.returncode == (0 if valid else 1), output

    if not valid:
        assert "str" in output
        assert "bool" in output


@pytest.mark.parametrize("checker", ["mypy", "pyright"])
@pytest.mark.parametrize("valid", [True, False])
def test_positioned_multiline_types(tmp_path: Path, checker: str, valid: bool) -> None:
    source = "from pysx import pysx, render, signal\n"

    if valid:
        source += (
            "value = signal(1.25)\n"
            "view = t'\\np(\\n title={value:.2f}\\n): {value!s:>8}'\n"
            "render(lambda: pysx(view))\n"
        )
    else:
        source += "pysx(f'\\np: {signal(1.25)}')\n"
    fixture = tmp_path / "positioned.py"
    fixture.write_text(source)
    args = [sys.executable, "-m", checker]

    if checker == "mypy":
        args += ["--strict"]
    result = subprocess.run(
        [*args, str(fixture)], cwd=ROOT, capture_output=True, text=True, timeout=60, check=False
    )
    output = result.stdout + result.stderr
    assert result.returncode == (0 if valid else 1), output

    if not valid:
        assert "Template" in output


def test_styled_authoring_import_usage_real_tools(tmp_path: Path) -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "tests/test_components.py::test_template_import_usage_real_checkers[use]",
            "--basetemp",
            str(tmp_path / "import-proof"),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "1 passed" in result.stdout


@pytest.mark.parametrize("checker", ["mypy", "pyright"])
@pytest.mark.parametrize("valid", [True, False])
def test_styled_authoring_bases_types(tmp_path: Path, checker: str, valid: bool) -> None:
    source = "from pysx import styled, div, Fragment, pysx\n"

    if valid:
        source += "from typing import assert_type\n"
        source += "def base(label: str) -> Fragment:\n    return pysx(t'\\nspan: {label}')\n"
        source += "tag = styled(styled(div)(t'color: red'))(t'color: blue')\n"
        source += "fn = styled(styled(base)(t'color: red'))(t'color: blue')\n"
        source += "assert_type(fn('hello'), Fragment)\nassert_type(tag.tag, str)\n"
        source += "button = styled.button(t'color: red', variants={'primary': t'color: blue'})\n"
        source += "extended = styled(button)(t'padding: 3px')\n"
        source += "assert_type(extended('go', disabled=True, variant='primary'), Fragment)\n"
        source += 'pysx(t\'\\n{extended}(variant="primary"): \\"hello\\"\')\n'
    else:
        source = "from pysx import styled, Fragment, pysx\n"
        source += "def base(label: str) -> Fragment:\n    return pysx(t'\\nspan: {label}')\n"
        source += "styled('div')(t'color: red')\nfn = styled(base)(t'color: red')\nfn(42)\n"
        source += (
            "button = styled.button(t'color: red')\nbutton(href='wrong')\nbutton(variant=42)\n"
        )
    fixture = tmp_path / "styled_contract.py"
    fixture.write_text(source)
    args = [sys.executable, "-m", checker]

    if checker == "mypy":
        args += ["--strict"]
    result = subprocess.run(
        [*args, str(fixture)], cwd=ROOT, capture_output=True, text=True, timeout=60, check=False
    )
    output = result.stdout + result.stderr
    assert result.returncode == (0 if valid else 1), output

    if not valid:
        assert "styled" in output
        assert "42" in output or "int" in output


@pytest.mark.parametrize("checker", ["mypy", "pyright"])
@pytest.mark.parametrize("valid", [True, False])
def test_callable_return_callable_dispatch_types(tmp_path: Path, checker: str, valid: bool) -> None:
    source = "from string.templatelib import Template\nfrom pysx import Component, pysx, render\n"

    if valid:
        source += "def app() -> Template:\n    return t'\\nspan: \\\"ok\\\"'\n"
        source += "fn: Component = app\nrender(app)\npysx(t'\\nspan:', namespace={'Alias': fn})\n"
        source += "def card(*, title: str, suffix: str = '!') -> Template:\n"
        source += "    return t'\\nspan: {title}; {suffix}'\ncard(title='ok')\n"
    else:
        source = "from pysx import Component, render\n"
        source += "def bad() -> str:\n    return 'bad'\nfn: Component = bad\nrender(bad)\n"
        source += "def card(*, title: str) -> str:\n    return title\n"
        source += "card()\ncard(title=42)\ncard(title='ok', unknown=True)\n"
    fixture = tmp_path / "callable_contract.py"
    fixture.write_text(source)
    args = [sys.executable, "-m", checker]

    if checker == "mypy":
        args += ["--strict"]
    result = subprocess.run(
        [*args, str(fixture)], cwd=ROOT, capture_output=True, text=True, timeout=60, check=False
    )
    output = result.stdout + result.stderr
    assert result.returncode == (0 if valid else 1), output

    if not valid:
        diagnostic = " - error:" if checker == "pyright" else ": error:"
        assert output.count(diagnostic) == 5, output


@pytest.mark.parametrize("checker", ["mypy", "pyright"])
@pytest.mark.parametrize("valid", [True, False])
def test_events_immediate_types(tmp_path: Path, checker: str, valid: bool) -> None:
    source = "from pysx import BrowserEvent, native, on_event\n"

    if valid:
        source += "from typing import assert_type\n"
        source += "def handle(event: BrowserEvent) -> None:\n"
        source += "    assert_type(event.key, str)\n    assert_type(event.shift, bool)\n"
        source += "native.Input(on_keydown=on_event(handle, keys=('Enter',)))\n"
    else:
        source = "from pysx import on_event\n"
        source += "def handle(event: int) -> None:\n    pass\n"
        source += "on_event(handle)\non_event(lambda event: None, phase='wrong')\n"
    fixture = tmp_path / "event_contract.py"
    fixture.write_text(source)
    args = [sys.executable, "-m", checker]

    if checker == "mypy":
        args += ["--strict"]
    result = subprocess.run(
        [*args, str(fixture)], cwd=ROOT, capture_output=True, text=True, timeout=60, check=False
    )
    output = result.stdout + result.stderr
    assert result.returncode == (0 if valid else 1), output

    if not valid:
        diagnostic = " - error:" if checker == "pyright" else ": error:"
        assert output.count(diagnostic) == 2, output


@pytest.mark.parametrize("checker", ["mypy", "pyright"])
@pytest.mark.parametrize("valid", [True, False])
def test_bindings_form_types(tmp_path: Path, checker: str, valid: bool) -> None:
    source = "from pysx import native as n, signal\n"

    if valid:
        source += 'n.Input(bind_value=signal("text"))\n'
        source += 'n.Input(type="checkbox", bind_checked=signal(True))\n'
        source += 'n.Select(multiple=True, bind_selected=signal(["a"]))\n'
        source += 'n.Textarea(bind_value=signal({"text": ["a"]})["text"][0])\n'
    else:
        source += 'number = signal(1)\ntext = signal("bad")\n'
        source += "n.Input(bind_value=number)\n"
        source += "n.Input(bind_checked=text)\n"
        source += "n.Select(bind_selected=text)\n"
        source += "n.Textarea(bind_checked=signal(True))\n"
    fixture = tmp_path / "bindings_contract.py"
    fixture.write_text(source)
    command = [sys.executable, "-m", checker]

    if checker == "mypy":
        command += ["--strict", "--show-error-codes"]
    result = subprocess.run(
        [*command, str(fixture)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    output = result.stdout + result.stderr
    assert result.returncode == (0 if valid else 1), output

    if not valid:
        diagnostic = " - error:" if checker == "pyright" else ": error:"
        assert output.count(diagnostic) == 4, output

        for name in ("bind_value", "bind_checked", "bind_selected"):
            assert name in output, output


@pytest.mark.parametrize("checker", ["mypy", "pyright"])
@pytest.mark.parametrize("valid", [True, False])
def test_schema_native_types(tmp_path: Path, checker: str, valid: bool) -> None:
    from pysx.components.schema import BASELINE_TAGS, BOOLEAN_ATTRS, TAG_ATTRS
    from scripts.generate_native import spelling

    source = "from pysx import native as n" + (", signal\n" if valid else "\n")

    if valid:
        for tag in BASELINE_TAGS:
            attrs = TAG_ATTRS.get(tag, frozenset())
            kwargs = [
                f"{spelling(attr)}="
                + (
                    "(lambda event: None)"
                    if attr.startswith("on")
                    else "signal(True)"
                    if attr in BOOLEAN_ATTRS
                    else 'signal("2")'
                )
                for attr in sorted(attrs)
            ]
            source += f"n.{tag.capitalize()}(" + ", ".join(kwargs) + ")\n"
        source += 'n.Div(n.Span("hello"), custom_attrs={"aria-hidden": False})\n'
    else:
        source += 'n.Div(href="/bad")\nn.Input(checked="bad")\nn.A(href=1)\n'
        source += 'n.Input(on_click="bad")\n'

        for tag in BASELINE_TAGS:
            forbidden = "cols" if "href" in TAG_ATTRS.get(tag, frozenset()) else "href"
            source += f'n.{tag.capitalize()}({forbidden}="invalid")\n'
        source += 'n.Fragment(id="invalid")\n'
    fixture = tmp_path / "native_contract.py"
    fixture.write_text(source)
    command = [sys.executable, "-m", checker]

    if checker == "mypy":
        command += ["--strict", "--show-error-codes"]
    result = subprocess.run(
        [*command, str(fixture)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    output = result.stdout + result.stderr
    assert result.returncode == (0 if valid else 1), output

    if not valid:
        diagnostic = " - error:" if checker == "pyright" else ": error:"
        assert output.count(diagnostic) == 5 + len(BASELINE_TAGS), output

        for name in ("href", "checked", "on_click"):
            assert name in output, output


POSITIVE = '''from typing import assert_type
from pysx import Each, Fragment, Signal, derived, each, pysx, signal
from pysx.runtime.wire import Op, PatchMessage

count = signal(1)
assert_type(count, Signal[int])
assert_type(count(), int)
label = derived(lambda: str(count()))
assert_type(label, Signal[str])
rows = signal([1, 2])

def item(value: int) -> Fragment:
    return pysx(t"""\n    div: {value}\n""")

assert_type(item(1), Fragment)
spec = each(rows, item, key=lambda value: value)
assert_type(spec, Each[int])
ops: list[Op] = [{"op": "attr", "id": "e1", "name": "value", "v": None}]
patch: PatchMessage = {"t": "patch", "ops": ops}
'''


@pytest.mark.parametrize("checker", ["mypy", "pyright"])
@pytest.mark.parametrize(
    ("source", "error"),
    [
        pytest.param(POSITIVE, None, id="inference"),
        pytest.param(
            "from typing import assert_type\n"
            "from pysx import structured, list_index, dict_key, Projection, Structured\n"
            'root = structured({"rows": [1, 2]})\n'
            "assert_type(root, Structured[dict[str, list[int]]])\n"
            'rows = dict_key(root, "rows")\n'
            "assert_type(rows, Projection[list[int]])\n"
            "item = list_index(rows, 0)\n"
            "assert_type(item, Projection[int])\nitem.set(3)\n",
            None,
            id="structured_state_inference",
        ),
        pytest.param(
            "from pysx import structured, list_index\nitem = list_index(structured([1]), 0)\n"
            'item.set("bad")\n',
            "set",
            id="structured_state_payload",
        ),
        pytest.param(
            "from typing import assert_type\n"
            "from pysx import Signal, signal, derived\n"
            "from collections.abc import Callable\n"
            'n = signal(1)\ns = signal("a")\n'
            "out = derived(lambda: s() * n())\n"
            "assert_type(out, Signal[str])\n"
            "assert_type(out.subscribe(lambda value: value.upper()), Callable[[], None])\n",
            None,
            id="identity_settled_inference",
        ),
        pytest.param(
            "from pysx import signal\ncount = signal(1)\n"
            "count.subscribe(lambda value: value.upper())\n",
            "upper",
            id="identity_settled_subscriber_payload",
        ),
        pytest.param(
            'from pysx import signal\ncount = signal(1)\ncount.set("wrong")\n',
            "set",
            id="payload",
        ),
        pytest.param(
            "from pysx.runtime.wire import TextOp\n"
            'op: TextOp = {"op": "wrong", "id": "x", "v": "x"}\n',
            "Literal",
            id="discriminant",
        ),
        pytest.param(
            "from pysx.runtime.wire import TextOp\n"
            'op: TextOp = {"op": "text", "id": "x", "v": None}\n',
            "None",
            id="text-value",
        ),
    ],
)
def test_public_api_contracts(
    tmp_path: Path,
    checker: str,
    source: str,
    error: str | None,
) -> None:
    fixture = tmp_path / "contract.py"
    fixture.write_text(source)
    command = [sys.executable, "-m", checker]

    if checker == "mypy":
        command += ["--strict", "--show-error-codes"]
    command.append(str(fixture))
    result = subprocess.run(
        command,
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    output = result.stdout + result.stderr

    if error is None:
        assert result.returncode == 0, output
    else:
        assert result.returncode == 1, output
        assert error in output, output
        assert reports(output, str(fixture)), output
        line = 3 if error in ("set", "upper") else 2
        assert reports(output, f"{fixture}:{line}:"), output
        # One diagnostic per case: the cascading "type is unknown" reports a bad
        # member used to add are owned by the projection now and silenced here.
        expected_count = 1
        diagnostic = " - error:" if checker == "pyright" else ": error:"
        assert output.count(diagnostic) == expected_count, output
        expected = (
            "[attr-defined]"
            if error == "upper"
            else ("[arg-type]" if error == "set" else "[typeddict-item]")
        )

        if checker == "mypy":
            assert expected in output, output
        else:
            expected = (
                "reportAttributeAccessIssue"
                if error == "upper"
                else ("reportArgumentType" if error == "set" else "reportAssignmentType")
            )
            assert expected in output, output


UNIFIED_POSITIVE = """from typing import assert_type
from dataclasses import dataclass, replace
from pysx import Signal, derived
from tests.prototypes.unified import Unified, signal
root = signal({"rows": {"scores": [1, 2]}})
assert_type(root, Unified[dict[str, dict[str, list[int]]]])
item = root["rows"]["scores"][0]
assert_type(item, Unified[int])
item.set(3)
assert_type(signal(2) * 3, Signal[int])
assert_type(3 * signal(2), Signal[int])
assert_type(signal(2.0) * 3.0, Signal[float])
assert_type(3.0 * signal(2.0), Signal[float])
assert_type(derived(lambda: signal(2)() * 1.5), Signal[float])
@dataclass
class Person:
    name: str
person = signal(Person("Ada"))
name = person.project(lambda p: p.name, lambda p, name: replace(p, name=name))
assert_type(name, Unified[str])
name.set("Grace")
"""


@pytest.mark.parametrize("checker", ["mypy", "pyright"])
@pytest.mark.parametrize(
    ("source", "valid"),
    [
        (UNIFIED_POSITIVE, True),
        ('from tests.prototypes.unified import signal\nsignal([1])[0].set("bad")\n', False),
        ('from tests.prototypes.unified import signal\nsignal({"a": 1})[2]\n', False),
        ('from tests.prototypes.unified import signal\nsignal([1])["a"]\n', False),
        ('from tests.prototypes.unified import signal\nsignal(1) * "bad"\n', False),
    ],
)
def test_unified_authoring_types(tmp_path: Path, checker: str, source: str, valid: bool) -> None:
    source = source.replace(
        "from tests.prototypes.unified import Unified, signal", "from pysx import Signal, signal"
    )
    source = source.replace(
        "from tests.prototypes.unified import signal", "from pysx import signal"
    )
    source = source.replace("Unified[", "Signal[")
    source = source.replace("from pysx import Signal, derived", "from pysx import derived")
    assert "tests.prototypes" not in source, (
        "prototype import survived the rewrite; this gate would type-check the "
        "prototype instead of the shipped package"
    )
    fixture = tmp_path / "unified_contract.py"
    fixture.write_text(source)
    command = [sys.executable, "-m", checker]

    if checker == "mypy":
        command += ["--strict", "--show-error-codes"]

    result = subprocess.run(
        [*command, str(fixture)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    output = result.stdout + result.stderr
    assert result.returncode == (0 if valid else 1), output

    if not valid:
        assert reports(output, str(fixture)), output
        assert "reportMissingImports" not in output, output
        assert "[import-not-found]" not in output, output


operator_positive = """from typing import assert_type
from tests.prototypes.operators import (
    Signal, all_of, any_of, not_, eq, ne, lt, le, gt, ge,
    concat, contains, length, inclusive_range, inclusive_enum_range,
)
n = Signal(1)
m = Signal(2)
f = Signal(1.5)
s = Signal("a")
b = Signal(True)
"""

for name in ("eq", "ne", "lt", "le", "gt", "ge"):
    for arguments in ("n, 2", "2, n", "n, m", 's, "b"', '"b", s'):
        operator_positive += f"assert_type({name}({arguments}), Signal[bool])\n"

for expression in (
    "n < 2",
    "n <= 2",
    "n > 2",
    "n >= 2",
    "2 < n",
    "2 <= n",
    "2 > n",
    "2 >= n",
    's < "b"',
    '"b" > s',
    "n < 2.5",
    "2 < f",
    "all_of(b, True)",
    "all_of(False, b)",
    "any_of(False, b)",
    "any_of(b, True)",
    "not_(b)",
):
    operator_positive += f"assert_type({expression}, Signal[bool])\n"
operator_positive += """assert_type(n == m, bool)
assert_type(2 == n, bool)
assert_type(n != m, bool)
assert_type(bool(b), bool)
assert_type(concat(s, n), Signal[str])
rows = Signal([1, 2])
assert_type(length(rows), Signal[int])
assert_type(len(rows.get()), int)
assert_type(1 in rows.get(), bool)
assert_type(contains(rows, n), Signal[bool])
assert_type(contains(Signal((1, 2)), n), Signal[bool])
assert_type(contains(Signal({1, 2}), n), Signal[bool])
assert_type(contains(Signal(frozenset({1, 2})), n), Signal[bool])
assert_type(contains((1, 2), n), Signal[bool])
assert_type(contains({1, 2}, n), Signal[bool])
assert_type(contains(frozenset({1, 2}), n), Signal[bool])
assert_type(contains(s, "a"), Signal[bool])
assert_type(contains("abc", s), Signal[bool])
assert_type(contains(Signal(inclusive_range(1, 3)), n), Signal[bool])
assert_type(contains(inclusive_range(1, 3), n), Signal[bool])
assert_type(inclusive_range("a", "c"), tuple[str, ...])
assert_type(contains(Signal(inclusive_range("a", "c")), "b"), Signal[bool])
from enum import Enum
class Ordinal(Enum):
    FIRST = 1
    LAST = 2
assert_type(inclusive_enum_range(Ordinal.FIRST, Ordinal.LAST), tuple[Ordinal, ...])
assert_type(contains(Signal(inclusive_enum_range(Ordinal.FIRST, Ordinal.LAST)),
                     Ordinal.FIRST), Signal[bool])
"""


@pytest.mark.parametrize("checker", ["mypy", "pyright"])
@pytest.mark.parametrize(
    ("source", "mypy_code", "pyright_code"),
    [
        pytest.param(operator_positive, None, None, id="operator_inference"),
        pytest.param(
            'from tests.prototypes.operators import Signal, eq\neq(Signal(1), "bad")\n',
            "[misc]",
            "reportCallIssue",
            id="equality_mismatch",
        ),
        pytest.param(
            'from tests.prototypes.operators import Signal\nSignal(1) < "bad"\n',
            "[operator]",
            "reportOperatorIssue",
            id="order_mismatch",
        ),
        pytest.param(
            "from tests.prototypes.operators import Signal, contains\n"
            'contains(Signal([1, 2]), "bad")\n',
            "[misc]",
            "reportCallIssue",
            id="membership_mismatch",
        ),
        pytest.param(
            "from tests.prototypes.operators import Signal, all_of\nall_of(Signal(1))\n",
            "[arg-type]",
            "reportArgumentType",
            id="boolean_mismatch",
        ),
        pytest.param(
            "from typing import assert_type\n"
            "from tests.prototypes.operators import Signal\n"
            "assert_type(2 == Signal(1), Signal[bool])\n",
            "[assert-type]",
            "reportAssertTypeFailure",
            id="equality_is_identity",
        ),
        pytest.param(
            "from tests.prototypes.operators import Signal\nlen(Signal([1]))\n",
            "[arg-type]",
            "reportArgumentType",
            id="len_not_reactive",
        ),
        pytest.param(
            "from tests.prototypes.operators import Signal\n1 in Signal([1])\n",
            "[operator]",
            "reportOperatorIssue",
            id="in_not_reactive",
        ),
    ],
)
def test_python_operator_operators_reactive_typing_contracts(
    tmp_path: Path,
    checker: str,
    source: str,
    mypy_code: str | None,
    pyright_code: str | None,
) -> None:
    source = source.replace("from tests.prototypes.operators import", "from pysx import")
    fixture = tmp_path / "operators_contract.py"
    fixture.write_text(source)
    command = [sys.executable, "-m", checker]

    if checker == "mypy":
        command += ["--strict", "--show-error-codes"]
    command.append(str(fixture))
    result = subprocess.run(
        command,
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    output = result.stdout + result.stderr
    expected_code = mypy_code if checker == "mypy" else pyright_code

    if expected_code is None:
        assert result.returncode == 0, output
    else:
        assert result.returncode == 1, output
        assert expected_code in output, output
        assert reports(output, str(fixture)), output
        assert " - error:" in output if checker == "pyright" else ": error:" in output
        # Pyright may emit both overload and argument diagnostics for one bad call.
        # Every negative must be rejected for its own contract, never an import failure.
        assert "reportMissingImports" not in output, output
        assert "[import-not-found]" not in output, output


@pytest.mark.parametrize("checker", ["mypy", "pyright"])
@pytest.mark.parametrize("valid", [True, False])
def test_browser_storage_types(tmp_path: Path, checker: str, valid: bool) -> None:
    source = ROOT / "tests/typing" / f"browser_storage_{'valid' if valid else 'invalid'}.txt"
    fixture = tmp_path / "browser_storage.py"
    fixture.write_text(source.read_text())
    args = [sys.executable, "-m", checker]

    if checker == "mypy":
        args.append("--strict")
    result = subprocess.run(
        [*args, str(fixture)], cwd=ROOT, capture_output=True, text=True, timeout=120, check=False
    )
    output = result.stdout + result.stderr
    assert result.returncode == (0 if valid else 1), output

    if not valid:
        assert reports(output, f"{fixture}:5:"), output
        assert reports(output, f"{fixture}:6:"), output
        assert ("[arg-type]" if checker == "mypy" else "reportArgumentType") in output, output
        assert "reportMissingImports" not in output, output
        assert "[import-not-found]" not in output, output


@pytest.mark.parametrize("checker", ["mypy", "pyright"])
@pytest.mark.parametrize("valid", [True, False])
def test_browser_behaviors_types(tmp_path: Path, checker: str, valid: bool) -> None:
    source = ROOT / "tests/typing" / f"browser_behaviors_{'valid' if valid else 'invalid'}.txt"
    fixture = tmp_path / "browser_behaviors.py"
    fixture.write_text(source.read_text())
    args = [sys.executable, "-m", checker]

    if checker == "mypy":
        args.append("--strict")
    result = subprocess.run(
        [*args, str(fixture)], cwd=ROOT, capture_output=True, text=True, timeout=120, check=False
    )
    output = result.stdout + result.stderr
    assert result.returncode == (0 if valid else 1), output

    if not valid:
        assert reports(output, f"{fixture}:3:"), output
        assert reports(output, f"{fixture}:4:"), output
        assert ("[arg-type]" if checker == "mypy" else "reportArgumentType") in output, output


INLINE_EVENT_PROJECT = (
    '[tool.mypy]\nstrict=true\npython_version="3.14"\n'
    '[tool.pyright]\ntypeCheckingMode="strict"\npythonVersion="3.14"\n'
)

INLINE_EVENT_VALID = """from pysx import Fragment, on_event, pysx, signal


def app() -> Fragment:
    count = signal(0)
    text = signal("a")
    return pysx(t'''
        div:
            button(onClick={(lambda _event: count.set(count() + 1))}): "unused"
            button(onClick={on_event(lambda event: text.set(event.target))}): "snapshot"
            input(onInput={(lambda event: text.set(event if isinstance(event, str) else ""))})
            input(bindValue={text} onInput={(lambda event: count.set(len(str(event))))})
            form(onSubmit={(lambda event: count.set(len(event["entries"])))}):
                input(onInvalid={(lambda event: text.set(event["value"]))})
            div(onMyThing={(lambda event: text.set(repr(event)))})
    ''')
"""

INLINE_EVENT_NAMED = """from pysx import BrowserEvent, Fragment, on_event, pysx, signal


def app() -> Fragment:
    text = signal("a")

    def typed(event: BrowserEvent) -> None:
        text.set(event.target)

    def legacy(_value: object) -> None:
        text.set("x")

    return pysx(t'''
        div:
            button(onClick={on_event(typed)}): "named"
            button(onClick={legacy}): "legacy"
    ''')
"""


def inline_event_fixture(root: Path, body: str) -> Path:
    (root / "pyproject.toml").write_text(INLINE_EVENT_PROJECT)
    path = root / "view.py"
    path.write_text(body)

    return path


@pytest.mark.parametrize("backend", ["mypy", "pyright"])
def test_inline_event_projection_accepts_supported_forms(tmp_path: Path, backend: str) -> None:
    inline_event_fixture(tmp_path, INLINE_EVENT_VALID)
    assert type_project(tmp_path, backend) == 0


@pytest.mark.parametrize("backend", ["mypy", "pyright"])
def test_inline_event_projection_keeps_named_handlers(tmp_path: Path, backend: str) -> None:
    inline_event_fixture(tmp_path, INLINE_EVENT_NAMED)
    assert type_project(tmp_path, backend) == 0


@pytest.mark.parametrize("backend", ["mypy", "pyright"])
@pytest.mark.parametrize(
    ("handler", "member"),
    [
        ("on_event(lambda event: text.set(event.nope))", "nope"),
        ("(lambda event: text.set(event.nope))", "nope"),
    ],
)
def test_inline_event_projection_rejects_invalid_members(
    tmp_path: Path, backend: str, handler: str, member: str
) -> None:
    body = (
        "from pysx import Fragment, on_event, pysx, signal\n\n\n"
        "def app() -> Fragment:\n"
        '    text = signal("a")\n'
        "    return pysx(t'''\n"
        "        div:\n"
        f'            button(onClick={{{handler}}}): "bad"\n'
        "    ''')\n"
    )
    inline_event_fixture(tmp_path, body)
    assert type_project(tmp_path, backend) == 1
    assert member in body


def test_inline_event_projection_unused_parameter_passes_ruff(tmp_path: Path) -> None:
    path = inline_event_fixture(tmp_path, INLINE_EVENT_VALID)
    assert "noqa" not in INLINE_EVENT_VALID
    assert lint_project(tmp_path) == 0
    assert path.read_text() == INLINE_EVENT_VALID


INLINE_EVENT_UNTYPED = """from pysx import Fragment, pysx, signal


def app() -> Fragment:
    count = signal(0)
    untyped = lambda value: value
    del untyped
    return pysx(t'''
        button(onClick={(lambda _event: count.set(0))}): "x"
    ''')
"""


def test_inline_event_projection_owns_the_unknown_rules(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The projection replaces what it silences, rather than only silencing it.

    An inline handler is an interpolation in the original file, so every "unknown"
    reported there is false. A lambda with no context anywhere is still genuinely
    unknown, and the projection has to keep saying so or the handoff loses a rule.
    """
    path = inline_event_fixture(tmp_path, INLINE_EVENT_UNTYPED)
    assert type_project(tmp_path, "pyright") == 1
    reported = [
        line
        for line in capsys.readouterr().out.splitlines()
        if str(path) in line and "unknown" in line.lower()
    ]
    assert reported, "a lambda with no context must stay reported"
    assert {int(line.split(":")[-3]) for line in reported} == {6}, reported
