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
from modules.internet_research import research_topic, get_latest_news, fact_check
from modules.file_management import open_file, create_file, delete_file, copy_file, move_file
from modules.system_settings import adjust_volume, adjust_brightness, lock_screen, minimize_all_windows
from modules.clipboard_manager import copy_to_clipboard, paste_from_clipboard
from modules.web_automation import open_url, search_google

# ============== Configuration ==============

SESSION_CONTEXT_FILE = "session_context.json"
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

# Session context management
context_history: List[tuple] = []

# Cached modules - loaded once at startup
CACHED_MODULES: Dict = {}

def load_context():
    global context_history
    if os.path.exists(SESSION_CONTEXT_FILE):
        try:
            with open(SESSION_CONTEXT_FILE, "r", encoding="utf-8") as f:
                context_history = json.load(f)
        except:
            context_history = []

def save_context():
    try:
        with open(SESSION_CONTEXT_FILE, "w", encoding="utf-8") as f:
            json.dump(context_history, f, ensure_ascii=False, indent=2)
    except:
        pass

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
    """Load context and modules on startup"""
    global CACHED_MODULES
    load_context()
    CACHED_MODULES = module_loader.load_modules()  # Cache at startup
    print(f"📦 Cached {len(CACHED_MODULES)} functions")
    yield
    save_context()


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

def needs_internet_research(text: str) -> bool:
    """
    Determine if a question needs internet research.
    Returns False for identity, general knowledge, and conversation.
    Returns True for current events, facts that change, and specific lookups.
    """
    text_lower = text.lower().strip()
    
    # NEVER use internet for these patterns
    no_internet_patterns = [
        r"(who|what) are you",
        r"(what's|whats|what is) your name",
        r"how are you",
        r"hello|hi |hey ",
        r"thank(s| you)",
        r"bye|goodbye|see you",
        r"introduce yourself",
        r"tell me about yourself",
        r"what can you do",
        r"help me",
        r"good (morning|afternoon|evening|night)",
        r"how('s| is) it going",
        r"nice to meet you",
        r"(set|change|adjust) (volume|brightness)",
        r"(open|close|minimize|maximize)",
        r"(create|delete|move|copy) (file|folder)",
        r"(find|search|look for) (file|document)",
        r"remind me",
        r"set (alarm|timer|reminder)",
    ]
    
    for pattern in no_internet_patterns:
        if re.search(pattern, text_lower):
            return False
    
    # USE internet for these patterns
    internet_patterns = [
        r"(latest|recent|current|today's|this week's) (news|update|development)",
        r"what (is|are) the (latest|newest|current)",
        r"(news|updates) (about|on|regarding)",
        r"(stock|weather|price|score) (of|for|in)",
        r"who (won|is winning|leads)",
        r"when (is|was|will|did) .+ (happen|start|end|release)",
        r"fact check",
        r"is it true that",
        r"research .+",
        r"look up .+",
        r"search (the web|online|internet) for",
        r"what happened (today|yesterday|recently)",
        r"(current|latest) (president|prime minister|ceo)",
    ]
    
    for pattern in internet_patterns:
        if re.search(pattern, text_lower):
            return True
    
    # Default: don't use internet for simple questions
    return False

# ============== Streaming AI Generation ==============

async def generate_ai_response_stream(message: str, context: List):
    """Generate AI response with streaming"""
    
    # Build the prompt with profile
    system_prompt = AI_PROFILE.get("system_prompt", "You are Murphix, a helpful AI assistant.")
    
    # Format context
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
    
    full_prompt = f"""{system_prompt}

{f"Previous conversation:{chr(10)}{context_prompt}" if context_prompt else ""}

User: {message}
Murphix:"""

    # Stream response from Ollama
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
    """Main command execution - using stable non-streaming approach"""
    result_text = ""
    task_executed = False
    task_details = None
    used_internet = False
    
    try:
        available_functions = get_cached_modules()
        
        # Check for internet research first
        if needs_internet_research(user_message):
            print("🌐 Using internet research...")
            try:
                result_text = research_topic(user_message)
                task_executed = True
                used_internet = True
            except Exception as e:
                result_text = f"Internet research failed: {e}"
            return {
                "response": result_text,
                "task_executed": task_executed,
                "task_details": {"task": "Internet research"},
                "used_internet": used_internet
            }
        
        # Generate task steps (non-streaming for stability)
        print(f"\n🧠 Processing: {user_message}")
        task_data = ai_interface.generate_task_steps(
            user_message,
            available_functions,
            context=context
        )
        
        task_details = task_data
        
        if task_data:
            # Check if AI returned a direct response (no second AI call needed!)
            if "response" in task_data and task_data.get("response"):
                print("💬 Direct response from AI (single call)")
                result_text = task_data["response"]
            elif "steps" in task_data:
                steps = task_data.get('steps', [])
                
                if not steps:
                    # No steps, use response or generate fallback
                    result_text = task_data.get("response", "I'm not sure how to help with that.")
                else:
                    # Execute system tasks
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
        "task_details": task_details,
        "used_internet": used_internet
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
    global context_history
    
    try:
        context_history.append(("user", request.message))
        if len(context_history) > 70:
            context_history = context_history[-70:]
        
        result = execute_command(request.message, context_history)
        
        context_history.append(("ai", result["response"]))
        save_context()
        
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
    """Direct Ollama streaming - same 1.2s latency as terminal test"""
    global context_history
    
    context_history.append(("user", request.message))
    if len(context_history) > 70:
        context_history = context_history[-70:]
    
    async def direct_ollama_stream():
        full_response = ""
        task_executed = False
        used_internet = False
        
        try:
            print(f"\n{'='*50}")
            print(f"📨 USER MESSAGE: {request.message}")
            print(f"{'='*50}")
            
            # Check for internet research first
            if needs_internet_research(request.message):
                print("🌐 Internet research mode")
                yield f"data: {json.dumps({'chunk': '🌐 Searching the web...'})}\n\n"
                result = research_topic(request.message)
                used_internet = True
                for i in range(0, len(result), 10):
                    chunk = result[i:i+10]
                    full_response += chunk
                    yield f"data: {json.dumps({'chunk': chunk})}\n\n"
                    await asyncio.sleep(0.005)
            else:
                # Build prompt with context and profile
                system_prompt = AI_PROFILE.get("system_prompt", "You are Murphix, a helpful AI assistant.")
                context_str = get_context_summary(context_history, max_items=5)
                
                full_prompt = f"""{system_prompt}

{f"Recent conversation:{chr(10)}{context_str}" if context_str else ""}

User: {request.message}
Murphix:"""
                
                print("⚡ Starting direct Ollama stream...")
                import time
                start_time = time.time()
                first_token = False
                
                # DIRECT STREAMING FROM OLLAMA - Same speed as terminal test!
                stream = ollama.chat(
                    model=AI_MODEL,
                    messages=[{"role": "user", "content": full_prompt}],
                    stream=True
                )
                
                for chunk in stream:
                    content = chunk.get("message", {}).get("content", "")
                    if content:
                        if not first_token:
                            latency = time.time() - start_time
                            print(f"⚡ First token in {latency:.2f}s")
                            first_token = True
                        
                        full_response += content
                        yield f"data: {json.dumps({'chunk': content})}\n\n"
                
                # Check if response mentions actions - execute them after streaming
                action_keywords = ['adjust_volume', 'adjust_brightness', 'minimize', 'create_file', 'lock']
                if any(kw in request.message.lower() for kw in ['volume', 'brightness', 'minimize', 'lock', 'create file']):
                    print("🔧 Checking for task execution...")
                    available_functions = get_cached_modules()
                    
                    # Quick task execution
                    msg_lower = request.message.lower()
                    
                    # Volume
                    import re
                    vol_match = re.search(r'volume\s*(?:to)?\s*(\d+)', msg_lower)
                    if vol_match:
                        vol = int(vol_match.group(1))
                        try:
                            adjust_volume(min(100, max(0, vol)))
                            result_msg = f"\n\n✅ Volume set to {vol}%"
                            full_response += result_msg
                            yield f"data: {json.dumps({'chunk': result_msg})}\n\n"
                            task_executed = True
                        except Exception as e:
                            print(f"❌ Volume error: {e}")
                    
                    # Brightness
                    bright_match = re.search(r'brightness\s*(?:to)?\s*(\d+)', msg_lower)
                    if bright_match:
                        bright = int(bright_match.group(1))
                        try:
                            adjust_brightness(min(100, max(0, bright)))
                            result_msg = f"\n\n✅ Brightness set to {bright}%"
                            full_response += result_msg
                            yield f"data: {json.dumps({'chunk': result_msg})}\n\n"
                            task_executed = True
                        except Exception as e:
                            print(f"❌ Brightness error: {e}")
                    
                    # Minimize
                    if 'minimize' in msg_lower:
                        try:
                            minimize_all_windows()
                            result_msg = "\n\n✅ Windows minimized"
                            full_response += result_msg
                            yield f"data: {json.dumps({'chunk': result_msg})}\n\n"
                            task_executed = True
                        except Exception as e:
                            print(f"❌ Minimize error: {e}")
                    
                    # Lock
                    if 'lock' in msg_lower:
                        try:
                            lock_screen()
                            result_msg = "\n\n✅ Screen locked"
                            full_response += result_msg
                            yield f"data: {json.dumps({'chunk': result_msg})}\n\n"
                            task_executed = True
                        except Exception as e:
                            print(f"❌ Lock error: {e}")
            
            # Save to context
            context_history.append(("ai", full_response))
            save_context()
            
            print(f"✅ Response complete: {len(full_response)} chars")
            yield f"data: {json.dumps({'done': True, 'task_executed': task_executed, 'used_internet': used_internet})}\n\n"
            
        except Exception as e:
            print(f"❌ Stream error: {e}")
            yield f"data: {json.dumps({'chunk': f'Error: {str(e)}'})}\n\n"
            yield f"data: {json.dumps({'done': True})}\n\n"
    
    return StreamingResponse(direct_ollama_stream(), media_type="text/event-stream")


@app.post("/api/research")

async def research(query: str, type: str = "research"):
    """Research a topic using internet"""
    try:
        if type == "news":
            result = get_latest_news(query)
        elif type == "fact_check":
            result = fact_check(query)
        else:
            result = research_topic(query)
        
        return {"result": result, "success": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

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

@app.post("/api/system")
async def system_action(action: str, value: Optional[int] = None):
    """Perform system actions"""
    try:
        if action == "volume" and value is not None:
            adjust_volume(value)
        elif action == "brightness" and value is not None:
            adjust_brightness(value)
        elif action == "lock":
            lock_screen()
        elif action == "minimize":
            minimize_all_windows()
        else:
            raise HTTPException(status_code=400, detail="Invalid action")
        
        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/context")
async def get_context():
    return {"context": context_history[-20:]}

@app.delete("/api/context")
async def clear_context():
    global context_history
    context_history = []
    save_context()
    return {"success": True}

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
