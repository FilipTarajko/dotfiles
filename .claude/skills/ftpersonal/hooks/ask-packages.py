#!/usr/bin/env python3
"""PreToolUse hook: asks before a Bash command that may download packages, or run downloaded ones.

Reads the hook's JSON on stdin. Prints an "ask" decision, or nothing to let the command through.
It only reads the command's text, and runs nothing. So it can't see what a script does inside
(`./build.sh`, `npm run x`): a safety net, not a sandbox.
Test it with hooks/test-ask-packages.py.
"""
import json
import re
import shlex
import sys

# Subcommands that may download. "" is the command without a subcommand (`yarn`, `uvx`).
ANY = None  # every use of the command
JS = {"install", "i", "in", "ci", "add", "update", "up", "upgrade", "dlx", "x", "create", "init",
      "import", "install-test", "it", "install-ci-test", "cit", "clean-install", "dedupe", "audit", "link"}
DOWNLOADS = {
    "npm": JS | {"exec"}, "pnpm": JS | {"fetch", "env"}, "yarn": JS | {""}, "bun": JS | {"pm"},
    "npx": ANY, "pnpx": ANY, "bunx": ANY, "uvx": ANY, "corepack": ANY,
    "cargo": {"build", "b", "run", "r", "test", "t", "check", "c", "bench", "doc", "d", "rustc", "rustdoc",
              "clippy", "fix", "nextest", "fetch", "install", "binstall", "add", "update", "generate-lockfile",
              "vendor", "package", "publish", "tree", "metadata", "tauri"},
    "rustup": {"install", "update", "toolchain", "target", "component"},
    "pip": {"install", "download", "wheel"}, "pipx": {"install", "run", "upgrade", "upgrade-all", "inject"},
    "uv": {"add", "sync", "run", "tool", "pip", "lock", "python", "build"},
    "poetry": {"install", "add", "update", "lock", "self"},
    "composer": {"install", "i", "require", "update", "u", "create-project", "global"},
    "gem": {"install", "update"}, "bundle": {"", "install", "update", "add"},
    "go": {"get", "install", "run", "build", "test", "mod", "generate"},
    "mix": {"deps.get", "deps.update", "archive.install", "local.hex", "local.rebar"},
    "playwright": {"install", "install-deps"},
    "docker": {"pull", "run", "build", "compose", "buildx"}, "podman": {"pull", "run", "build", "compose"},
    "pacman": ANY, "yay": ANY, "paru": ANY, "makepkg": ANY,
    "apt": {"install", "upgrade", "full-upgrade"}, "apt-get": {"install", "upgrade", "dist-upgrade"},
    "dnf": {"install", "upgrade", "update"}, "brew": {"install", "upgrade", "reinstall"},
    "flatpak": {"install", "update"},
}
# These only query or remove.
PACMAN_LOCAL = re.compile(r"-(Q|R|T|D|F(?!y)|Si|Ss|Sl|Sg)")
# With one of these the command uses only what's already on the disk.
OFFLINE = {
    "cargo": {"--offline", "--frozen"}, "npm": {"--offline", "--dry-run"}, "pnpm": {"--offline"},
    "yarn": {"--offline"}, "npx": {"--no-install", "--no", "--offline"}, "uv": {"--offline"}, "uvx": {"--offline"},
}
HINT = {
    "cargo": "To build with the crates already downloaded, without asking, add --offline.",
    "npx": "To run a package already in node_modules, without asking, use npx --no-install.",
}
# Options followed by a value, so that the value isn't taken for the subcommand.
WITH_VALUE = {"--prefix", "-C", "--dir", "--cwd", "--workspace", "-w", "--filter", "-F", "--manifest-path",
              "--config", "--color", "--context", "-d", "--directory", "--project"}
WRAPPERS = {"sudo", "doas", "env", "time", "timeout", "nice", "ionice", "nohup", "setsid", "command", "exec",
            "builtin", "stdbuf", "xargs", "then", "do", "else", "elif", "if", "while", "until", "!", "{"}
SHELLS = {"bash", "sh", "zsh", "fish", "dash", "eval"}
FETCHERS = {"curl", "wget"}
ASSIGNMENT = re.compile(r"[A-Za-z_]\w*\+?=")
HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)([A-Za-z_]\w*)\1([^\n]*)\n(.*?)(?:\n[ \t]*\2[ \t]*(?=\n|$)|$)", re.S)


def tokens(text):
    lexer = shlex.shlex(text.replace("\\\n", " "), posix=True, punctuation_chars=";&|()<>\n")
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    lexer.commenters = ""
    return list(lexer)


def commands(text):
    """The simple commands in the text, each as its words, with the separator before it."""
    words, before = [], ""
    for token in tokens(text):
        if token and set(token) <= set(";&|()\n"):
            if words:
                yield before, words
            words, before = [], token
        else:
            words.append(token)
    if words:
        yield before, words


def check(words):
    """The reason to ask about one simple command, or None."""
    offline_cargo = False
    while words:
        word = words[0]
        if ASSIGNMENT.match(word):
            offline_cargo |= word == "CARGO_NET_OFFLINE=true"
            words = words[1:]
        elif word in WRAPPERS:
            words = words[1:]
            while words and (words[0].startswith("-") or re.fullmatch(r"[\d.]+[smhd]?", words[0])):
                words = words[1:]
        else:
            break
    if not words:
        return None
    name, args = words[0].rsplit("/", 1)[-1], words[1:]
    if name in SHELLS:
        # bash -c "…", eval "…"
        return next(filter(None, (scan(arg) for arg in args if " " in arg)), None)
    if re.fullmatch(r"python[\d.]*", name) and args[:1] == ["-m"] and args[1:]:
        name, args = args[1], args[2:]
    if re.fullmatch(r"pip[\d.]+", name):
        name = "pip"
    if name == "claude" and args[:1] in (["plugin"], ["plugins"]) and {"install", "i", "update", "add"} & set(args):
        return "claude plugin: installs a plugin, which can run code"
    if name not in DOWNLOADS:
        return None
    own = args[: args.index("--")] if "--" in args else args
    # Everything after npx's package name is that package's own arguments.
    options = own
    if name == "npx":
        first = next((i for i, a in enumerate(own) if not a.startswith("-")), len(own))
        options = own[:first]
    if OFFLINE.get(name, set()) & set(options) or (name == "cargo" and offline_cargo):
        return None
    if name in ("pacman", "yay", "paru") and args and PACMAN_LOCAL.match(args[0]):
        return None
    rest, subcommand = iter(own), ""
    for arg in rest:
        if arg in WITH_VALUE:
            next(rest, None)
        elif not arg.startswith(("-", "+")):
            subcommand = arg
            break
    if {"--version", "-V", "--help", "-h"} & set(options) and subcommand == "":
        return None
    known = DOWNLOADS[name]
    if known is not ANY and subcommand not in known:
        return None
    what = f"{name} {subcommand}".strip()
    return f"{what}: may download packages or run downloaded code. {HINT.get(name, '')}".strip()


def scan(text):
    """The reason to ask about a piece of shell code, or None."""
    # A heredoc's body is data, unless a shell reads it.
    bodies = []

    def drop(match):
        line = text[text.rfind("\n", 0, match.start()) + 1 : match.start()] + match.group(3)
        if re.search(r"(^|[\s;&|/])(bash|sh|zsh|fish|dash)\b", line):
            bodies.append(match.group(4))
        return match.group(3) + "\n"

    code = HEREDOC.sub(drop, text)
    for body in bodies:
        if reason := scan(body):
            return reason
    # $(…) and `…` also run inside double quotes, where they'd be part of one word.
    for inner in re.findall(r"\$\(([^()]*)\)|`([^`]*)`", re.sub(r"'[^']*'", "''", code)):
        if reason := scan(inner[0] or inner[1]):
            return reason
    fetched = False
    for before, words in commands(code):
        if reason := check(words):
            return reason
        name = next((w.rsplit("/", 1)[-1] for w in words if not ASSIGNMENT.match(w) and w not in WRAPPERS), "")
        piped = before == "|"
        if fetched and piped and (name in SHELLS or name.startswith(("python", "node", "perl"))) and "-c" not in words:
            return f"{name}: runs a script straight from the internet"
        fetched = name in FETCHERS or (piped and fetched)
    return None


def main():
    command = json.load(sys.stdin).get("tool_input", {}).get("command", "")
    try:
        reason = scan(command)
    except ValueError:
        # Quotes that shlex can't follow: look for the names anywhere in the text.
        found = re.search(r"(?<![\w-])(npx|npm|pnpm|yarn|bun|cargo|pip3?|uvx?|playwright)\s+\w", command)
        reason = found and f"{found.group(1)}: the command couldn't be parsed, and may download packages"
    if reason:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": f"[ftpersonal] {reason}",
        }}))


if __name__ == "__main__":
    main()
