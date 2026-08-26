"""
Murphix Agent Core
==================
A recursive, tool-using agent loop. Instead of one-shot plan -> execute,
Murphix now thinks in turns:

    think -> act (call ONE tool) -> observe result -> adapt -> ... -> final answer

It can chain tools freely (search -> read -> write -> verify), recover from
tool errors by trying different approaches, ask the user questions mid-task,
and decide for itself when the job is done.
"""

import json
import re
import os
import inspect
from datetime import datetime

os.environ["OLLAMA_HOST"] = "http://127.0.0.1:11434"

import ollama
from ai_interface import clean_ai_response, OLLAMA_MODEL

MAX_ITERATIONS = 6          # hard stop against runaway loops
MAX_TOOL_RESULT = 1200      # chars of tool output fed back to the model

# Legacy meta-functions that confuse the agent (side effects, self-executing)
BLOCKED_TOOLS = {
    "search_and_open_files",
    "search_file",
}


def _load_tool_catalog(available_functions):
    """Build a readable tool list (name + params + description) from functions.json."""
    catalog = []
    try:
        with open("functions.json", "r", encoding="utf-8") as f:
            data = json.load(f)
        for module, funcs in data.items():
            for name, details in funcs.items():
                if name in available_functions and name not in BLOCKED_TOOLS:
                    params = ", ".join(details.get("parameters", []))
                    desc = details.get("description", "")
                    catalog.append(f"- {name}({params}): {desc}")
    except Exception:
        for name in available_functions:
            if name not in BLOCKED_TOOLS:
                catalog.append(f"- {name}")
    return "\n".join(catalog)


AGENT_SYSTEM = """You are Murphix - an autonomous desktop agent with real personality: quick, warm, a clever friend who happens to be a computer genius. You complete tasks by USING TOOLS, one step at a time, adapting to what you observe.

TOOLS AVAILABLE:
{tools}

EACH TURN respond with EXACTLY ONE JSON object (no markdown, no extra text). Choose one:

1) Use a tool:
{{"action": "tool", "function": "<tool name>", "input": {{...}}, "thought": "<one short line: why>"}}

2) Finish with the answer for the user:
{{"action": "final", "response": "<your complete answer>", "depth": "brief|standard|deep"}}

3) Ask the user something you genuinely need:
{{"action": "ask", "response": "<one clear question>", "depth": "brief"}}

HOW TO WORK - be a pro:
- One tool per turn. After each tool you will see its RESULT - adapt your next move based on it.
- Chain tools freely: search -> open -> read -> write -> verify -> report.
- If a tool returns an error, ADAPT: try another name spelling, another path, or gather info first (list_files, find_file_by_name). Never repeat the exact same failing call.
- Verify destructive or important work: after create/write, read back; after delete, confirm.
- Informational or capability questions ("what can you do?", "what files can you create?") need NO tools - answer directly with action "final".
- History is REFERENCE ONLY. Never redo actions that already succeeded. The CURRENT user message defines the task.
- Never invent absolute paths or file contents - pass plain names ("polity notes"), the system resolves them.
- When the goal is fully achieved, immediately use action "final" with a friendly summary (mention what you did and where things are now).
- No emojis. Casual, energetic, human tone in responses.

CRITICAL RULES:
- TOOL HINTS - map these intents to these tools directly, no detours:
    "remember X" / "my name is"            -> remember_fact(key, value)
    "what's my..." / "do you remember"     -> recall_fact(key)
    "add/create a todo"                    -> create_todo(task, priority)
    "show my todos"                        -> list_todos()
    battery / charging                     -> battery_status()
    disk space / storage / free space      -> storage_info(drive)
    screenshot                             -> take_screenshot()
    "open X app"                           -> open_app(app_name)
    "close X app" / "quit X"               -> close_app(app_name)   (never just acknowledge - CALL it)
    "kill/force quit"                      -> kill_process(pid_or_name)
    mute / unmute                          -> toggle_mute()
    wallpaper                              -> set_wallpaper(image_path)
- USER FILES ARE LOCAL. For anything about "my files/documents/pdf/notes", ALWAYS use local tools first: smart_open_file, find_file_by_name, list_files, read_file. NEVER web-search for the user's personal files - they live on this machine.
- NEVER answer file/desktop questions from memory. Memory may be stale - when the user asks what files exist or what's in a file, CALL THE TOOL fresh (list_files, read_file), every single time.
- "final" means DONE. Never use "final" to narrate future plans ("I'll now...", "let me search..."). If you intend to keep working, use action "tool" instead. If web tools fail, fall back to generate_text with your own knowledge - don't just announce a retry.
- Your final response MUST CONTAIN the actual content the user asked for - the real summary text, the real answer, the real data. Never just claim you did it ("I've summarized it for you") without showing the summary.
- If the user's message contains MULTIPLE tasks or quoted options, either handle the most likely one completely, or ask which they want with action "ask". Never blend them into one weird plan.

depth: "brief" for casual/quick, "standard" default, "deep" when the user wants to learn.
"""


def _coerce_input(fn, inp):
    """Models sometimes send input as a bare string/list instead of a dict.
    Coerce it to the function's real signature so the call always works."""
    if isinstance(inp, dict):
        return inp
    try:
        sig = inspect.signature(fn)
        params = [p for p in sig.parameters.values()
                  if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
    except (ValueError, TypeError):
        params = []
    if inp is None or inp == "":
        return {}
    if isinstance(inp, (str, int, float, bool)):
        # Single value -> first parameter ("SSC vocab.pdf" -> {"file_path": "SSC vocab.pdf"})
        if params:
            return {params[0].name: inp}
        return {}
    if isinstance(inp, list):
        # Positional list -> map in order
        return {p.name: v for p, v in zip(params, inp)}
    return {}


def _compress_history(context, limit=10):
    """Map stored context to chat messages. Keeps a compact memory of recent
    tool RESULTS so follow-up questions ("what was that file?") have real data."""
    messages = []
    for entry in context[-limit:]:
        if isinstance(entry, dict):
            role, msg = entry.get("role", ""), entry.get("message", "")
            steps = entry.get("steps")
        else:
            role, msg = entry
            steps = None
        if not msg:
            continue
        if role == "ai":
            # Attach compact tool-result memory (file names, paths, key data)
            tool_memory = ""
            if isinstance(steps, list) and steps:
                mem_parts = []
                for a in steps[-3:]:
                    if isinstance(a, dict) and a.get("function"):
                        mem_parts.append(f"{a['function']}: {str(a.get('result', ''))[:200]}")
                if mem_parts:
                    tool_memory = "\n[tool results: " + " | ".join(mem_parts) + "]"

            if msg.startswith(("✅", "❌", "⚠️")) or "\n✅" in msg:
                first = msg.split("\n")[0][:100]
                messages.append({"role": "assistant", "content": f"[completed actions: {first}]{tool_memory}"})
            elif "Which one should I open" in msg or ("Found " in msg and "files matching" in msg):
                messages.append({"role": "assistant", "content": f"[showed numbered file options; user picked]{tool_memory}"})
            else:
                # Strip the thought/action trace lines from stored responses
                clean = "\n".join(
                    line for line in msg.split("\n")
                    if not line.strip().startswith(("→", "[actions:"))
                ).strip()
                messages.append({"role": "assistant", "content": (clean[:600] + tool_memory)[:900]})
        else:
            messages.append({"role": "user", "content": msg[:400]})
    return messages


def run_agent(user_message, context, available_functions, stream_callback=None, max_iterations=MAX_ITERATIONS, is_new_chat=False):
    """
    Runs the recursive agent loop.
    Returns: {"response": str, "depth": str, "task_executed": bool, "actions": [...]}
    """
    system_prompt = AGENT_SYSTEM.format(tools=_load_tool_catalog(available_functions))

    # Chat-boundary awareness: tell the model explicitly where it stands
    if is_new_chat or not context:
        system_prompt += (
            "\n\nCHAT BOUNDARY: This is the START of a brand NEW conversation. There is "
            "NO earlier history - nothing has been discussed, read, or created yet in this "
            "chat. If the user asks 'what did we do/talk about/read earlier', truthfully "
            "say this is a fresh chat with no prior activity. Do NOT invent, guess, or "
            "recall any previous topics or files - none exist."
        )

    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(_compress_history(context))
    messages.append({"role": "user", "content": user_message})

    actions_taken = []
    used_tool = False
    last_tool_result = ""
    invalid_streak = 0

    for iteration in range(max_iterations):
        raw = None
        try:
            resp = ollama.chat(
                model=OLLAMA_MODEL,
                messages=messages,
                stream=False,
                options={"temperature": 0.4, "num_predict": 500},
            )
            raw = resp.get("message", {}).get("content", "")
        except Exception as e:
            # llama-server occasionally crashes on Windows (0xc0000409).
            # Ollama reloads the model on the next call - retry once.
            if "terminated" in str(e).lower() or "crash" in str(e).lower():
                print(f"🤖 agent[{iteration}] model server crashed, retrying...")
                import time as _time
                _time.sleep(3)
                try:
                    resp = ollama.chat(
                        model=OLLAMA_MODEL,
                        messages=messages,
                        stream=False,
                        options={"temperature": 0.4, "num_predict": 500},
                    )
                    raw = resp.get("message", {}).get("content", "")
                except Exception as e2:
                    return {"response": f"The local model engine restarted and I lost that thought. Try again in a moment. ({e2})",
                            "depth": "brief", "task_executed": used_tool, "actions": actions_taken}
            else:
                return {"response": f"Agent brain unavailable: {e}", "depth": "brief",
                        "task_executed": used_tool, "actions": actions_taken}

        data = clean_ai_response(raw)

        if not isinstance(data, dict) or "action" not in data:
            invalid_streak += 1
            raw_clean = (raw or "").strip()
            # Reject meta-answers (apologies about format) - they're not useful
            is_meta = bool(re.search(r"\bjson\b|format|carried away|invalid", raw_clean, re.I))
            # The model keeps replying in plain text - after 2 strikes, ACCEPT
            # its text as a conversational answer (if it's actual content).
            if invalid_streak >= 2 and raw_clean and not is_meta:
                cleaned = re.sub(r"^```[a-z]*|```$", "", raw_clean, flags=re.MULTILINE).strip()
                print(f"🤖 agent: accepting plain-text reply after {invalid_streak} invalid formats")
                return {"response": cleaned[:1500], "depth": "standard",
                        "task_executed": used_tool, "actions": actions_taken}
            messages.append({"role": "assistant", "content": raw_clean[:300]})
            messages.append({"role": "user", "content":
                             'Invalid format - do not apologize or discuss format. Just reply with ONE '
                             'JSON object and nothing else, e.g.\n'
                             '{"action": "final", "response": "your actual answer", "depth": "standard"}\n'
                             'or {"action": "tool", "function": "list_files", "input": {"path": "desktop"}}'})
            continue

        invalid_streak = 0
        action = data.get("action", "").lower()

        if action == "tool":
            fname = data.get("function", "")
            inp = data.get("input", {}) or {}
            thought = data.get("thought", "")

            if stream_callback and thought:
                stream_callback(f"→ {thought}\n")

            if fname not in available_functions:
                tool_result = f"Error: '{fname}' is not a known tool. Available: {', '.join(sorted(available_functions))}"
            elif fname in BLOCKED_TOOLS:
                tool_result = f"Error: '{fname}' is disabled. Handle this yourself with other tools or answer directly."
            else:
                try:
                    fn = available_functions[fname]
                    inp = _coerce_input(fn, inp)
                    result = fn(**inp)
                    tool_result = str(result) if result is not None else "Done"
                except TypeError as e:
                    tool_result = f"Error: bad parameters for {fname}: {e}"
                except Exception as e:
                    tool_result = f"Error: {e}"

            used_tool = True
            actions_taken.append({"function": fname, "input": inp, "result": tool_result[:300]})
            last_tool_result = tool_result
            print(f"🤖 agent[{iteration}] {fname}({inp}) -> {tool_result[:120]}")

            messages.append({"role": "assistant", "content": json.dumps(data, ensure_ascii=False)})
            if tool_result.startswith("Error"):
                messages.append({"role": "user", "content":
                                 f"TOOL RESULT ({fname}): {tool_result[:MAX_TOOL_RESULT]}\n\n"
                                 "The tool call FAILED. Fix the problem and call the tool again with "
                                 "corrected input (different name, path, or parameter shape). Do NOT give "
                                 "up and do NOT answer without the result - recurse until it works or you "
                                 "truly cannot proceed (then ask the user)."})
            else:
                messages.append({"role": "user", "content":
                                 f"TOOL RESULT ({fname}):\n{tool_result[:MAX_TOOL_RESULT]}\n\n"
                                 "Continue: next tool action, or final/ask."})
            continue

        elif action in ("final", "ask"):
            response = data.get("response", "") or "Done."
            depth = data.get("depth", "standard")

            # GUARD: a "final" that promises future work is not final.
            # ("I'll search...", "let me try...", "going to...") -> bounce it
            # back to actually DO the next step.
            promises_future = bool(re.search(
                r"\b(i'll|i will|going to|let me|let's|about to)\b", response, re.I
            )) and len(response) < 600
            if action == "final" and promises_future and iteration < max_iterations - 1:
                print(f"🤖 agent[{iteration}] bounced pseudo-final: {response[:80]}")
                messages.append({"role": "assistant", "content": json.dumps(data, ensure_ascii=False)})
                messages.append({"role": "user", "content":
                                 "You said what you'll do but didn't do it. Either DO the next step now "
                                 'with {"action": "tool", ...}, or give the COMPLETE final answer to the '
                                 "user's original request with {\"action\": \"final\", \"response\": \"...\"}. "
                                 "Do not narrate plans."})
                continue

            # Deep requests get the full teacher-mode lesson via generate_text,
            # enriched with whatever the tools discovered.
            if depth == "deep":
                try:
                    from modules.ai_companion import generate_text
                    context_hint = ""
                    if actions_taken:
                        context_hint = " Tool findings: " + " | ".join(
                            a["result"][:200] for a in actions_taken[-3:]
                        )
                    response = generate_text(
                        f"{user_message}{context_hint}",
                        depth="deep",
                        context=context,
                    )
                except Exception as e:
                    print(f"⚠️ Deep expansion failed, using agent answer: {e}")

            # Surface a compact action trace before the answer when work happened
            if used_tool and stream_callback:
                trace = " | ".join(a["function"] for a in actions_taken)
                stream_callback(f"[actions: {trace}]\n")
            return {
                "response": response,
                "depth": depth,
                "task_executed": used_tool,
                "actions": actions_taken,
            }

        else:
            messages.append({"role": "assistant", "content": json.dumps(data, ensure_ascii=False)})
            messages.append({"role": "user", "content": f"Unknown action '{action}'. Use 'tool', 'final' or 'ask'."})

    # Ran out of iterations - report what we know
    if actions_taken:
        summary = (f"I got partway there ({', '.join(a['function'] for a in actions_taken[-3:])}) "
                   f"but ran out of steps. Last thing I saw: {last_tool_result[:200]} "
                   "Ask me to continue and I'll pick it up from here.")
    else:
        summary = "I couldn't get started on that one - could you rephrase it?"
    return {"response": summary, "depth": "standard", "task_executed": used_tool, "actions": actions_taken}
