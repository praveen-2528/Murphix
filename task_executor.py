import importlib
import module_loader
import threading
from typing import Callable, Optional

def execute_task_steps(task_data, stream_callback: Optional[Callable[[str], None]] = None, context: Optional[list] = None, original_command: Optional[str] = None):
    if not task_data or "steps" not in task_data:
        print("⚠️ No valid task found in AI response!")
        return None

    # Clarification questions and chat replies arrive as response-only payloads.
    # Surface them to the user instead of falling through as "done".
    if not task_data.get("steps") and task_data.get("response"):
        response = task_data["response"]
        if stream_callback:
            try:
                for i in range(0, len(response), 600):
                    stream_callback(response[i:i + 600])
            except Exception:
                pass
        return response

    available_functions = module_loader.load_modules()
    print(f"\n🚀 Executing Task: {task_data.get('task', 'Unknown Task')}")

    # Try to get the original user command
    if original_command is None:
        # Try to infer from context (last user message)
        if context and len(context) > 0:
            for role, msg in reversed(context):
                if role == "user":
                    original_command = msg
                    break

    def execute_step(step):
        func_name = step["function"]
        inputs = step.get("input", {})
        result = None

        if func_name in available_functions:
            try:
                func_ref = available_functions[func_name]
                func_params = func_ref.__code__.co_varnames[:func_ref.__code__.co_argcount]

                corrected_inputs = {}
                for param in func_params:
                    if param in inputs:
                        corrected_inputs[param] = inputs[param]
                    elif param == "query":
                        # For generate_text, use the original user command if no explicit query is given
                        if func_name == "generate_text":
                            if "query" in inputs:
                                corrected_inputs[param] = inputs["query"]
                            elif original_command:
                                corrected_inputs[param] = original_command
                            else:
                                corrected_inputs[param] = task_data["task"]
                        else:
                            corrected_inputs[param] = task_data["task"]
                    elif param == "context":
                        corrected_inputs[param] = context
                    else:
                        corrected_inputs[param] = None

                if func_name == "generate_text" and task_data.get("raw_generation"):
                    result = task_data["raw_generation"]
                    print(f"🧠 Optimized Output: {result}")
                else:
                    # Add callback for generate_text function
                    if func_name == "generate_text" and stream_callback:
                        corrected_inputs["callback"] = stream_callback
                    result = func_ref(**corrected_inputs)
                    # Stream non-generate_text string results to UI
                    try:
                        if func_name != "generate_text" and isinstance(result, str) and result and stream_callback:
                            for i in range(0, len(result), 600):
                                stream_callback(result[i:i+600])
                    except Exception:
                        pass
                    print(f"✅ {func_name} executed successfully: {result}")
            except Exception as e:
                print(f"❌ Error executing {func_name}: {e}")
        else:
            print(f"⚠️ Function '{func_name}' not found in registered modules!")
        
        return result

    # Pass context and original command to each step
    last_result = None
    for step in task_data["steps"]:
        last_result = execute_step(step)
    
    return last_result
