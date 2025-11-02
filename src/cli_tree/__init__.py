"""Defines types and functions for extracting a command tree."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import TYPE_CHECKING, cast

import click
import typer
from rich.console import Console

if TYPE_CHECKING:
    from typing import Any

console = Console()


def _get_type_name(opt_type: Any) -> str:
    name = getattr(opt_type, "name", None)
    if isinstance(name, str) and name:
        return name
    return type(opt_type).__name__


def _coalesce_envvar(envvar: Any) -> str | None:
    if envvar is None:
        return None
    if isinstance(envvar, (list, tuple)):
        return ",".join(str(x) for x in envvar)
    return str(envvar)


@dataclass
class OptionNode:
    """A CLI option/flag (e.g., '-v' / '--verbose')."""

    kind: str = field(init=False, default="option")
    name: str = field(metadata={"doc": "Internal parameter name (snake_case)."})
    flags: list[str] = field(
        default_factory=list,
        metadata={"doc": "All option strings, e.g. ['-v', '--verbose']."},
    )
    help: str | None = None
    type: str = field(
        default="string",
        metadata={"doc": "Click type name, e.g. 'int', 'string', 'choice'."},
    )
    choices: list[str] | None = None
    default: Any = None
    required: bool = False
    multiple: bool = False
    is_flag: bool = False
    nargs: int = 1
    envvar: str | None = None
    metavar: str | None = None

    @classmethod
    def from_option(cls, opt: click.Option) -> OptionNode:
        """Create an `OptionNode` from a `click.Option`."""
        flags = list(getattr(opt, "opts", []) or [])
        secondary = list(getattr(opt, "secondary_opts", []) or [])
        flags.extend(secondary)

        choices = None
        if hasattr(opt.type, "choices"):
            choices = list(opt.type.choices)  # type: ignore[attr-defined]

        return OptionNode(
            name=cast("str", opt.name),
            flags=flags,
            type=_get_type_name(opt.type),
            required=bool(getattr(opt, "required", False)),
            multiple=bool(getattr(opt, "multiple", False)),
            is_flag=bool(getattr(opt, "is_flag", False)),
            nargs=int(getattr(opt, "nargs", 1) or 1),
            default=getattr(opt, "default", None),
            help=getattr(opt, "help", None),
            envvar=_coalesce_envvar(getattr(opt, "envvar", None)),
            metavar=getattr(opt, "metavar", None),
            choices=choices,
        )


@dataclass
class ArgumentNode:
    """A CLI argument (positional)."""

    kind: str = field(init=False, default="argument")
    name: str = field(metadata={"doc": "Argument name."})
    type: str = field(default="string")
    default: Any = None
    required: bool = True
    nargs: int = 1
    metavar: str | None = None

    @classmethod
    def from_argument(cls, arg: click.Argument) -> ArgumentNode:
        """Create an `ArgumentNode` from a `click.Argument`."""
        return ArgumentNode(
            name=cast("str", arg.name),
            type=_get_type_name(arg.type),
            required=bool(getattr(arg, "required", True)),
            nargs=int(getattr(arg, "nargs", 1) or 1),
            default=getattr(arg, "default", None),
            metavar=getattr(arg, "metavar", None),
        )


@dataclass
class CommandNode:
    """A CLI command/group node."""

    kind: str = field(init=False, default="command")
    name: str = field(metadata={"doc": "Command name."})
    help: str | None = None
    short_help: str | None = None
    chainable: bool = False
    hidden: bool = False
    options: list[OptionNode] = field(default_factory=list)
    arguments: list[ArgumentNode] = field(default_factory=list)
    subcommands: list[CommandNode] = field(default_factory=list)

    @classmethod
    def from_command(
        cls,
        cmd: click.Command,
        parent_ctx: click.Context | None = None,
    ) -> CommandNode:
        """Create an `CommandNode` from a `click.Command`."""
        ctx = click.Context(cmd, info_name=cmd.name, parent=parent_ctx)

        options: list[OptionNode] = []
        arguments: list[ArgumentNode] = []
        for p in getattr(cmd, "params", []) or []:
            if isinstance(p, click.Option):
                options.append(OptionNode.from_option(p))
            elif isinstance(p, click.Argument):
                arguments.append(ArgumentNode.from_argument(p))

        subs: list[CommandNode] = []

        if isinstance(cmd, click.Group):
            try:
                names = cmd.list_commands(ctx) or []
            except TypeError:
                # Some custom MultiCommands may not require ctx
                names = cmd.list_commands(None) or []  # type: ignore[reportArgumentType]
            for name in names:
                sub = cmd.get_command(ctx, name)  # may return None for dynamic commands
                if sub is None:
                    continue
                subs.append(cls.from_command(sub, parent_ctx=ctx))

        return CommandNode(
            name=cmd.name or "root",
            chainable=getattr(cmd, "chain", False),
            help=getattr(cmd, "help", None),
            short_help=getattr(cmd, "short_help", None),
            hidden=bool(getattr(cmd, "hidden", False)),
            options=options,
            arguments=arguments,
            subcommands=subs,
        )


@dataclass
class AppTree:
    """Root tree object representing a Typer (Click) app."""

    name: str
    root: CommandNode

    def to_json(self, *, indent: int = 2) -> str:
        """Convert object to json."""

        def _default(o: Any):
            # Fallback for non-JSON-serializable defaults
            if hasattr(o, "__str__"):
                return str(o)
            return repr(o)

        return json.dumps(asdict(self), default=_default, indent=indent)

    @classmethod
    def from_app_or_command(
        cls,
        app: click.Command | typer.Typer,
        name: str | None = None,
    ) -> AppTree:
        """
        Build a typed tree from a Typer() instance or a click command/group.

        Parameters
        ----------
        app : typer.Typer | click.Command
            A Typer application object (preferred) or a click command/group.
        name : str | None
            Override the name of the command in the tree (useful if first
            command and coming from a "project.scripts" entrypoint). Default
            `None`.

        Returns
        -------
        AppTree
            The full typed tree.

        """
        if isinstance(app, click.Command):
            click_cmd = app
        elif hasattr(app, "to_click_command"):  # Typer >= 0.9
            click_cmd = app.to_click_command()  # type: ignore[attr-defined]
        else:  # maybe older Typer?
            try:
                # Fallback: older Typer
                from typer.main import get_command  # noqa: PLC0415

                click_cmd = get_command(app)
                ### type: ignore[arg-type]
            except Exception as e:  # pragma: no cover
                raise TypeError(
                    "Expected a click.Command/Group or a Typer app. "
                    "Could not convert the given object.",
                ) from e

        root = CommandNode.from_command(click_cmd)
        app_name = name or click_cmd.name or "app"
        return AppTree(name=app_name, root=root)


# =======================
# ASCII rendering helpers
# =======================


def _fmt_option(o: OptionNode) -> str:
    flag_str = ", ".join(o.flags) if o.flags else f"--{o.name.replace('_', '-')}"
    type_str = "" if o.is_flag else f" <{o.type}>"
    extras: list[str] = []
    if o.multiple:
        extras.append("multiple")
    if o.required:
        extras.append("required")
    if o.choices:
        extras.append("choices=" + "|".join(map(str, o.choices)))
    if o.nargs not in (None, 1):
        extras.append(f"nargs={o.nargs}")
    if o.envvar:
        extras.append(f"env={o.envvar}")
    if o.default not in (None, (), []):
        try:
            extras.append(f"default={json.dumps(o.default)}")
        except TypeError:
            extras.append(f"default={o.default!r}")
    meta = f" [{' ,'.join(extras)}]" if extras else ""
    help_part = f" — {o.help}" if o.help else ""
    return f"{flag_str}{type_str}{meta}{help_part}"


def _fmt_argument(a: ArgumentNode) -> str:
    core = f"<{a.name}:{a.type}>"
    extras: list[str] = []
    if a.required:
        extras.append("required")
    if a.nargs not in (None, 1):
        extras.append(f"nargs={a.nargs if a.nargs != -1 else '*'}")
    if a.default not in (None, (), []):
        try:
            extras.append(f"default={json.dumps(a.default)}")
        except TypeError:
            extras.append(f"default={a.default!r}")
    meta = f" [{' ,'.join(extras)}]" if extras else ""
    return f"{core}{meta}"


def _render_command_children(cmd: CommandNode, prefix: str) -> list[str]:
    """
    Return lines to render children of a command node.

    Order: positional arguments, options, then subcommands.
    """
    items: list[tuple[str, object]] = []
    items.extend(("arg", _fmt_argument(a)) for a in cmd.arguments)
    items.extend(("opt", _fmt_option(o)) for o in cmd.options)
    items.extend(("node", sc) for sc in cmd.subcommands)

    lines: list[str] = []
    for idx, (kind, payload) in enumerate(items):
        is_last = idx == (len(items) - 1)
        connector = "│ " if kind == "opt" else ("└── " if is_last else "├──")
        cont_prefix = prefix + ("    " if is_last else "│   ")
        if kind in ("arg", "opt"):
            lines.append(prefix + connector + str(payload))
        else:
            sc: CommandNode = payload  # type: ignore[assignment]
            head = sc.name
            detail = sc.short_help or sc.help
            if detail:
                head += f" — {detail}"
            lines.append(prefix + connector + head)
            lines.extend(_render_command_children(sc, cont_prefix))
    return lines


def render_ascii(tree: AppTree) -> str:
    """Pretty-print the CLI tree in ASCII format."""
    title = tree.name
    if tree.root.help:
        title += f" — {tree.root.help}"
    lines = [title]
    lines.extend(_render_command_children(tree.root, prefix=""))
    return "\n".join(lines)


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
        console.print(render_ascii(tree))
    elif val == "json":
        console.print(tree.to_json())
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
