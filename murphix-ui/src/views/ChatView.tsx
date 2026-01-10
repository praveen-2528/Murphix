import { useState, useRef, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { GaugeControl } from '../components/GaugeControl';
import { TypingText } from '../components/TypingText';
import { Toast, useToast } from '../components/Toast';
import {
    Send,
    Square,
    Copy,
    Check,
    Sparkles,
    CheckCircle,
    Zap,
    Wifi,
    Trash2,
    RefreshCw,
    MessageSquare,
    FolderOpen,
    Volume2,
    Sun,
    Monitor,
    Settings,
    ChevronLeft,
    ChevronRight,
    ChevronDown,
    Power,
    Moon,
    Lock,
    RotateCcw,
    Cpu,
    HardDrive
} from 'lucide-react';

const API_BASE = 'http://127.0.0.1:8765';

interface Message {
    id: string;
    role: 'user' | 'ai';
    content: string;
    timestamp: Date;
    taskExecuted?: boolean;
    usedInternet?: boolean;
    isStreaming?: boolean;
}

interface RecentChat {
    id: string;
    title: string;
    message_count: number;
    is_current: boolean;
    updated_at: string;
}

// Helper function for time-based greeting
function getGreeting(): { text: string; emoji: string } {
    const hour = new Date().getHours();
    if (hour >= 5 && hour < 12) return { text: 'Good morning', emoji: '☀️' };
    if (hour >= 12 && hour < 17) return { text: 'Good afternoon', emoji: '🌤️' };
    if (hour >= 17 && hour < 21) return { text: 'Good evening', emoji: '🌅' };
    return { text: 'Good night', emoji: '🌙' };
}

// Helper function for relative time
function getRelativeTime(date: Date): string {
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffMins = Math.floor(diffMs / 60000);
    const diffHours = Math.floor(diffMs / 3600000);
    const diffDays = Math.floor(diffMs / 86400000);

    if (diffMins < 1) return 'Just now';
    if (diffMins < 60) return `${diffMins}m ago`;
    if (diffHours < 24) return `${diffHours}h ago`;
    if (diffDays === 1) return 'Yesterday';
    if (diffDays < 7) return `${diffDays}d ago`;
    return date.toLocaleDateString();
}

// Helper to group chats by date
function getChatDateLabel(dateStr: string): string {
    const date = new Date(dateStr);
    const now = new Date();
    const diffDays = Math.floor((now.getTime() - date.getTime()) / 86400000);

    if (diffDays === 0) return 'Today';
    if (diffDays === 1) return 'Yesterday';
    if (diffDays < 7) return 'This Week';
    return 'Earlier';
}

export function ChatView() {
    const [messages, setMessages] = useState<Message[]>([]);
    const [input, setInput] = useState('');
    const [isLoading, setIsLoading] = useState(false);
    const [copiedId, setCopiedId] = useState<string | null>(null);
    const [leftSidebarOpen, setLeftSidebarOpen] = useState(true);
    const [rightSidebarOpen, setRightSidebarOpen] = useState(true);
    const [volume, setVolume] = useState(50);
    const [brightness, setBrightness] = useState(100);
    const [recentChats, setRecentChats] = useState<RecentChat[]>([]);
    const [currentChatId, setCurrentChatId] = useState<string | null>(null);
    const [showScrollIndicator, setShowScrollIndicator] = useState(false);
    const messagesEndRef = useRef<HTMLDivElement>(null);
    const messagesContainerRef = useRef<HTMLDivElement>(null);
    const abortControllerRef = useRef<AbortController | null>(null);
    const { toasts, addToast, removeToast } = useToast();

    const scrollToBottom = () => {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
        setShowScrollIndicator(false);
    };

    // Handle scroll to show/hide scroll indicator
    const handleScroll = () => {
        if (messagesContainerRef.current) {
            const { scrollTop, scrollHeight, clientHeight } = messagesContainerRef.current;
            const isNearBottom = scrollHeight - scrollTop - clientHeight < 100;
            setShowScrollIndicator(!isNearBottom && messages.length > 2);
        }
    };

    useEffect(() => {
        scrollToBottom();
    }, [messages]);

    // Load recent chats on mount
    useEffect(() => {
        loadRecentChats();
    }, []);

    const loadRecentChats = async () => {
        try {
            const res = await fetch(`${API_BASE}/api/chats`);
            const data = await res.json();
            setRecentChats(data.chats || []);
            setCurrentChatId(data.current_chat_id);
        } catch (e) { console.error('Failed to load chats:', e); }
    };

    const copyMessage = async (id: string, content: string) => {
        await navigator.clipboard.writeText(content);
        setCopiedId(id);
        addToast('success', 'Message copied to clipboard');
        setTimeout(() => setCopiedId(null), 2000);
    };

    const stopGeneration = () => {
        if (abortControllerRef.current) {
            abortControllerRef.current.abort();
            abortControllerRef.current = null;
            setIsLoading(false);
            setMessages(prev => prev.map(msg =>
                msg.isStreaming ? { ...msg, isStreaming: false } : msg
            ));
            addToast('info', 'Generation stopped');
        }
    };

    const newChat = async () => {
        try {
            const res = await fetch(`${API_BASE}/api/chat/new`, { method: 'POST' });
            const data = await res.json();
            setMessages([]);
            setCurrentChatId(data.chat_id);
            loadRecentChats();
            addToast('success', 'Started new chat');
        } catch (e) { console.error('Failed to create new chat:', e); }
    };

    const switchChat = async (chatId: string) => {
        try {
            const res = await fetch(`${API_BASE}/api/chat/switch/${chatId}`, { method: 'POST' });
            const data = await res.json();
            if (data.success) {
                const chatMessages: Message[] = data.messages.map((msg: [string, string], index: number) => ({
                    id: `${chatId}-${index}`,
                    role: msg[0] as 'user' | 'ai',
                    content: msg[1],
                    timestamp: new Date()
                }));
                setMessages(chatMessages);
                setCurrentChatId(chatId);
                loadRecentChats();
            }
        } catch (e) { console.error('Failed to switch chat:', e); }
    };

    const deleteChat = async (chatId: string) => {
        try {
            await fetch(`${API_BASE}/api/chat/${chatId}`, { method: 'DELETE' });
            loadRecentChats();
            if (chatId === currentChatId) {
                setMessages([]);
            }
            addToast('success', 'Chat deleted');
        } catch (e) { console.error('Failed to delete chat:', e); }
    };

    const loadSystemSettings = async () => {
        try {
            const res = await fetch(`${API_BASE}/api/system/settings`);
            const data = await res.json();
            setVolume(data.volume || 50);
            setBrightness(data.brightness || 50);
        } catch (e) { console.error('Failed to load system settings:', e); }
    };

    useEffect(() => {
        loadSystemSettings();
    }, []);

    const applyVolume = async (newValue: number) => {
        setVolume(newValue);
        try {
            await fetch(`${API_BASE}/api/system`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ action: 'volume', value: newValue })
            });
            addToast('success', `Volume set to ${newValue}%`);
        } catch (e) { console.error(e); }
    };

    const applyBrightness = async (newValue: number) => {
        setBrightness(newValue);
        try {
            await fetch(`${API_BASE}/api/system`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ action: 'brightness', value: newValue })
            });
            addToast('success', `Brightness set to ${newValue}%`);
        } catch (e) { console.error(e); }
    };

    const executeQuickAction = async (command: string, label: string) => {
        setInput(command);
        addToast('info', `Executing: ${label}...`);
    };

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        if (!input.trim() || isLoading) return;

        const userMessage: Message = {
            id: Date.now().toString(),
            role: 'user',
            content: input.trim(),
            timestamp: new Date(),
        };

        const aiMessageId = (Date.now() + 1).toString();
        const aiMessage: Message = {
            id: aiMessageId,
            role: 'ai',
            content: '',
            timestamp: new Date(),
            isStreaming: true,
        };

        setMessages(prev => [...prev, userMessage, aiMessage]);
        setInput('');
        setIsLoading(true);
        abortControllerRef.current = new AbortController();

        try {
            const response = await fetch(`${API_BASE}/api/chat/stream`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ message: userMessage.content }),
                signal: abortControllerRef.current.signal,
            });

            if (!response.ok) throw new Error(`API error: ${response.status}`);
            const reader = response.body?.getReader();
            if (!reader) throw new Error('No response body');

            const decoder = new TextDecoder();
            let fullContent = '';
            let usedInternet = false;
            let taskExecuted = false;

            while (true) {
                const { done, value } = await reader.read();
                if (done) break;
                const text = decoder.decode(value);
                for (const line of text.split('\n')) {
                    if (line.startsWith('data: ')) {
                        try {
                            const data = JSON.parse(line.slice(6));
                            if (data.chunk) {
                                fullContent += data.chunk;
                                setMessages(prev => prev.map(msg =>
                                    msg.id === aiMessageId ? { ...msg, content: fullContent } : msg
                                ));
                            }
                            if (data.done) {
                                usedInternet = data.used_internet || false;
                                taskExecuted = data.task_executed || false;
                            }
                        } catch { }
                    }
                }
            }

            setMessages(prev => prev.map(msg =>
                msg.id === aiMessageId
                    ? { ...msg, content: fullContent, isStreaming: false, usedInternet, taskExecuted }
                    : msg
            ));
            loadRecentChats();
            if (taskExecuted) {
                loadSystemSettings();
                addToast('success', 'Task completed successfully!');
            }
        } catch (error) {
            if ((error as Error).name !== 'AbortError') {
                setMessages(prev => prev.map(msg =>
                    msg.id === aiMessageId
                        ? { ...msg, content: `❌ Error connecting to Murphix`, isStreaming: false }
                        : msg
                ));
                addToast('error', 'Failed to get response');
            }
        } finally {
            setIsLoading(false);
        }
    };

    const greeting = getGreeting();

    // Group recent chats by date
    const groupedChats = recentChats.reduce((acc, chat) => {
        const label = getChatDateLabel(chat.updated_at);
        if (!acc[label]) acc[label] = [];
        acc[label].push(chat);
        return acc;
    }, {} as Record<string, RecentChat[]>);

    return (
        <div className="flex h-full w-full bg-[var(--bg-primary)] relative">
            {/* Toast Notifications */}
            <Toast toasts={toasts} removeToast={removeToast} />

            {/* LEFT SIDEBAR - History & Files */}
            <div className={`${leftSidebarOpen ? 'w-64' : 'w-0'} transition-all duration-300 border-r border-[var(--glass-border)] glass-panel overflow-hidden flex-shrink-0`}>
                <div className="w-64 h-full flex flex-col">

                    {/* Navigation */}
                    <div className="p-4 space-y-2">
                        <button className="w-full flex items-center gap-4 px-4 py-3 rounded-lg bg-[var(--accent-orange)]/15 text-[var(--accent-orange)] text-sm quick-action-btn border border-[var(--accent-orange)]/20 ripple-container" style={{ fontFamily: 'var(--font-satoshi)', fontWeight: 500 }}>
                            <MessageSquare className="w-4 h-4" />
                            <span>Chat</span>
                        </button>
                        <button className="w-full flex items-center gap-4 px-4 py-3 rounded-lg text-[var(--text-secondary)] hover:text-[var(--accent-orange)] hover:bg-[var(--accent-orange)]/10 text-sm quick-action-btn transition-colors ripple-container" style={{ fontFamily: 'var(--font-satoshi)', fontWeight: 500 }}>
                            <FolderOpen className="w-4 h-4" />
                            <span>Files</span>
                        </button>
                    </div>

                    {/* Chat History with Date Separators */}
                    <div className="flex-1 p-3 overflow-y-auto">
                        {Object.entries(groupedChats).map(([dateLabel, chats]) => (
                            <div key={dateLabel}>
                                <div className="date-separator text-[10px] my-2">
                                    <span>{dateLabel}</span>
                                </div>
                                <div className="space-y-1">
                                    {chats.map((chat) => (
                                        <div
                                            key={chat.id}
                                            onClick={() => switchChat(chat.id)}
                                            className={`chat-history-item ${chat.is_current ? 'active' : ''}`}
                                        >
                                            <span className="chat-history-title">{chat.title}</span>
                                            <div className="flex items-center justify-between">
                                                <span className="chat-history-meta">{chat.message_count} messages</span>
                                                {!chat.is_current && (
                                                    <button
                                                        onClick={(e) => { e.stopPropagation(); deleteChat(chat.id); }}
                                                        className="opacity-0 group-hover:opacity-100 p-1 hover:text-red-400 transition-opacity"
                                                    >
                                                        <Trash2 className="w-3 h-3" />
                                                    </button>
                                                )}
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            </div>
                        ))}
                        {recentChats.length === 0 && (
                            <div className="text-center py-8">
                                <MessageSquare className="w-8 h-8 mx-auto mb-3 text-[var(--text-secondary)]/30" />
                                <p className="text-xs text-[var(--text-secondary)]/50">No chats yet</p>
                            </div>
                        )}
                    </div>

                    {/* New Chat Button */}
                    <div className="p-3 border-t border-[var(--border)]">
                        <button
                            onClick={newChat}
                            className="w-full py-2.5 rounded-lg bg-gradient-to-r from-violet-500/20 to-fuchsia-500/20 text-purple-400 text-sm hover:from-violet-500/30 hover:to-fuchsia-500/30 transition-all border border-purple-500/20 ripple-container"
                        >
                            + New Chat
                        </button>
                    </div>
                </div>
            </div>

            {/* Toggle Left Sidebar */}
            <button
                onClick={() => setLeftSidebarOpen(!leftSidebarOpen)}
                className="absolute left-0 top-1/2 -translate-y-1/2 z-10 p-1.5 bg-[var(--bg-secondary)] border border-[var(--border)] rounded-r-lg text-[var(--text-secondary)] hover:text-[var(--text-primary)] transition-all hover:bg-[var(--bg-tertiary)]"
                style={{ left: leftSidebarOpen ? '256px' : '0' }}
            >
                {leftSidebarOpen ? <ChevronLeft className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
            </button>

            {/* CENTER - Chat Interface */}
            <div className="flex-1 flex flex-col min-w-0 relative">
                {/* Chat Header */}
                {messages.length > 0 && (
                    <div className="flex items-center justify-end px-6 py-3 border-b border-[var(--border)]">
                        <button onClick={newChat} className="p-2 rounded-lg hover:bg-red-500/10 text-[var(--text-secondary)] hover:text-red-400 transition-all ripple-container" title="New Chat">
                            <RefreshCw className="w-5 h-5" />
                        </button>
                    </div>
                )}

                {/* Messages */}
                <div
                    ref={messagesContainerRef}
                    onScroll={handleScroll}
                    className="flex-1 overflow-y-auto p-8 my-6 mx-4 rounded-2xl relative"
                    style={{ backgroundColor: 'rgba(80, 118, 135, 0.65)' }}
                >
                    {messages.length === 0 ? (
                        <div className="flex flex-col items-center justify-center h-full text-center">
                            {/* Animated Icon */}
                            <motion.div
                                initial={{ scale: 0, opacity: 0 }}
                                animate={{ scale: 1, opacity: 1 }}
                                transition={{ duration: 0.5, type: 'spring' }}
                                className="w-24 h-24 rounded-2xl bg-gradient-to-br from-violet-500 via-fuchsia-500 to-pink-500 flex items-center justify-center mb-6 shadow-2xl animate-gradient"
                                style={{ backgroundSize: '200% 200%' }}
                            >
                                <Sparkles className="w-12 h-12 text-white" />
                            </motion.div>

                            {/* Personalized Greeting */}
                            <motion.h3
                                initial={{ opacity: 0, y: 10 }}
                                animate={{ opacity: 1, y: 0 }}
                                transition={{ delay: 0.2 }}
                                className="text-2xl font-bold text-[var(--text-primary)] mb-2"
                            >
                                {greeting.text}! <span className="greeting-emoji">{greeting.emoji}</span>
                            </motion.h3>
                            <motion.p
                                initial={{ opacity: 0, y: 10 }}
                                animate={{ opacity: 1, y: 0 }}
                                transition={{ delay: 0.3 }}
                                className="text-[var(--text-secondary)] max-w-sm mb-8"
                            >
                                I'm Murphix, your AI assistant. Ask me anything!
                            </motion.p>

                            {/* Suggestion Chips with Staggered Animation */}
                            <motion.div
                                initial={{ opacity: 0 }}
                                animate={{ opacity: 1 }}
                                transition={{ delay: 0.4 }}
                                className="flex flex-wrap gap-3 justify-center"
                            >
                                {['Who are you?', 'Set volume to 50%', 'Minimize all windows', 'Lock my screen'].map((s, i) => (
                                    <motion.button
                                        key={s}
                                        initial={{ opacity: 0, y: 10 }}
                                        animate={{ opacity: 1, y: 0 }}
                                        transition={{ delay: 0.5 + i * 0.1 }}
                                        onClick={() => setInput(s)}
                                        className="suggestion-chip"
                                    >
                                        {s}
                                    </motion.button>
                                ))}
                            </motion.div>
                        </div>
                    ) : (
                        <div className="w-full px-20 pt-8 pb-8 space-y-6">
                            <AnimatePresence mode="popLayout">
                                {messages.map((message) => (
                                    <motion.div
                                        key={message.id}
                                        initial={{ opacity: 0, y: 20 }}
                                        animate={{ opacity: 1, y: 0 }}
                                        transition={{ duration: 0.3 }}
                                        className={`flex gap-4 ${message.role === 'user' ? 'justify-end' : 'justify-start'}`}
                                    >
                                        {/* AI Avatar */}
                                        {message.role === 'ai' && (
                                            <motion.div
                                                initial={{ scale: 0 }}
                                                animate={{ scale: 1 }}
                                                className="flex-shrink-0 w-10 h-10 rounded-xl avatar-ai flex items-center justify-center"
                                            >
                                                <span className="text-white font-serif italic text-lg">m</span>
                                            </motion.div>
                                        )}

                                        {/* Message Bubble */}
                                        <div className={`group max-w-[70%] ${message.role === 'user' ? 'order-first' : ''}`}>
                                            <div
                                                className={`px-6 py-4 text-white ${message.role === 'ai' ? 'message-bubble-ai' : 'message-bubble-user'
                                                    }`}
                                            >
                                                {message.role === 'ai' && (message.taskExecuted || message.usedInternet) && (
                                                    <div className="flex gap-2 text-xs mb-3 pb-2 border-b border-white/10">
                                                        {message.taskExecuted && (
                                                            <span className="flex items-center gap-1 text-green-400 bg-green-400/10 px-2 py-0.5 rounded-full">
                                                                <Zap className="w-3 h-3" />Done
                                                            </span>
                                                        )}
                                                        {message.usedInternet && (
                                                            <span className="flex items-center gap-1 text-blue-400 bg-blue-400/10 px-2 py-0.5 rounded-full">
                                                                <Wifi className="w-3 h-3" />Web
                                                            </span>
                                                        )}
                                                    </div>
                                                )}
                                                <p className={`text-sm whitespace-pre-wrap leading-relaxed message-text break-words ${message.isStreaming ? 'typing-effect' : ''}`}>
                                                    {message.role === 'ai' && message.isStreaming ? (
                                                        <TypingText
                                                            text={message.content}
                                                            isStreaming={message.isStreaming}
                                                            baseDelay={20}
                                                        />
                                                    ) : (
                                                        message.content
                                                    )}
                                                    {message.isStreaming && (
                                                        <motion.span
                                                            className="inline-block ml-1 w-2 h-4 bg-purple-400 rounded-sm"
                                                            animate={{ opacity: [1, 0.3, 1] }}
                                                            transition={{ repeat: Infinity, duration: 0.7 }}
                                                        />
                                                    )}
                                                </p>
                                            </div>
                                            <div className={`flex items-center gap-2 mt-2 px-1 ${message.role === 'user' ? 'justify-end' : ''}`}>
                                                <span className="text-[10px] text-white/40">
                                                    {getRelativeTime(message.timestamp)}
                                                </span>
                                                {!message.isStreaming && message.role === 'ai' && <CheckCircle className="w-3 h-3 text-green-500/50" />}
                                                {!message.isStreaming && (
                                                    <button
                                                        onClick={() => copyMessage(message.id, message.content)}
                                                        className="opacity-0 group-hover:opacity-100 p-1 rounded transition-all hover:bg-white/10"
                                                    >
                                                        {copiedId === message.id ? <Check className="w-3 h-3 text-green-400" /> : <Copy className="w-3 h-3 text-white/50" />}
                                                    </button>
                                                )}
                                            </div>
                                        </div>

                                        {/* User Avatar */}
                                        {message.role === 'user' && (
                                            <motion.div
                                                initial={{ scale: 0 }}
                                                animate={{ scale: 1 }}
                                                className="flex-shrink-0 w-10 h-10 rounded-xl avatar-user flex items-center justify-center"
                                            >
                                                <span className="text-white font-serif italic text-lg">u</span>
                                            </motion.div>
                                        )}
                                    </motion.div>
                                ))}
                            </AnimatePresence>
                            <div ref={messagesEndRef} />
                        </div>
                    )}

                    {/* Scroll to Bottom Indicator */}
                    <AnimatePresence>
                        {showScrollIndicator && (
                            <motion.button
                                initial={{ opacity: 0, y: 20 }}
                                animate={{ opacity: 1, y: 0 }}
                                exit={{ opacity: 0, y: 20 }}
                                onClick={scrollToBottom}
                                className="scroll-indicator"
                            >
                                <ChevronDown className="w-4 h-4 animate-scroll-bounce" />
                                New messages
                            </motion.button>
                        )}
                    </AnimatePresence>
                </div>

                {/* Input */}
                <div className="px-6 py-4 border-t border-[var(--border)]">
                    <form onSubmit={handleSubmit} className="max-w-3xl mx-auto flex items-center gap-3">
                        <div className="flex-1 relative">
                            <input
                                type="text"
                                value={input}
                                onChange={(e) => setInput(e.target.value)}
                                placeholder="Try: 'Set volume to 50%' or ask me anything..."
                                className="w-full px-5 py-3.5 pr-12 chat-input-enhanced text-[var(--text-primary)]"
                                disabled={isLoading}
                            />
                            {isLoading && (
                                <div className="absolute right-4 top-1/2 -translate-y-1/2">
                                    <motion.div
                                        className="w-5 h-5 border-2 border-purple-500 border-t-transparent rounded-full"
                                        animate={{ rotate: 360 }}
                                        transition={{ repeat: Infinity, duration: 1, ease: 'linear' }}
                                    />
                                </div>
                            )}
                        </div>
                        {isLoading ? (
                            <button
                                type="button"
                                onClick={stopGeneration}
                                className="p-3.5 rounded-xl bg-red-500 text-white float-hover shadow-lg shadow-red-500/30 ripple-container"
                            >
                                <Square className="w-5 h-5" />
                            </button>
                        ) : (
                            <button
                                type="submit"
                                disabled={!input.trim()}
                                className="p-3.5 send-button-enhanced text-white ripple-container"
                            >
                                <Send className="w-5 h-5" />
                            </button>
                        )}
                    </form>
                </div>
            </div>

            {/* Toggle Right Sidebar */}
            <button
                onClick={() => setRightSidebarOpen(!rightSidebarOpen)}
                className="absolute right-0 top-1/2 -translate-y-1/2 z-10 p-1.5 bg-[var(--bg-secondary)] border border-[var(--border)] rounded-l-lg text-[var(--text-secondary)] hover:text-[var(--text-primary)] transition-all hover:bg-[var(--bg-tertiary)]"
                style={{ right: rightSidebarOpen ? '256px' : '0' }}
            >
                {rightSidebarOpen ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
            </button>

            {/* RIGHT SIDEBAR - Quick Settings */}
            <div className={`${rightSidebarOpen ? 'w-64' : 'w-0'} transition-all duration-300 border-l border-[var(--glass-border)] glass-panel overflow-hidden flex-shrink-0`}>
                <div className="w-64 h-full flex flex-col">
                    <div className="p-4 border-b border-[var(--glass-border)]">
                        <div className="flex items-center gap-2 float-subtle">
                            <Settings className="w-5 h-5 text-[var(--text-secondary)]" />
                            <span className="font-semibold text-[var(--text-primary)]">Quick Settings</span>
                        </div>
                    </div>

                    <div className="flex-1 p-4 space-y-5 overflow-y-auto">
                        {/* Gauges Side by Side */}
                        <div className="flex gap-2 justify-center">
                            <GaugeControl
                                value={volume}
                                onChange={setVolume}
                                onChangeEnd={applyVolume}
                                label="Volume"
                                icon={<Volume2 className="w-3 h-3" />}
                                color="#A78BFA"
                            />
                            <GaugeControl
                                value={brightness}
                                onChange={setBrightness}
                                onChangeEnd={applyBrightness}
                                label="Brightness"
                                icon={<Sun className="w-3 h-3" />}
                                color="#FBBF24"
                            />
                        </div>

                        {/* Quick Actions - Enhanced */}
                        <div>
                            <div className="text-xs text-[var(--text-secondary)] uppercase tracking-wider mb-3 flex items-center gap-2">
                                <Zap className="w-3 h-3" />
                                Quick Actions
                            </div>
                            <div className="space-y-2">
                                <button
                                    onClick={() => executeQuickAction('minimize all windows', 'Minimize All')}
                                    className="quick-action-enhanced w-full"
                                >
                                    <div className="icon">
                                        <Monitor className="w-4 h-4 text-blue-400" />
                                    </div>
                                    <span>Minimize All</span>
                                </button>
                                <button
                                    onClick={() => executeQuickAction('lock screen', 'Lock Screen')}
                                    className="quick-action-enhanced w-full"
                                >
                                    <div className="icon">
                                        <Lock className="w-4 h-4 text-yellow-400" />
                                    </div>
                                    <span>Lock Screen</span>
                                </button>
                                <button
                                    onClick={() => executeQuickAction('sleep system', 'Sleep')}
                                    className="quick-action-enhanced w-full"
                                >
                                    <div className="icon">
                                        <Moon className="w-4 h-4 text-purple-400" />
                                    </div>
                                    <span>Sleep</span>
                                </button>
                                <button
                                    onClick={() => executeQuickAction('restart system', 'Restart')}
                                    className="quick-action-enhanced w-full"
                                >
                                    <div className="icon">
                                        <RotateCcw className="w-4 h-4 text-orange-400" />
                                    </div>
                                    <span>Restart</span>
                                </button>
                                <button
                                    onClick={() => executeQuickAction('shutdown system', 'Shutdown')}
                                    className="quick-action-enhanced w-full"
                                >
                                    <div className="icon">
                                        <Power className="w-4 h-4 text-red-400" />
                                    </div>
                                    <span>Shutdown</span>
                                </button>
                            </div>
                        </div>

                        {/* System Info */}
                        <div>
                            <div className="text-xs text-[var(--text-secondary)] uppercase tracking-wider mb-3 flex items-center gap-2">
                                <Cpu className="w-3 h-3" />
                                System
                            </div>
                            <div className="space-y-2">
                                <div className="system-stat-card">
                                    <Cpu className="w-4 h-4 text-cyan-400" />
                                    <div className="flex-1">
                                        <div className="flex justify-between text-xs mb-1">
                                            <span className="text-[var(--text-secondary)]">CPU</span>
                                            <span className="text-[var(--text-primary)]">--</span>
                                        </div>
                                        <div className="stat-progress">
                                            <div className="stat-progress-fill bg-cyan-400" style={{ width: '0%' }} />
                                        </div>
                                    </div>
                                </div>
                                <div className="system-stat-card">
                                    <HardDrive className="w-4 h-4 text-emerald-400" />
                                    <div className="flex-1">
                                        <div className="flex justify-between text-xs mb-1">
                                            <span className="text-[var(--text-secondary)]">Memory</span>
                                            <span className="text-[var(--text-primary)]">--</span>
                                        </div>
                                        <div className="stat-progress">
                                            <div className="stat-progress-fill bg-emerald-400" style={{ width: '0%' }} />
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    );
}
