// SPDX-License-Identifier: GPL-2.0-or-later

import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';
import {InjectionManager} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Background from 'resource:///org/gnome/shell/ui/background.js';
import * as Layout from 'resource:///org/gnome/shell/ui/layout.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as NativePopup from 'resource:///org/gnome/shell/ui/workspaceSwitcherPopup.js';

const MODIFIER_CHECK_MS = 32;

export function ctrlAltHeld(modifiers) {
    const mask = Clutter.ModifierType.CONTROL_MASK | Clutter.ModifierType.MOD1_MASK;
    return (modifiers & mask) === mask;
}

export function primaryCount() {
    return global.workspace_manager.n_workspaces;
}

const Thumbnail = GObject.registerClass(
class LocalWorkspacePreviewV7 extends St.Widget {
    _init(monitor, windows, width) {
        super._init({width, height: width * monitor.height / monitor.width,
            clip_to_allocation: true, style_class: 'local-ws-preview-image'});
        this._monitor = monitor;
        this._contents = new Clutter.Actor({width: monitor.width, height: monitor.height});
        this.add_child(this._contents);
        const background = new Meta.BackgroundGroup();
        this._contents.add_child(background);
        this._background = new Background.BackgroundManager({
            container: background, monitorIndex: monitor.index, controlPosition: false,
        });
        for (const window of global.display.sort_windows_by_stacking(windows)) {
            if (window.skip_taskbar || window.is_override_redirect())
                continue;
            const frame = window.get_frame_rect();
            const preview = new Clutter.Actor({
                layout_manager: new Shell.WindowPreviewLayout(),
                x: frame.x - monitor.x, y: frame.y - monitor.y,
                width: frame.width, height: frame.height,
            });
            if (preview.layout_manager.add_window(window))
                this._contents.add_child(preview);
            else
                preview.destroy();
        }
        this.connect('destroy', () => {
            this._background?.destroy();
            this._background = null;
        });
    }

    vfunc_allocate(box) {
        this.set_allocation(box);
        const [width, height] = box.get_size();
        this._contents.set_scale(width / this._monitor.width, height / this._monitor.height);
        this._contents.allocate_preferred_size(0, 0);
    }
});

export function previewIndices(count, active) {
    const shown = Math.min(7, count);
    const first = Math.max(0, Math.min(active - 3, count - shown));
    const indices = Array.from({length: shown}, (_, index) => first + index);

    if (indices.length && indices.at(-1) !== count - 1)
        indices[indices.length - 1] = count - 1;
    return indices;
}

function render(list, monitor, active, count, windowsOn) {
    list.destroy_all_children();
    const scale = St.ThemeContext.get_for_stage(global.stage).scale_factor;
    const indices = previewIndices(count, active);
    const shown = indices.length;
    const width = Math.max(60 * scale,
        Math.min(160 * scale, (monitor.width * 0.82 - 24 * scale * shown) / shown));
    let previous = -1;
    for (const index of indices) {
        const gap = index - previous - 1;
        if (gap > 0)
            list.add_child(new St.Label({text: `+${gap}`, y_align: Clutter.ActorAlign.CENTER}));
        const card = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL,
            style_class: 'local-ws-preview-card'});
        if (index === active)
            card.add_style_pseudo_class('active');
        card.add_child(new Thumbnail(monitor, windowsOn(index), width));
        card.add_child(new St.Label({text: `${index + 1} / ${count}`,
            style_class: 'local-ws-preview-label', x_align: Clutter.ActorAlign.CENTER}));
        list.add_child(card);
        previous = index;
    }
}

function bottomPopup(actor, list) {
    if (actor._localPreviewBottom)
        return;
    actor.layout_manager = new Clutter.BinLayout();
    actor.x_expand = actor.y_expand = true;
    actor.x_align = actor.y_align = Clutter.ActorAlign.FILL;

    list.x_expand = list.y_expand = true;
    list.x_align = Clutter.ActorAlign.CENTER;
    list.y_align = Clutter.ActorAlign.END;
    list.add_style_class_name('local-ws-preview-strip');
    actor._localPreviewBottom = true;
    actor.connect('destroy', () => {
        if (actor._localPlacementCheckId)
            GLib.Source.remove(actor._localPlacementCheckId);
        actor._localPlacementCheckId = 0;
    });
}

function verifyPlacement(actor, monitor) {
    if (actor._localPlacementChecked || actor._localPlacementCheckId)
        return;
    actor._localPlacementCheckId = GLib.timeout_add_once(GLib.PRIORITY_DEFAULT, 100, () => {
        actor._localPlacementCheckId = 0;
        actor._localPlacementChecked = true;
        const list = actor._list;
        const [x, y] = list.get_transformed_position();
        const [width, height] = list.get_transformed_size();
        const expectedBottomGap = list.get_theme_node().get_margin(St.Side.BOTTOM);
        const bottomGap = monitor.y + monitor.height - y - height;
        const centerOffset = x + width / 2 - monitor.x - monitor.width / 2;
        const success = list.has_allocation() && width > 0 && height > 0 &&
            Math.abs(bottomGap - expectedBottomGap) <= 2 && Math.abs(centerOffset) <= 2;
        console.log('workspace-previews: placement=' + JSON.stringify({
            version: 7, monitor: monitor.index, monitorRect: {
                x: monitor.x, y: monitor.y, width: monitor.width, height: monitor.height},
            stripRect: {x, y, width, height}, expectedBottomGap, bottomGap, centerOffset, success,
        }));
    });
}

const PreviewPopup = GObject.registerClass(
class LocalWorkspacePopupV7 extends Clutter.Actor {
    _init(monitor) {
        super._init({layout_manager: new Clutter.BinLayout(), visible: false});
        this.add_constraint(new Layout.MonitorConstraint({index: monitor.index}));
        this._list = new St.BoxLayout({style_class: 'workspace-switcher'});
        this.add_child(this._list);
        bottomPopup(this, this._list);
    }

    display(monitor, active, count, windowsOn) {
        render(this._list, monitor, active, count, windowsOn);
        this.show();
        verifyPlacement(this, monitor);
    }
});

export class WorkspacePreviews {
    constructor(extension) {
        this._extension = extension;
        this._destroyed = false;
        this._popups = new Map();
        this._signature = null;
        this._injections = new InjectionManager();
        this._css = Gio.File.new_for_uri(import.meta.url.replace(/\.js$/, '.css'));
        St.ThemeContext.get_for_stage(global.stage).get_theme().load_stylesheet(this._css);
        extension._popup._destroyPopups();
        if (Main.wm._workspaceSwitcherPopup)
            Main.wm._workspaceSwitcherPopup.destroy();
        const controller = this;
        this._injections.overrideMethod(extension._popup, 'show', () => function () {
            controller._syncChord();
        });
        this._injections.overrideMethod(NativePopup.WorkspaceSwitcherPopup.prototype,
            'display', () => function () {
                this.remove_all_transitions();
                this.hide();
                this.destroy();
                controller._syncChord(true);
            });
        this._layoutId = Main.layoutManager.connect('monitors-changed', () => {
            this._clearPopups('monitors-changed');
            this._syncChord();
        });
        this._sessionId = Main.sessionMode.connect('updated', () => this._syncChord());

        this._modifierSource = GLib.timeout_add(GLib.PRIORITY_DEFAULT, MODIFIER_CHECK_MS, () => {
            this._syncChord();
            return GLib.SOURCE_CONTINUE;
        });
        this._syncChord();
        console.log(`workspace-previews: enabled; dynamic=${Meta.prefs_get_dynamic_workspaces()} ` +
            `primary-cycle-count=${primaryCount()} position=bottom version=7 ` +
            'visibility=ctrl-alt-trigger monitor=pointer include-empty-last=true');
    }

    _syncChord(force = false) {
        if (this._destroyed)
            return;
        if (Main.sessionMode.isLocked || Main.overview.visible) {
            this._clearPopups('session-or-overview');
            return;
        }
        const [x, y, modifiers] = global.get_pointer();
        if (!ctrlAltHeld(modifiers)) {
            this._clearPopups('ctrl-alt-released');
            return;
        }
        const monitor = Main.layoutManager.monitors.find(m =>
            x >= m.x && x < m.x + m.width && y >= m.y && y < m.y + m.height);
        if (!monitor) {
            this._clearPopups('no-monitor-under-pointer');
            return;
        }
        let active, count, windowsOn;
        if (monitor.index === Main.layoutManager.primaryIndex) {
            const manager = global.workspace_manager;
            active = manager.get_active_workspace_index();
            count = primaryCount();
            windowsOn = index => manager.get_workspace_by_index(index).list_windows()
                .filter(window => window.get_monitor() === monitor.index);
        } else {
            const state = this._extension._registry?.forMonitorIndex(monitor.index);
            if (!state || !this._extension._settings.get_boolean('switcher-popup')) {
                this._clearPopups('secondary-unavailable');
                return;
            }
            const session = this._extension._slide?._session;
            active = session?.state === state && !session.gesture &&
                Number.isInteger(session.targetIndex) ? session.targetIndex : state.activeIndex;
            count = state.size;
            windowsOn = index => state.windowsOn(index);
        }
        if (count < 1)
            return;
        const signature = `${monitor.index}:${active}:${count}`;
        if (!force && signature === this._signature)
            return;
        if (!this._popups.has(monitor.index))
            this._clearPopups('pointer-monitor-changed');
        let popup = this._popups.get(monitor.index);
        const opened = !popup;
        if (!popup) {
            popup = new PreviewPopup(monitor);
            Main.uiGroup.add_child(popup);
            this._popups.set(monitor.index, popup);
        }
        popup.display(monitor, active, count, windowsOn);
        this._signature = signature;
        console.log(`workspace-previews: ${opened ? 'chord-open' : 'chord-update'} version=7 ` +
            `monitor=${monitor.index} active=${active + 1} count=${count}`);
    }

    _clearPopups(reason) {
        const hadPopup = this._popups.size > 0;
        for (const popup of this._popups.values()) {
            popup.remove_all_transitions();
            popup.hide();
            popup.destroy();
        }
        this._popups.clear();
        this._signature = null;
        if (hadPopup)
            console.log(`workspace-previews: hidden version=7 reason=${reason}`);
    }

    destroy() {
        if (this._destroyed)
            return;
        this._destroyed = true;
        if (this._modifierSource)
            GLib.Source.remove(this._modifierSource);
        this._modifierSource = 0;
        this._clearPopups('extension-disabled');
        this._injections.clear();
        if (this._layoutId)
            Main.layoutManager.disconnect(this._layoutId);
        if (this._sessionId)
            Main.sessionMode.disconnect(this._sessionId);
        St.ThemeContext.get_for_stage(global.stage).get_theme().unload_stylesheet(this._css);
        this._extension = this._css = null;
    }
}
