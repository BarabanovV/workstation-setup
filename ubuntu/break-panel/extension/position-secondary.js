import * as Main from 'resource:///org/gnome/shell/ui/main.js';

export function positionTimer(panel) {
    if (!panel._box)
        return;
    const area = Main.layoutManager.monitors.find(
        monitor => monitor.index !== Main.layoutManager.primaryIndex)
        ?? Main.layoutManager.primaryMonitor;
    if (!area)
        return;
    panel._box.set_position(
        Math.round(area.x + (area.width - panel._box.width) / 2),
        Math.round(area.y + (area.height - panel._box.height) / 2));
}
