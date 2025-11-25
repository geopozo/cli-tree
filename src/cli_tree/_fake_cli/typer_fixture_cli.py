"""Demonstration Typer CLI showcasing the full feature surface."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path  # noqa: TC003 typer needs it
from typing import Annotated, cast

import typer

app = typer.Typer(
    add_completion=True,
    rich_markup_mode="markdown",
    no_args_is_help=True,
    context_settings={"help_option_names": ["-h", "--help"]},
)

state_app = typer.Typer(help="Commands that inspect and mutate app state")
users_app = typer.Typer(help="User management operations")

app.add_typer(state_app, name="state")
app.add_typer(users_app, name="user")


def _validate_datetime(value: str):
    try:
        return datetime.fromisoformat(value)
    except ValueError as exc:  # pragma: no cover - defensive
        raise typer.BadParameter("Use ISO 8601 timestamps") from exc


@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
    config: Annotated[
        Path | None,
        typer.Option(
            "--config",
            exists=True,
            dir_okay=False,
            writable=False,
            envvar="CLI_TREE_TYPER_CONFIG",
        ),
    ] = None,
    *,
    version: Annotated[
        bool,
        typer.Option("--version", "-V", is_eager=True, help="Print version and exit"),
    ] = False,
):
    """Parent callback attaches configuration and handles eager flags."""
    ctx.ensure_object(dict)
    ctx.obj["config"] = config
    if version:
        typer.echo("cli-tree typer fixture")
        raise typer.Exit


@app.command()
def serve(  # noqa: PLR0913 too many args
    host: Annotated[str, typer.Option("--host", "-H", show_default=True)] = "127.0.0.1",
    port: Annotated[int, typer.Option("--port", "-p", min=1024, max=65535)] = 8000,
    workers: Annotated[
        int,
        typer.Option(min=1, max=8, help="Number of worker processes"),
    ] = 1,
    log_level: Annotated[
        str,
        typer.Option(
            "--log-level",
            case_sensitive=False,
            help="Logging level",
            show_choices=True,
        ),
    ] = "info",
    *,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Skip execution", is_flag=True),
    ] = False,
    reload: Annotated[bool, typer.Option("--reload/--no-reload")] = False,
):
    """Run the pretend service with several toggles."""
    typer.echo(
        f"Serving {host}:{port} level={log_level} reload={reload} "
        f"workers={workers} dry_run={dry_run}",
    )


@users_app.callback()
def user_callback(ctx: typer.Context):
    """Ensure state shared with parent callbacks."""
    ctx.ensure_object(dict)


_tag_option = typer.Option(
    [],
    "--tag",
    "-t",
    help="Attach zero or more tags",
    rich_help_panel="Role management",
)


@users_app.command("create")
def create_user(  # noqa: PLR0913 too many arguments
    username: Annotated[
        str,
        typer.Argument(help="Unique username"),
    ],
    email: Annotated[
        str,
        typer.Option("--email", prompt=True, help="Notification email"),
    ],
    role: Annotated[
        str,
        typer.Option(
            "--role",
            case_sensitive=False,
            help="Role to assign",
            show_choices=True,
            rich_help_panel="Role management",
        ),
    ] = "viewer",
    expires: Annotated[
        datetime | None,
        typer.Option(
            "--expires",
            callback=_validate_datetime,
            help="ISO 8601 timestamp",
        ),
    ] = None,
    tags: list[str] = _tag_option,
    *,
    notify: Annotated[bool, typer.Option("--notify/--no-notify")] = True,
):
    """Create a fake user with validated options."""
    typer.echo(
        f"create:{username}:{email}:{role}:notify={notify}:expires={expires}:tags={tags}",
    )


@users_app.command("delete")
def delete_user(
    identifier: Annotated[str, typer.Argument(help="Username or id")],
    *,
    purge: Annotated[
        bool,
        typer.Option("--purge", help="Remove home directory", is_flag=True),
    ] = False,
    confirm: Annotated[
        bool,
        typer.Option("--confirm", prompt="Type yes to continue"),
    ] = False,
):
    """Delete a user with optional purge step."""
    typer.echo(f"delete:{identifier}:purge={purge}:confirm={confirm}")


_listuple = cast("list[str]", ())
# typer needs to use list type, can't use tuple type
# default needs to be immutable


@state_app.command("show")
def show_state(
    ctx: typer.Context,
    *,
    keys: Annotated[
        list[str],
        typer.Argument(
            help="Keys to display",
        ),
    ] = _listuple,
    dump: Annotated[
        bool,
        typer.Option("--json", help="Return JSON instead of text"),
    ] = False,
):
    """Inspect the Typer context object."""
    payload = ctx.obj.copy()
    if keys:
        payload = {key: payload.get(key) for key in keys}
    typer.echo(payload if dump else f"state:{payload}")


@state_app.command("set")
def set_state(
    ctx: typer.Context,
    key: Annotated[str, typer.Argument()],
    value: Annotated[str, typer.Argument()],
    *,
    append: Annotated[bool, typer.Option("--append/--replace")] = False,
):
    """Mutate context state, optionally appending to a list."""
    if append:
        ctx.obj.setdefault(key, [])
        ctx.obj[key].append(value)
    else:
        ctx.obj[key] = value
    typer.echo(ctx.obj)


@app.command()
def files(
    paths: Annotated[
        list[Path],
        typer.Argument(
            exists=True,
            file_okay=True,
            dir_okay=True,
            readable=True,
            allow_dash=True,
        ),
    ],
    color: Annotated[
        str,
        typer.Option("--color", case_sensitive=False, show_choices=True),
    ] = "auto",
    *,
    summary: Annotated[
        bool,
        typer.Option("--summary", help="Only show summary", is_flag=True),
    ] = False,
):
    """Operate on a list of files or directories."""
    typer.echo(f"files:{paths}:color={color}:summary={summary}")


def main_entry() -> None:
    """Console script entry point."""
    app()


if __name__ == "__main__":  # pragma: no cover - convenience entry point
    main_entry()
