import React, { useState, useEffect } from 'react';

interface TypingTextProps {
    text: string;
    isStreaming: boolean;
    baseDelay?: number; // ms per character
    className?: string;
}

export const TypingText: React.FC<TypingTextProps> = ({
    text,
    isStreaming,
    baseDelay = 15, // 15ms per character default
    className = ''
}) => {
    const [displayedText, setDisplayedText] = useState('');
    const [currentIndex, setCurrentIndex] = useState(0);

    useEffect(() => {
        // If streaming is complete, show full text
        if (!isStreaming) {
            setDisplayedText(text);
            setCurrentIndex(text.length);
            return;
        }

        // Calculate delay based on character (shorter for spaces/punctuation)
        const getDelay = (char: string) => {
            if (char === ' ') return baseDelay * 0.5;
            if ('.!?'.includes(char)) return baseDelay * 3;
            if (',;:'.includes(char)) return baseDelay * 2;
            return baseDelay;
        };

        // If there's new text to display
        if (currentIndex < text.length) {
            const char = text[currentIndex];
            const delay = getDelay(char);

            const timeout = setTimeout(() => {
                setDisplayedText(text.slice(0, currentIndex + 1));
                setCurrentIndex(currentIndex + 1);
            }, delay);

            return () => clearTimeout(timeout);
        }
    }, [text, currentIndex, isStreaming, baseDelay]);

    // Reset when text changes significantly (new message)
    useEffect(() => {
        if (text.length < displayedText.length) {
            setDisplayedText('');
            setCurrentIndex(0);
        }
    }, [text]);

    return (
        <span className={className}>
            {isStreaming ? displayedText : text}
        </span>
    );
};

export default TypingText;
