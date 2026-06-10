

from openai import OpenAI, OpenAIError
import os
import json
import socket
import urllib.error
import urllib.request

from history import SessionHistory
from tools import replace_file_section, run_bash


def load_env_file(path=".env"):
    if not os.path.exists(path):
        return

    with open(path, "r", encoding="utf-8") as file:
        for line in file:
            line = line.strip()

            if not line or line.startswith("#") or "=" not in line:
                continue

            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")

            os.environ.setdefault(key, value)


load_env_file()


def build_client(config):
    provider = config.get("provider", "openai")

    if provider == "ollama":
        return {
            "provider": "ollama",
            "base_url": config.get("ollama_base_url", "http://localhost:11434"),
        }

    if provider == "gemini":
        api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            raise RuntimeError(
                "Missing GEMINI_API_KEY. Add it to your .env file, or set it in your terminal."
            )

        return {
            "provider": "gemini",
            "api_key": api_key,
            "base_url": config.get(
                "gemini_base_url",
                "https://generativelanguage.googleapis.com/v1beta",
            ),
        }

    if provider == "openrouter":
        api_key = os.environ.get("OPENROUTER_API_KEY")
        if not api_key:
            raise RuntimeError(
                "Missing OPENROUTER_API_KEY. Add it to your .env file, or set it in your terminal."
            )

        return OpenAI(
            api_key=api_key,
            base_url="https://openrouter.ai/api/v1",
            timeout=config.get("request_timeout_seconds", 30),
            default_headers={
                "HTTP-Referer": config.get("site_url", "http://localhost"),
                "X-Title": config.get("app_name", "ML Assignment 2 Agent"),
            },
        )

    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "Missing OPENAI_API_KEY. Add it to your .env file, or set it in your terminal."
        )

    return OpenAI(
        api_key=api_key,
        timeout=config.get("request_timeout_seconds", 30),
    )


def load_config(path="config.json"):
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def load_system_prompt(path="system_prompt.txt"):
    with open(path, "r", encoding="utf-8") as file:
        return file.read()

def get_model_list(config):
    models = [config["model"]]

    for model in config.get("fallback_models", []):
        if model not in models:
            models.append(model)

    return models


def call_ollama_model(client, messages, config):
    url = client["base_url"].rstrip("/") + "/api/chat"
    payload = {
        "model": config["model"],
        "messages": messages,
        "stream": False,
        "options": {
            "temperature": 0.2,
            "num_predict": config.get("max_response_tokens", 600),
        },
    }

    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=config.get("request_timeout_seconds", 60),
        ) as response:
            body = response.read().decode("utf-8")
    except urllib.error.URLError as error:
        return (
            "FINAL:\n"
            "Could not connect to Ollama. Make sure Ollama is running and the model is installed.\n"
            f"Model: {config['model']}\n"
            f"Details: {error}"
        )

    result = json.loads(body)
    message = result.get("message", {})
    content = message.get("content")

    if not content:
        return "FINAL:\nOllama returned an empty response."

    return content


def call_single_gemini_model(client, messages, config, model):
    url = (
        client["base_url"].rstrip("/")
        + f"/models/{model}:generateContent"
    )

    system_parts = []
    contents = []

    for message in messages:
        role = message["role"]
        content = message["content"]

        if role == "system":
            system_parts.append({"text": content})
            continue

        gemini_role = "model" if role == "assistant" else "user"
        contents.append({
            "role": gemini_role,
            "parts": [{"text": content}],
        })

    payload = {
        "contents": contents,
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": config.get("max_response_tokens", 600),
        },
    }

    if system_parts:
        payload["systemInstruction"] = {"parts": system_parts}

    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": client["api_key"],
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=config.get("request_timeout_seconds", 30),
        ) as response:
            body = response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        error_body = error.read().decode("utf-8", errors="replace")
        return (
            "FINAL:\n"
            "Gemini provider error.\n"
            f"Model: {model}\n"
            f"HTTP status: {error.code}\n"
            f"Details: {error_body}"
        )
    except (TimeoutError, socket.timeout) as error:
        return (
            "FINAL:\n"
            "Gemini provider timeout.\n"
            f"Model: {model}\n"
            f"Details: {error}"
        )
    except urllib.error.URLError as error:
        return (
            "FINAL:\n"
            "Gemini provider connection error.\n"
            f"Model: {model}\n"
            f"Details: {error}"
        )

    result = json.loads(body)
    candidates = result.get("candidates", [])

    if not candidates:
        return "FINAL:\nGemini returned no candidates."

    parts = candidates[0].get("content", {}).get("parts", [])
    text_parts = [part.get("text", "") for part in parts]
    content = "".join(text_parts).strip()

    if not content:
        finish_reason = candidates[0].get("finishReason", "unknown")
        return f"FINAL:\nGemini returned empty output. Finish reason: {finish_reason}."

    return content


def call_gemini_model(client, messages, config):
    failures = []

    for model in get_model_list(config):
        content = call_single_gemini_model(client, messages, config, model)

        provider_error_prefixes = [
            "FINAL:\nGemini provider error.",
            "FINAL:\nGemini provider timeout.",
            "FINAL:\nGemini provider connection error.",
        ]

        if not any(content.startswith(prefix) for prefix in provider_error_prefixes):
            return content

        failures.append(content)

    return (
        "FINAL:\n"
        "All configured Gemini models failed.\n"
        "Try again later, check your internet connection/API key, or choose another provider.\n"
        f"Failed attempts: {len(failures)}"
    )


def call_openai_compatible_model(client, messages, config, model):
    response = client.chat.completions.create(
        model=model,
        messages=messages,
        temperature=0.2,
        max_tokens=config.get("max_response_tokens", 600),
        timeout=config.get("request_timeout_seconds", 30),
    )
    if not response.choices:
        return None, "The model returned no choices."

    message = response.choices[0].message

    if message.content is None:
        finish_reason = response.choices[0].finish_reason
        return None, f"The model returned an empty message. Finish reason: {finish_reason}."

    return message.content, None


def call_model(client, messages, config):
    if config.get("provider") == "ollama":
        return call_ollama_model(client, messages, config)

    if config.get("provider") == "gemini":
        return call_gemini_model(client, messages, config)

    failures = []

    for model in get_model_list(config):
        try:
            content, error = call_openai_compatible_model(client, messages, config, model)
        except OpenAIError as error:
            failures.append(f"{model}: {error}")
            continue

        if content:
            if model != config["model"]:
                return f"FINAL:\nUsed fallback model: {model}\n\n{content}"

            return content

        failures.append(f"{model}: {error}")

    return (
        "FINAL:\n"
        "All configured OpenRouter free models failed or were rate-limited.\n"
        "Wait 30-60 seconds, choose different :free models, or use a paid/BYOK provider.\n\n"
        + "\n".join(failures)
    )


def parse_model_output(text):
    if text is None:
        return {
            "type": "final",
            "content": "The model returned empty output. Try another model."
        }

    text = text.strip()

    if text.startswith("FINAL:"):
        return {
            "type": "final",
            "content": text[len("FINAL:"):].strip()
        }

    if text.startswith("TOOL:"):
        lines = text.splitlines()
        tool_name = lines[0].replace("TOOL:", "").strip()

        command = None
        arguments = {}
        for line in lines:
            if line.startswith("COMMAND:"):
                command = line.replace("COMMAND:", "").strip()
            elif ":" in line:
                key, value = line.split(":", 1)
                arguments[key.strip().lower()] = value.strip()

        return {
            "type": "tool",
            "tool": tool_name,
            "command": command,
            "arguments": arguments,
        }

    return {
        "type": "final",
        "content": text
    }


def execute_tool(parsed, config):
    workspace = os.getcwd()
    tool_name = parsed["tool"].lower()
    max_output_chars = config.get("max_tool_output_chars", 4000)

    if tool_name == "bash":
        result = run_bash(
            parsed.get("command") or "",
            workspace=workspace,
            max_output_chars=max_output_chars,
            timeout_seconds=config.get("tool_timeout_seconds", 10),
        )
        return (
            f"Tool: bash\n"
            f"Return code: {result['returncode']}\n"
            f"Output:\n{result['output']}"
        )

    if tool_name in ["replace_section", "file_replace_section"]:
        args = parsed.get("arguments", {})
        path = args.get("path")
        start_marker = args.get("start_marker")
        end_marker = args.get("end_marker")
        new_content = args.get("new_content", "")

        if not path or not start_marker or not end_marker:
            return (
                "Tool: replace_section\n"
                "Output:\nMissing PATH, START_MARKER, or END_MARKER."
            )

        result = replace_file_section(
            path=os.path.abspath(path),
            start_marker=start_marker,
            end_marker=end_marker,
            new_content=new_content,
            workspace=workspace,
        )
        output = result["output"]
        output = output[:max_output_chars]
        return f"Tool: replace_section\nOutput:\n{output}"

    return f"Unknown tool requested: {parsed['tool']}"


def agent_loop(user_input, history, config, system_prompt, client):
    history.add_user(user_input)

    for _ in range(config.get("max_rounds", 8)):
        messages = history.get_messages(system_prompt)
        try:
            model_output = call_model(client, messages, config)
        except OpenAIError as error:
            error_text = str(error)
            if "429" in error_text or "rate-limited" in error_text:
                return (
                    "API request was rate limited.\n"
                    "Wait about 30 seconds, try again, or use another model.\n"
                    f"Current model: {config['model']}\n"
                    f"Details: {error}"
                )

            return (
                "API request failed.\n"
                "Possible causes: provider is busy, rate limited, unavailable, or your key has no quota.\n"
                f"Details: {error}"
            )

        history.add_assistant(model_output)

        parsed = parse_model_output(model_output)

        if parsed["type"] == "final":
            return parsed["content"]

        if parsed["type"] == "tool":
            tool_result = execute_tool(parsed, config)
            history.add_tool_result(tool_result)
            continue

        return "Could not understand the model output."

    return "Stopped: maximum tool rounds reached."


def main():
    config = load_config()
    system_prompt = load_system_prompt()
    client = build_client(config)
    history = SessionHistory()

    print("Part 2 agent started. Type 'exit' to quit.")

    while True:
        user_input = input("\nYou: ").strip()

        if user_input.lower() in ["exit", "quit"]:
            print("Goodbye.")
            break

        try:
            answer = agent_loop(user_input, history, config, system_prompt, client)
            print(f"\nAgent: {answer}")
        except KeyboardInterrupt:
            print("\nRequest cancelled. Try a shorter prompt or choose a faster OpenRouter model.")


if __name__ == "__main__":
    main()
