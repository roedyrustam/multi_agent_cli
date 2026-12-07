import json
import os
from typing import Callable, Optional
import litellm
from litellm import completion_cost
from skills_parser import load_skill
from tools.core_tools import AVAILABLE_TOOLS_MAP, MUTATING_TOOLS, get_tools_schema

# Prevent provider errors when frontier models receive optional params they ignore
litellm.drop_params = True


class Agent:
    def __init__(
        self,
        config: dict,
        skills_dir: str = "skills",
        enable_tools: bool = True,
        max_loops: Optional[int] = None,
        on_tool_call: Optional[Callable[[str, dict], None]] = None,
        confirm_tool_call: Optional[Callable[[str, dict], bool]] = None,
        max_tool_output_chars: int = 16000,
    ):
        self.name = config.get("name", "Unnamed Agent")
        self.role = config.get("role", "AI Assistant")
        self.description = config.get("description", "")

        raw_model = config.get("model", "default")
        if raw_model == "default":
            self.model = os.getenv("DEFAULT_MODEL", "gemini/gemini-2.5-flash")
        else:
            self.model = raw_model

        self.reasoning_effort = config.get("reasoning_effort", None)
        self.enable_tools = enable_tools
        self.allowed_tools = config.get("tools", None)
        self.tools_schema = (
            get_tools_schema(self.allowed_tools) if self.enable_tools else []
        )
        self.max_loops = max_loops or config.get("max_loops", 10)
        self.on_tool_call = on_tool_call
        self.confirm_tool_call = confirm_tool_call
        self.max_tool_output_chars = max_tool_output_chars

        # Load skills and build system prompt
        self.skills = config.get("skills", [])
        self.system_prompt = self._build_system_prompt(skills_dir)

        # Tracking
        self.total_tokens = 0
        self.total_cost = 0.0
        self.last_reasoning = ""

        # Conversation history
        self.messages = [{"role": "system", "content": self.system_prompt}]

    def _build_system_prompt(self, skills_dir: str) -> str:
        prompt = f"You are a {self.role}. {self.description}\n\n"

        if self.skills:
            prompt += (
                "You have been equipped with the following specialized skills. "
                "Follow their instructions strictly:\n"
            )
            for skill_name in self.skills:
                skill_content = load_skill(skill_name)
                prompt += skill_content

        return prompt

    def reset_history(self):
        """Clear conversation history while preserving the system prompt."""
        self.messages = [{"role": "system", "content": self.system_prompt}]
        self.last_reasoning = ""

    @staticmethod
    def _serialize_assistant_message(message) -> dict:
        """Convert a LiteLLM message object with tool_calls into a plain dict."""
        serialized_calls = []
        for tc in message.tool_calls:
            serialized_calls.append(
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                }
            )
        return {
            "role": "assistant",
            "content": getattr(message, "content", None) or "",
            "tool_calls": serialized_calls,
        }

    def chat(self, user_input: str) -> str:
        self.messages.append({"role": "user", "content": user_input})

        try:
            for _ in range(self.max_loops):
                completion_kwargs = {
                    "model": self.model,
                    "messages": self.messages,
                }
                if self.tools_schema:
                    completion_kwargs["tools"] = self.tools_schema
                if self.reasoning_effort:
                    completion_kwargs["reasoning_effort"] = self.reasoning_effort

                response = litellm.completion(**completion_kwargs)

                # Track tokens and cost
                usage = getattr(response, "usage", None)
                if usage:
                    self.total_tokens += getattr(usage, "total_tokens", 0)

                try:
                    self.total_cost += completion_cost(completion_response=response)
                except Exception:
                    pass

                message = response.choices[0].message
                reasoning = getattr(message, "reasoning_content", None)
                if reasoning:
                    self.last_reasoning = reasoning

                # Check for tool calls
                if not getattr(message, "tool_calls", None):
                    reply = message.content or ""
                    self.messages.append({"role": "assistant", "content": reply})
                    return reply

                # Handle tool calls
                self.messages.append(self._serialize_assistant_message(message))
                for tool_call in message.tool_calls:
                    func_name = tool_call.function.name
                    try:
                        args = json.loads(tool_call.function.arguments or "{}")
                        if self.allowed_tools is not None and func_name not in self.allowed_tools:
                            result = f"Error: Tool '{func_name}' is not permitted for agent '{self.name}'."
                        elif func_name in AVAILABLE_TOOLS_MAP:
                            if (
                                self.confirm_tool_call
                                and func_name in MUTATING_TOOLS
                                and not self.confirm_tool_call(func_name, args)
                            ):
                                result = f"Tool '{func_name}' execution denied by user in safe mode."
                            else:
                                if self.on_tool_call:
                                    self.on_tool_call(func_name, args)
                                func = AVAILABLE_TOOLS_MAP[func_name]
                                result = str(func(**args))
                        else:
                            result = f"Error: Tool '{func_name}' not found."
                    except Exception as e:
                        result = f"Error parsing/executing tool '{func_name}': {str(e)}"

                    if len(result) > self.max_tool_output_chars:
                        result = (
                            result[: self.max_tool_output_chars]
                            + "\n... (tool output truncated to protect context window)"
                        )

                    self.messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "name": func_name,
                            "content": result,
                        }
                    )

            return f"Agent stopped after reaching maximum tool call loops ({self.max_loops})."

        except Exception as e:
            return f"Error during completion: {str(e)}"
