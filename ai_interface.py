import json
import os
import re
import subprocess
from string import Template
from datetime import datetime

# Force IPv4 loopback for the Ollama client connection.
# NOTE: A global OLLAMA_HOST=0.0.0.0 (used for LAN serving) makes the
# Python client try to CONNECT to 0.0.0.0, which fails on Windows,
# so we override it unconditionally before importing ollama.
os.environ["OLLAMA_HOST"] = "http://127.0.0.1:11434"

import ollama  # For direct streaming

import ollama  # For direct streaming

FUNCTIONS_JSON = "functions.json"
AI_RESPONSE_FILE = "ai_response.json"
OLLAMA_MODEL = "gemma3:latest"  # Using installed Gemma 3 model

def load_function_descriptions():
    with open(FUNCTIONS_JSON, "r") as file:
        data = json.load(file)

    # Flatten it: {"generate_text": ["query"], "copy_to_clipboard": ["text"]}
    return {
        func_name: details["parameters"]
        for module in data.values()
        for func_name, details in module.items()
    }

def call_ai_model(prompt):
    """
    Calls the Ollama AI model and returns raw text response.
    """
    try:
        response = ollama.chat(
            model=OLLAMA_MODEL,
            messages=[{"role": "user", "content": prompt}],
            stream=False
        )
        return response.get("message", {}).get("content", "").strip()
    except Exception as e:
        print(f"❌ AI Model Error: {e}")
        return None


def stream_ai_response(prompt):
    """
    Real-time streaming from Ollama - yields tokens as they're generated.
    """
    try:
        stream = ollama.chat(
            model=OLLAMA_MODEL,
            messages=[{"role": "user", "content": prompt}],
            stream=True
        )
        for chunk in stream:
            content = chunk.get("message", {}).get("content", "")
            if content:
                yield content
    except Exception as e:
        yield f"Error: {str(e)}"



def stream_ai_model(prompt):
    """
    Streams output from Ollama model line by line using Popen.
    Yields chunks as they arrive.
    """
    try:
        process = subprocess.Popen(
            ["ollama", "run", OLLAMA_MODEL, prompt],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1
        )
        
        for line in iter(process.stdout.readline, ''):
            if line:
                yield line
        
        process.wait()
    except Exception as e:
        print(f"❌ Stream Error: {e}")
        yield ""


def extract_steps_incrementally(accumulated_text):
    """
    Try to extract complete step objects from accumulated JSON text.
    Returns (list of complete steps, remaining text).
    """
    steps = []
    text = accumulated_text
    
    # Look for complete step objects: {"step": N, "function": "...", ...}
    step_pattern = r'\{\s*"step"\s*:\s*\d+\s*,\s*"function"\s*:\s*"[^"]+"\s*(?:,\s*"input"\s*:\s*\{[^}]*\})?\s*\}'
    
    matches = list(re.finditer(step_pattern, text))
    for match in matches:
        try:
            step_obj = json.loads(match.group())
            steps.append(step_obj)
        except json.JSONDecodeError:
            pass
    
    return steps



def _repair_json_fragment(frag: str):
    """Repair common LLM JSON mistakes: unclosed braces/brackets, trailing
    commas, and MISMATCHED closers (e.g. ']' used to close an '{' object)."""
    result = []
    stack = []
    in_string = False
    escape = False
    for ch in frag:
        if escape:
            result.append(ch)
            escape = False
            continue
        if ch == "\\" and in_string:
            result.append(ch)
            escape = True
            continue
        if ch == '"':
            in_string = not in_string
            result.append(ch)
            continue
        if in_string:
            result.append(ch)
            continue
        if ch in "{[":
            stack.append(ch)
            result.append(ch)
        elif ch in "}]":
            expected = "{" if ch == "}" else "["
            if stack and stack[-1] == expected:
                stack.pop()
                result.append(ch)
            else:
                # Mismatched closer - drop it and keep the correct stack
                continue
        else:
            result.append(ch)
    repaired = "".join(result)
    if in_string:
        repaired += '"'
    # Kill trailing commas before ANY closer, anywhere: [1, 2,] / {"a": 1,}
    repaired = re.sub(r",\s*([}\]])", r"\1", repaired)
    while stack:
        repaired = repaired.rstrip().rstrip(",")
        repaired += "}" if stack.pop() == "{" else "]"
    return repaired


def clean_ai_response(response_text):
    """
    Cleans raw AI response by removing backticks, `json`, and ensuring valid JSON.
    Includes auto-repair for unclosed braces and trailing commas.
    """
    if not isinstance(response_text, str) or not response_text.strip():
        print("❌ AI returned no valid text (None/empty).")
        return None

    # Remove markdown-style JSON formatting (`json ... `)
    response_text = re.sub(r"```json|```", "", response_text).strip()

    # Try parsing as-is first
    try:
        return json.loads(response_text)
    except json.JSONDecodeError:
        pass

    # Model may wrap JSON in prose - extract from first '{' to last '}'
    start, end = response_text.find("{"), response_text.rfind("}")
    if start != -1 and end > start:
        fragment = response_text[start:end + 1]
        try:
            return json.loads(fragment)
        except json.JSONDecodeError:
            pass
        # Auto-repair: unclosed braces, trailing commas, unterminated strings
        try:
            repaired = _repair_json_fragment(fragment)
            obj = json.loads(repaired)
            print("🔧 Repaired malformed AI JSON automatically.")
            return obj
        except (json.JSONDecodeError, Exception) as e:
            print(f"❌ Repair attempt failed: {e}")

    print("❌ AI response was not valid JSON.")
    return None


def generate_task_steps(command, available_functions, context=None):
    """Generate task steps from user command with conversation context"""
    
    context_prompt = ""
    if context:
        # Small local models anchor badly on long, action-heavy histories.
        # Keep it short and compress completed task results to one-liners.
        context_to_send = context[-12:]
        conversation_json = []
        
        for i, entry in enumerate(context_to_send):
            # Handle both old tuple format and new dict format
            if isinstance(entry, dict):
                role = entry.get("role", "unknown")
                message = entry.get("message", "")
                timestamp = entry.get("timestamp", "")
                task = entry.get("task")
                steps = entry.get("steps")
            else:
                # Old tuple format (role, message)
                role, message = entry
                timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                task = None
                steps = None

            # Collapse long candidate lists - they anchor the model onto OLD
            # search terms (e.g. re-searching "vocabulary words" when the user
            # just asked for "polity notes").
            if role == "ai" and isinstance(message, str) and (
                "Which one should I open" in message
                or ("Found " in message and "files matching" in message)
            ):
                message = "[Showed numbered file options to the user; user picked one]"

            msg_obj = {
                "index": i + 1,
                "role": role,
                "message": message,
                "timestamp": timestamp,
                "task": task,
                "steps": steps
            }
            conversation_json.append(msg_obj)
        
        context_prompt = "\n**CONVERSATION HISTORY (JSON format - 50 messages with tasks):**\n```json\n" + json.dumps(conversation_json, indent=2) + "\n```\n"

    # Load full function definitions from functions.json
    function_defs = load_function_descriptions()
    # Format functions with parameters for clarity
    func_list = "\n".join([f"- {name}({', '.join(params)})" for name, params in function_defs.items()])

    # Read prompt template from file
    with open("prompt_template.txt", "r", encoding="utf-8") as f:
        prompt_template = Template(f.read())
    
    prompt = prompt_template.substitute(
        context_prompt=context_prompt,
        command=command,
        func_list=func_list,
    )



    # Print the full prompt for debugging
    print("\n===== AI PROMPT SENT TO MODEL =====\n")
    print(prompt)
    print("\n===== END OF PROMPT =====\n")


    # 🔹 Send request to AI model
    ai_response = call_ai_model(prompt)

    # 🔹 Clean and parse AI response
    task_data = clean_ai_response(ai_response)

    # 🔹 Retry if JSON is invalid (max 3 attempts to avoid infinite loop)
    max_retries = 3
    for attempt in range(max_retries):
        if task_data is not None:
            break
        print(f"🔄 Retrying AI request... (attempt {attempt + 1}/{max_retries})")
        ai_response = call_ai_model(prompt)
        task_data = clean_ai_response(ai_response)

    # 🔹 Fallback if AI never returned valid JSON
    if task_data is None:
        print("❌ Failed to get valid JSON after retries. Using fallback response.")
        return {
            "task": command,
            "response": "I couldn't parse a structured plan for that. Could you rephrase your request?",
            "steps": []
        }

    # 🔹 Defensive: some models wrap the plan in a JSON array - unwrap it
    if isinstance(task_data, list):
        task_data = next((item for item in task_data if isinstance(item, dict)), None)
        if task_data is None:
            return {
                "task": command,
                "response": "I couldn't structure a plan for that. Could you rephrase?",
                "steps": []
            }

    # Save response for debugging
    with open(AI_RESPONSE_FILE, "w") as file:
        json.dump(task_data, file, indent=4)

    print("\n✅ AI Response saved to ai_response.json\n")
    return task_data


def stream_generate_task_steps(command, available_functions, context=None):
    """
    Streaming version - yields each step as soon as it's detected.
    Allows execution to start before full AI response is complete.
    """
    context_prompt = ""
    if context:
        context_to_send = context[-10:]  # Reduced for speed
        conversation = []
        for role, msg in context_to_send:
            short_msg = msg[:100] + "..." if len(msg) > 100 else msg
            if role == "user":
                conversation.append(f"User: {short_msg}")
            elif role == "ai":
                conversation.append(f"AI: {short_msg}")
        context_prompt = "\n**Recent context:**\n" + "\n".join(conversation) + "\n"

    # Simplified prompt for faster response
    prompt = f"""You are an AI task parser. Convert user input to JSON steps using available functions.

{context_prompt}
**User Input:** {command}

**Available Functions:** {list(available_functions.keys())}

**Output ONLY valid JSON:**
{{"task": "description", "steps": [{{"step": 1, "function": "name", "input": {{}}}}]}}
"""
    
    print(f"\n🔄 Streaming task parse for: {command}")
    
    accumulated = ""
    yielded_steps = set()
    task_info = {"task": command, "steps": []}
    
    for chunk in stream_ai_model(prompt):
        accumulated += chunk
        
        # Try to extract steps from accumulated text
        steps = extract_steps_incrementally(accumulated)
        
        for step in steps:
            step_id = step.get("step", 0)
            if step_id not in yielded_steps:
                yielded_steps.add(step_id)
                task_info["steps"].append(step)
                print(f"⚡ Step {step_id} detected: {step.get('function')}")
                yield step
    
    # Try final parse of complete response
    try:
        cleaned = re.sub(r"```json|```", "", accumulated).strip()
        final_data = json.loads(cleaned)
        if "steps" in final_data:
            for step in final_data["steps"]:
                step_id = step.get("step", 0)
                if step_id not in yielded_steps:
                    yielded_steps.add(step_id)
                    print(f"⚡ Final step {step_id}: {step.get('function')}")
                    yield step
    except:
        pass
    
    print(f"✅ Streaming complete: {len(yielded_steps)} steps")
