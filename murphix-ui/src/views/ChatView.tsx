import { useState, useRef, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
    Send,
    Mic,
    Square,
    Copy,
    Check,
    Sparkles,
    CheckCircle,
    Zap,
    Wifi,
    Trash2
} from 'lucide-react';

const API_BASE = 'http://127.0.0.1:8765';

interface Message {
    id: string;
    role: 'user' | 'ai';
    content: string;
    timestamp: Date;
    taskExecuted?: boolean;
    taskName?: string;
    usedInternet?: boolean;
    isStreaming?: boolean;
}

export function ChatView() {
    const [messages, setMessages] = useState<Message[]>([]);
    const [input, setInput] = useState('');
    const [isLoading, setIsLoading] = useState(false);
    const [copiedId, setCopiedId] = useState<string | null>(null);
    const messagesEndRef = useRef<HTMLDivElement>(null);
    const abortControllerRef = useRef<AbortController | null>(null);

    const scrollToBottom = () => {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    };

    useEffect(() => {
        scrollToBottom();
    }, [messages]);

    // Copy message to clipboard
    const copyMessage = async (id: string, content: string) => {
        await navigator.clipboard.writeText(content);
        setCopiedId(id);
        setTimeout(() => setCopiedId(null), 2000);
    };

    // Stop generation
    const stopGeneration = () => {
        if (abortControllerRef.current) {
            abortControllerRef.current.abort();
            abortControllerRef.current = null;
            setIsLoading(false);

            // Mark streaming message as complete
            setMessages(prev => prev.map(msg =>
                msg.isStreaming ? { ...msg, isStreaming: false, content: msg.content + ' [Stopped]' } : msg
            ));
        }
    };

    // Clear chat history
    const clearChat = () => {
        setMessages([]);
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

        // Create abort controller for stop functionality
        abortControllerRef.current = new AbortController();

        try {
            const response = await fetch(`${API_BASE}/api/chat/stream`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ message: userMessage.content, stream: true }),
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
                const lines = text.split('\n');

                for (const line of lines) {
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
                        } catch { /* ignore */ }
                    }
                }
            }

            setMessages(prev => prev.map(msg =>
                msg.id === aiMessageId
                    ? { ...msg, content: fullContent, isStreaming: false, usedInternet, taskExecuted }
                    : msg
            ));

        } catch (error) {
            if ((error as Error).name === 'AbortError') {
                // User stopped generation
            } else {
                setMessages(prev => prev.map(msg =>
                    msg.id === aiMessageId
                        ? { ...msg, content: `Error: ${error instanceof Error ? error.message : 'Failed'}`, isStreaming: false }
                        : msg
                ));
            }
        } finally {
            setIsLoading(false);
            abortControllerRef.current = null;
        }
    };

    return (
        <div className="flex flex-col h-full">
            {/* Header */}
            <div className="flex items-center justify-between p-4 border-b border-[var(--border)]">
                <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-full bg-gradient-to-br from-[var(--accent)] to-purple-500 flex items-center justify-center">
                        <Sparkles className="w-5 h-5 text-white" />
                    </div>
                    <div>
                        <h2 className="font-semibold text-[var(--text-primary)]">Murphix AI</h2>
                        <p className="text-xs text-[var(--text-secondary)]">
                            {isLoading ? '✨ Generating...' : 'Online • Ready to help'}
                        </p>
                    </div>
                </div>
                <div className="flex items-center gap-2">
                    {messages.length > 0 && (
                        <button
                            onClick={clearChat}
                            className="btn-ghost p-2 rounded-lg text-[var(--text-secondary)] hover:text-red-400"
                            title="Clear chat"
                        >
                            <Trash2 className="w-5 h-5" />
                        </button>
                    )}
                </div>
            </div>

            {/* Messages */}
            <div className="flex-1 overflow-y-auto p-4 space-y-4">
                {messages.length === 0 && (
                    <div className="flex flex-col items-center justify-center h-full text-center">
                        <div className="w-20 h-20 rounded-full bg-gradient-to-br from-[var(--accent)] to-purple-500 flex items-center justify-center mb-4">
                            <Sparkles className="w-10 h-10 text-white" />
                        </div>
                        <h3 className="text-xl font-semibold text-[var(--text-primary)] mb-2">
                            Hey! I'm Murphix 👋
                        </h3>
                        <p className="text-[var(--text-secondary)] max-w-md">
                            Your AI assistant from Murphix Labs. I can help with files, system controls, research, and more!
                        </p>
                        <div className="flex flex-wrap gap-2 mt-4 justify-center">
                            {['Who are you?', 'Set volume to 50%', 'Research AI trends'].map((suggestion) => (
                                <button
                                    key={suggestion}
                                    onClick={() => setInput(suggestion)}
                                    className="px-3 py-1.5 text-sm bg-[var(--bg-secondary)] border border-[var(--border)] rounded-full hover:border-[var(--accent)] transition-colors"
                                >
                                    {suggestion}
                                </button>
                            ))}
                        </div>
                    </div>
                )}

                <AnimatePresence mode="popLayout">
                    {messages.map((message) => (
                        <motion.div
                            key={message.id}
                            initial={{ opacity: 0, y: 20 }}
                            animate={{ opacity: 1, y: 0 }}
                            exit={{ opacity: 0, y: -20 }}
                            className={`flex ${message.role === 'user' ? 'justify-end' : 'justify-start'} group`}
                        >
                            <div className={`relative ${message.role === 'user' ? 'message-user' : 'message-ai'}`}>
                                {/* Copy button */}
                                {!message.isStreaming && (
                                    <button
                                        onClick={() => copyMessage(message.id, message.content)}
                                        className="absolute top-2 right-2 opacity-0 group-hover:opacity-100 transition-opacity p-1 rounded bg-black/20 hover:bg-black/40"
                                        title="Copy"
                                    >
                                        {copiedId === message.id ? (
                                            <Check className="w-3 h-3 text-green-400" />
                                        ) : (
                                            <Copy className="w-3 h-3" />
                                        )}
                                    </button>
                                )}

                                {/* Status badges */}
                                {message.role === 'ai' && (message.taskExecuted || message.usedInternet) && (
                                    <div className="flex items-center gap-2 text-xs mb-2">
                                        {message.taskExecuted && (
                                            <span className="flex items-center gap-1 text-[var(--success)]">
                                                <Zap className="w-3 h-3" />
                                                Task executed
                                            </span>
                                        )}
                                        {message.usedInternet && (
                                            <span className="flex items-center gap-1 text-[var(--accent)]">
                                                <Wifi className="w-3 h-3" />
                                                Internet
                                            </span>
                                        )}
                                    </div>
                                )}

                                {/* Message content */}
                                <p className="whitespace-pre-wrap pr-8">
                                    {message.content}
                                    {message.isStreaming && (
                                        <span className="inline-block w-2 h-4 bg-[var(--accent)] ml-1 animate-pulse" />
                                    )}
                                </p>

                                {/* Timestamp */}
                                <div className="flex items-center gap-2 mt-1">
                                    <span className="text-xs opacity-50">
                                        {message.timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                                    </span>
                                    {message.role === 'ai' && !message.isStreaming && (
                                        <CheckCircle className="w-3 h-3 text-[var(--success)] opacity-50" />
                                    )}
                                </div>
                            </div>
                        </motion.div>
                    ))}
                </AnimatePresence>

                <div ref={messagesEndRef} />
            </div>

            {/* Input */}
            <div className="p-4 border-t border-[var(--border)]">
                <form onSubmit={handleSubmit} className="flex items-center gap-2">
                    <button type="button" className="btn-ghost p-3 rounded-full">
                        <Mic className="w-5 h-5" />
                    </button>
                    <input
                        type="text"
                        value={input}
                        onChange={(e) => setInput(e.target.value)}
                        placeholder="Type a message or command..."
                        className="flex-1"
                        disabled={isLoading}
                    />
                    {isLoading ? (
                        <button
                            type="button"
                            onClick={stopGeneration}
                            className="btn-primary p-3 rounded-full bg-red-500 hover:bg-red-600"
                            title="Stop generation"
                        >
                            <Square className="w-5 h-5" />
                        </button>
                    ) : (
                        <button
                            type="submit"
                            disabled={!input.trim()}
                            className="btn-primary p-3 rounded-full disabled:opacity-50 disabled:cursor-not-allowed"
                        >
                            <Send className="w-5 h-5" />
                        </button>
                    )}
                </form>
            </div>
        </div>
    );
}
