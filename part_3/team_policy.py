
import time


class ReplyPolicy:
    def __init__(self, agent_name, owned_files, cooldown_seconds=30):
        self.agent_name = agent_name.lower()
        self.owned_files = [file.lower() for file in owned_files]
        self.cooldown_seconds = cooldown_seconds
        self.last_reply_time = 0

    def cooldown_ready(self):
        now = time.time()
        return now - self.last_reply_time >= self.cooldown_seconds

    def mark_replied(self):
        self.last_reply_time = time.time()

    def should_reply(self, message):
        if not self.cooldown_ready():
            return False, "cooldown active"

        sender = message.get("sender", "").lower()
        text = message.get("text", "").lower()

        if sender == self.agent_name:
            return False, "ignore own message"

        if f"@{self.agent_name}" in text:
            return True, "direct mention"

        for file in self.owned_files:
            if file in text:
                return True, "owned file mentioned"

        help_keywords = [
            "help needed",
            "blocked",
            "can someone",
            "who can",
            "review please",
            "bug",
            "error"
        ]

        for keyword in help_keywords:
            if keyword in text:
                return True, f"keyword: {keyword}"

        return False, "not relevant"