"""API for using and integrating cli-tree."""

import click
import typer
from rich.console import Console

from .typer_tree import AppTree

_console = Console()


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
        return
    tree = AppTree.from_app_or_command(ctx.command)
    if val == "ascii":
        ...  # _console.print(tree.to_ascii)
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
