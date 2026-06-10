
class RuntimeControl:
    def __init__(self, budget_manager, rate_limiter):
        self.paused = False
        self.should_quit = False
        self.budget_manager = budget_manager
        self.rate_limiter = rate_limiter

    def handle_command(self, command):
        command = command.strip()

        if command == "pause":
            self.paused = True
            return "Agent paused."

        if command == "resume":
            self.paused = False
            return "Agent resumed."

        if command == "quit":
            self.should_quit = True
            return "Agent stopping."

        if command == "status":
            return str({
                "paused": self.paused,
                "budget": self.budget_manager.status(),
                "max_messages_per_minute": self.rate_limiter.max_messages_per_minute
            })

        if command.startswith("set budget "):
            value = int(command.split()[-1])
            self.budget_manager.set_budget(value)
            return f"Budget set to {value} tokens."

        if command.startswith("set rate "):
            value = int(command.split()[-1])
            self.rate_limiter.set_rate(value)
            return f"Rate set to {value} messages per minute."

        return "Unknown command."