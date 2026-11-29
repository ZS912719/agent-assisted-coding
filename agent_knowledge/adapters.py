"""Provider-specific argv contracts; workflow phases and security remain shared."""

from .errors import KnowledgeError

CLIENT_KINDS = frozenset({"deepseek", "antigravity", "codex", "claude", "opencode"})


def client_kind(client):
    kind = client.get("kind")
    if not isinstance(kind, str) or kind not in CLIENT_KINDS:
        raise KnowledgeError("Unsupported client kind")
    return kind


def help_command(client):
    kind = client_kind(client)
    prefix = (["--profile", client.get("profile", "headless")] if kind == "deepseek"
              else ["exec"] if kind == "codex" else ["run"] if kind == "opencode" else [])
    required = {"deepseek": ["--json", "--approval-policy"],
                "antigravity": ["--output-format", "--model", "--print"],
                "codex": ["--json", "--sandbox", "--model"],
                "claude": ["--output-format", "--print", "--model", "--permission-mode"],
                "opencode": ["--format", "--model", "--standalone"]}
    return list(client["command"]) + prefix + ["--help"], required[kind]


def invocation(client, prompt):
    """Start a fresh foreground run, returning argv and stdin without shell interpolation."""
    kind = client_kind(client)
    argv = list(client["command"])
    args = list(client.get("args", []))
    if kind == "deepseek":
        return argv + ["--profile", client.get("profile", "headless")] + args + ["--json", "--approval-policy", "never", "-"], prompt
    if kind == "codex":
        return argv + ["exec"] + args + ["--config", 'approval_policy="never"', "--sandbox", "read-only", "--json", "-"], prompt
    if kind == "claude":
        return argv + args + ["--print", "--output-format", "json", "--permission-mode", "dontAsk", prompt], ""
    if kind == "opencode":
        return argv + ["run", "--standalone"] + args + ["--format", "json", "--", prompt], ""
    return argv + args + ["--output-format", "json", "-p", prompt], ""


def reject_session_switches(client):
    """Scheduling reserves fresh artifact IDs; implicit attach/cloud/background modes are invalid."""
    if client_kind(client) == "opencode":
        # Restrict options to prevent server attachment, command substitution, cwd changes or auto approval.
        args = client.get("args", [])
        index = 0
        while index < len(args):
            option, separator, value = args[index].partition("=")
            if option not in {"--model", "-m", "--agent", "--title"}:
                raise KnowledgeError("OpenCode args allow only --model/-m, --agent and --title")
            if not separator:
                index += 1
                value = args[index] if index < len(args) else ""
            if not value or value.startswith("-"):
                raise KnowledgeError("OpenCode options require a non-option value")
            index += 1
        return
    forbidden = {"--resume", "--continue", "--conversation", "--session-id", "--fork-session",
                 "--remote", "--remote-agent", "--remote-control", "--cloud", "--bg", "--background",
                 "--dangerously-skip-permissions", "--dangerously-bypass-approvals-and-sandbox",
                 "--allow-dangerously-skip-permissions", "--trust"}
    short = {"-c", "-r"} if client_kind(client) in {"antigravity", "claude"} else set()
    # command contains an executable/launcher prefix, so provider options belong in args.
    if any(arg.split("=", 1)[0] in forbidden | short for arg in client.get("args", [])):
        raise KnowledgeError("Client args cannot attach sessions, detach work or bypass permissions")
    args = client.get("args", [])
    if client_kind(client) == "codex" and any(arg in {"resume", "fork", "review"} for arg in args):
        raise KnowledgeError("Codex execution subcommands cannot replace a fresh mailbox task")
    for index, arg in enumerate(args):
        if arg == "--" or arg == "--permission-mode=bypassPermissions" or (
                arg == "--permission-mode" and args[index + 1:index + 2] == ["bypassPermissions"]):
            raise KnowledgeError("Client args cannot bypass enforced permission flags")
