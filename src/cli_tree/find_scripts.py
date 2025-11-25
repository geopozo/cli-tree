"""Find scripts."""

from __future__ import annotations

import inspect
import sys
from dataclasses import dataclass
from functools import partial
from importlib.metadata import distribution
from importlib.util import find_spec
from typing import TYPE_CHECKING

from rich.console import Console
from rich.segment import Segments
from rich.syntax import Syntax
from rich.traceback import Traceback

from cli_tree import AppTree

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any

_c = Console()


def _print_help():
    out = """
USAGE
    cli_tree --help                                   display this help and exit
    cli_tree list <package> [-l|--long]               list entrypoints
    cli_tree tree <package> <entrypoint> [-j|--json]  print CLI tree


DESCRIPTION
    cli_tree gives us a preview of what certain commands do, by printing out the
    entry point type and code (list) or printing its interface (tree)

    tree only works if the entrypoint is driven by typer or click packages.

"""
    print(out)  # noqa: T201 print ok
    sys.exit(0)


# ruff: noqa: PLR2004 Function has lots of magic values.
# we don't use typer or click for CLI because we modify those imports
def cli():
    """Process the user's CLI input."""
    if (nargs := len(sys.argv)) < 3:
        _print_help()

    _dist = sys.argv[2]

    match sys.argv[1]:
        case "list":
            short = True
            if len(sys.argv) == 4 and sys.argv[3] in ("-l", "--long"):
                short = False
            elif len(sys.argv) != 3:
                _print_help()
            eps = get_entrypoints(_dist)
            for _e in eps.values():
                _e.print(short=short)

        case "tree":
            json = False
            if nargs == 5 and sys.argv[4] in ("-j", "--json"):
                json = True
            elif nargs != 4:
                _print_help()
            _patch(json)
            ep = get_entrypoints(_dist).get(sys.argv[3], None)
            if not ep:
                raise KeyError(
                    f"Could not find {ep} in entrypoints. Check `cli_tree list`.",
                )
            ep.obj()
        case _:
            _print_help()


def _fake_run(json, fn):
    import typer  # noqa: PLC0415 not at top, not formatted

    _cli = typer.Typer()
    _cli.command()(fn)
    tree = AppTree.from_app_or_command(_cli)
    if json:
        _c.print(tree.to_json())
    else:
        _c.print(tree.to_ascii())


def _fake_cmd_or_app(json, obj, *_args, **_kwargs):
    tree = AppTree.from_app_or_command(obj)
    if json:
        _c.print(tree.to_json())
    else:
        _c.print(tree.to_ascii())


def _patch(json):  # logic could be pulled into submod and used again in __init__
    _with_click = False
    if _with_typer := bool(find_spec("typer")):
        import typer  # noqa: PLC0415, import errors: top

        typer.run = partial(_fake_run, json)
        typer.Typer.__call__ = partial(  # type: ignore[reportAttributeAccessIssue]
            _fake_cmd_or_app,
            json,
        )

    if _with_click or (_with_click := bool(find_spec("click"))):
        import click  # noqa: PLC0415 import errors: top

        click.core.BaseCommand.__call__ = (  # type: ignore[reportAttributeAccessIssue]
            partial(_fake_cmd_or_app, json)
        )


class EntryPointError(RuntimeError):  # should be top
    """An error if an entry point couldn't be loaded."""

    def __init__(self, ep, *args, **kwargs):
        """Construct EntryPointError."""
        msg = f"Entrypoint {ep.name} couldn't resolve {ep.value}"
        super().__init__(msg, *args, **kwargs)


@dataclass
class EntryPoint:  # should be top
    """Represent information about an entrypoint and pretty prints."""

    name: str
    value: str
    kind: type[Any]
    obj: Callable[..., Any]
    signature: str
    doc: str
    source: str | TypeError

    def print(self, *, short=True):
        """Print info about an entrypoint."""
        type_str = f"{self.kind.__module__}.{self.kind.__qualname__}"
        _c.print()
        _c.print(f"[u b]{self.name}[/u b] = {self.value} [i]({type_str})[/i]")
        if isinstance(self.source, Exception):
            tb = Traceback.from_exception(
                type(self.source),
                self.source,
                self.source.__traceback__,
            )
            tb.max_frames = 2  # arg didn't work
            _c.print(tb)
            _c.print()
            return
        syntax = Syntax(
            self.source.strip(),
            "python",
            line_numbers=True,
            theme="monokai",
            word_wrap=True,
        )
        if short:
            _print_short(syntax)
        else:
            _c.print(syntax)


# this will at some point (distribution()? load()?) import the module
def get_entrypoints(dist):  # clasmethod to above + simpler list
    """List and process a packages entrypoints."""
    _d = distribution(dist)
    entry_points = {}

    for ep in _d.entry_points:
        if ep.group not in ("console_scripts", "gui_scripts"):
            continue
        _name = ep.name
        _value = ep.value
        try:
            _obj = ep.load()  # will *always* be called like a fn in these groups
        except Exception as e:
            raise EntryPointError(ep) from e
        _type = type(_obj)
        _sig = str(inspect.signature(_obj))
        _doc = _obj.__doc__
        try:
            _source = inspect.getsource(_obj)
        except TypeError as e:
            if hasattr(_obj, "callback"):
                _source = inspect.getsource(_obj.callback)
            else:
                _source = e

        entry_points[_name] = EntryPoint(
            name=_name,
            value=_value,
            kind=_type,
            obj=_obj,
            signature=_sig,
            doc=_doc,
            source=_source,
        )

    return entry_points


# from chat cpt, no idea how rich segments work
# also, line counts aren't accurate
def _print_short(  # utils file or something
    syntax: Syntax,
    top: int = 6,
    bottom: int = 6,
):
    lines = list(_c.render_lines(syntax, pad=False))
    total = len(lines)
    omitted = len(lines) - top - bottom

    if total <= top + bottom:
        _c.print(syntax)
    else:

        def seg(lineslice):
            return [Segments(list(line)) for line in lineslice]

        for s in seg(lines[:top]):
            _c.print(s)
        _c.print(f"[dim on #272822](… omitted {omitted} …)[/]")
        for s in seg(lines[-bottom:]):
            _c.print(s)
    _c.print()
