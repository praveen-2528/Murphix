import json
import re
import subprocess

FUNCTIONS_JSON = "functions.json"
AI_RESPONSE_FILE = "ai_response.json"
OLLAMA_MODEL = "gemma3:latest"  # Using installed Phi-3 model

def load_function_descriptions():
    with open(FUNCTIONS_JSON, "r") as file:
        data = json.load(file)

    # Flatten it: {"generate_text": ["query"], "copy_to_clipboard": ["text"]}
    return {
        func_name: details["parameters"]
        for module in data.values()
        for func_name, details in module.items()
    }

import ollama  # For direct streaming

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



def clean_ai_response(response_text):
    """
    Cleans raw AI response by removing backticks, `json`, and ensuring valid JSON.
    """
    # Remove markdown-style JSON formatting (`json ... `)
    response_text = re.sub(r"```json|```", "", response_text).strip()

    try:
        return json.loads(response_text)
    except json.JSONDecodeError as e:
        print(f"❌ AI response was not valid JSON. Retrying...\nError: {e}")
        return None


def generate_task_steps(command, available_functions, context=None):
    context_prompt = ""
    if context:
        # Use up to 10 previous pairs for speed
        context_to_send = context[-20:]
        conversation = []
        for role, msg in context_to_send:
            short_msg = msg[:100] + "..." if len(msg) > 100 else msg
            if role == "user":
                conversation.append(f"User: {short_msg}")
            elif role == "ai":
                conversation.append(f"AI: {short_msg}")
        context_prompt = "\n**Recent conversation:**\n" + "\n".join(conversation) + "\n"

    # Load full function definitions from functions.json
    function_defs = load_function_descriptions()
    # Format functions with parameters for clarity
    func_list = "\n".join([f"- {name}({', '.join(params)})" for name, params in function_defs.items()])
    
    prompt = f"""You are Murphix, an AI assistant from Murphix Labs. Parse the user input and respond.

{context_prompt}

**User Input:** {command}

**Available Functions with Parameters:**
{func_list}

**IMPORTANT: Return ONLY valid JSON in this exact format:**


For QUESTIONS/CONVERSATION (no action needed):
{{
    "task": "conversation",
    "response": "Your helpful answer here. Be friendly and concise.",
    "steps": []
}}

For SYSTEM ACTIONS (like volume, brightness, files):
{{
    "task": "description of action",
    "steps": [{{"step": 1, "function": "function_name", "input": {{"param": "value"}}}}]
}}

**Examples:**

User: "Who are you?"
{{
    "task": "conversation",
    "response": "Hey! I'm Murphix, your AI desktop assistant from Murphix Labs. I can help with file management, system controls, and answering questions!",
    "steps": []
}}

User: "Set volume to 50%"
{{
    "task": "adjust volume",
    "steps": [{{"step": 1, "function": "adjust_volume", "input": {{"volume_percentage": 50}}}}]
}}

User: "Set volume to 50 and brightness to 100"
{{
    "task": "adjust volume and brightness",
    "steps": [
        {{"step": 1, "function": "adjust_volume", "input": {{"volume_percentage": 50}}}},
        {{"step": 2, "function": "adjust_brightness", "input": {{"brightness_percentage": 100}}}}
    ]
}}

User: "minimize all windows and lock"
{{
    "task": "minimize and lock",
    "steps": [
        {{"step": 1, "function": "minimize_all_windows", "input": {{}}}},
        {{"step": 2, "function": "lock_screen", "input": {{}}}}
    ]
}}

User: "What is Python?"
{{
    "task": "conversation",
    "response": "Python is a popular programming language known for its simple syntax and versatility. It's used for web development, AI, data science, and automation!",
    "steps": []
}}

**IMPORTANT: If user asks for MULTIPLE actions (using 'and'), include ALL actions in steps array.**
**Return ONLY the JSON, no other text.**
"""




    # Print the full prompt for debugging
    print("\n===== AI PROMPT SENT TO MODEL =====\n")
    print(prompt)
    print("\n===== END OF PROMPT =====\n")


    # 🔹 Send request to AI model
    ai_response = call_ai_model(prompt)

    # 🔹 Clean and parse AI response
    task_data = clean_ai_response(ai_response)

    # 🔹 Retry if JSON is invalid
    while task_data is None:
        print("🔄 Retrying AI request...")
        ai_response = call_ai_model(prompt)
        task_data = clean_ai_response(ai_response)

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
