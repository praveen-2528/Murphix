import { useState, useRef, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { TypingText } from '../components/TypingText';
import { Toast, useToast } from '../components/Toast';
import {
    Send,
    Square,
    Copy,
    Check,
    Sparkles,
    Zap,
    Globe,
    ChevronDown,
    Sun,
    CloudSun,
    Sunset,
    Moon,
    Wrench,
} from 'lucide-react';

const API_BASE = 'http://127.0.0.1:8765';

/** Shared content column - hero, messages and composer align perfectly */
const COL = 'chat-col';

interface Message {
    id: string;
    role: 'user' | 'ai';
    content: string;
    timestamp: Date;
    taskExecuted?: boolean;
    usedInternet?: boolean;
    isStreaming?: boolean;
}

const PROMPT_CARDS = [
    { icon: Sparkles, title: 'Meet your assistant', sub: '"who are you?"', command: 'who are you?' },
    { icon: Wrench, title: 'Control the PC', sub: '"set volume to 50%"', command: 'set volume to 50%' },
    { icon: Zap, title: 'Files & folders', sub: '"list files on my desktop"', command: 'list files on my desktop' },
    { icon: Globe, title: 'Research live', sub: '"latest news about AI"', command: 'latest news about AI' },
];

function getGreeting(): { text: string; Icon: typeof Sun; tone: string } {
    const hour = new Date().getHours();
    if (hour >= 5 && hour < 12) return { text: 'Good morning', Icon: Sun, tone: '#d3bd7e' };
    if (hour >= 12 && hour < 17) return { text: 'Good afternoon', Icon: CloudSun, tone: '#a9c295' };
    if (hour >= 17 && hour < 21) return { text: 'Good evening', Icon: Sunset, tone: '#8fae7b' };
    return { text: 'Working late', Icon: Moon, tone: '#b2c48c' };
}

function getRelativeTime(date: Date): string {
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffMins = Math.floor(diffMs / 60000);
    const diffHours = Math.floor(diffMs / 3600000);
    const diffDays = Math.floor(diffMs / 86400000);
    if (diffMins < 1) return 'now';
    if (diffMins < 60) return `${diffMins}m ago`;
    if (diffHours < 24) return `${diffHours}h ago`;
    if (diffDays === 1) return 'yesterday';
    return date.toLocaleDateString();
}

/**
 * Splits an AI message into render blocks:
 * plain text / agent thoughts (→ ...) / action chips ([actions: ...])
 */
function parseBlocks(content: string): Array<{ type: 'text' | 'thought' | 'actions'; text: string }> {
    const blocks: Array<{ type: 'text' | 'thought' | 'actions'; text: string }> = [];
    let textBuf: string[] = [];
    for (const line of content.split('\n')) {
        const t = line.trim();
        if (t.startsWith('→')) {
            if (textBuf.length) blocks.push({ type: 'text', text: textBuf.join('\n') });
            textBuf = [];
            blocks.push({ type: 'thought', text: t.replace(/^→\s*/, '') });
        } else if (t.startsWith('[actions:')) {
            if (textBuf.length) blocks.push({ type: 'text', text: textBuf.join('\n') });
            textBuf = [];
            blocks.push({ type: 'actions', text: t });
        } else {
            textBuf.push(line);
        }
    }
    if (textBuf.length) blocks.push({ type: 'text', text: textBuf.join('\n') });
    return blocks;
}

/** Strip backend status prefixes + emojis from displayed text */
function prettifyContent(content: string): string {
    return content
        .split('\n')
        .map((line) =>
            line
                .replace(/^[✅❌⚠]+\s*/, '')
                .replace(/^[a-z][a-z0-9_]*:\s*/i, '')
                .replace(/[\u{1F000}-\u{1FAFF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}\u{FE0F}]/gu, '')
        )
        .join('\n')
        .replace(/[ \t]{2,}/g, ' ')
        .trim();
}

function ChatBlock({ block }: { block: { type: string; text: string } }) {
    if (block.type === 'thought') {
        return (
            <div className="agent-thought">
                <Wrench className="w-3 h-3 inline mr-1.5 -mt-0.5" />
                {block.text}
            </div>
        );
    }
    if (block.type === 'actions') {
        const tools = block.text
            .replace(/^\[actions:\s*/, '')
            .replace(/\]$/, '')
            .split('|')
            .map((s) => s.trim())
            .filter(Boolean);
        return (
            <div className="flex flex-wrap gap-1.5 my-1.5">
                {tools.map((t, i) => (
                    <span key={i} className="agent-action-chip">
                        <Wrench className="w-3 h-3" />
                        {t}
                    </span>
                ))}
            </div>
        );
    }
    return (
        <p className="text-[14px] whitespace-pre-wrap leading-relaxed break-words">
            {prettifyContent(block.text)}
        </p>
    );
}

interface ChatViewProps {
    chatId: string;
    onChatsChanged: () => void;
}

export function ChatView({ chatId, onChatsChanged }: ChatViewProps) {
    const [messages, setMessages] = useState<Message[]>([]);
    const [input, setInput] = useState('');
    const [isLoading, setIsLoading] = useState(false);
    const [copiedId, setCopiedId] = useState<string | null>(null);
    const [showScrollIndicator, setShowScrollIndicator] = useState(false);
    const messagesEndRef = useRef<HTMLDivElement>(null);
    const messagesContainerRef = useRef<HTMLDivElement>(null);
    const abortControllerRef = useRef<AbortController | null>(null);
    const { toasts, addToast, removeToast } = useToast();

    const scrollToBottom = () => {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
        setShowScrollIndicator(false);
    };

    useEffect(() => {
        scrollToBottom();
    }, [messages]);

    // Load messages whenever the active chat changes
    useEffect(() => {
        let active = true;
        const load = async () => {
            try {
                const res = await fetch(`${API_BASE}/api/chat/${chatId}`);
                if (!res.ok) return;
                const data = await res.json();
                if (!active) return;
                const msgs: Message[] = (data.messages || []).map(
                    (m: { role?: string; message?: string; timestamp?: string }, i: number) => ({
                        id: `${chatId}-${i}`,
                        role: m.role === 'user' ? 'user' : 'ai',
                        content: typeof m.message === 'string' ? m.message : '',
                        timestamp: m.timestamp ? new Date(m.timestamp) : new Date(),
                    })
                );
                setMessages(msgs);
            } catch {
                /* ignore */
            }
        };
        load();
        return () => {
            active = false;
        };
    }, [chatId]);

    const handleScroll = () => {
        if (messagesContainerRef.current) {
            const { scrollTop, scrollHeight, clientHeight } = messagesContainerRef.current;
            setShowScrollIndicator(scrollHeight - scrollTop - clientHeight > 120 && messages.length > 2);
        }
    };

    const copyMessage = async (id: string, content: string) => {
        await navigator.clipboard.writeText(prettifyContent(content));
        setCopiedId(id);
        addToast('success', 'Copied');
        setTimeout(() => setCopiedId(null), 2000);
    };

    const stopGeneration = () => {
        if (abortControllerRef.current) {
            abortControllerRef.current.abort();
            abortControllerRef.current = null;
            setIsLoading(false);
            setMessages((prev) =>
                prev.map((m) => (m.isStreaming ? { ...m, isStreaming: false } : m))
            );
        }
    };

    const submitMessage = async (text: string) => {
        if (!text.trim() || isLoading) return;

        const userMessage: Message = {
            id: `${Date.now()}-u`,
            role: 'user',
            content: text.trim(),
            timestamp: new Date(),
        };
        const aiMessageId = `${Date.now()}-a`;
        const aiMessage: Message = {
            id: aiMessageId,
            role: 'ai',
            content: '',
            timestamp: new Date(),
            isStreaming: true,
        };

        setMessages((prev) => [...prev, userMessage, aiMessage]);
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
                for (const line of decoder.decode(value).split('\n')) {
                    if (!line.startsWith('data: ')) continue;
                    try {
                        const data = JSON.parse(line.slice(6));
                        if (data.chunk) {
                            fullContent += data.chunk;
                            setMessages((prev) =>
                                prev.map((m) =>
                                    m.id === aiMessageId ? { ...m, content: fullContent } : m
                                )
                            );
                        }
                        if (data.done) {
                            usedInternet = data.used_internet || false;
                            taskExecuted = data.task_executed || false;
                        }
                    } catch { /* ignore */ }
                }
            }

            setMessages((prev) =>
                prev.map((m) =>
                    m.id === aiMessageId
                        ? { ...m, content: fullContent, isStreaming: false, usedInternet, taskExecuted }
                        : m
                )
            );
            onChatsChanged();
        } catch (error) {
            if ((error as Error).name !== 'AbortError') {
                setMessages((prev) =>
                    prev.map((m) =>
                        m.id === aiMessageId
                            ? { ...m, content: 'Could not reach the Murphix backend.', isStreaming: false }
                            : m
                    )
                );
                addToast('error', 'Connection failed');
            }
        } finally {
            setIsLoading(false);
        }
    };

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        await submitMessage(input);
    };

    const greeting = getGreeting();

    return (
        <div className="flex flex-col h-full min-w-0 relative">
            <Toast toasts={toasts} removeToast={removeToast} />

            {/* Minimal header */}
            <header className="h-12 shrink-0 flex items-center px-5 border-b border-[var(--border)]">
                <h1 className="text-[13px] font-medium text-[var(--text-secondary)]">
                    {messages.length > 0
                        ? (messages.find((m) => m.role === 'user')?.content.slice(0, 48) || 'Conversation')
                        : 'New conversation'}
                </h1>
                <span
                    className={`ml-auto ${isLoading ? 'status-online' : 'status-online'}`}
                    style={{ width: 6, height: 6, animation: isLoading ? 'pulse 1s infinite' : undefined }}
                />
            </header>

            {messages.length === 0 ? (
                /* ============ EMPTY STATE ============ */
                <div className="flex-1 flex flex-col items-center justify-center px-6 overflow-y-auto">
                    <motion.div
                        initial={{ opacity: 0, scale: 0.95 }}
                        animate={{ opacity: 1, scale: 1 }}
                        transition={{ duration: 0.35 }}
                        className="w-11 h-11 rounded-xl bg-[var(--accent-soft)] border border-[rgba(143,174,123,0.22)] grid place-items-center mb-6"
                    >
                        <Sparkles className="w-5 h-5 text-[var(--accent)]" />
                    </motion.div>

                    <motion.h2
                        initial={{ opacity: 0, y: 8 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ delay: 0.1 }}
                        className="display-1 flex items-center gap-3"
                    >
                        {greeting.text}
                        <greeting.Icon className="w-6 h-6" strokeWidth={1.8} style={{ color: greeting.tone }} />
                    </motion.h2>

                    <motion.p
                        initial={{ opacity: 0 }}
                        animate={{ opacity: 1 }}
                        transition={{ delay: 0.18 }}
                        className="text-[var(--text-secondary)] text-[14px] mt-2.5"
                    >
                        What can I do for you?
                    </motion.p>

                    <motion.div
                        initial={{ opacity: 0, y: 12 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ delay: 0.26 }}
                        className="grid grid-cols-2 gap-2.5 mt-9 w-full max-w-lg"
                    >
                        {PROMPT_CARDS.map((p) => (
                            <button
                                key={p.command}
                                onClick={() => submitMessage(p.command)}
                                className="prompt-card !py-3.5"
                            >
                                <div className="flex items-center gap-3">
                                    <div className="prompt-icon !w-8 !h-8 !mb-0">
                                        <p.icon className="w-4 h-4" />
                                    </div>
                                    <div>
                                        <div className="prompt-title">{p.title}</div>
                                        <div className="prompt-sub" style={{ fontFamily: 'var(--font-mono)', fontSize: 10.5 }}>
                                            {p.sub}
                                        </div>
                                    </div>
                                </div>
                            </button>
                        ))}
                    </motion.div>
                </div>
            ) : (
                /* ============ MESSAGES ============ */
                <div
                    ref={messagesContainerRef}
                    onScroll={handleScroll}
                    className="flex-1 overflow-y-auto relative"
                >
                    <div className={`${COL} pt-6 pb-4 space-y-4`}>
                        {messages.map((message) => (
                            <motion.div
                                key={message.id}
                                initial={{ opacity: 0, y: 10 }}
                                animate={{ opacity: 1, y: 0 }}
                                transition={{ duration: 0.22 }}
                                className={`flex gap-3 ${message.role === 'user' ? 'justify-end' : 'justify-start'}`}
                            >
                                {message.role === 'ai' && (
                                    <div className="avatar-ai flex-shrink-0 w-8 h-8 rounded-lg grid place-items-center mt-0.5">
                                        <span
                                            className="font-semibold text-[13px]"
                                            style={{ fontFamily: 'var(--font-display)', color: 'var(--accent)' }}
                                        >
                                            M
                                        </span>
                                    </div>
                                )}

                                <div className={`group max-w-[76%] ${message.role === 'user' ? 'order-first' : ''}`}>
                                    <div
                                        className={`px-4 py-3 ${
                                            message.role === 'ai' ? 'message-bubble-ai' : 'message-bubble-user'
                                        }`}
                                    >
                                        {(message.taskExecuted || message.usedInternet) && (
                                            <div className="flex gap-1.5 text-[10.5px] mb-2 pb-1.5 border-b border-white/5">
                                                {message.taskExecuted && (
                                                    <span className="flex items-center gap-1 text-[var(--accent)] px-1.5 py-0.5 rounded font-medium">
                                                        <Zap className="w-3 h-3" /> Task
                                                    </span>
                                                )}
                                                {message.usedInternet && (
                                                    <span className="flex items-center gap-1 text-[var(--warning)] px-1.5 py-0.5 rounded font-medium">
                                                        <Globe className="w-3 h-3" /> Web
                                                    </span>
                                                )}
                                            </div>
                                        )}

                                        {message.isStreaming ? (
                                            <p className="text-[14px] whitespace-pre-wrap leading-relaxed break-words typing-effect">
                                                <TypingText text={message.content} isStreaming baseDelay={16} />
                                                <motion.span
                                                    className="inline-block ml-1 w-[2px] h-4 align-middle rounded-sm"
                                                    style={{ background: 'var(--accent)' }}
                                                    animate={{ opacity: [1, 0.2, 1] }}
                                                    transition={{ repeat: Infinity, duration: 0.8 }}
                                                />
                                            </p>
                                        ) : (
                                            parseBlocks(message.content).map((b, i) => <ChatBlock key={i} block={b} />)
                                        )}
                                    </div>

                                    <div
                                        className={`flex items-center gap-2 mt-1 px-1 ${
                                            message.role === 'user' ? 'justify-end' : ''
                                        }`}
                                    >
                                        <span
                                            className="text-[10px]"
                                            style={{ color: 'var(--text-faint)', fontFamily: 'var(--font-mono)' }}
                                        >
                                            {getRelativeTime(message.timestamp)}
                                        </span>
                                        {!message.isStreaming && (
                                            <button
                                                onClick={() => copyMessage(message.id, message.content)}
                                                className="opacity-0 group-hover:opacity-100 p-1 rounded hover:bg-white/5 transition-all"
                                            >
                                                {copiedId === message.id ? (
                                                    <Check className="w-3 h-3 text-emerald-400" />
                                                ) : (
                                                    <Copy className="w-3 h-3 text-white/30" />
                                                )}
                                            </button>
                                        )}
                                    </div>
                                </div>

                                {message.role === 'user' && (
                                    <div className="avatar-user flex-shrink-0 w-8 h-8 rounded-lg grid place-items-center mt-0.5">
                                        <span
                                            className="text-[11px] text-[var(--text-secondary)]"
                                            style={{ fontFamily: 'var(--font-display)' }}
                                        >
                                            You
                                        </span>
                                    </div>
                                )}
                            </motion.div>
                        ))}
                        <div ref={messagesEndRef} />
                    </div>

                    <AnimatePresence>
                        {showScrollIndicator && (
                            <motion.button
                                initial={{ opacity: 0, y: 12 }}
                                animate={{ opacity: 1, y: 0 }}
                                exit={{ opacity: 0, y: 12 }}
                                onClick={scrollToBottom}
                                className="scroll-indicator"
                            >
                                <ChevronDown className="w-3.5 h-3.5 animate-scroll-bounce" />
                                Latest
                            </motion.button>
                        )}
                    </AnimatePresence>
                </div>
            )}

            {/* ============ COMPOSER ============ */}
            <div className="shrink-0">
                <form onSubmit={handleSubmit} className={`${COL} pt-2 pb-4`}>
                    <div className="composer-shell">
                        <input
                            type="text"
                            value={input}
                            onChange={(e) => setInput(e.target.value)}
                            placeholder="Message Murphix…"
                            className="composer-input"
                            disabled={isLoading}
                        />
                        {isLoading ? (
                            <button type="button" onClick={stopGeneration} className="composer-stop" title="Stop">
                                <Square className="w-4 h-4" />
                            </button>
                        ) : (
                            <button
                                type="submit"
                                disabled={!input.trim()}
                                className="composer-send"
                                title="Send"
                            >
                                <Send className="w-4 h-4" />
                            </button>
                        )}
                    </div>
                    <div
                        className="text-center mt-2 text-[10.5px]"
                        style={{ color: 'var(--text-faint)', fontFamily: 'var(--font-mono)' }}
                    >
                        runs entirely on this machine
                    </div>
                </form>
            </div>
        </div>
    );
}
