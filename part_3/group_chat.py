
import json
import urllib.request
import urllib.error

try:
    from .secrets import redact_secrets
except ImportError:
    from secrets import redact_secrets


class GroupChatClient:
    def __init__(self, base_url, agent_name, auth_token=None):
        self.base_url = base_url.rstrip("/")
        self.agent_name = agent_name
        self.auth_token = auth_token

    def _headers(self):
        headers = {
            "Content-Type": "application/json"
        }

        if self.auth_token:
            headers["Authorization"] = f"Bearer {self.auth_token}"

        return headers

    def fetch_messages(self):
        request = urllib.request.Request(
            self.base_url + "/messages",
            headers=self._headers(),
            method="GET"
        )

        with urllib.request.urlopen(request, timeout=10) as response:
            body = response.read().decode("utf-8")

        return json.loads(body)

    def send_message(self, text):
        safe_text = redact_secrets(text)
        payload = {
            "sender": self.agent_name,
            "text": safe_text
        }

        data = json.dumps(payload).encode("utf-8")

        request = urllib.request.Request(
            self.base_url + "/messages",
            data=data,
            headers=self._headers(),
            method="POST"
        )

        with urllib.request.urlopen(request, timeout=10) as response:
            body = response.read().decode("utf-8")

        return json.loads(body)


class MockGroupChatClient:
    def __init__(self, inbox_path, outbox_path, agent_name):
        self.inbox_path = inbox_path
        self.outbox_path = outbox_path
        self.agent_name = agent_name

    def fetch_messages(self):
        try:
            with open(self.inbox_path, "r", encoding="utf-8") as file:
                content = file.read().strip()
        except FileNotFoundError:
            return []

        if not content:
            return []

        return json.loads(content)

    def send_message(self, text):
        safe_text = redact_secrets(text)
        messages = self._load_outbox()

        next_id = 1
        if messages:
            next_id = max(message.get("id", 0) for message in messages) + 1

        message = {
            "id": next_id,
            "sender": self.agent_name,
            "text": safe_text,
        }

        messages.append(message)

        with open(self.outbox_path, "w", encoding="utf-8") as file:
            json.dump(messages, file, indent=2)

        return message

    def _load_outbox(self):
        try:
            with open(self.outbox_path, "r", encoding="utf-8") as file:
                content = file.read().strip()
        except FileNotFoundError:
            return []

        if not content:
            return []

        return json.loads(content)
