import { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
    Search,
    FileText,
    Image,
    FileCode,
    File,
    FolderOpen,
    ExternalLink,
    Loader2
} from 'lucide-react';
import { searchFiles, fileAction, FileSearchResult } from '../lib/api';

const getFileIcon = (type: string) => {
    switch (type?.toLowerCase()) {
        case 'document':
        case 'docx':
        case 'pdf':
            return <FileText className="w-5 h-5 text-blue-400" />;
        case 'image':
        case 'png':
        case 'jpg':
        case 'jpeg':
            return <Image className="w-5 h-5 text-green-400" />;
        case 'code':
        case 'py':
        case 'js':
        case 'ts':
            return <FileCode className="w-5 h-5 text-yellow-400" />;
        default:
            return <File className="w-5 h-5 text-gray-400" />;
    }
};

export function FileSearchView() {
    const [query, setQuery] = useState('');
    const [results, setResults] = useState<FileSearchResult[]>([]);
    const [isLoading, setIsLoading] = useState(false);
    const [hasSearched, setHasSearched] = useState(false);

    const handleSearch = async (e: React.FormEvent) => {
        e.preventDefault();
        if (!query.trim()) return;

        setIsLoading(true);
        setHasSearched(true);

        try {
            const data = await searchFiles(query);
            setResults(data.results);
        } catch (error) {
            console.error('Search failed:', error);
            setResults([]);
        } finally {
            setIsLoading(false);
        }
    };

    const handleOpenFile = async (path: string) => {
        try {
            await fileAction('open', path);
        } catch (error) {
            console.error('Failed to open file:', error);
        }
    };

    return (
        <div className="flex flex-col h-full p-6">
            {/* Header */}
            <div className="mb-6">
                <h1 className="text-2xl font-bold text-[var(--text-primary)] mb-2">
                    File Search
                </h1>
                <p className="text-[var(--text-secondary)]">
                    Search your indexed files by name, type, or content
                </p>
            </div>

            {/* Search Input */}
            <form onSubmit={handleSearch} className="mb-6">
                <div className="relative">
                    <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-[var(--text-secondary)]" />
                    <input
                        type="text"
                        value={query}
                        onChange={(e) => setQuery(e.target.value)}
                        placeholder="Search files..."
                        className="w-full pl-12 pr-4 py-3 text-lg"
                    />
                    {isLoading && (
                        <Loader2 className="absolute right-4 top-1/2 -translate-y-1/2 w-5 h-5 animate-spin text-[var(--accent)]" />
                    )}
                </div>
            </form>

            {/* Quick Filters */}
            <div className="flex gap-2 mb-6 flex-wrap">
                {['Documents', 'Images', 'Code', 'PDFs', 'Recent'].map((filter) => (
                    <button
                        key={filter}
                        onClick={() => setQuery(filter.toLowerCase())}
                        className="px-4 py-2 text-sm bg-[var(--bg-secondary)] border border-[var(--border)] rounded-full hover:border-[var(--accent)] transition-colors"
                    >
                        {filter}
                    </button>
                ))}
            </div>

            {/* Results */}
            <div className="flex-1 overflow-y-auto">
                {!hasSearched && (
                    <div className="flex flex-col items-center justify-center h-full text-center">
                        <FolderOpen className="w-16 h-16 text-[var(--text-secondary)] mb-4" />
                        <p className="text-[var(--text-secondary)]">
                            Enter a search query to find files
                        </p>
                    </div>
                )}

                {hasSearched && results.length === 0 && !isLoading && (
                    <div className="flex flex-col items-center justify-center h-full text-center">
                        <Search className="w-16 h-16 text-[var(--text-secondary)] mb-4" />
                        <p className="text-[var(--text-secondary)]">
                            No files found matching "{query}"
                        </p>
                    </div>
                )}

                <AnimatePresence mode="popLayout">
                    <div className="space-y-2">
                        {results.map((file, index) => (
                            <motion.div
                                key={file.path}
                                initial={{ opacity: 0, y: 10 }}
                                animate={{ opacity: 1, y: 0 }}
                                exit={{ opacity: 0 }}
                                transition={{ delay: index * 0.05 }}
                                onClick={() => handleOpenFile(file.path)}
                                className="glass-card p-4 cursor-pointer hover:border-[var(--accent)] transition-all group"
                            >
                                <div className="flex items-start gap-4">
                                    <div className="p-2 bg-[var(--bg-tertiary)] rounded-lg">
                                        {getFileIcon(file.type)}
                                    </div>
                                    <div className="flex-1 min-w-0">
                                        <div className="flex items-center gap-2">
                                            <h3 className="font-medium text-[var(--text-primary)] truncate">
                                                {file.name}
                                            </h3>
                                            <ExternalLink className="w-4 h-4 text-[var(--text-secondary)] opacity-0 group-hover:opacity-100 transition-opacity" />
                                        </div>
                                        <p className="text-sm text-[var(--text-secondary)] truncate">
                                            {file.path}
                                        </p>
                                        {file.summary && (
                                            <p className="text-sm text-[var(--text-secondary)] mt-1 line-clamp-2">
                                                {file.summary}
                                            </p>
                                        )}
                                    </div>
                                    <span className="text-xs text-[var(--text-secondary)] bg-[var(--bg-tertiary)] px-2 py-1 rounded">
                                        {file.type || 'File'}
                                    </span>
                                </div>
                            </motion.div>
                        ))}
                    </div>
                </AnimatePresence>
            </div>
        </div>
    );
}
