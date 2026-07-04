import json
import re
import anthropic

MODEL = "claude-opus-4-8"

_PLAN_SYSTEM = """\
You are a planning agent. Given a goal and available tools, produce a step-by-step
execution plan as a JSON array. Each element must have:
  - "step_id": integer starting at 1
  - "description": concise description of what this step does
  - "tool": tool name to call (string), or null for analysis/synthesis steps
  - "notes": important conditions or edge cases to watch for

Return ONLY valid JSON — no explanation, no markdown fences.
"""

_REPLAN_SYSTEM = """\
You are a replanning agent. The original plan hit a problem. Given the original goal,
completed steps so far, and the reason for replanning, produce a REVISED plan
as a JSON array for REMAINING steps only.

Each element: {"step_id": int, "description": str, "tool": str|null, "notes": str}

Return ONLY valid JSON.
"""


def generate_plan(client: anthropic.Anthropic, goal: str, tool_names: list[str]) -> list[dict]:
    resp = client.messages.create(
        model=MODEL,
        max_tokens=800,
        system=_PLAN_SYSTEM,
        messages=[{
            "role": "user",
            "content": (
                f"Goal: {goal}\n\n"
                f"Available tools: {json.dumps(tool_names)}\n\n"
                "Generate the plan."
            ),
        }],
    )
    raw = _extract_text(resp)
    return _parse_json_list(raw, fallback_goal=goal)


def replan(
    client: anthropic.Anthropic,
    goal: str,
    completed_steps: list[dict],
    failure_reason: str,
    tool_names: list[str],
) -> list[dict]:
    history = json.dumps(
        [{"step_id": s.get("step_id"), "description": s.get("description")} for s in completed_steps],
        indent=2,
    )
    resp = client.messages.create(
        model=MODEL,
        max_tokens=800,
        system=_REPLAN_SYSTEM,
        messages=[{
            "role": "user",
            "content": (
                f"Original goal: {goal}\n\n"
                f"Completed steps:\n{history}\n\n"
                f"Failure reason: {failure_reason}\n\n"
                f"Available tools: {json.dumps(tool_names)}\n\n"
                "Produce the revised plan for remaining steps."
            ),
        }],
    )
    raw = _extract_text(resp)
    return _parse_json_list(raw, fallback_goal=goal)


def _extract_text(resp) -> str:
    for block in resp.content:
        if hasattr(block, "text"):
            return block.text
    return "[]"


def _parse_json_list(raw: str, fallback_goal: str) -> list[dict]:
    raw = re.sub(r"```(?:json)?", "", raw).strip()
    try:
        data = json.loads(raw)
        if isinstance(data, list):
            return data
    except json.JSONDecodeError:
        pass
    return [{"step_id": 1, "description": fallback_goal, "tool": None, "notes": "Plan parsing failed — proceed adaptively"}]
