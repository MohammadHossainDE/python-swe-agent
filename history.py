class SessionHistory:
    def __init__(self):
        self.messages = []

    def add_user(self, content):
        self.messages.append({"role": "user", "content": content})

    def add_assistant(self, content):
        self.messages.append({"role": "assistant", "content": content})

    def add_tool_result(self, content):
        self.messages.append({"role": "user", "content": f"TOOL RESULT:\n{content}"})

    def get_messages(self, system_prompt):
        return [{"role": "system", "content": system_prompt}] + self.messages
