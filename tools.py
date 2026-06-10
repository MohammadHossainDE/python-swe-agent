import os
import subprocess

from safety import is_command_safe, is_path_inside_workspace


def truncate_output(output, max_chars):
    if len(output) <= max_chars:
        return output

    return output[:max_chars] + "\n...[TRUNCATED]"


def run_bash(command, workspace, max_output_chars=4000, timeout_seconds=10):
    safe, reason = is_command_safe(command)

    if not safe:
        return {
            "ok": False,
            "returncode": 1,
            "output": f"Command blocked: {reason}",
        }

    result = subprocess.run(
        command,
        shell=True,
        cwd=workspace,
        capture_output=True,
        text=True,
        timeout=timeout_seconds,
    )

    output = result.stdout + result.stderr
    output = truncate_output(output, max_output_chars)

    return {
        "ok": result.returncode == 0,
        "returncode": result.returncode,
        "output": output,
    }


def replace_file_section(path, start_marker, end_marker, new_content, workspace):
    if not is_path_inside_workspace(path, workspace):
        return {
            "ok": False,
            "output": "File edit blocked: path is outside the workspace.",
        }

    if not os.path.exists(path):
        return {
            "ok": False,
            "output": "File edit failed: file does not exist.",
        }

    with open(path, "r", encoding="utf-8") as file:
        text = file.read()

    start_index = text.find(start_marker)
    end_index = text.find(end_marker)

    if start_index == -1 or end_index == -1 or end_index < start_index:
        return {
            "ok": False,
            "output": "File edit failed: markers were not found in the correct order.",
        }

    replacement_start = start_index + len(start_marker)
    updated = (
        text[:replacement_start]
        + "\n"
        + new_content
        + "\n"
        + text[end_index:]
    )

    with open(path, "w", encoding="utf-8") as file:
        file.write(updated)

    return {
        "ok": True,
        "output": "File section replaced successfully.",
    }
