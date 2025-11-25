"""Defines types and functions for extracting a command tree."""

from __future__ import annotations

import enum
import json
from dataclasses import asdict, dataclass, field
from typing import TYPE_CHECKING, cast

import click

if TYPE_CHECKING:
    from typing import Any

    import typer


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


def _strip_sentinel_default(value: Any) -> Any:
    """Hide Typer/Click sentinel objects that indicate "no default"."""

    # Typer exports an ``enum.Enum`` subclass literally named ``Sentinel`` for
    # defaults that should not appear to users. When the Typer command is
    # converted into Click, that sentinel bubbles through to ``option.default``
    # and would otherwise show up as ``default=Sentinel.DEFAULT`` in the ASCII
    # tree.

    if isinstance(value, enum.Enum) and value.__class__.__name__ == "Sentinel":
        return None
    return value


def _format_help_text(*values: str | None) -> str:
    """Coalesce multiple help/short-help strings into a single line."""

    details: list[str] = []
    seen: set[str] = set()
    for entry in values:
        if not entry:
            continue
        normalized = " ".join(entry.split())
        if normalized and normalized not in seen:
            details.append(normalized)
            seen.add(normalized)
    return " · ".join(details)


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
            default=_strip_sentinel_default(getattr(opt, "default", None)),
            help=getattr(opt, "help", None),
            envvar=_coalesce_envvar(getattr(opt, "envvar", None)),
            metavar=getattr(opt, "metavar", None),
            choices=choices,
        )

    def __str__(self) -> str:
        """Return OptionNode as string."""
        flag_str = (
            ", ".join(self.flags) if self.flags else f"--{self.name.replace('_', '-')}"
        )
        placeholder = self.metavar or self.name.upper()
        type_str = "" if self.is_flag else f" <{placeholder}:{self.type}>"
        extras: list[str] = []
        if self.multiple:
            extras.append("multiple")
        if self.required:
            extras.append("required")
        if self.choices:
            extras.append("choices=" + "|".join(map(str, self.choices)))
        if self.nargs not in (None, 1):
            extras.append(f"nargs={self.nargs}")
        if self.envvar:
            extras.append(f"env={self.envvar}")
        if self.default not in (None, (), []):
            try:
                extras.append(f"default={json.dumps(self.default)}")
            except TypeError:
                extras.append(f"default={self.default!r}")
        meta = f" [{', '.join(extras)}]" if extras else ""
        help_text = _format_help_text(self.help)
        help_part = f" — {help_text}" if help_text else ""
        return f"{flag_str}{type_str}{meta}{help_part}"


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
            default=_strip_sentinel_default(getattr(arg, "default", None)),
            metavar=getattr(arg, "metavar", None),
        )

    def __str__(self) -> str:  # should respect metavar
        """Return ArgumentNode as string."""

        label = self.metavar or self.name.upper()
        base = f"{label}:{self.type}"
        if self.nargs not in (None, 1):
            if self.nargs == -1:
                base = f"{base} || ..."
            else:
                base = " || ".join(base for _ in range(self.nargs))
        opener, closer = ("{", "}") if self.required else ("[", "]")
        core = f"{opener}{base}{closer}"
        extras: list[str] = []
        if not self.required:
            extras.append("optional")
        if self.nargs not in (None, 1):
            extras.append(
                f"nargs={'*' if self.nargs == -1 else self.nargs}"
            )
        if self.default not in (None, (), []):
            try:
                extras.append(f"default={json.dumps(self.default)}")
            except TypeError:
                extras.append(f"default={self.default!r}")
        meta = f" [{', '.join(extras)}]" if extras else ""
        return f"{core}{meta}"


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

    def __str__(self) -> str:
        """Return Command as string."""
        head = self.name
        detail = _format_help_text(self.short_help, self.help)
        if detail:
            head += f" — {detail}"
        return head

    def to_ascii(self, prefix: str) -> list[str]:
        """
        Return lines to render children of a command node.

        Order: positional arguments, options, then subcommands.
        """
        items: list[tuple[str, object]] = []
        items.extend(("arg", str(a)) for a in self.arguments)
        items.extend(("opt", str(o)) for o in self.options)
        items.extend(("node", sc) for sc in self.subcommands)

        lines: list[str] = []
        for idx, (kind, payload) in enumerate(items):
            is_last = idx == (len(items) - 1)
            connector = "│ " if kind == "opt" else ("└── " if is_last else "├──")
            cont_prefix = prefix + ("    " if is_last else "│   ")
            if kind in ("arg", "opt"):
                lines.append(prefix + connector + str(payload))
            elif isinstance(payload, CommandNode):
                lines.append(prefix + connector + str(payload))
                lines.extend(payload.to_ascii(cont_prefix))
        return lines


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

    def to_ascii(self) -> str:
        """Pretty-print the CLI tree in ASCII format."""
        title = f"[bold]{self.name}[/bold]"
        detail = _format_help_text(self.root.short_help, self.root.help)
        if detail:
            title += f" — {detail}"
        lines = [title]
        lines.extend(self.root.to_ascii(prefix=""))
        return "\n".join(lines)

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


"""
| Semantic element              | Typical Rich styling                            |
| ----------------------------- | ----------------------------------------------- |
| **Command name**              | `bold`                                          |
| **Option flags**              | `bold cyan` (or yellow/blue depending on theme) |
| **Arguments**                 | `green`                                         |
| **Metavars** (like `<value>`) | `cyan`, sometimes dimmed                        |
| **Default values**            | `dim`                                           |
| **Section titles**            | `bold underline`                                |
| **Descriptions**              | normal text                                     |
| **Environment variables**     | `italic` or `cyan`                              |
"""
