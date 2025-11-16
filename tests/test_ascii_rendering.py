import enum

import click

from cli_tree.click_tree import AppTree


@click.group(name="demo", help="Full root help text")
@click.option("-v", "--verbose", is_flag=True, help="Enable verbose mode")
def demo(verbose: bool) -> None:  # pragma: no cover - invoked indirectly
    """Root CLI with a verbose flag."""


@demo.command(name="greet", short_help="Say hi", help="Greets a person verbosely")
@click.argument("person")
@click.argument("nickname", required=False)
@click.argument("coords", nargs=2)
@click.option("--count", type=int, default=1, show_default=True, help="Repeat count")
def greet(person: str, nickname: str | None, coords: tuple[str, str], count: int) -> None:  # pragma: no cover - invoked indirectly
    """Dummy command for exercising the tree renderer."""


@demo.command(name="status", help="Report status")
@click.option("--json", is_flag=True, help="Emit JSON")
def status(json: bool) -> None:  # pragma: no cover - invoked indirectly
    """Secondary command."""


def test_ascii_tree_includes_help_and_argument_markers():
    tree = AppTree.from_app_or_command(demo)

    ascii_tree = tree.to_ascii()
    assert "[bold]demo[/bold] — Full root help text" in ascii_tree
    assert "greet — Say hi · Greets a person verbosely" in ascii_tree
    # Required argument gets curly braces
    assert "{PERSON:text}" in ascii_tree
    # Optional positional argument gets square brackets and is marked optional
    assert "[NICKNAME:text] [optional" in ascii_tree
    # Multi-value positional argument shows || separators
    assert "{COORDS:text || COORDS:text}" in ascii_tree
    # Options still include default/metadata payloads
    assert "--count" in ascii_tree and "default=1" in ascii_tree


def test_ascii_tree_includes_other_commands():
    tree = AppTree.from_app_or_command(demo)

    ascii_tree = tree.to_ascii().splitlines()
    # Ensure the status command is present with its help text
    assert any("status — Report status" in line for line in ascii_tree)
    # Ensure options display their help text on a single line
    assert any("--json" in line and "Emit JSON" in line for line in ascii_tree)


def test_ascii_tree_hides_typer_default_sentinel_values():
    # Typer uses an Enum subclass literally named "Sentinel" for its default marker.
    typer_sentinel = enum.Enum("Sentinel", {"DEFAULT": object()})

    @click.command(name="typerish")
    @click.option("--maybe", default=typer_sentinel.DEFAULT, help="Optional flag")
    def typerish(maybe: object) -> None:  # pragma: no cover - invoked indirectly
        """Command used purely for testing sentinel suppression."""

    tree = AppTree.from_app_or_command(typerish)

    option_line = next(line for line in tree.to_ascii().splitlines() if "--maybe" in line)
    # Without filtering, the sentinel's repr would show up as DEFAULT or similar.
    assert "default" not in option_line
    assert "Sentinel" not in option_line
