"""Find scripts."""

from __future__ import annotations

import inspect
import sys
from dataclasses import dataclass
from importlib import import_module
from importlib.metadata import distribution
from typing import TYPE_CHECKING

from rich.console import Console
from rich.segment import Segments
from rich.syntax import Syntax

if TYPE_CHECKING:
    from typing import Any

_c = Console()


def _print_help():
    out = """
USAGE
    cli_tree --help                                   display this help and exit
    cli_tree list <package> [--long]                  list entrypoints
    cli_tree tree <package> <entrypoint> [--json]     print CLI tree


DESCRIPTION
    cli_tree gives us a preview of what certain commands do, by printing out the
    entry point type and code (list) or printing its interface (tree)

    tree only works if the entrypoint is driven by typer or click packages.

"""
    print(out)  # noqa: T201 print ok
    sys.exit(0)


# ruff: noqa: PLR2004 Function has lots of magic values.
def cli():
    """Process the user's CLI input."""
    if len(sys.argv) < 3:
        _print_help()
    match sys.argv[1]:
        case "list":
            short = True  # default, silence linter
            if len(sys.argv) == 4:
                short = False
            elif len(sys.argv) == 3:
                short = True
            else:
                _print_help()
            _dist = sys.argv[2]
            eps = get_entrypoints(_dist)
            for _e in eps.values():
                _e.print(short=short)

        case "tree":
            # patch typer/click
            # get entry points
            # call it?
            ...
        case _:
            _print_help()


class EntryPointError(RuntimeError):
    """An error if an entry point couldn't be loaded."""

    def __init__(self, ep, *args, **kwargs):
        """Construct EntryPointError."""
        msg = f"Entrypoint {ep.name} couldn't resolve {ep.value}"
        super().__init__(msg, *args, **kwargs)


# from chat cpt, no idea how rich segments work
# also, line counts aren't accurate
def _print_short(
    syntax: Syntax,
    top: int = 5,
    bottom: int = 5,
):
    lines = list(_c.render_lines(syntax, pad=False))

    total = len(lines)

    # Easy case: just print the syntax normally
    if total <= top + bottom:
        _c.print(syntax)
        return

    # Convert list[list[Segment]] → Segments object for printing
    def seg(lineslice):
        return Segments([seg for line in lineslice for seg in line])

    # TOP
    _c.print(seg(lines[:top]))

    # Separator — plain rich text, not styled code
    _c.print("[dim]   (… omitted …)[/dim]")

    # BOTTOM
    _c.print(seg(lines[-(bottom):]))


@dataclass
class EntryPoint:
    """Represent information about an entrypoint and pretty prints."""

    name: str
    value: str
    kind: type[Any]
    signature: str
    doc: str
    source: str

    def print(self, *, short=True):
        """Print info about an entrypoint."""
        type_str = f"{self.kind.__module__}.{self.kind.__qualname__}"
        _c.print(f"[b]{self.name}[/b] = {self.value} [i]({type_str})[/i]")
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
def get_entrypoints(dist):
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
        _source = inspect.getsource(_obj)

        entry_points[_name] = EntryPoint(
            name=_name,
            value=_value,
            kind=_type,
            signature=_sig,
            doc=_doc,
            source=_source,
        )

    return entry_points


_scrap = '''
def _iter_script_entrypoints(data):
    # PEP 621: [project.scripts]
    project = data.get("project") or {}

    scripts = project.get("scripts") or {}
    for name, target in scripts.items():
        yield name, target

    # PEP 621: [project.entry-points."console_scripts"]
    entry_points = project.get("entry-points") or {}
    console_scripts = entry_points.get("console_scripts") or {}
    for name, target in console_scripts.items():
        yield name, target

    # Poetry: [tool.poetry.scripts]
    tool = data.get("tool") or {}
    poetry = tool.get("poetry") or {}
    poetry_scripts = poetry.get("scripts") or {}
    for name, target in poetry_scripts.items():
        yield name, target


def _load_entrypoint_target(value: str):
    """
    Given an entry point target string like 'pkg.mod:obj[extra1,extra2]',
    import and return the referenced Python object.
    """
    # Strip extras: 'pkg.mod:obj[foo,bar]' -> 'pkg.mod:obj'
    target = value.split("[", 1)[0].strip()

    module_name, _, obj_path = target.partition(":")
    if not module_name:
        raise ValueError(f"Malformed entry point: {value!r}")

    module = import_module(module_name)

    if obj_path:
        obj = module
        for part in obj_path.split("."):
            obj = getattr(obj, part)
        return obj

    # If there was no ":obj", try common attribute names
    for candidate in ("app", "cli", "typer_app"):
        if hasattr(module, candidate):
            return getattr(module, candidate)

    raise AttributeError(f"Can't resolve object for entry point {value!r}")
'''
