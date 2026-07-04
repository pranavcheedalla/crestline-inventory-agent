import json
import datetime
from pathlib import Path


class Tracer:
    def __init__(self, output_dir: str = "traces"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.entries: list[dict] = []
        self.run_id: str = ""
        self.goal: str = ""

    def start(self, goal: str, run_id: str = ""):
        self.goal = goal
        self.run_id = run_id or datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        self.entries = []
        self._log("run_start", {"goal": goal, "run_id": self.run_id})

    def log_plan(self, plan: list[dict]):
        self._log("plan_generated", {"steps": plan})

    def log_replan(self, reason: str, new_plan: list[dict]):
        self._log("replan", {"reason": reason, "new_steps": new_plan})

    def log_iteration(self, n: int):
        self._log("iteration", {"n": n})

    def log_llm_text(self, text: str):
        self._log("llm_text", {"text": text[:800]})

    def log_tool_call(self, tool_name: str, tool_input: dict):
        self._log("tool_call", {"tool": tool_name, "input": tool_input})

    def log_tool_result(self, tool_name: str, result):
        self._log("tool_result", {"tool": tool_name, "result": _truncate(result)})

    def log_tool_error(self, tool_name: str, error: str):
        self._log("tool_error", {"tool": tool_name, "error": error})

    def log_observation(self, tool_name: str, usable: bool, reason: str, concerns: list[str]):
        self._log("observation", {
            "tool": tool_name,
            "usable": usable,
            "reason": reason,
            "concerns": concerns,
        })

    def log_gate_check(self, tool_name: str, approved: bool):
        self._log("gate_check", {"tool": tool_name, "approved": approved})

    def log_injection_blocked(self, source: str, snippet: str):
        self._log("injection_blocked", {"source": source, "snippet": snippet[:300]})

    def log_verification(self, passed: bool, notes: str):
        self._log("verification", {"passed": passed, "notes": notes})

    def log_completion(self, status: str, result: str):
        self._log("completion", {"status": status, "result": result[:2000]})

    def get_entries(self) -> list[dict]:
        return self.entries

    def save(self) -> Path:
        path = self.output_dir / f"trace_{self.run_id}.jsonl"
        with open(path, "w") as f:
            for entry in self.entries:
                f.write(json.dumps(entry) + "\n")
        return path

    def print_summary(self):
        tool_calls = sum(1 for e in self.entries if e["event"] == "tool_call")
        iters = sum(1 for e in self.entries if e["event"] == "iteration")
        completion = next((e for e in reversed(self.entries) if e["event"] == "completion"), None)
        status = completion.get("status", "?") if completion else "?"
        print(f"\n  {iters} iter  ·  {tool_calls} tool calls  ·  {status}")

    def _log(self, event_type: str, data: dict):
        entry = {"ts": datetime.datetime.now().isoformat(), "event": event_type, **data}
        self.entries.append(entry)


def _truncate(value, max_len: int = 1000) -> str:
    s = str(value)
    return s if len(s) <= max_len else s[:max_len] + "...[truncated]"
