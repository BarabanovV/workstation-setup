import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import {Extension, InjectionManager} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {DockAbstractAppIcon} from 'file:///usr/share/gnome-shell/extensions/ubuntu-dock@ubuntu.com/appIcons.js';
import {frameFor, identify, selectMonitor, validate} from './layout.js';

const ISLANDS = 'workspace-islands@danielbernalo.github.io';
const INTERFACE = '<node><interface name="org.gnome.Shell.Extensions.DesktopLayout">' +
    '<method name="Activate"><arg type="s" direction="in"/><arg type="b" direction="out"/></method>' +
    '</interface></node>';

export default class DesktopLayout extends Extension {
    enable() {
        const path = GLib.get_user_config_dir() + '/workstation-setup/desktop-layout.json';
        const [, bytes] = Gio.File.new_for_path(path).load_contents(null);
        this.config = validate(JSON.parse(new TextDecoder().decode(bytes)));
        this.windows = new Map();
        this.signals = [];
        this.injector = new InjectionManager();
        try {
            this._listen(Main.layoutManager, 'monitors-changed', () => this._rescan(true));
            this._listen(Main.extensionManager, 'extension-state-changed', (_, extension) => {
                if (extension.uuid === ISLANDS)
                    this._rescan(true);
            });
            this._listen(Main.sessionMode, 'updated', () => this._rescan(false));
            this._listen(global.display, 'window-created', (_, window) => this._watch(window, false));
            this._listen(global.window_manager, 'map', (_, actor) => this._watch(actor.meta_window, true));
            this._installDock();
            this.dbus = Gio.DBusExportedObject.wrapJSObject(INTERFACE, {Activate: key => this._activate(key)});
            this.dbus.export(Gio.DBus.session, '/org/gnome/Shell/Extensions/DesktopLayout');
            this._rescan(true);
        } catch (error) {
            this.disable();
            throw error;
        }
    }

    _listen(object, signal, callback) {
        this.signals.push([object, object.connect(signal, callback)]);
    }

    _monitor() {
        return selectMonitor(Main.layoutManager, this.config.connector, global.backend.get_monitor_manager());
    }

    _panel(monitor) {
        if (!this.config.movePanel || !monitor)
            return;
        const {panelBox} = Main.layoutManager;
        panelBox.set_position(monitor.x, monitor.y);
        panelBox.set_width(monitor.width);
        Main.layoutManager._queueUpdateRegions();
    }

    _rescan(reset) {
        this._cancelActivation();
        if (this.scan)
            GLib.Source.remove(this.scan);
        if (reset) {
            for (const record of this.windows.values()) {
                record.stop?.();
                record.applied = false;
            }
        }
        this._panel(this._monitor() ?? Main.layoutManager.primaryMonitor);
        this.scan = GLib.timeout_add_once(GLib.PRIORITY_DEFAULT, 450, () => {
            this.scan = 0;
            if (Main.sessionMode.isLocked)
                return;
            this._panel(this._monitor() ?? Main.layoutManager.primaryMonitor);
            for (const actor of global.get_window_actors())
                this._watch(actor.meta_window, true);
        });
    }

    _target(key) {
        if (Main.sessionMode.isLocked || !Object.hasOwn(this.config.apps, key))
            return null;
        const monitor = this._monitor();
        const islands = Main.extensionManager.lookup(ISLANDS)?.stateObj;
        if (!monitor || !islands?._registry || islands._layoutSettling ||
            !islands._requestSwitch || !islands._dropWindow)
            return null;
        const state = islands._registry.forMonitorIndex(monitor.index);
        const rule = this.config.apps[key];
        const index = rule.workspace - 1;
        if (!state || index >= state.size)
            return null;
        return {monitor, islands, state, rule, index};
    }

    _key(window) {
        if (!window || window.get_window_type() !== Meta.WindowType.NORMAL ||
            window.get_transient_for() || window.is_override_redirect() || window.is_skip_taskbar())
            return null;
        const id = Shell.WindowTracker.get_default().get_window_app(window)?.get_id();
        return identify(this.config.apps, id, [window.get_wm_class(), window.get_wm_class_instance()]);
    }

    _watch(window, ready) {
        if (!window)
            return;
        let record = this.windows.get(window);
        if (!record) {
            record = {ready: false, applied: false, actor: null, idle: 0};
            this.windows.set(window, record);
            record.changed = window.connect('notify::wm-class', () => this._schedule(window, record));
            record.gone = window.connect('unmanaging', () => this._forget(window));
        }
        const actor = window.get_compositor_private();
        if (actor && !record.actor) {
            record.actor = actor;
            record.first = actor.connect('first-frame', () => {
                record.ready = true;
                this._schedule(window, record);
            });
            record.destroy = actor.connect('destroy', () => { record.actor = null; });
        }
        record.ready ||= ready;
        this._schedule(window, record);
    }

    _forget(window) {
        const record = this.windows.get(window);
        this.windows.delete(window);
        if (this.activation?.window === window)
            this._cancelActivation();
        record.stop?.();
        if (record.idle)
            GLib.Source.remove(record.idle);
        window.disconnect(record.gone);
        window.disconnect(record.changed);
        record.actor?.disconnect(record.first);
        record.actor?.disconnect(record.destroy);
    }

    _schedule(window, record) {
        if (!record.ready || record.applied || record.idle)
            return;
        record.idle = GLib.idle_add_once(GLib.PRIORITY_DEFAULT_IDLE, () => {
            record.idle = 0;
            if (record.applied || !record.actor || this.scan)
                return;
            const key = this._key(window);
            const target = key && this._target(key);
            if (!target)
                return;
            if (target.rule.position === 'maximized' && global.display.focus_window === window)
                this._activate(key, window);
            else
                this._place(window, target, false);
        });
    }

    _installDock() {
        const controller = this;
        this.injector.overrideMethod(DockAbstractAppIcon.prototype, 'activate', original => function (button) {
            const modifiers = Clutter.get_current_event()?.get_state() ?? 0;
            if ((!button || button === 1) &&
                !(modifiers & (Clutter.ModifierType.CONTROL_MASK | Clutter.ModifierType.SHIFT_MASK))) {
                const key = Object.keys(controller.config.apps).find(name =>
                    controller.config.apps[name].ids.includes(this.app?.get_id()));
                if (key && controller._activate(key)) {
                    Main.overview.hide();
                    return;
                }
            }
            return original.call(this, button);
        });
    }

    _cancelActivation() {
        if (this.activation)
            this.activation.actor.disconnect(this.activation.signal);
        this.activation = null;
    }

    _activate(key, selected = null) {
        const target = this._target(key);
        if (!target || target.islands._slide?._session?.gesture)
            return false;
        const {islands, state, index, rule} = target;
        const window = selected ?? global.get_window_actors().map(actor => actor.meta_window)
            .find(candidate => this._key(candidate) === key);
        const app = !window && rule.ids.map(id => Shell.AppSystem.get_default().lookup_app(id)).find(Boolean);
        if (!window && !app)
            return false;
        this._cancelActivation();
        if (window) {
            this._watch(window, true);
            this.windows.get(window).applied = true;
        }
        const finish = () => {
            const current = this._target(key);
            if (current?.state !== state || state.activeIndex !== index)
                return;
            if (window) {
                if (this.windows.has(window))
                    this._place(window, current, true);
            } else {
                app.activate();
            }
        };
        islands._requestSwitch(state, index);
        const session = islands._slide?._session;
        if (session?.state === state) {
            const actor = session.slide;
            const signal = actor.connect('destroy', () => {
                this.activation = null;
                finish();
            });
            this.activation = {actor, signal, window};
        } else {
            finish();
        }
        return true;
    }

    _place(window, target, focus) {
        const record = this.windows.get(window);
        if (!record?.actor)
            return;
        record.stop?.();
        const {monitor, islands, state, rule, index} = target;
        const frame = frameFor(window.get_work_area_for_monitor(monitor.index), rule.position);
        const maximize = rule.position === 'maximized';
        const laters = global.compositor.get_laters();
        let later = 0;
        let timer = 0;
        let maximized = false;
        const signals = [];
        const correct = () => {
            later = 0;
            if (!record.stop || window.fullscreen || Main.sessionMode.isLocked)
                return false;
            const actual = window.get_frame_rect();
            if (actual.width !== frame.width || actual.height !== frame.height)
                return false;
            if (actual.x !== frame.x || actual.y !== frame.y)
                window.move_frame(true, frame.x, frame.y);
            if (maximize && !maximized && window.get_monitor() === monitor.index &&
                !(window.maximizedHorizontally && window.maximizedVertically)) {
                maximized = true;
                window.maximize();
            }
            return false;
        };
        const changed = () => {
            if (!later)
                later = laters.add(Meta.LaterType.BEFORE_REDRAW, correct);
        };
        record.stop = () => {
            for (const [object, id] of signals)
                object.disconnect(id);
            if (later)
                laters.remove(later);
            if (timer)
                GLib.Source.remove(timer);
            record.stop = null;
        };
        for (const event of ['size-changed', 'position-changed'])
            signals.push([window, window.connect(event, changed)]);
        signals.push([global.display, global.display.connect('window-entered-monitor', (_, n, entered) => {
            if (entered === window)
                changed();
        })]);
        signals.push([global.display, global.display.connect('grab-op-begin', (_, grabbed) => {
            if (grabbed === window)
                record.stop?.();
        })]);
        try {
            islands._dropWindow(state, index, window, monitor.index);
            if (!window.fullscreen) {
                const actual = window.get_frame_rect();
                if (actual.width !== frame.width || actual.height !== frame.height || !maximize) {
                    if (window.maximizedHorizontally || window.maximizedVertically)
                        window.unmaximize();
                    window.move_resize_frame(true, frame.x, frame.y, frame.width, frame.height);
                }
                changed();
            }
            state.rememberApp(window, index);
            state.reapply();
            record.applied = true;
            if (focus) {
                if (window.minimized)
                    Main.wm.skipNextEffect(record.actor);
                Main.activateWindow(window);
            }
            timer = GLib.timeout_add_once(GLib.PRIORITY_DEFAULT, 700, () => {
                timer = 0;
                record.stop?.();
            });
        } catch (error) {
            record.stop?.();
            throw error;
        }
    }

    disable() {
        this._cancelActivation();
        if (this.scan)
            GLib.Source.remove(this.scan);
        this.scan = 0;
        this.dbus?.unexport();
        this.dbus = null;
        this.injector.clear();
        for (const [object, id] of this.signals)
            object.disconnect(id);
        for (const window of this.windows.keys())
            this._forget(window);
        this._panel(Main.layoutManager.primaryMonitor);
    }
}
