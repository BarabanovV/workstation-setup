// SPDX-License-Identifier: GPL-2.0-or-later
import Clutter from 'gi://Clutter';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const UUID = 'workspace-islands@danielbernalo.github.io';
const installed = new WeakMap();
const liveEnable = new WeakMap();

function monitorNames() {
    const manager = global.backend.get_monitor_manager();
    const names = new Map();
    for (const monitor of manager.get_monitors()) {
        if (!monitor.is_active())
            continue;
        const index = manager.get_monitor_for_connector(monitor.get_connector());
        const vendor = monitor.get_vendor();
        names.set(index, vendor === 'ACR' ? 'Acer' : vendor);
    }
    return names;
}

function makeRow(original, registry) {
    const {monitors, primaryIndex} = Main.layoutManager;
    const secondary = monitors.filter(m => m.index !== primaryIndex &&
        registry.forMonitorIndex(m.index));
    if (!monitors[primaryIndex] || !secondary.length)
        return null;

    const names = monitorNames();
    const box = new St.BoxLayout({style: 'spacing: 5px; padding: 0;'});
    const groups = [];
    for (const {index} of [monitors[primaryIndex], ...secondary]) {
        if (groups.length) {
            box.add_child(new St.Widget({
                y_align: Clutter.ActorAlign.CENTER,
                style: 'width: 1px; height: 14px; margin: 0 6px; background-color: rgba(160,160,160,0.65);',
            }));
        }
        const label = new St.Label({
            text: names.get(index) || String(index + 1),
            y_align: Clutter.ActorAlign.CENTER,
            style: 'font-size: 0.85em; font-weight: 600;',
        });
        const dots = new original.constructor();
        box.add_child(label);
        box.add_child(dots);
        groups.push({dots, index, label});
    }
    original.get_parent().insert_child_at_index(box, 0);
    original.hide();
    return {box, groups};
}

export function installWorkspacePanel(extension) {
    const {_indicator: indicator, _registry: registry} = extension;
    if (installed.has(indicator))
        return;
    const {sync, destroy} = indicator;
    let original = null;
    let row = null;
    function clear() {
        if (row) {
            original.show();
            row.box.destroy();
        }
        row = null;
        original = null;
    }
    indicator.sync = function () {
        if (original !== this._dots) {
            clear();
            original = this._dots;
            if (original?.get_parent()) {
                row = makeRow(original, registry);
                row?.box.connect('destroy', () => { row = null; });
            }
        }
        if (!row)
            return sync.call(this);
        const {upper, value} = this._nativeAdjustment;
        row.groups[0].dots.set(upper, value);
        for (let i = 1; i < row.groups.length; i++) {
            const {dots, index} = row.groups[i];
            const state = registry.forMonitorIndex(index);
            if (state)
                dots.set(state.size, this._preview?.state === state
                    ? this._preview.value : state.activeIndex);
        }
    };
    const id = Main.layoutManager.connect('monitors-changed', () => {
        clear();
        indicator.sync();
    });
    function restore() {
        Main.layoutManager.disconnect(id);
        indicator.sync = sync;
        indicator.destroy = destroy;
        installed.delete(indicator);
        clear();
    }
    indicator.destroy = function () {
        restore();
        destroy.call(this);
    };
    installed.set(indicator, {restore, groups: () => row?.groups ?? []});
    try {
        indicator.sync();
    } catch (error) {
        restore();
        console.error('workspace-panel: keeping original indicator', error);
    }
}

function activeExtension() {
    const extension = Main.extensionManager.lookup(UUID)?.stateObj;
    if (!extension?._indicator || !extension._registry)
        throw new Error('Workspace Islands must be active');
    return extension;
}

export function apply() {
    const extension = activeExtension();
    const cached = !installed.has(extension._indicator);
    installWorkspacePanel(extension);
    const panel = installed.get(extension._indicator);
    if (!panel)
        throw new Error('Workspace panel could not be attached');
    if (cached && !liveEnable.has(extension)) {
        const enable = extension.enable;
        liveEnable.set(extension, enable);
        extension.enable = function () {
            enable.call(this);
            installWorkspacePanel(this);
        };
    }
    const summary = panel.groups().map(({label, dots}) =>
        `${label.text} ${dots.adjustment.value + 1}/${dots.adjustment.upper}`).join(' | ');
    console.log(`workspace-panel: ${summary || 'single indicator'}`);
    return summary || 'Single indicator';
}

export function undo() {
    const extension = activeExtension();
    if (liveEnable.has(extension)) {
        extension.enable = liveEnable.get(extension);
        liveEnable.delete(extension);
    }
    installed.get(extension._indicator)?.restore();
    extension._indicator.sync();
    return 'Workspace Islands · original indicator';
}
