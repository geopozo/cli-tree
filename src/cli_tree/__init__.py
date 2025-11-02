"""API for using and integrating cli-tree."""

from importlib.util import find_spec
from typing import TYPE_CHECKING

from rich.console import Console

if TYPE_CHECKING:
    import click
    import typer

_with_click = False
if _with_typer := bool(find_spec("typer")):
    import typer

    _with_click = True  # typer implies click

if _with_click or (_with_click := bool(find_spec("click"))):
    import click

    from .click_tree import AppTree


__all__ = [
    "AppTree",
    "eager_printer_callback",
    "help_tree_option",
]

# ruff: noqa: PYI056 Not all typers support __all__.remove()
if not _with_typer:
    __all__.remove("help_tree_option")
    __all__.remove("eager_printer_callback")
    if not _with_click:
        __all__.remove("AppTree")

_console = Console()

if _with_typer:

    def eager_printer_callback(
        ctx: click.Context,
        _param: click.Option,
        val: str | None,
    ):
        """
        The actual typer callback to build the command tree.

        It is assigned as a callback of an option of the parent callback of the main
        typer app.

        See `def app_callback(...)` to see how it is used.
        """  # noqa: D401
        if (
            not (_n := _param.name)
            or ctx.get_parameter_source(_n) == click.core.ParameterSource.DEFAULT
        ):
            return  # flag wasn't wasn't set

        tree = AppTree.from_app_or_command(  # type: ignore[reportPossibleUnboundVariable]
            ctx.command,
        )
        if val == "ascii":
            _console.print(tree.to_ascii())
        elif val == "json":
            _console.print(tree.to_json())
        ctx.exit()

    help_tree_option = typer.Option(
        "ascii",
        "--help-tree",
        is_eager=True,
        callback=eager_printer_callback,
        help="Output a tree of all possible arguments",
        case_sensitive=False,
        show_choices=True,
        show_default=False,
        click_type=click.Choice(["json", "ascii"], case_sensitive=False),
    )


def __getattr__(name):
    if name in ("help_tree_option", "eager_printer_callback"):
        raise ImportError(f"`{name}` requires the `typer` module to be installed")
    if name == "AppTree":
        raise ImportError(f"`{name}` requires the `click` module to be installed")
