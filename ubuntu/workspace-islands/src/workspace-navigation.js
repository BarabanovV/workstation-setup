// SPDX-License-Identifier: GPL-2.0-or-later

import Shell from 'gi://Shell';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

export function targetIndex(current, count, delta) {
    const size = Math.max(1, count);
    if (current >= size)
        return delta > 0 ? 0 : size - 1;
    return (current + delta + size) % size;
}

export function installNativeWorkspaceKeys(extension) {
    const nativeHandler = Main.wm._showWorkspaceSwitcher.bind(Main.wm);
    const modes = Shell.ActionMode.NORMAL | Shell.ActionMode.OVERVIEW;
    const keys = [
        ['switch-to-workspace-left', -1],
        ['switch-to-workspace-right', 1],
    ];
    for (const [name, delta] of keys) {
        Main.wm.setCustomKeybindingHandler(name, modes, (...args) => {
            const monitor = global.display.get_current_monitor();
            if (monitor === Main.layoutManager.primaryIndex) {
                const manager = global.workspace_manager;
                if (manager.n_workspaces < 1)
                    return;
                const current = manager.get_active_workspace_index();
                const target = targetIndex(current, manager.n_workspaces, delta);
                if (target === current)
                    return;
                const [display, window, event] = args;
                nativeHandler(display, window, event, {
                    get_name: () => `switch-to-workspace-${target + 1}`,
                });
                return;
            }
            const state = extension._registry?.forMonitorIndex(monitor);
            if (!state || state.size < 1)
                return;
            extension._requestSwitch(state,
                (state.activeIndex + delta + state.size) % state.size, delta > 0);
        });
    }
    return () => {
        for (const [name] of keys)
            Main.wm.setCustomKeybindingHandler(name, modes, nativeHandler);
    };
}
