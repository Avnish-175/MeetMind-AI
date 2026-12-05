import json
import logging
import re
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.ai.agent_prompts import build_agent_system_prompt
from app.ai.llm_service import (
    LLMServiceError,
    OllamaConnectionError,
    OllamaModelNotFoundError,
    generate_chat_response,
)
from app.ai.tool_executor import execute_read_tool, stage_write_tool
from app.ai.tool_registry import TOOL_REGISTRY, format_tools_for_prompt
from app.models.chat_message import ChatMessage
from app.models.conversation import Conversation
from app.schemas.agent import (
    AgentChatResponse,
    PendingActionResponse,
    ToolExecutionTrace,
)
from app.services.chat_service import create_conversation, get_user_conversation

logger = logging.getLogger(__name__)

_MAX_AGENT_STEPS = 5


def _extract_json_object(raw_text: str) -> dict[str, Any] | None:
    """Extract a JSON object from an LLM response, stripping optional markdown fences."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    else:
        brace_match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if brace_match:
            cleaned = brace_match.group(0).strip()
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        return None


async def run_agent_turn(
    db: Session,
    user_id: int,
    message: str,
    conversation_id: int | None = None,
) -> AgentChatResponse:
    """Execute an agentic turn: persist user message, run multi-step tool loop, stage writes, persist reply."""
    if conversation_id is not None:
        conversation = get_user_conversation(db, conversation_id, user_id)
        if conversation is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found.",
            )
    else:
        conversation = create_conversation(db=db, user_id=user_id, payload=None)

    clean_message = message.strip()
    user_msg = ChatMessage(
        conversation_id=conversation.id,
        role="user",
        content=clean_message,
        mode="general",
    )
    if conversation.title in ("New Conversation", "New Chat", ""):
        first_line = clean_message.split("\n")[0].strip()
        conversation.title = first_line[:47] + "..." if len(first_line) > 50 else first_line
    conversation.updated_at = func.now()
    db.add(user_msg)
    db.commit()
    db.refresh(user_msg)

    # Load recent conversation history
    history_records = (
        db.query(ChatMessage)
        .filter(ChatMessage.conversation_id == conversation.id)
        .order_by(ChatMessage.created_at.asc(), ChatMessage.id.asc())
        .all()
    )
    llm_messages: list[dict[str, str]] = [
        {"role": rec.role, "content": rec.content}
        for rec in history_records[-8:]
    ]

    system_prompt = build_agent_system_prompt(format_tools_for_prompt())
    tool_traces: list[ToolExecutionTrace] = []
    pending_actions: list[PendingActionResponse] = []
    final_answer = ""
    needs_clarification = False
    validation_retry_used = False

    for _step in range(_MAX_AGENT_STEPS):
        try:
            raw_reply = await generate_chat_response(
                messages=llm_messages,
                system_prompt=system_prompt,
            )
        except (OllamaConnectionError, OllamaModelNotFoundError, LLMServiceError, Exception) as exc:
            logger.error("Agent LLM call failed for user %d: %s", user_id, exc)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Local AI model unavailable. Please ensure Ollama is running. Your message was saved.",
            )

        parsed = _extract_json_object(raw_reply)
        if parsed is None:
            # If the model returned plain text on step 0 for an explicit action request, retry once with strict JSON reminder
            if _step == 0 and any(
                kw in clean_message.lower()
                for kw in ("create a task", "add a task", "create task", "schedule", "create a note", "create note")
            ):
                llm_messages.append({"role": "assistant", "content": raw_reply})
                llm_messages.append(
                    {
                        "role": "user",
                        "content": (
                            "SYSTEM REMINDER: Do not reply with manual instructions. "
                            "Respond ONLY with a valid JSON object: "
                            '{"type": "tool_calls", "calls": [{"tool_name": "...", "arguments": {...}}]}.'
                        ),
                    }
                )
                continue
            final_answer = raw_reply.strip()
            break

        # Normalize single-tool JSON shapes into tool_calls
        if "type" not in parsed and ("tool_name" in parsed or "name" in parsed):
            parsed = {
                "type": "tool_calls",
                "calls": [
                    {
                        "tool_name": parsed.get("tool_name") or parsed.get("name"),
                        "arguments": parsed.get("arguments") or {},
                    }
                ],
            }

        msg_type = parsed.get("type")
        if msg_type == "final":
            final_answer = str(parsed.get("answer") or "").strip()
            needs_clarification = bool(parsed.get("needs_clarification", False))
            break

        if msg_type == "tool_calls" and isinstance(parsed.get("calls"), list):
            calls = parsed["calls"][:5]
            tool_results_for_llm: list[dict[str, Any]] = []

            for call in calls:
                if not isinstance(call, dict):
                    continue
                t_name = str(call.get("tool_name") or "").strip()
                t_args = call.get("arguments")
                if not isinstance(t_args, dict):
                    t_args = {}

                tool_def = TOOL_REGISTRY.get(t_name)
                if tool_def is None:
                    tool_traces.append(
                        ToolExecutionTrace(
                            tool_name=t_name or "unknown",
                            arguments=t_args,
                            status="error",
                            summary=f"Unknown tool '{t_name}'.",
                        )
                    )
                    tool_results_for_llm.append(
                        {"tool_name": t_name, "status": "error", "error": f"Unknown tool '{t_name}'"}
                    )
                    continue

                if tool_def.is_write:
                    ok, summary, pending = stage_write_tool(
                        db=db,
                        user_id=user_id,
                        conversation_id=conversation.id,
                        tool_name=t_name,
                        raw_args=t_args,
                    )
                    if ok and pending is not None:
                        pending_actions.append(PendingActionResponse.model_validate(pending))
                        tool_results_for_llm.append(
                            {
                                "tool_name": t_name,
                                "status": "pending_approval",
                                "action_id": pending.id,
                                "summary": summary,
                            }
                        )
                    else:
                        tool_traces.append(
                            ToolExecutionTrace(
                                tool_name=t_name,
                                arguments=t_args,
                                status="error",
                                summary=summary,
                            )
                        )
                        tool_results_for_llm.append(
                            {"tool_name": t_name, "status": "error", "error": summary}
                        )
                else:
                    ok, summary, result_data = await execute_read_tool(
                        db=db,
                        user_id=user_id,
                        tool_name=t_name,
                        raw_args=t_args,
                    )
                    tool_traces.append(
                        ToolExecutionTrace(
                            tool_name=t_name,
                            arguments=t_args,
                            status="success" if ok else "error",
                            summary=summary,
                            result=result_data,
                        )
                    )
                    tool_results_for_llm.append(
                        {
                            "tool_name": t_name,
                            "status": "success" if ok else "error",
                            "summary": summary,
                            "result": result_data,
                        }
                    )

            llm_messages.append({"role": "assistant", "content": raw_reply})
            has_validation_error = any(
                item.get("status") == "error"
                and str(item.get("summary") or item.get("error") or "").startswith(
                    "Invalid arguments for "
                )
                for item in tool_results_for_llm
            )
            results_payload = "TOOL_RESULTS:\n" + json.dumps(tool_results_for_llm, default=str)
            if has_validation_error:
                if not validation_retry_used:
                    validation_retry_used = True
                    results_payload += (
                        "\n\nSYSTEM CORRECTION: One or more tool calls failed argument validation. "
                        "You have ONE retry: use the exact argument schema from AVAILABLE TOOLS, "
                        "never pass placeholders like 'latest_meeting_id', 'latest', or 'null' for "
                        "integer IDs. If `search_meetings` already returned meeting records above, "
                        "extract the integer `id` field from those results and pass it as an integer; "
                        "otherwise call ONLY `search_meetings` first."
                    )
                else:
                    results_payload += (
                        "\n\nSYSTEM NOTICE: Argument validation failed again. Do NOT retry the invalid "
                        "tool call; respond with type='final' explaining what is missing or asking the user."
                    )
            llm_messages.append(
                {
                    "role": "user",
                    "content": results_payload,
                }
            )
            continue

        # Unrecognized JSON shape
        final_answer = raw_reply.strip()
        break

    if not final_answer:
        if pending_actions:
            final_answer = "I have prepared the requested action(s) below. Please review and approve or reject them."
        else:
            final_answer = "I completed checking your workspace."

    assistant_msg = ChatMessage(
        conversation_id=conversation.id,
        role="assistant",
        content=final_answer,
        mode="general",
    )
    conversation.updated_at = func.now()
    db.add(assistant_msg)
    db.commit()

    return AgentChatResponse(
        conversation_id=conversation.id,
        answer=final_answer,
        tool_executions=tool_traces,
        pending_actions=pending_actions,
        needs_clarification=needs_clarification,
    )
