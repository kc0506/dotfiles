#!/usr/bin/env python3
"""PreToolUse(Bash) guard: the user's own Brave is reached only through Brave Gate (127.0.0.1:9322).

Denies commands that would bypass the gate: relaunching the real Brave with --remote-debugging-port,
reading Brave's DevToolsActivePort, connecting a network tool straight to Brave's debugging port 9222,
or running the retired brave-debug helpers. The automation clone (`brave-automation`,
"Brave Automation.app") is not affected.

Commands are parsed with shlex, so text that only *mentions* these names (grep patterns, sed scripts,
commit messages) is not blocked; only what would actually run is.
Managed by chezmoi; see ~/main/tools/brave-gate.
"""
import json
import os
import re
import shlex
import sys

REASON_TAIL = (
    "使用者本人的 Brave 只能經過 Brave Gate 操作：連 http://127.0.0.1:9322（Playwright connectOverCDP、"
    "Puppeteer browserURL、chrome-devtools-mcp --browserUrl 都可以），並用 BRAVE_GATE_PURPOSE=\"目的\" 說明要做什麼。"
    "需要乾淨的 headless 瀏覽器就用 brave-automation。詳見 ~/.claude/CLAUDE.md 的 Brave 段落。"
)

NET_TOOLS = {"curl", "wget", "websocat", "wscat", "nc", "ncat", "http", "https", "xh"}
READERS = {"cat", "head", "tail", "less", "more", "bat", "xxd", "od"}
WRAPPERS = {"bash", "sh", "zsh", "exec", "env", "command", "nohup", "time", "sudo"}
PUNCT = set(";&|()\n")
BRAVE_PORT = re.compile(r"(127\.0\.0\.1|localhost|\[::1\]):9222\b")


def commands(cmd: str) -> list[list[str]]:
    """Split a shell command into simple commands (argv lists). Quoted strings stay single tokens."""
    try:
        lex = shlex.shlex(cmd, posix=True, punctuation_chars=";&|()\n")
        lex.whitespace_split = True
        tokens = list(lex)
    except ValueError:
        return []
    out: list[list[str]] = []
    cur: list[str] = []
    for t in tokens:
        if t and set(t) <= PUNCT:
            if cur:
                out.append(cur)
            cur = []
        else:
            cur.append(t)
    if cur:
        out.append(cur)
    norm = []
    for argv in out:
        # drop leading VAR=value assignments and wrappers (`bash x.sh`, `env A=1 cmd`)
        while argv and (re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", argv[0]) or os.path.basename(argv[0]) in WRAPPERS):
            argv = argv[1:]
        if argv:
            norm.append(argv)
    return norm


def launches_real_brave_with_port(cmd: str) -> bool:
    return (
        "--remote-debugging-port" in cmd
        and re.search(r"Brave Browser(\.app)?|com\.brave\.Browser|-a\s+['\"]?Brave", cmd) is not None
        and "Brave Automation" not in cmd
        and "brave-automation" not in cmd
    )


def reads_active_port(cmd: str) -> bool:
    return any(
        os.path.basename(argv[0]) in READERS and any("Brave-Browser/DevToolsActivePort" in a for a in argv[1:])
        for argv in commands(cmd)
    )


def hits_brave_port(cmd: str) -> bool:
    return any(
        os.path.basename(argv[0]) in NET_TOOLS and any(BRAVE_PORT.search(a) for a in argv[1:])
        for argv in commands(cmd)
    )


def runs_brave_debug(cmd: str) -> bool:
    for argv in commands(cmd):
        name = os.path.basename(argv[0])
        if name in {"brave-debug", "brave-debug.sh"}:
            return True
        if name in {"npm", "pnpm", "yarn", "bun"} and argv[1:3] == ["run", "brave"]:
            return True
    return False


RULES = [
    (launches_real_brave_with_port, "不要用 --remote-debugging-port 啟動使用者的 Brave：這會繞過 Brave Gate 的同意機制。"),
    (reads_active_port, "不要直接讀 Brave 的 DevToolsActivePort 去連 Brave 本體。"),
    (hits_brave_port, "9222 是 Brave 本體的 debug port，不要直接連。"),
    (runs_brave_debug, "brave-debug／npm run brave 會帶 --remote-debugging-port 重開使用者的 Brave，已停用。"),
]


def main() -> None:
    try:
        data = json.load(sys.stdin)
    except Exception:
        return
    if data.get("tool_name") != "Bash":
        return
    cmd = (data.get("tool_input") or {}).get("command") or ""
    for test, reason in RULES:
        if test(cmd):
            json.dump(
                {
                    "hookSpecificOutput": {
                        "hookEventName": "PreToolUse",
                        "permissionDecision": "deny",
                        "permissionDecisionReason": f"[brave-gate-guard] {reason}{REASON_TAIL}",
                    }
                },
                sys.stdout,
                ensure_ascii=False,
            )
            return


if __name__ == "__main__":
    main()
