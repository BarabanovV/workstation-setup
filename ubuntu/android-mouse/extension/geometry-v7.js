export function edgeRect(monitor, dock) {
    if (!monitor || !dock || ![monitor.x, monitor.y, monitor.width, monitor.height, dock.x, dock.width].every(Number.isFinite))
        return null;
    const start = Math.ceil(dock.x + dock.width + 6);
    const right = monitor.x + monitor.width;
    const end = right - Math.min(341, Math.floor((right - start) / 2));
    if (dock.width <= 0 || start <= monitor.x || end - start < 10)
        return null;
    return {x: start, y: monitor.y + monitor.height - 12, width: Math.floor(end - start), height: 12};
}

export function contains(rect, x, y) {
    return rect && x >= rect.x && x < rect.x + rect.width && y >= rect.y && y < rect.y + rect.height;
}
