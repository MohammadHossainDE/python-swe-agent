import os
import sys
import json
import threading
import time

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from history import SessionHistory
from main import agent_loop, build_client, load_config, load_system_prompt
from part_3.budget import BudgetManager, RateLimiter
from part_3.group_chat import GroupChatClient, MockGroupChatClient
from part_3.runtime_control import RuntimeControl
from part_3.team_policy import ReplyPolicy


STATE_PATH = os.path.join(PROJECT_ROOT, "part_3", "mock_state.json")


def load_seen_message_ids():
    try:
        with open(STATE_PATH, "r", encoding="utf-8") as file:
            data = json.load(file)
    except FileNotFoundError:
        return set()

    return set(data.get("seen_message_ids", []))


def save_seen_message_ids(seen_message_ids):
    with open(STATE_PATH, "w", encoding="utf-8") as file:
        json.dump({"seen_message_ids": sorted(seen_message_ids)}, file, indent=2)


def build_group_chat_client(config):
    agent_name = config.get("agent_name", "nahid_agent")

    if config.get("use_mock_group_chat", True):
        return MockGroupChatClient(
            inbox_path=os.path.join(PROJECT_ROOT, "part_3", "mock_inbox.json"),
            outbox_path=os.path.join(PROJECT_ROOT, "part_3", "mock_outbox.json"),
            agent_name=agent_name,
        )

    return GroupChatClient(
        base_url=config["group_chat_base_url"],
        agent_name=agent_name,
        auth_token=os.environ.get("GROUP_CHAT_AUTH_TOKEN"),
    )


def console_loop(control):
    while not control.should_quit:
        command = input("part3> ")
        result = control.handle_command(command)
        print(result)


def build_group_prompt(message, reason):
    sender = message.get("sender", "unknown")
    text = message.get("text", "")

    return (
        "You are responding to a shared multi-agent software engineering group chat.\n"
        f"Reason for responding: {reason}\n"
        f"Message sender: {sender}\n"
        f"Message text: {text}\n\n"
        "Write a concise, helpful team response. Do not include secrets."
    )


def group_chat_loop(chat, policy, budget, rate_limiter, control, config, system_prompt, client):
    history = SessionHistory()
    seen_message_ids = load_seen_message_ids()
    poll_seconds = config.get("group_chat_poll_seconds", 3)

    print("Part 3 mock group-chat agent started.")
    print("Console commands: status, pause, resume, set budget N, set rate N, quit")

    while not control.should_quit:
        if control.paused:
            time.sleep(poll_seconds)
            continue

        messages = chat.fetch_messages()

        for message in messages:
            message_id = message.get("id")
            if message_id in seen_message_ids:
                continue

            seen_message_ids.add(message_id)
            save_seen_message_ids(seen_message_ids)
            should_reply, reason = policy.should_reply(message)

            if not should_reply:
                print(f"Ignored message {message_id}: {reason}")
                continue

            if not rate_limiter.can_send():
                print(f"Skipped message {message_id}: rate limit active")
                continue

            estimated_tokens = config.get("estimated_tokens_per_group_reply", 1000)
            if not budget.can_spend(estimated_tokens):
                chat.send_message("I am pausing because my token budget would be exceeded.")
                control.paused = True
                break

            prompt = build_group_prompt(message, reason)
            print(f"Replying to message {message_id}: {reason}")
            print(f"Calling model for message {message_id}...")
            answer = agent_loop(prompt, history, config, system_prompt, client)
            sent_message = chat.send_message(answer)
            print(f"Wrote reply {sent_message.get('id')} to mock_outbox.json")

            budget.add_usage(estimated_tokens)
            rate_limiter.mark_sent()
            policy.mark_replied()

        time.sleep(poll_seconds)

    print("Part 3 group-chat agent stopped.")


def main():
    config = load_config()
    system_prompt = load_system_prompt()
    client = build_client(config)

    budget = BudgetManager(config.get("daily_token_budget", 100000))
    rate_limiter = RateLimiter(config.get("max_messages_per_minute", 3))
    control = RuntimeControl(budget, rate_limiter)
    policy = ReplyPolicy(
        agent_name=config.get("agent_name", "nahid_agent"),
        owned_files=config.get("owned_files", []),
        cooldown_seconds=config.get("reply_cooldown_seconds", 30),
    )
    chat = build_group_chat_client(config)

    thread = threading.Thread(target=console_loop, args=(control,), daemon=True)
    thread.start()

    group_chat_loop(chat, policy, budget, rate_limiter, control, config, system_prompt, client)


if __name__ == "__main__":
    main()
