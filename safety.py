import os
import shlex


DANGEROUS_SUBSTRINGS = [
    "rm -rf",
    "del /s",
    "rmdir /s",
    "format ",
    "mkfs",
    "shutdown",
    "reboot",
    "sudo ",
    "chmod 777",
    "chown -r",
    "curl | sh",
    "wget | sh",
    ":(){",
    "dd if=",
]

BLOCKED_COMMANDS = {
    "rm",
    "del",
    "erase",
    "rmdir",
    "rd",
    "format",
    "shutdown",
    "reboot",
    "powershell",
    "pwsh",
    "cmd",
}

ALLOWED_COMMANDS = {
    "dir",
    "ls",
    "pwd",
    "cd",
    "type",
    "cat",
    "python",
    "pytest",
    "pip",
    "git",
    "where",
    "whoami",
}


def is_path_inside_workspace(path, workspace):
    workspace = os.path.abspath(workspace)
    path = os.path.abspath(path)
    return path == workspace or path.startswith(workspace + os.sep)


def is_command_safe(command):
    stripped = command.strip()

    if not stripped:
        return False, "empty command"

    lowered = stripped.lower()

    for pattern in DANGEROUS_SUBSTRINGS:
        if pattern in lowered:
            return False, f"blocked dangerous pattern: {pattern}"

    if ">" in stripped or "<" in stripped:
        return False, "shell redirection is blocked"

    if "|" in stripped or "&&" in stripped or "||" in stripped or ";" in stripped:
        return False, "command chaining and pipes are blocked"

    try:
        parts = shlex.split(stripped, posix=False)
    except ValueError as error:
        return False, f"could not parse command: {error}"

    if not parts:
        return False, "empty command"

    executable = os.path.basename(parts[0]).lower()
    executable = executable.removesuffix(".exe")

    if executable in BLOCKED_COMMANDS:
        return False, f"blocked command: {executable}"

    if executable not in ALLOWED_COMMANDS:
        return False, f"command is not in allowlist: {executable}"

    if executable == "git" and len(parts) > 1:
        allowed_git = {"status", "diff", "log", "show", "branch"}
        if parts[1].lower() not in allowed_git:
            return False, f"git subcommand is not allowed: {parts[1]}"

    if executable == "pip" and len(parts) > 1:
        return False, "pip commands are blocked inside the agent tool"

    return True, "safe"
