import { useState, useEffect, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
    Plus,
    Settings,
    ArrowLeft,
    Trash2,
    MessageSquare,
    PanelLeftClose,
    PanelLeft,
} from 'lucide-react';
import { ChatView } from './views/ChatView';
import { SettingsView } from './views/SettingsView';

const API_BASE = 'http://127.0.0.1:8765';

interface ChatSummary {
    id: string;
    title: string;
    message_count: number;
    is_current: boolean;
    updated_at: string;
}

/**
 * Murphix - single-chat interface.
 * The conversation IS the app: files, system control, research - all through chat.
 */
function App() {
    const [chats, setChats] = useState<ChatSummary[]>([]);
    const [currentChatId, setCurrentChatId] = useState<string | null>(null);
    const [view, setView] = useState<'chat' | 'settings'>('chat');
    const [sidebarOpen, setSidebarOpen] = useState(true);
    const [isConnected, setIsConnected] = useState(true);

    const loadChats = useCallback(async () => {
        try {
            const res = await fetch(`${API_BASE}/api/chats`);
            const data = await res.json();
            setChats(data.chats || []);
            if (data.current_chat_id) setCurrentChatId(data.current_chat_id);
        } catch {
            setIsConnected(false);
        }
    }, []);

    useEffect(() => {
        loadChats();
        const iv = setInterval(async () => {
            try {
                const res = await fetch(`${API_BASE}/api/health`);
                setIsConnected(res.ok);
            } catch {
                setIsConnected(false);
            }
        }, 10000);
        return () => clearInterval(iv);
    }, [loadChats]);

    const newChat = async () => {
        try {
            await fetch(`${API_BASE}/api/chat/new`, { method: 'POST' });
            await loadChats();
            setView('chat');
        } catch { /* ignore */ }
    };

    const selectChat = async (id: string) => {
        try {
            await fetch(`${API_BASE}/api/chat/switch/${id}`, { method: 'POST' });
            setCurrentChatId(id);
            setView('chat');
        } catch { /* ignore */ }
    };

    const deleteChat = async (id: string) => {
        try {
            await fetch(`${API_BASE}/api/chat/${id}`, { method: 'DELETE' });
            await loadChats();
        } catch { /* ignore */ }
    };

    return (
        <div className="flex h-screen bg-[var(--bg-primary)]">
            {/* ============ SLIM RAIL ============ */}
            <AnimatePresence initial={false}>
                {sidebarOpen && (
                    <motion.aside
                        initial={{ width: 0, opacity: 0 }}
                        animate={{ width: 232, opacity: 1 }}
                        exit={{ width: 0, opacity: 0 }}
                        transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
                        className="bg-[var(--bg-sidebar)] border-r border-[var(--border)] overflow-hidden shrink-0 flex flex-col"
                    >
                        <div className="w-[232px] h-full flex flex-col">
                            {/* Brand */}
                            <div className="px-4 h-14 flex items-center gap-2.5 border-b border-[var(--border)]">
                                <div
                                    className="w-7 h-7 rounded-lg grid place-items-center text-[13px] font-bold"
                                    style={{
                                        background: 'var(--accent)',
                                        color: '#141a12',
                                        fontFamily: 'var(--font-display)',
                                    }}
                                >
                                    M
                                </div>
                                <span
                                    className="font-semibold text-[14px] tracking-wide"
                                    style={{ fontFamily: 'var(--font-display)' }}
                                >
                                    Murphix
                                </span>
                                <button
                                    onClick={() => setSidebarOpen(false)}
                                    className="ml-auto p-1.5 rounded-md hover:bg-[var(--surface-hover)] text-[var(--text-faint)] hover:text-[var(--text-primary)] transition-colors"
                                >
                                    <PanelLeftClose className="w-4 h-4" />
                                </button>
                            </div>

                            {/* New chat */}
                            <div className="px-3 pt-3">
                                <button
                                    onClick={newChat}
                                    className="w-full flex items-center gap-2.5 px-3 py-2.5 rounded-lg border border-[var(--border-strong)] text-[13px] font-medium text-[var(--text-primary)] hover:bg-[var(--surface-hover)] transition-colors"
                                >
                                    <Plus className="w-4 h-4 text-[var(--accent)]" />
                                    New chat
                                </button>
                            </div>

                            {/* History */}
                            <div className="flex-1 overflow-y-auto px-3 pt-4 pb-2">
                                <div className="eyebrow px-1 mb-2">Recent</div>
                                <div className="space-y-0.5">
                                    {chats.map((chat) => (
                                        <div
                                            key={chat.id}
                                            onClick={() => selectChat(chat.id)}
                                            className={`chat-history-item group flex-row items-center justify-between !flex ${
                                                chat.is_current ? 'active' : ''
                                            }`}
                                        >
                                            <span className="chat-history-title flex items-center gap-2 min-w-0">
                                                <MessageSquare className="w-3.5 h-3.5 shrink-0 opacity-40" />
                                                <span className="truncate">{chat.title}</span>
                                            </span>
                                            <button
                                                onClick={(e) => {
                                                    e.stopPropagation();
                                                    deleteChat(chat.id);
                                                }}
                                                className="opacity-0 group-hover:opacity-100 p-1 hover:text-red-400 transition-all shrink-0"
                                                title="Delete"
                                            >
                                                <Trash2 className="w-3 h-3" />
                                            </button>
                                        </div>
                                    ))}
                                    {chats.length === 0 && (
                                        <p className="text-xs text-[var(--text-faint)] px-1 py-3">
                                            No conversations yet
                                        </p>
                                    )}
                                </div>
                            </div>

                            {/* Footer */}
                            <div className="p-3 border-t border-[var(--border)] flex items-center gap-2">
                                <button
                                    onClick={() => setView(view === 'settings' ? 'chat' : 'settings')}
                                    className={`flex items-center gap-2 px-3 py-2 rounded-lg text-[12.5px] transition-colors ${
                                        view === 'settings'
                                            ? 'bg-[var(--accent-soft)] text-[var(--accent-hover)]'
                                            : 'text-[var(--text-secondary)] hover:bg-[var(--surface-hover)] hover:text-[var(--text-primary)]'
                                    }`}
                                >
                                    {view === 'settings' ? <ArrowLeft className="w-4 h-4" /> : <Settings className="w-4 h-4" />}
                                    {view === 'settings' ? 'Back to chat' : 'Settings'}
                                </button>
                                <div className="ml-auto flex items-center gap-1.5 pr-1">
                                    <span
                                        className={isConnected ? 'status-online' : 'status-offline'}
                                        style={{ width: 6, height: 6 }}
                                    />
                                </div>
                            </div>
                        </div>
                    </motion.aside>
                )}
            </AnimatePresence>

            {!sidebarOpen && (
                <button
                    onClick={() => setSidebarOpen(true)}
                    className="fixed top-4 left-4 z-30 p-2 rounded-lg bg-[var(--bg-secondary)] border border-[var(--border)] text-[var(--text-secondary)] hover:text-[var(--text-primary)] transition-colors"
                    title="Show sidebar"
                >
                    <PanelLeft className="w-4 h-4" />
                </button>
            )}

            {/* ============ MAIN ============ */}
            <main className="flex-1 min-w-0 flex flex-col">
                {view === 'settings' ? (
                    <SettingsView />
                ) : currentChatId ? (
                    <ChatView
                        key={currentChatId}
                        chatId={currentChatId}
                        onChatsChanged={loadChats}
                    />
                ) : (
                    <div className="flex-1 grid place-items-center text-[var(--text-faint)] text-sm">
                        Starting Murphix…
                    </div>
                )}
            </main>
        </div>
    );
}

export default App;
