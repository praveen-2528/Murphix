import React, { useRef, useState, useCallback } from 'react';

interface GaugeControlProps {
    value: number;
    onChange: (value: number) => void;
    onChangeEnd?: (value: number) => void;
    min?: number;
    max?: number;
    label: string;
    icon: React.ReactNode;
    color?: string;
}

export const GaugeControl: React.FC<GaugeControlProps> = ({
    value,
    onChange,
    onChangeEnd,
    min = 0,
    max = 100,
    label,
    icon,
    color = '#89B4FA'
}) => {
    const gaugeRef = useRef<SVGSVGElement>(null);
    const [isDragging, setIsDragging] = useState(false);

    const valueToAngle = (val: number) => {
        const normalized = (val - min) / (max - min);
        return -135 + (normalized * 270);
    };

    const angleToValue = (angle: number) => {
        const clampedAngle = Math.max(-135, Math.min(135, angle));
        const normalized = (clampedAngle + 135) / 270;
        return Math.round(min + normalized * (max - min));
    };

    const getAngleFromPosition = useCallback((clientX: number, clientY: number) => {
        if (!gaugeRef.current) return 0;
        const rect = gaugeRef.current.getBoundingClientRect();
        const centerX = rect.left + rect.width / 2;
        const centerY = rect.top + rect.height / 2;
        const deltaX = clientX - centerX;
        const deltaY = clientY - centerY;
        let angle = Math.atan2(deltaY, deltaX) * (180 / Math.PI);
        angle += 90;
        return angle;
    }, []);

    const handleInteraction = useCallback((clientX: number, clientY: number) => {
        const angle = getAngleFromPosition(clientX, clientY);
        const newValue = angleToValue(angle);
        onChange(newValue);
    }, [getAngleFromPosition, onChange, min, max]);

    const handleMouseDown = (e: React.MouseEvent) => {
        e.preventDefault();
        setIsDragging(true);
        handleInteraction(e.clientX, e.clientY);
    };

    const handleMouseMove = useCallback((e: MouseEvent) => {
        if (isDragging) {
            handleInteraction(e.clientX, e.clientY);
        }
    }, [isDragging, handleInteraction]);

    const handleMouseUp = useCallback(() => {
        if (isDragging) {
            setIsDragging(false);
            onChangeEnd?.(value);
        }
    }, [isDragging, onChangeEnd, value]);

    const handleTouchStart = (e: React.TouchEvent) => {
        e.preventDefault();
        setIsDragging(true);
        const touch = e.touches[0];
        handleInteraction(touch.clientX, touch.clientY);
    };

    const handleTouchMove = useCallback((e: TouchEvent) => {
        if (isDragging && e.touches.length > 0) {
            const touch = e.touches[0];
            handleInteraction(touch.clientX, touch.clientY);
        }
    }, [isDragging, handleInteraction]);

    React.useEffect(() => {
        if (isDragging) {
            window.addEventListener('mousemove', handleMouseMove);
            window.addEventListener('mouseup', handleMouseUp);
            window.addEventListener('touchmove', handleTouchMove);
            window.addEventListener('touchend', handleMouseUp);
        }
        return () => {
            window.removeEventListener('mousemove', handleMouseMove);
            window.removeEventListener('mouseup', handleMouseUp);
            window.removeEventListener('touchmove', handleTouchMove);
            window.removeEventListener('touchend', handleMouseUp);
        };
    }, [isDragging, handleMouseMove, handleMouseUp, handleTouchMove]);

    const angle = valueToAngle(value);
    const needleLength = 28;
    const centerX = 50;
    const centerY = 45;
    const arcRadius = 32;

    const needleAngleRad = (angle - 90) * (Math.PI / 180);
    const needleEndX = centerX + needleLength * Math.cos(needleAngleRad);
    const needleEndY = centerY + needleLength * Math.sin(needleAngleRad);

    const polarToCartesian = (cx: number, cy: number, r: number, deg: number) => {
        const rad = (deg - 90) * Math.PI / 180;
        return { x: cx + r * Math.cos(rad), y: cy + r * Math.sin(rad) };
    };

    const createArc = (startDeg: number, endDeg: number) => {
        const start = polarToCartesian(centerX, centerY, arcRadius, endDeg);
        const end = polarToCartesian(centerX, centerY, arcRadius, startDeg);
        const largeArcFlag = endDeg - startDeg <= 180 ? 0 : 1;
        return `M ${start.x} ${start.y} A ${arcRadius} ${arcRadius} 0 ${largeArcFlag} 0 ${end.x} ${end.y}`;
    };

    const startAngle = -135;
    const endAngle = 135;
    const valueEndAngle = valueToAngle(value);

    return (
        <div className="flex flex-col items-center w-[100px]">
            <div
                className="relative cursor-pointer select-none"
                style={{
                    filter: isDragging ? 'brightness(1.1)' : 'none',
                    transition: 'filter 0.15s ease'
                }}
            >
                <svg
                    ref={gaugeRef}
                    width="100"
                    height="70"
                    viewBox="0 0 100 70"
                    onMouseDown={handleMouseDown}
                    onTouchStart={handleTouchStart}
                    style={{ touchAction: 'none' }}
                >
                    <defs>
                        <filter id={`glow-${label}`} x="-50%" y="-50%" width="200%" height="200%">
                            <feGaussianBlur stdDeviation="1.5" result="coloredBlur" />
                            <feMerge>
                                <feMergeNode in="coloredBlur" />
                                <feMergeNode in="SourceGraphic" />
                            </feMerge>
                        </filter>
                        <linearGradient id={`grad-${label}`} x1="0%" y1="0%" x2="100%" y2="0%">
                            <stop offset="0%" style={{ stopColor: color, stopOpacity: 0.4 }} />
                            <stop offset="100%" style={{ stopColor: color, stopOpacity: 1 }} />
                        </linearGradient>
                    </defs>

                    {/* Background arc - dark and sharp */}
                    <path
                        d={createArc(startAngle, endAngle)}
                        fill="none"
                        stroke="rgba(17, 24, 39, 0.9)"
                        strokeWidth="6"
                        strokeLinecap="butt"
                    />

                    {/* Track outline */}
                    <path
                        d={createArc(startAngle, endAngle)}
                        fill="none"
                        stroke="rgba(55, 65, 81, 0.5)"
                        strokeWidth="6"
                        strokeLinecap="butt"
                    />

                    {/* Value arc - sharp edges */}
                    <path
                        d={createArc(startAngle, Math.min(valueEndAngle, endAngle))}
                        fill="none"
                        stroke={`url(#grad-${label})`}
                        strokeWidth="6"
                        strokeLinecap="butt"
                        filter={`url(#glow-${label})`}
                    />

                    {/* Sharp tick marks */}
                    {[0, 50, 100].map((tick) => {
                        const tickAngle = valueToAngle(tick);
                        const tickRad = (tickAngle - 90) * (Math.PI / 180);
                        const innerR = 25;
                        const outerR = 28;
                        return (
                            <line
                                key={tick}
                                x1={centerX + innerR * Math.cos(tickRad)}
                                y1={centerY + innerR * Math.sin(tickRad)}
                                x2={centerX + outerR * Math.cos(tickRad)}
                                y2={centerY + outerR * Math.sin(tickRad)}
                                stroke="rgba(148, 163, 184, 0.6)"
                                strokeWidth="1"
                            />
                        );
                    })}

                    {/* Center hub - sharp hexagonal style */}
                    <polygon
                        points={`${centerX},${centerY - 5} ${centerX + 4},${centerY - 2} ${centerX + 4},${centerY + 2} ${centerX},${centerY + 5} ${centerX - 4},${centerY + 2} ${centerX - 4},${centerY - 2}`}
                        fill="rgba(17, 24, 39, 1)"
                        stroke={color}
                        strokeWidth="1"
                    />

                    {/* Needle - sharp and angular */}
                    <polygon
                        points={`${centerX},${centerY - 2} ${needleEndX},${needleEndY} ${centerX},${centerY + 2}`}
                        fill={color}
                        filter={`url(#glow-${label})`}
                    />
                </svg>

                {/* Value display - sharp edges */}
                <div
                    className="absolute bottom-1 left-1/2 -translate-x-1/2 text-sm font-bold tracking-tight px-2 py-0.5"
                    style={{
                        color,
                        background: 'rgba(0,0,0,0.5)',
                        clipPath: 'polygon(10% 0, 90% 0, 100% 50%, 90% 100%, 10% 100%, 0% 50%)'
                    }}
                >
                    {value}
                </div>
            </div>

            {/* Label below */}
            <div className="flex items-center gap-1 mt-1 text-xs text-[var(--text-secondary)]">
                {icon}
                <span className="uppercase tracking-wider font-medium">{label}</span>
            </div>
        </div>
    );
};

export default GaugeControl;
