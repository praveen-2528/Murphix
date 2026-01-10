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
    
    # Format as conversation
    lines = []
    for role, msg in recent:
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
    """Load modules on startup - context starts fresh each session"""
    global CACHED_MODULES
    CACHED_MODULES = module_loader.load_modules()  # Cache at startup
    print(f"📦 Cached {len(CACHED_MODULES)} functions")
    print(f"🆕 Fresh session started - no previous context loaded")
    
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

# CORS for Tauri frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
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
        for role, msg in context_to_send:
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

def execute_command(user_message: str, context: List) -> Dict[str, Any]:
    """Main command execution with conversation context"""
    result_text = ""
    task_executed = False
    task_details = None
    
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
            # Check if AI returned a direct response (conversation)
            if "response" in task_data and task_data.get("response") and not task_data.get("steps"):
                print("💬 Direct response from AI")
                result_text = task_data["response"]
            
            # Handle steps execution
            elif "steps" in task_data:
                steps = task_data.get('steps', [])
                
                if not steps:
                    result_text = task_data.get("response", "I'm not sure how to help with that.")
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
                result_text = task_data.get("response", "I processed your request.")
        else:
            result_text = "I couldn't process that request."
        
    except Exception as e:
        print(f"❌ Error: {e}")
        result_text = f"Error: {str(e)}"
    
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
        # Add user message to current chat context
        add_to_context("user", request.message)
        context = get_current_context()
        
        result = execute_command(request.message, context)
        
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
            
            # Use AI task parsing with current chat context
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


@app.post("/api/files/search")
async def file_search(query: str):
    """Search indexed files"""
    try:
        if os.path.exists('file_summary.json'):
            with open('file_summary.json', encoding='utf-8') as f:
                all_entries = json.load(f)
            
            query_lower = query.lower()
            matches = [
                entry for entry in all_entries 
                if any(query_lower in str(entry.get(field, '')).lower() 
                       for field in ['name', 'path', 'type', 'summary', 'label'])
            ]
            return {"results": matches[:50], "total": len(matches)}
        return {"results": [], "total": 0}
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
        
        # Get current volume
        try:
            from ctypes import cast, POINTER
            from comtypes import CLSCTX_ALL
            from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
            devices = AudioUtilities.GetSpeakers()
            interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            volume_interface = cast(interface, POINTER(IAudioEndpointVolume))
            current_volume = int(volume_interface.GetMasterVolumeLevelScalar() * 100)
        except:
            current_volume = 50  # Default if can't get volume
        
        return {
            "volume": current_volume,
            "brightness": current_brightness
        }
    except Exception as e:
        return {"volume": 50, "brightness": 50, "error": str(e)}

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
                context_history.append(("user", user_message))
                
                # Check identity first
                identity_key = is_identity_question(user_message)
                if identity_key:
                    identity_responses = AI_PROFILE.get("identity_responses", {})
                    if identity_key in identity_responses:
                        response = identity_responses[identity_key]
                        for i in range(0, len(response), 5):
                            await websocket.send_json({"type": "chunk", "content": response[i:i+5]})
                            await asyncio.sleep(0.01)
                        context_history.append(("ai", response))
                        save_context()
                        await websocket.send_json({"type": "done"})
                        continue
                
                # Stream AI response
                full_response = ""
                async for chunk in generate_ai_response_stream(user_message, context_history):
                    full_response += chunk
                    await websocket.send_json({"type": "chunk", "content": chunk})
                
                context_history.append(("ai", full_response))
                save_context()
                await websocket.send_json({"type": "done"})
                
    except WebSocketDisconnect:
        pass

# ============== Run Server ==============

if __name__ == "__main__":
    print(f"🚀 Starting {AI_PROFILE.get('name', 'Murphix')} API Server...")
    print(f"📋 Profile: {AI_PROFILE.get('role', 'AI Assistant')}")
    uvicorn.run(app, host="127.0.0.1", port=8765, log_level="info")
