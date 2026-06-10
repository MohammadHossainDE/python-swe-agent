
import time


class BudgetManager:
    def __init__(self, max_tokens):
        self.max_tokens = max_tokens
        self.used_tokens = 0

    def add_usage(self, tokens):
        self.used_tokens += tokens

    def can_spend(self, estimated_tokens):
        return self.used_tokens + estimated_tokens <= self.max_tokens

    def set_budget(self, max_tokens):
        self.max_tokens = max_tokens

    def status(self):
        return {
            "used_tokens": self.used_tokens,
            "max_tokens": self.max_tokens,
            "remaining_tokens": self.max_tokens - self.used_tokens
        }


class RateLimiter:
    def __init__(self, max_messages_per_minute):
        self.max_messages_per_minute = max_messages_per_minute
        self.sent_times = []

    def can_send(self):
        now = time.time()
        one_minute_ago = now - 60

        self.sent_times = [
            sent_time for sent_time in self.sent_times
            if sent_time >= one_minute_ago
        ]

        return len(self.sent_times) < self.max_messages_per_minute

    def mark_sent(self):
        self.sent_times.append(time.time())

    def set_rate(self, max_messages_per_minute):
        self.max_messages_per_minute = max_messages_per_minute