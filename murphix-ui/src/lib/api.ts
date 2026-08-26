const API_BASE = 'http://127.0.0.1:8765';

export interface ChatResponse {
    response: string;
    success: boolean;
    task_executed?: boolean;
    task_details?: {
        task?: string;
        steps?: Array<{ function: string; step: number; input?: Record<string, unknown> }>;
    };
}

export interface FileSearchResult {
    name: string;
    path: string;
    type: string;
    summary?: string;
    label?: string;
    metadata?: Record<string, unknown>;
}

// Chat API
export async function sendMessage(message: string): Promise<ChatResponse> {
    const response = await fetch(`${API_BASE}/api/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message, stream: false }),
    });

    if (!response.ok) {
        throw new Error(`API error: ${response.status}`);
    }

    return response.json();
}

// Streaming chat
export async function* streamMessage(message: string): AsyncGenerator<string> {
    const response = await fetch(`${API_BASE}/api/chat/stream`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message, stream: true }),
    });

    if (!response.ok) {
        throw new Error(`API error: ${response.status}`);
    }

    const reader = response.body?.getReader();
    if (!reader) throw new Error('No response body');

    const decoder = new TextDecoder();

    while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        const text = decoder.decode(value);
        const lines = text.split('\n');

        for (const line of lines) {
            if (line.startsWith('data: ')) {
                try {
                    const data = JSON.parse(line.slice(6));
                    if (data.chunk) yield data.chunk;
                    if (data.done) return;
                } catch { /* ignore */ }
            }
        }
    }
}

// System stats
export interface SystemStats {
    cpu_percent: number;
    memory_percent: number;
    memory_used_gb?: number;
    memory_total_gb?: number;
    error?: string;
}

export async function getSystemStats(): Promise<SystemStats> {
    const response = await fetch(`${API_BASE}/api/system/stats`);
    if (!response.ok) throw new Error(`API error: ${response.status}`);
    return response.json();
}

// Document AI APIs
export async function openDocument(path: string): Promise<{ success: boolean; text: string; name: string; path: string }> {
    const response = await fetch(`${API_BASE}/api/documents/open`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path }),
    });
    if (!response.ok) {
        const err = await response.json().catch(() => null);
        throw new Error(err?.detail || `API error: ${response.status}`);
    }
    return response.json();
}

export async function saveDocument(path: string, content: string): Promise<{ success: boolean; path: string }> {
    const response = await fetch(`${API_BASE}/api/documents/save`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path, content }),
    });
    if (!response.ok) {
        const err = await response.json().catch(() => null);
        throw new Error(err?.detail || `API error: ${response.status}`);
    }
    return response.json();
}

export async function aiEditDocument(selection: string, prompt: string, fullText?: string): Promise<{ success: boolean; result: string }> {
    const response = await fetch(`${API_BASE}/api/documents/ai-edit`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ selection, prompt, full_text: fullText }),
    });
    if (!response.ok) {
        const err = await response.json().catch(() => null);
        throw new Error(err?.detail || `API error: ${response.status}`);
    }
    return response.json();
}

// Indexer status
export async function getIndexerStatus(): Promise<Record<string, unknown>> {
    const response = await fetch(`${API_BASE}/api/indexer/status`);
    return response.json();
}

// File search API
export async function searchFiles(query: string): Promise<{ results: FileSearchResult[]; total: number }> {
    const response = await fetch(`${API_BASE}/api/files/search`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query }),
    });

    if (!response.ok) {
        throw new Error(`API error: ${response.status}`);
    }

    return response.json();
}

// File actions
export async function fileAction(action: string, path: string, destination?: string): Promise<{ success: boolean }> {
    const response = await fetch(`${API_BASE}/api/files/action`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action, path, destination }),
    });

    if (!response.ok) {
        throw new Error(`API error: ${response.status}`);
    }

    return response.json();
}

// System actions
export async function systemAction(action: string, value?: number): Promise<{ success: boolean }> {
    const response = await fetch(`${API_BASE}/api/system`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action, value }),
    });

    if (!response.ok) {
        throw new Error(`API error: ${response.status}`);
    }

    return response.json();
}

// Context management
export async function getContext(): Promise<{ context: [string, string][] }> {
    const response = await fetch(`${API_BASE}/api/context`);
    return response.json();
}

export async function clearContext(): Promise<{ success: boolean }> {
    const response = await fetch(`${API_BASE}/api/context`, { method: 'DELETE' });
    return response.json();
}

// Health check
export async function healthCheck(): Promise<boolean> {
    try {
        const response = await fetch(`${API_BASE}/api/health`);
        return response.ok;
    } catch {
        return false;
    }
}
