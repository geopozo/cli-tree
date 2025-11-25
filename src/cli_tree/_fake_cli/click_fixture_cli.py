"""Demonstration Click CLI used for exercising cli-tree features."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import click


class CSVList(click.ParamType):
    """Simple comma separated list type that returns a tuple of strings."""

    name = "csv"

    def convert(
        self,
        value: Any,
        param: click.Parameter | None,  # noqa: ARG002 hook
        ctx: click.Context | None,  # noqa: ARG002 hook
    ):
        if value in (None, ""):
            return ()
        if isinstance(value, (list, tuple)):
            return tuple(value)
        return tuple(str(value).split(","))


@click.group()
@click.option(
    "--config",
    type=click.Path(path_type=Path, exists=True, dir_okay=False),
    envvar="CLI_TREE_CLICK_CONFIG",
    help="Path to a global config file.",
)
@click.option("-v", "--verbose", count=True, help="Increase verbosity")
@click.option("-q", "--quiet", is_flag=True, help="Suppress all output")
@click.version_option(package_name="cli-tree")
@click.pass_context
def cli(ctx: click.Context, config: Path | None, verbose: int, *, quiet: bool):
    """Do nothing. Root of fake commands to showcase the click integration."""
    ctx.ensure_object(dict)
    ctx.obj["config"] = config
    ctx.obj["verbosity"] = 0 if quiet else verbose


# Originally used as a result callback when cli was chain=True
# @cli.result_callback()
# def process_results(results: list[str]):
#     """Chain runner that prints out all accumulated results."""
#     for result in results:
#         click.echo(result)  # noqa: ERA001


@cli.command("hello")
@click.argument("name", default="world")
@click.option("--count", type=click.IntRange(1, 5), default=1, show_default=True)
@click.option("--excited/--calm", default=False)
def greet(name: str, count: int, *, excited: bool):
    """Repeatedly greet a user."""
    punctuation = "!!!" if excited else "."
    return "\n".join(f"Hello {name}{punctuation}" for _ in range(count))


@cli.command()
@click.option("--format", type=click.Choice(["json", "yaml", "toml"]), default="json")
@click.option(
    "--destination",
    type=click.File("w"),
    default="-",
    help="Where to write output",
)
@click.argument("path", type=click.Path(path_type=Path))
@click.pass_context
def export(
    ctx: click.Context,
    format: str,  # noqa: A002 shadowing python
    destination,
    path: Path,
):
    """Pretend to export data to various formats."""
    verbosity = ctx.obj.get("verbosity", 0)
    click.echo(f"Exporting {path} as {format}", file=destination)
    return f"exported:{format}:verbosity={verbosity}"


@cli.command()
@click.option(
    "--tag",
    "tags",
    multiple=True,
    help="Attach arbitrary tags to the dataset.",
)
@click.option(
    "--parameters",
    type=CSVList(),
    help="Comma separated key=value pairs passed downstream.",
)
@click.argument("dataset", nargs=-1)
def run(dataset: tuple[str, ...], tags: tuple[str, ...], parameters: tuple[str, ...]):
    """Execute a dataset pipeline with tagging and arbitrary params."""
    tag_block = ", ".join(tags) or "<no tags>"
    params = ", ".join(parameters) or "<no parameters>"
    payload = ", ".join(dataset) or "<no dataset>"
    return f"run:{payload}:tags={tag_block}:params={params}"


@cli.group(chain=True, help="User management operations")
@click.pass_context
def user(ctx: click.Context):
    """Nested group with chain=True to allow chaining user operations."""
    ctx.ensure_object(dict)


@user.result_callback()
def process_user_results(results: list[str]):
    """Chain runner that prints out all accumulated user operation results."""
    for result in results:
        click.echo(result)


@user.command("add")
@click.argument("username")
@click.option("--role", default="reader", show_default=True)
@click.option("--notify/--no-notify", default=True)
@click.option("--quota", type=float, default=1.0, show_default=True)
@click.pass_context
def add_user(
    ctx: click.Context,
    username: str,
    role: str,
    quota: float,
    *,
    notify: bool,
):
    """Create a user with several toggle options."""
    verbosity = ctx.obj.get("verbosity", 0)
    status = "notify" if notify else "silent"
    return f"user:add:{username}:{role}:{status}:{quota}:verbosity={verbosity}"


@user.command("delete")
@click.argument("username")
@click.option("--force", is_flag=True, help="Force deletion without prompt")
def delete_user(username: str, *, force: bool):
    """Delete a user, optionally forcing removal."""
    if not force:
        click.confirm(f"Delete user {username}?", abort=True)
    return f"user:delete:{username}:forced={force}"


@cli.command()
@click.argument("pattern", required=False)
@click.option("--page", type=int, default=1)
@click.option("--page-size", type=click.IntRange(5, 100), default=25)
def search(pattern: str | None, page: int, page_size: int):
    """Search command using optional arguments and ranges."""
    return f"search:{pattern or '*'}:page={page}:{page_size}"


if __name__ == "__main__":  # pragma: no cover - convenience entry point
    cli()
