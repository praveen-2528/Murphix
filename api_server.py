"""
Murphix FastAPI Backend Server
With AI Profile, Smart Internet Routing, and Token Streaming
"""

import sys
import os
import json
import asyncio
import re
from typing import Optional, List, Dict, Any
from contextlib import asynccontextmanager

# Force IPv4 loopback for the Ollama client connection (must be set before
# importing ollama) - a global OLLAMA_HOST=0.0.0.0 breaks client connections
os.environ["OLLAMA_HOST"] = "http://127.0.0.1:11434"

# Ensure UTF-8 encoding
try:
    sys.stdin.reconfigure(encoding='utf-8')
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import uvicorn

# Import existing modules - AI and task automation
import ai_interface
import task_executor
import module_loader
import ollama

# Import module functions
from modules.ai_companion import generate_text
# Internet research removed
from modules.file_management import open_file, create_file, delete_file, copy_file, move_file
from modules.system_settings import adjust_volume, adjust_brightness, lock_screen, minimize_all_windows
from modules.clipboard_manager import copy_to_clipboard, paste_from_clipboard
from modules.web_automation import open_url, search_google

# ============== Configuration ==============

AI_PROFILE_FILE = "ai_profile.json"
AI_MODEL = "gemma3:latest"

# Load AI Profile
def load_ai_profile() -> Dict:
    """Load the AI personality profile"""
    if os.path.exists(AI_PROFILE_FILE):
        with open(AI_PROFILE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {
        "name": "Murphix",
        "system_prompt": "You are Murphix, a helpful AI assistant.",
        "identity_responses": {}
    }

AI_PROFILE = load_ai_profile()

# ============== Multi-Chat Session Management ==============
import uuid
from datetime import datetime

# All chat sessions: {chat_id: {"messages": [], "title": "", "created_at": "", "updated_at": ""}}
chat_sessions: Dict[str, Dict] = {}
current_chat_id: Optional[str] = None

CHAT_STORE_FILE = "chat_sessions.json"


def save_chat_sessions():
    """Persist chat sessions so conversations survive server restarts."""
    try:
        with open(CHAT_STORE_FILE, "w", encoding="utf-8") as f:
            json.dump({"current_chat_id": current_chat_id, "sessions": chat_sessions},
                      f, ensure_ascii=False)
    except Exception as e:
        print(f"⚠️ Chat save failed: {e}")


def load_chat_sessions():
    """Restore chat sessions from disk (called at startup)."""
    global chat_sessions, current_chat_id
    if os.path.exists(CHAT_STORE_FILE):
        try:
            with open(CHAT_STORE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            chat_sessions = data.get("sessions", {})
            current_chat_id = data.get("current_chat_id")
            if current_chat_id and current_chat_id not in chat_sessions:
                current_chat_id = None
            total = sum(len(s.get("messages", [])) for s in chat_sessions.values())
            print(f"💬 Restored {len(chat_sessions)} chat session(s), {total} messages")
        except Exception as e:
            print(f"⚠️ Chat load failed: {e}")


def create_new_chat() -> str:
    """Create a new chat session and return its ID"""
    global current_chat_id, chat_sessions
    chat_id = str(uuid.uuid4())[:8]
    chat_sessions[chat_id] = {
        "messages": [],
        "title": "New Chat",
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat()
    }
    current_chat_id = chat_id
    # Cross-chat module state must not leak into the fresh conversation
    try:
        import modules.file_management as _fm
        _fm._last_candidates = []
    except Exception:
        pass
    save_chat_sessions()
    return chat_id

def get_current_context() -> List:
    """Get context for current chat"""
    global current_chat_id, chat_sessions
    if not current_chat_id or current_chat_id not in chat_sessions:
        create_new_chat()
    return chat_sessions[current_chat_id]["messages"]

def add_to_context(role: str, message: str, task: str = None, steps: List = None):
    """Add message to current chat context with optional task info"""
    global current_chat_id, chat_sessions
    if not current_chat_id or current_chat_id not in chat_sessions:
        create_new_chat()
    
    # Store as dict with all info
    msg_entry = {
        "role": role,
        "message": message,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "task": task,
        "steps": steps
    }
    
    chat_sessions[current_chat_id]["messages"].append(msg_entry)
    chat_sessions[current_chat_id]["updated_at"] = datetime.now().isoformat()
    
    # Update title from first user message
    if role == "user" and chat_sessions[current_chat_id]["title"] == "New Chat":
        chat_sessions[current_chat_id]["title"] = message[:30] + ("..." if len(message) > 30 else "")
    
    # Keep max 100 messages per chat (50 pairs)
    if len(chat_sessions[current_chat_id]["messages"]) > 100:
        chat_sessions[current_chat_id]["messages"] = chat_sessions[current_chat_id]["messages"][-100:]

    save_chat_sessions()

def switch_chat(chat_id: str) -> bool:
    """Switch to a different chat"""
    global current_chat_id
    if chat_id in chat_sessions:
        current_chat_id = chat_id
        return True
    return False

def get_recent_chats() -> List[Dict]:
    """Get list of recent chats (excluding current)"""
    global current_chat_id, chat_sessions
    chats = []
    for chat_id, data in chat_sessions.items():
        chats.append({
            "id": chat_id,
            "title": data["title"],
            "created_at": data["created_at"],
            "updated_at": data["updated_at"],
            "message_count": len(data["messages"]),
            "is_current": chat_id == current_chat_id
        })
    # Sort by updated_at, most recent first
    return sorted(chats, key=lambda x: x["updated_at"], reverse=True)

# Cached modules - loaded once at startup
CACHED_MODULES: Dict = {}

def get_context_summary(context: List, max_items: int = 10) -> str:
    """Get a summarized context string for the AI prompt"""
    if not context:
        return ""
    
    # Take last N items
    recent = context[-max_items:]
    
    # Format as conversation (supports dict entries and legacy tuples)
    lines = []
    for entry in recent:
        if isinstance(entry, dict):
            role, msg = entry.get("role", ""), entry.get("message", "")
        else:
            role, msg = entry
        # Truncate long messages to 150 chars
        short_msg = msg[:150] + "..." if len(msg) > 150 else msg
        if role == "user":
            lines.append(f"User: {short_msg}")
        elif role == "ai":
            lines.append(f"Murphix: {short_msg}")
    
    return "\n".join(lines)

def get_cached_modules() -> Dict:
    """Get cached modules - loads once, reuses after"""
    global CACHED_MODULES
    if not CACHED_MODULES:
        CACHED_MODULES = module_loader.load_modules()
    return CACHED_MODULES

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load modules on startup - restore chats, start indexer"""
    global CACHED_MODULES
    CACHED_MODULES = module_loader.load_modules()  # Cache at startup
    print(f"📦 Cached {len(CACHED_MODULES)} functions")

    # Restore previous chat sessions from disk
    load_chat_sessions()
    if not current_chat_id:
        create_new_chat()
    print(f"🆕 Session ready - current chat: {current_chat_id}")
    
    # Start background file indexer
    try:
        from file_indexer import start_background_indexing
        start_background_indexing()
        print(f"🔍 Background file indexer started")
    except Exception as e:
        print(f"⚠️ File indexer not started: {e}")
    
    yield
    
    # Stop indexer on shutdown
    try:
        from file_indexer import stop_indexing
        stop_indexing()
    except:
        pass


# Initialize FastAPI
app = FastAPI(
    title="Murphix API",
    description="AI Assistant Backend with Profile, Smart Routing, and Streaming",
    version="2.1.0",
    lifespan=lifespan
)

# CORS - the UI is served from this same origin; dev server + Tauri allowed explicitly
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:8765",
        "http://localhost:8765",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "tauri://localhost",
        "http://tauri.localhost",
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============== Request/Response Models ==============

class ChatRequest(BaseModel):
    message: str
    stream: bool = False

class ChatResponse(BaseModel):
    response: str
    success: bool = True
    task_executed: bool = False
    task_details: Optional[Dict] = None
    used_internet: bool = False

# ============== Smart Query Classification ==============

def is_identity_question(text: str) -> Optional[str]:
    """Check if the question is about the AI's identity"""
    text_lower = text.lower().strip()
    
    # Identity patterns
    identity_patterns = [
        (r"(who|what) are you", "who_are_you"),
        (r"(what's|whats|what is) your name", "who_are_you"),
        (r"introduce yourself", "who_are_you"),
        (r"tell me about yourself", "who_are_you"),
        (r"(what|how) can you (do|help)", "what_can_you_do"),
        (r"what are your (capabilities|abilities|features)", "what_can_you_do"),
        (r"who (created|made|built) you", "creator"),
        (r"who is your (creator|developer|maker)", "creator"),
    ]
    
    for pattern, response_key in identity_patterns:
        if re.search(pattern, text_lower):
            return response_key
    
    return None


# ============== Streaming AI Generation ==============

async def generate_ai_response_stream(message: str, context: List):
    """Generate AI response with streaming"""
    system_prompt = AI_PROFILE.get("system_prompt", "You are Murphix, a helpful AI assistant.")
    context_prompt = ""
    if context:
        context_to_send = context[-20:]
        conversation = []
        for entry in context_to_send:
            if isinstance(entry, dict):
                role, msg = entry.get("role", ""), entry.get("message", "")
            else:
                role, msg = entry
            if role == "user":
                conversation.append(f"User: {msg}")
            elif role == "ai":
                conversation.append(f"Murphix: {msg}")
        context_prompt = "\n".join(conversation)
    
    full_prompt = f"{system_prompt}\n\n{context_prompt}\n\nUser: {message}\nMurphix:"
    
    try:
        for chunk in ollama.chat(
            model=AI_MODEL,
            messages=[{"role": "user", "content": full_prompt}],
            stream=True
        ):
            content = chunk.get("message", {}).get("content", "")
            if content:
                yield content
    except Exception as e:
        yield f"Error: {str(e)}"


def generate_ai_response(message: str, context: List) -> str:
    """Generate AI response (synchronous - for use in execute_command)"""
    
    # Build the prompt with profile
    system_prompt = AI_PROFILE.get("system_prompt", "You are Murphix, a helpful AI assistant.")
    
    # Get summarized context (max 10 items, truncated)
    context_prompt = get_context_summary(context, max_items=10)
    
    
    full_prompt = f"""{system_prompt}

{f"Previous conversation:{chr(10)}{context_prompt}" if context_prompt else ""}

User: {message}
Murphix:"""

    # Use synchronous Ollama call
    try:
        response = ollama.chat(
            model=AI_MODEL,
            messages=[{"role": "user", "content": full_prompt}],
            stream=False
        )
        return response.get("message", {}).get("content", "I couldn't generate a response.")
    except Exception as e:
        return f"Error generating response: {str(e)}"


# ============== Main Command Execution ==============

def try_selection_shortcut(user_message: str, context: List) -> Optional[Dict[str, Any]]:
    """If the user is picking from a numbered candidate list shown in the
    previous AI message, resolve it deterministically (no LLM). Returns a
    result dict or None."""
    try:
        last_ai = ""
        for entry in reversed(context[-4:] if context else []):
            if isinstance(entry, dict) and entry.get("role") == "ai":
                last_ai = entry.get("message", "")
                break
        is_candidate_list = ("Which one should I open" in last_ai) or \
                            ("Found " in last_ai and "files matching" in last_ai)
        um = user_message.strip().lower()
        looks_like_pick = (
            re.fullmatch(r"[\d\s,.and]+", um) is not None
            or re.search(r"\b(all|everything|first|second|third|fourth|fifth|1st|2nd|3rd|4th|5th)\b", um) is not None
            or (re.search(r"\b\d+\b", um) is not None and re.search(r"\b(open|pick|choose|select|launch|delete)\b", um) is not None)
        )
        if is_candidate_list and looks_like_pick:
            from modules.file_management import open_from_candidates
            result = open_from_candidates(user_message)
            return {
                "response": result,
                "task_executed": True,
                "task_details": {
                    "task": "Open selected files from candidates",
                    "steps": [{"step": 1, "function": "open_from_candidates", "input": {"selection": user_message}}],
                },
            }
    except Exception as e:
        print(f"⚠️ Selection shortcut skipped: {e}")
    return None


def try_memory_shortcut(user_message: str) -> Optional[Dict[str, Any]]:
    """Deterministic router for memory intents - the flagship personal-assistant
    feature must work even when the model picks wrong tools."""
    try:
        um = user_message.strip()
        uml = um.lower().rstrip("?!. ")

        # "remember (that) [my] KEY is VALUE"
        m = re.match(r"^remember(?: that)?\s+(?:my\s+)?(.+?)\s+is\s+(.+)$", um, re.I)
        if m and len(m.group(1)) < 60:
            from modules.productivity import remember_fact
            result = remember_fact(m.group(1), m.group(2))
            return {
                "response": result,
                "task_executed": True,
                "task_details": {"task": "Remember fact", "steps": [
                    {"step": 1, "function": "remember_fact",
                     "input": {"key": m.group(1), "value": m.group(2)}}]},
            }
        # bare "remember X" -> store as a note
        m2 = re.match(r"^remember(?: that)?\s+(.+)$", um, re.I)
        if m2 and len(m2.group(1)) < 200 and "json" not in m2.group(1).lower():
            from modules.productivity import remember_fact
            result = remember_fact("note", m2.group(1))
            return {
                "response": result,
                "task_executed": True,
                "task_details": {"task": "Remember note", "steps": [
                    {"step": 1, "function": "remember_fact",
                     "input": {"key": "note", "value": m2.group(1)}}]},
            }
        # "what is my X" / "do you remember my X"
        m3 = re.match(r"^(?:what\s+(?:is|are)\s+my|do you remember(?: my)?|whats my)\s+(.+)$", uml, re.I)
        if m3:
            from modules.productivity import recall_fact
            result = recall_fact(m3.group(1))
            # Only answer if we actually have it - otherwise let the agent talk
            if not result.lower().startswith(("i don't have", "error")):
                return {
                    "response": result,
                    "task_executed": False,
                    "task_details": {"task": "Recall fact", "steps": [
                        {"step": 1, "function": "recall_fact", "input": {"key": m3.group(1)}}]},
                }
        # Device facts - NEVER let the model guess these (it hallucinates numbers)
        if re.search(r"\bbattery\b", uml):
            from modules.window_app_control import battery_status
            result = battery_status()
            return {"response": result, "task_executed": True,
                    "task_details": {"task": "Battery status", "steps": [
                        {"step": 1, "function": "battery_status", "input": {}}]}}
        if re.search(r"\b(storage|disk space|free space|how much space)\b", uml):
            from modules.window_app_control import storage_info
            dm = re.search(r"\b([a-z])\s*(?:drive|:)\b", uml)
            result = storage_info(dm.group(1) if dm else None)
            return {"response": result, "task_executed": True,
                    "task_details": {"task": "Storage info", "steps": [
                        {"step": 1, "function": "storage_info",
                         "input": {"drive": dm.group(1) if dm else None}}]}}
    except Exception as e:
        print(f"⚠️ Memory shortcut skipped: {e}")
    return None


def execute_command(user_message: str, context: List, is_new_chat: bool = False) -> Dict[str, Any]:
    """Main command execution with conversation context"""
    result_text = ""
    task_executed = False
    task_details = None

    # ── Deterministic shortcut: user is picking from a candidate list ──
    shortcut = try_selection_shortcut(user_message, context)
    if shortcut:
        return shortcut

    # ── Deterministic shortcut: memory intents ──
    mem = try_memory_shortcut(user_message)
    if mem:
        return mem

    # ── Agentic execution: think -> act -> observe -> adapt ──
    try:
        from agent import run_agent
        agent_result = run_agent(user_message, context, get_cached_modules(), is_new_chat=is_new_chat)
        return {
            "response": agent_result["response"],
            "task_executed": agent_result["task_executed"],
            "task_details": {
                "task": user_message,
                "steps": agent_result.get("actions", []),
                "depth": agent_result.get("depth", "standard"),
            },
        }
    except Exception as e:
        print(f"❌ Agent failed, falling back: {e}")

    try:
        available_functions = get_cached_modules()
        
        # Generate task steps
        print(f"\n🧠 Processing: {user_message}")
        
        task_data = ai_interface.generate_task_steps(
            user_message,
            available_functions,
            context=context
        )
        
        task_details = task_data
        
        if task_data:
            # Direct conversation response
            if "response" in task_data and task_data.get("response") and not task_data.get("steps"):
                print("💬 Direct response from AI")
                result_text = task_data["response"]
            
            # Handle steps execution
            elif "steps" in task_data:
                steps = task_data.get('steps', [])
                
                if not steps:
                    # Model produced a plan with no steps and no text (common for
                    # greetings) - fall back to a real conversational reply
                    result_text = task_data.get("response") or generate_ai_response(user_message, context)
                else:
                    print(f"🚀 Executing {len(steps)} task steps...")
                    results = []
                    for step in steps:
                        func_name = step.get("function")
                        inputs = step.get("input", {})
                        
                        if func_name in available_functions:
                            try:
                                func_ref = available_functions[func_name]
                                result = func_ref(**inputs) if inputs else func_ref()
                                results.append(f"✅ {func_name}: {result if result else 'Done'}")
                            except Exception as e:
                                results.append(f"❌ {func_name}: {e}")
                        
                    result_text = "\n".join(results) if results else "Tasks completed"
                    task_executed = True
            else:
                # No steps key at all - converse instead of dead fallback
                result_text = task_data.get("response") or generate_ai_response(user_message, context)
        else:
            # Model returned nothing usable - fall back to conversation
            result_text = generate_ai_response(user_message, context)
        
    except Exception as e:
        print(f"❌ Error: {e}")
        result_text = f"Error: {str(e)}"

    # Never return an empty reply (models occasionally emit {"response": ""})
    if not result_text or not result_text.strip():
        result_text = generate_ai_response(user_message, context)

    return {
        "response": result_text,
        "task_executed": task_executed,
        "task_details": task_details
    }


# ============== API Endpoints ==============


@app.get("/api/health")
async def health_check():
    return {"status": "healthy", "version": "2.1.0", "profile": AI_PROFILE.get("name", "Murphix")}

@app.get("/api/profile")
async def get_profile():
    """Get AI profile information"""
    return {
        "name": AI_PROFILE.get("name"),
        "greeting": AI_PROFILE.get("greeting"),
        "capabilities": AI_PROFILE.get("identity_responses", {}).get("what_can_you_do")
    }

@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """Send a message - uses smart routing for tasks vs chat"""
    try:
        # Detect fresh chat BEFORE adding this message
        is_new_chat = len(get_current_context()) == 0

        # Add user message to current chat context
        add_to_context("user", request.message)
        context = get_current_context()
        
        result = execute_command(request.message, context, is_new_chat=is_new_chat)
        
        # Add AI response to current chat context with task info
        task_name = result["task_details"].get("task") if result["task_details"] else None
        task_steps = result["task_details"].get("steps") if result["task_details"] else None
        add_to_context("ai", result["response"], task=task_name, steps=task_steps)
        
        return ChatResponse(
            response=result["response"],
            success=True,
            task_executed=result["task_executed"],
            task_details=result["task_details"],
            used_internet=result.get("used_internet", False)
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/chat/stream")
async def chat_stream(request: ChatRequest):
    """Streaming chat - uses task parsing for commands"""
    # Notify file indexer of user activity (pause indexing)
    try:
        from file_indexer import notify_user_activity
        notify_user_activity()
    except:
        pass
    
    # Add user message to current chat context
    is_new_chat = len(get_current_context()) == 0
    add_to_context("user", request.message)
    context = get_current_context()
    
    async def stream_response():
        full_response = ""
        task_executed = False
        
        try:
            print(f"\n{'='*50}")
            print(f"📨 USER MESSAGE: {request.message}")
            print(f"📋 CHAT ID: {current_chat_id}")
            print(f"{'='*50}")
            
            import time
            start_time = time.time()
            
            # Deterministic shortcut: picking from a candidate list (same as /api/chat)
            shortcut = try_selection_shortcut(request.message, context)
            if shortcut:
                full_response = shortcut["response"]
                task_executed = shortcut["task_executed"]
                for i in range(0, len(full_response), 40):
                    yield f"data: {json.dumps({'chunk': full_response[i:i+40]})}\n\n"
                add_to_context("ai", full_response)
                yield f"data: {json.dumps({'done': True, 'task_executed': task_executed, 'chat_id': current_chat_id})}\n\n"
                return

            # Deterministic shortcut: memory intents ("remember my name is X")
            mem = try_memory_shortcut(request.message)
            if mem:
                full_response = mem["response"]
                for i in range(0, len(full_response), 40):
                    yield f"data: {json.dumps({'chunk': full_response[i:i+40]})}\n\n"
                add_to_context("ai", full_response, task=mem["task_details"]["task"],
                               steps=mem["task_details"]["steps"])
                yield f"data: {json.dumps({'done': True, 'task_executed': mem['task_executed'], 'chat_id': current_chat_id})}\n\n"
                return

            # ── Agentic execution with live thought/action streaming ──
            import queue as _queue
            import threading as _threading
            evq: _queue.Queue = _queue.Queue()

            def _agent_cb(text):
                try:
                    evq.put(("text", text))
                except Exception:
                    pass

            def _agent_worker():
                try:
                    from agent import run_agent
                    res = run_agent(request.message, context, get_cached_modules(),
                                    stream_callback=_agent_cb, is_new_chat=is_new_chat)
                except Exception as e:
                    res = {"response": f"Agent error: {e}", "task_executed": False, "actions": [], "depth": "standard"}
                evq.put(("done", res))

            _threading.Thread(target=_agent_worker, daemon=True).start()

            agent_result = None
            while True:
                try:
                    kind, payload = evq.get(timeout=300)
                except Exception:
                    break
                if kind == "done":
                    agent_result = payload
                    break
                full_response += payload
                yield f"data: {json.dumps({'chunk': payload})}\n\n"

            if agent_result is not None:
                task_executed = agent_result.get("task_executed", False)
                answer = agent_result.get("response", "")
                for i in range(0, len(answer), 24):
                    full_response += answer[i:i+24]
                    yield f"data: {json.dumps({'chunk': answer[i:i+24]})}\n\n"
                    await asyncio.sleep(0.008)

                # Store actions so the next agent run remembers tool results
                add_to_context("ai", full_response,
                               task=request.message,
                               steps=agent_result.get("actions", []))
                print(f"✅ Agent response complete: {len(full_response)} chars")
                yield f"data: {json.dumps({'done': True, 'task_executed': task_executed, 'chat_id': current_chat_id})}\n\n"
                return

            # Legacy fallback (should rarely run): LLM plan + step execution
            available_functions = get_cached_modules()
            
            task_data = ai_interface.generate_task_steps(
                request.message,
                available_functions,
                context=context
            )
            
            latency = time.time() - start_time
            print(f"⚡ Task parsed in {latency:.2f}s")
            
            if task_data:
                # Direct conversation response
                if "response" in task_data and task_data.get("response") and not task_data.get("steps"):
                    response = task_data["response"]
                    # Stream response character by character for smooth UI
                    for char in response:
                        full_response += char
                        yield f"data: {json.dumps({'chunk': char})}\n\n"
                        await asyncio.sleep(0.01)
                
                # Execute steps
                elif "steps" in task_data and task_data.get("steps"):
                    steps = task_data["steps"]
                    print(f"🚀 Executing {len(steps)} task steps...")
                    
                    for step in steps:
                        func_name = step.get("function")
                        inputs = step.get("input", {})
                        
                        if func_name in available_functions:
                            try:
                                func_ref = available_functions[func_name]
                                result = func_ref(**inputs) if inputs else func_ref()
                                result_msg = f"✅ {func_name}: {result if result else 'Done'}\n"
                                full_response += result_msg
                                yield f"data: {json.dumps({'chunk': result_msg})}\n\n"
                                task_executed = True
                            except Exception as e:
                                err_msg = f"❌ {func_name}: {e}\n"
                                full_response += err_msg
                                yield f"data: {json.dumps({'chunk': err_msg})}\n\n"
                        else:
                            err_msg = f"⚠️ Unknown function: {func_name}\n"
                            full_response += err_msg
                            yield f"data: {json.dumps({'chunk': err_msg})}\n\n"
                
                else:
                    response = task_data.get("response", "I processed your request.")
                    for char in response:
                        full_response += char
                        yield f"data: {json.dumps({'chunk': char})}\n\n"
                        await asyncio.sleep(0.01)
            
            else:
                err_msg = "I couldn't process that request."
                full_response = err_msg
                yield f"data: {json.dumps({'chunk': err_msg})}\n\n"
            
            # Add AI response to current chat context
            add_to_context("ai", full_response)
            
            print(f"✅ Response complete: {len(full_response)} chars")
            yield f"data: {json.dumps({'done': True, 'task_executed': task_executed, 'chat_id': current_chat_id})}\n\n"
            
        except Exception as e:
            print(f"❌ Stream error: {e}")
            import traceback
            traceback.print_exc()
            yield f"data: {json.dumps({'chunk': f'Error: {str(e)}'})}\n\n"
            yield f"data: {json.dumps({'done': True})}\n\n"
    
    return StreamingResponse(stream_response(), media_type="text/event-stream")


# Research endpoint removed (internet research disabled)


class FileSearchRequest(BaseModel):
    query: str = ""
    type: Optional[str] = None      # pdf | word | excel | slides | text | .ext
    limit: int = 50

@app.post("/api/files/search")
async def file_search(request: Optional[FileSearchRequest] = None, query: Optional[str] = None):
    """Ranked search over the live document index.
    Accepts JSON body {"query", "type", "limit"} or ?query= param."""
    try:
        q = (request.query if request else None) or query or ""
        type_filter = request.type if request else None
        limit = min(request.limit if request else 50, 200)
        from file_indexer import search_index
        return search_index(q, type_filter=type_filter, limit=limit)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class FileActionRequest(BaseModel):
    action: str  # open | delete | copy | move
    path: str
    destination: Optional[str] = None

@app.post("/api/files/action")
async def file_action(request: FileActionRequest):
    """Perform a file action (open by default)"""
    try:
        if request.action == "open":
            open_file(request.path)
        elif request.action == "delete":
            delete_file(request.path)
        elif request.action == "copy":
            copy_file(request.path, request.destination)
        elif request.action == "move":
            move_file(request.path, request.destination)
        else:
            raise HTTPException(status_code=400, detail=f"Unknown action: {request.action}")
        return {"success": True}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class SystemActionRequest(BaseModel):
    action: str
    value: Optional[int] = None

@app.post("/api/system")
async def system_action(request: SystemActionRequest):
    """Perform system actions"""
    try:
        if request.action == "volume" and request.value is not None:
            adjust_volume(request.value)
        elif request.action == "brightness" and request.value is not None:
            adjust_brightness(request.value)
        elif request.action == "lock":
            lock_screen()
        elif request.action == "minimize":
            minimize_all_windows()
        else:
            raise HTTPException(status_code=400, detail="Invalid action")
        
        return {"success": True, "value": request.value}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/system/settings")
async def get_system_settings():
    """Get current volume and brightness values"""
    try:
        # Get current brightness
        import screen_brightness_control as sbc
        brightness_list = sbc.get_brightness()
        current_brightness = brightness_list[0] if brightness_list else 50
    except Exception as e:
        current_brightness = 50
        print(f"⚠️ Could not read brightness: {e}")

    try:
        from modules.system_settings import get_current_volume, is_muted
        vol = get_current_volume()
        if vol is None:
            raise RuntimeError("volume read failed")
        return {"volume": vol, "brightness": current_brightness, "muted": is_muted()}
    except Exception as e:
        print(f"⚠️ Could not read volume: {e}")
        return {"volume": None, "brightness": current_brightness, "error": str(e)}

@app.get("/api/system/stats")
async def get_system_stats():
    """Live CPU / memory stats for the UI"""
    try:
        import psutil
        return {
            "cpu_percent": psutil.cpu_percent(interval=None),
            "memory_percent": psutil.virtual_memory().percent,
            "memory_used_gb": round(psutil.virtual_memory().used / (1024 ** 3), 1),
            "memory_total_gb": round(psutil.virtual_memory().total / (1024 ** 3), 1)
        }
    except Exception as e:
        return {"error": str(e), "cpu_percent": 0, "memory_percent": 0}

@app.get("/api/indexer/status")
async def get_indexer_status():
    """Get file indexer status"""
    try:
        from file_indexer import get_index_stats
        return get_index_stats()
    except Exception as e:
        return {"error": str(e), "is_running": False}

@app.post("/api/indexer/stop")
async def stop_indexer():
    """Stop the file indexer"""
    try:
        from file_indexer import stop_indexing
        stop_indexing()
        return {"success": True, "message": "Indexer stopped"}
    except Exception as e:
        return {"error": str(e)}

# ============== Chat Session Management Endpoints ==============

@app.get("/api/chats")
async def list_chats():
    """Get list of all chats (recent chats)"""
    return {"chats": get_recent_chats(), "current_chat_id": current_chat_id}

@app.post("/api/chat/new")
async def new_chat_endpoint():
    """Start a new chat - creates new session, keeps old chats in history"""
    chat_id = create_new_chat()
    return {
        "success": True, 
        "chat_id": chat_id,
        "message": "New chat created"
    }

@app.post("/api/chat/switch/{chat_id}")
async def switch_chat_endpoint(chat_id: str):
    """Switch to a different chat"""
    if switch_chat(chat_id):
        return {
            "success": True, 
            "chat_id": chat_id,
            "messages": chat_sessions[chat_id]["messages"],
            "title": chat_sessions[chat_id]["title"]
        }
    raise HTTPException(status_code=404, detail="Chat not found")

@app.get("/api/chat/{chat_id}")
async def get_chat(chat_id: str):
    """Get a specific chat's messages"""
    if chat_id in chat_sessions:
        return {
            "chat_id": chat_id,
            "messages": chat_sessions[chat_id]["messages"],
            "title": chat_sessions[chat_id]["title"],
            "created_at": chat_sessions[chat_id]["created_at"],
            "is_current": chat_id == current_chat_id
        }
    raise HTTPException(status_code=404, detail="Chat not found")

@app.delete("/api/chat/{chat_id}")
async def delete_chat(chat_id: str):
    """Delete a specific chat"""
    global current_chat_id
    if chat_id in chat_sessions:
        del chat_sessions[chat_id]
        # If deleted current chat, create a new one
        if chat_id == current_chat_id:
            create_new_chat()
        save_chat_sessions()
        return {"success": True, "message": "Chat deleted"}
    raise HTTPException(status_code=404, detail="Chat not found")

@app.get("/api/context")
async def get_context():
    """Get current chat context"""
    context = get_current_context()
    return {
        "context": context[-20:], 
        "total_messages": len(context),
        "chat_id": current_chat_id
    }

@app.delete("/api/context")
async def clear_context():
    """Clear the current chat's message history"""
    global current_chat_id, chat_sessions
    if not current_chat_id or current_chat_id not in chat_sessions:
        create_new_chat()
        return {"success": True, "message": "No history to clear"}
    chat_sessions[current_chat_id]["messages"] = []
    chat_sessions[current_chat_id]["title"] = "New Chat"
    return {"success": True, "message": "Context cleared"}

# ============== Document AI Endpoints ==============

class DocumentOpenRequest(BaseModel):
    path: str

@app.post("/api/documents/open")
async def document_open(request: DocumentOpenRequest):
    """Extract text from a .docx or .pdf file for the editor"""
    try:
        path = request.path
        if not os.path.exists(path):
            raise HTTPException(status_code=404, detail="File not found")
        text = ""
        if path.lower().endswith(".docx"):
            import docx
            doc = docx.Document(path)
            text = "\n".join(p.text for p in doc.paragraphs)
        elif path.lower().endswith(".pdf"):
            import fitz
            doc = fitz.open(path)
            text = "\n".join(page.get_text() for page in doc)
        else:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()
        return {"success": True, "text": text, "name": os.path.basename(path), "path": path}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class DocumentSaveRequest(BaseModel):
    path: str
    content: str

@app.post("/api/documents/save")
async def document_save(request: DocumentSaveRequest):
    """Save editor content as .docx or .pdf"""
    try:
        path = request.path
        if path.lower().endswith(".docx"):
            import docx
            doc = docx.Document()
            for line in request.content.splitlines():
                doc.add_paragraph(line)
            doc.save(path)
        elif path.lower().endswith(".pdf"):
            from fpdf import FPDF
            pdf = FPDF()
            pdf.add_page()
            pdf.set_font("Arial", size=12)
            for line in request.content.splitlines():
                line = line.encode("latin-1", "replace").decode("latin-1")
                pdf.cell(200, 10, txt=line, ln=1)
            pdf.output(path)
        else:
            with open(path, "w", encoding="utf-8") as f:
                f.write(request.content)
        return {"success": True, "path": path}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class DocumentAIEditRequest(BaseModel):
    selection: str
    prompt: str
    full_text: Optional[str] = None

@app.post("/api/documents/ai-edit")
async def document_ai_edit(request: DocumentAIEditRequest):
    """Apply an AI instruction to selected text"""
    try:
        instruction = f"{request.prompt} (Selection: {request.selection})"
        new_text = generate_text(instruction)
        return {"success": True, "result": new_text}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ============== WebSocket for real-time streaming ==============

@app.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket):
    """WebSocket for real-time token streaming"""
    await websocket.accept()
    
    try:
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)
            
            if message.get("type") == "chat":
                user_message = message.get("content", "")
                add_to_context("user", user_message)
                context = get_current_context()
                
                # Check identity first
                identity_key = is_identity_question(user_message)
                if identity_key:
                    identity_responses = AI_PROFILE.get("identity_responses", {})
                    if identity_key in identity_responses:
                        response = identity_responses[identity_key]
                        for i in range(0, len(response), 5):
                            await websocket.send_json({"type": "chunk", "content": response[i:i+5]})
                            await asyncio.sleep(0.01)
                        add_to_context("ai", response)
                        await websocket.send_json({"type": "done"})
                        continue
                
                # Stream AI response
                full_response = ""
                async for chunk in generate_ai_response_stream(user_message, context):
                    full_response += chunk
                    await websocket.send_json({"type": "chunk", "content": chunk})
                
                add_to_context("ai", full_response)
                await websocket.send_json({"type": "done"})
                
    except WebSocketDisconnect:
        pass

# ============== Serve Web UI (built React app) ==============

from fastapi.staticfiles import StaticFiles

UI_DIST_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "murphix-ui", "dist")
if os.path.isdir(UI_DIST_DIR) and os.path.exists(os.path.join(UI_DIST_DIR, "index.html")):
    # Mounted LAST so all /api routes above keep priority
    app.mount("/", StaticFiles(directory=UI_DIST_DIR, html=True), name="ui")
    print(f"🖥️  Web UI served from {UI_DIST_DIR}")

# ============== Run Server ==============

if __name__ == "__main__":
    print(f"🚀 Starting {AI_PROFILE.get('name', 'Murphix')} API Server...")
    print(f"📋 Profile: {AI_PROFILE.get('role', 'AI Assistant')}")
    uvicorn.run(app, host="127.0.0.1", port=8765, log_level="info")
