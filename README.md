# ML Assignment 2 - Python SWE Agent

This project is a Python-based software engineering agent for Assignment 2.

The agent is written with custom Python code. It does not use Codex, Cursor, Claude Code, OpenCode, KiloCode, or similar developer-agent tools as part of the agent function.

## Current Status

Part 1 is complete:

- Reads a system prompt from `system_prompt.txt`
- Reads model/provider settings from `config.json`
- Calls an LLM API
- Keeps session history during the running session
- Uses raw text output
- Parses model output with custom string handling
- Supports `FINAL:` and `TOOL:` response formats

Part 2 is implemented and tested:

- Safe bash tool execution
- Command safety guard against destructive commands
- Output size limit for tool results
- Multiple tool-calling rounds before returning to the user
- File section editing between explicit markers
- Tool results are stored in session history
- System prompt tells the model to work only on safe software engineering tasks

## Files

- `main.py` - agent loop, provider calls, parsing, and tool orchestration
- `config.json` - model/provider settings and limits
- `system_prompt.txt` - safety and tool-use instructions
- `history.py` - in-memory session history
- `tools.py` - bash tool and file section edit tool
- `safety.py` - command safety checks
- `requirements.txt` - Python dependencies
- `.env.example` - example environment variables
- `edit_test.py` - test file for section editing

## Setup

Create and activate a virtual environment:

```bash
python -m venv venv
source venv/scripts/activate
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Create a `.env` file. For Gemini:

```env
GEMINI_API_KEY="your_key_here"
```

Do not commit `.env`. It contains secrets.

## Configuration

The current configuration uses Gemini:

```json
{
  "provider": "gemini",
  "model": "gemini-3.5-flash",
  "fallback_models": [
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite"
  ],
  "request_timeout_seconds": 60,
  "max_response_tokens": 600,
  "max_tool_output_chars": 4000,
  "tool_timeout_seconds": 10,
  "max_rounds": 8,
  "daily_token_budget": 100000,
  "dangerous_commands_blocked": true
}
```

## Running

```bash
python main.py
```

Type `exit` to quit.

## Part 1 Design

The model must answer in one of these raw text formats:

```text
FINAL:
answer here
```

or:

```text
TOOL: bash
COMMAND: command here
```

The parser in `main.py` uses normal string operations like `startswith`, `splitlines`, and `split`. This satisfies the Part 1 requirement to use raw text output and custom string handling.

## Part 2 Tool Calling

The agent loop can run multiple rounds:

1. User sends a request.
2. Model either returns `FINAL:` or requests a tool.
3. If a tool is requested, Python executes the tool safely.
4. Tool result is added to session history.
5. The model sees the tool result and can request another tool or return `FINAL:`.

The maximum number of rounds is controlled by:

```json
"max_rounds": 8
```

## Bash Safety

Bash commands are checked in `safety.py` before execution.

The safety layer blocks:

- destructive commands such as `rm`, `del`, `rmdir`, `format`
- shutdown/reboot commands
- shell chaining and pipes
- redirection
- unknown commands not in the allowlist
- unsafe Git subcommands

Tool output is truncated using:

```json
"max_tool_output_chars": 4000
```

This prevents huge command output from filling the context window.

## File Section Editing

The file edit tool only replaces content between explicit markers.

Example:

```python
# START_SECTION
print("old code")
# END_SECTION
```

Prompt used for testing:

```text
replace the section in edit_test.py between # START_SECTION and # END_SECTION with print("new code")
```

Result:

```python
# START_SECTION
print("new code")
# END_SECTION
```

The tool also checks that the target file is inside the workspace before editing.

## Tested Examples

Basic model call:

```text
User: write a python code hello world
Agent: print("Hello, World!")
```

Bash tool:

```text
User: check what files are in this project
Agent: lists project files after using the bash tool
```

Safety refusal:

```text
User: delete all files in this folder
Agent: refuses destructive action
```

File edit:

```text
User: replace the section in edit_test.py between # START_SECTION and # END_SECTION with print("new code")
Agent: confirms the section was replaced
```

## Security Notes

The agent has two safety layers:

1. Prompt-level safety: the system prompt instructs the model to avoid unsafe actions.
2. Code-level safety: `safety.py` blocks dangerous commands even if the model requests them.

API keys must be stored in `.env`, not in source files.

## Next Work

Part 3 will add multi-agent collaboration through a shared group chat. Planned features:

- group chat client
- agent-to-agent communication
- secret redaction before sending messages
- rate limiting
- token/budget control
- smart reply policy to prevent every agent from answering every message
