import { useState } from 'react';
import { motion } from 'framer-motion';
import {
    Volume2,
    Sun,
    Lock,
    Minimize2,
    Palette,
    Bell,
    Keyboard,
    Info,
    Check
} from 'lucide-react';
import { systemAction } from '../lib/api';

export function SettingsView() {
    const [volume, setVolume] = useState(50);
    const [brightness, setBrightness] = useState(75);
    const [notifications, setNotifications] = useState(true);
    const [toast, setToast] = useState<string | null>(null);

    const showToast = (message: string) => {
        setToast(message);
        setTimeout(() => setToast(null), 2000);
    };

    const handleVolumeChange = async (value: number) => {
        setVolume(value);
        try {
            await systemAction('volume', value);
            showToast(`Volume set to ${value}%`);
        } catch (error) {
            console.error('Failed to set volume:', error);
        }
    };

    const handleBrightnessChange = async (value: number) => {
        setBrightness(value);
        try {
            await systemAction('brightness', value);
            showToast(`Brightness set to ${value}%`);
        } catch (error) {
            console.error('Failed to set brightness:', error);
        }
    };

    const handleLockScreen = async () => {
        try {
            await systemAction('lock');
            showToast('Screen locked');
        } catch (error) {
            console.error('Failed to lock screen:', error);
        }
    };

    const handleMinimizeAll = async () => {
        try {
            await systemAction('minimize');
            showToast('Windows minimized');
        } catch (error) {
            console.error('Failed to minimize:', error);
        }
    };

    return (
        <div className="flex flex-col h-full p-6 overflow-y-auto">
            {/* Toast */}
            {toast && (
                <motion.div
                    initial={{ opacity: 0, y: -20 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0 }}
                    className="fixed top-4 right-4 bg-[var(--success)] text-[var(--bg-primary)] px-4 py-2 rounded-lg flex items-center gap-2 z-50"
                >
                    <Check className="w-4 h-4" />
                    {toast}
                </motion.div>
            )}

            {/* Header */}
            <div className="mb-8">
                <h1 className="text-2xl font-bold text-[var(--text-primary)] mb-2">
                    Settings
                </h1>
                <p className="text-[var(--text-secondary)]">
                    Configure Murphix and system controls
                </p>
            </div>

            {/* System Controls */}
            <section className="mb-8">
                <h2 className="text-lg font-semibold text-[var(--text-primary)] mb-4 flex items-center gap-2">
                    <Palette className="w-5 h-5 text-[var(--accent)]" />
                    System Controls
                </h2>
                <div className="space-y-6">
                    {/* Volume */}
                    <div className="glass-card p-4">
                        <div className="flex items-center justify-between mb-3">
                            <div className="flex items-center gap-3">
                                <Volume2 className="w-5 h-5 text-[var(--accent)]" />
                                <span className="text-[var(--text-primary)]">Volume</span>
                            </div>
                            <span className="text-[var(--accent)] font-medium">{volume}%</span>
                        </div>
                        <input
                            type="range"
                            min="0"
                            max="100"
                            value={volume}
                            onChange={(e) => handleVolumeChange(Number(e.target.value))}
                            className="w-full h-2 bg-[var(--bg-tertiary)] rounded-lg appearance-none cursor-pointer accent-[var(--accent)]"
                        />
                    </div>

                    {/* Brightness */}
                    <div className="glass-card p-4">
                        <div className="flex items-center justify-between mb-3">
                            <div className="flex items-center gap-3">
                                <Sun className="w-5 h-5 text-[var(--warning)]" />
                                <span className="text-[var(--text-primary)]">Brightness</span>
                            </div>
                            <span className="text-[var(--warning)] font-medium">{brightness}%</span>
                        </div>
                        <input
                            type="range"
                            min="0"
                            max="100"
                            value={brightness}
                            onChange={(e) => handleBrightnessChange(Number(e.target.value))}
                            className="w-full h-2 bg-[var(--bg-tertiary)] rounded-lg appearance-none cursor-pointer accent-[var(--warning)]"
                        />
                    </div>
                </div>
            </section>

            {/* Quick Actions */}
            <section className="mb-8">
                <h2 className="text-lg font-semibold text-[var(--text-primary)] mb-4 flex items-center gap-2">
                    <Keyboard className="w-5 h-5 text-[var(--accent)]" />
                    Quick Actions
                </h2>
                <div className="grid grid-cols-2 gap-4">
                    <button
                        onClick={handleLockScreen}
                        className="glass-card p-4 flex flex-col items-center gap-2 hover:border-[var(--accent)] transition-all"
                    >
                        <Lock className="w-6 h-6 text-[var(--error)]" />
                        <span className="text-sm text-[var(--text-primary)]">Lock Screen</span>
                    </button>
                    <button
                        onClick={handleMinimizeAll}
                        className="glass-card p-4 flex flex-col items-center gap-2 hover:border-[var(--accent)] transition-all"
                    >
                        <Minimize2 className="w-6 h-6 text-[var(--accent)]" />
                        <span className="text-sm text-[var(--text-primary)]">Minimize All</span>
                    </button>
                </div>
            </section>

            {/* Preferences */}
            <section className="mb-8">
                <h2 className="text-lg font-semibold text-[var(--text-primary)] mb-4 flex items-center gap-2">
                    <Bell className="w-5 h-5 text-[var(--accent)]" />
                    Preferences
                </h2>
                <div className="glass-card p-4">
                    <div className="flex items-center justify-between">
                        <div className="flex items-center gap-3">
                            <Bell className="w-5 h-5 text-[var(--text-secondary)]" />
                            <span className="text-[var(--text-primary)]">Notifications</span>
                        </div>
                        <button
                            onClick={() => setNotifications(!notifications)}
                            className={`w-12 h-6 rounded-full transition-colors ${notifications ? 'bg-[var(--accent)]' : 'bg-[var(--bg-tertiary)]'
                                }`}
                        >
                            <div className={`w-5 h-5 rounded-full bg-white transition-transform ${notifications ? 'translate-x-6' : 'translate-x-0.5'
                                }`} />
                        </button>
                    </div>
                </div>
            </section>

            {/* About */}
            <section>
                <h2 className="text-lg font-semibold text-[var(--text-primary)] mb-4 flex items-center gap-2">
                    <Info className="w-5 h-5 text-[var(--accent)]" />
                    About
                </h2>
                <div className="glass-card p-4">
                    <div className="text-center">
                        <h3 className="text-xl font-bold text-[var(--accent)] mb-1">Murphix</h3>
                        <p className="text-[var(--text-secondary)] text-sm">Version 2.0.0 (Tauri)</p>
                        <p className="text-[var(--text-secondary)] text-sm mt-2">
                            AI-powered desktop assistant with internet research,
                            file management, and system automation.
                        </p>
                    </div>
                </div>
            </section>
        </div>
    );
}
