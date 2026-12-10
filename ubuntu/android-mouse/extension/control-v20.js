import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';
import {getPointerWatcher} from 'resource:///org/gnome/shell/ui/pointerWatcher.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as ModalDialog from 'resource:///org/gnome/shell/ui/modalDialog.js';
import {ExtensionState} from 'resource:///org/gnome/shell/misc/extensionUtils.js';
import {DockManager} from 'file:///usr/share/gnome-shell/extensions/ubuntu-dock@ubuntu.com/docking.js';
import {edgeRect, contains} from './geometry-v7.js';

const NAME = 'io.github.BarabanovV.AndroidMouse';
const PATH = '/io/github/BarabanovV/AndroidMouse';
const XML = '<node><interface name="org.gnome.Shell.Extensions.AndroidMouse"><method name="GetStatus"><arg type="s" direction="out"/></method><method name="Leave"/><method name="SetEnabled"><arg type="b" direction="in"/></method><method name="ProbeEscape"><arg type="b" direction="out"/></method><method name="Test"><arg type="b" direction="out"/></method><method name="Reload"><arg type="u" direction="in"/><arg type="b" direction="out"/></method></interface></node>';
const heldButtons = Clutter.ModifierType.BUTTON1_MASK | Clutter.ModifierType.BUTTON2_MASK |
    Clutter.ModifierType.BUTTON3_MASK | Clutter.ModifierType.BUTTON4_MASK | Clutter.ModifierType.BUTTON5_MASK;

function drawRuler(cr, width, fraction) {
    const end = width - 11;
    for (const [weight, r, g, b] of [[5, 18, 43, 48], [2, 130, 201, 179]]) {
        cr.setSourceRGB(r / 255, g / 255, b / 255);
        cr.setLineWidth(weight);
        cr.moveTo(10, 21);
        cr.lineTo(end, 21);
        cr.stroke();
    }
    cr.setSourceRGB(219 / 255, 1, 240 / 255);
    for (let i = 0; i <= 4; i++) {
        const tick = 10 + Math.round((end - 10) * i / 4);
        cr.moveTo(tick, 15);
        cr.lineTo(tick, 27);
    }
    cr.stroke();
    const x = 10 + Math.round((end - 10) * fraction);
    cr.moveTo(x - 9, 3);
    cr.lineTo(x + 9, 3);
    cr.lineTo(x, 23);
    cr.closePath();
    cr.setSourceRGB(61 / 255, 220 / 255, 132 / 255);
    cr.fillPreserve();
    cr.setSourceRGB(16 / 255, 37 / 255, 27 / 255);
    cr.stroke();
}

function drawAndroid(cr, active) {
    cr.arc(18, 18, 17.5, 0, 2 * Math.PI);
    cr.setSourceRGBA(.055, .085, .10, .94);
    cr.fillPreserve();
    cr.setSourceRGBA(1, 1, 1, .22);
    cr.setLineWidth(1);
    cr.stroke();

    if (active) cr.setSourceRGB(.32, .93, .60);
    else cr.setSourceRGB(.66, .72, .75);
    cr.setLineWidth(1.65);
    for (const side of [-1, 1]) {
        cr.moveTo(18 + side * 5.5, 15);
        cr.lineTo(18 + side * 8, 10.5);
        cr.stroke();
        cr.arc(18 + side * 8, 10.5, .825, 0, 2 * Math.PI);
        cr.fill();
    }
    cr.arc(18, 24, 11.5, Math.PI, 2 * Math.PI);
    cr.fill();
    cr.setSourceRGB(.055, .085, .10);
    for (const x of [12.75, 23.25]) {
        cr.arc(x, 19.5, 1.45, 0, 2 * Math.PI);
        cr.fill();
    }
}

function summary(values) {
    if (!values?.length) return null;
    const sorted = [...values].sort((a, b) => a - b);
    const n = sorted.length;
    return {count: n, median_ms: sorted[Math.floor(n / 2)], p95_ms: sorted[Math.floor((n - 1) * .95)], max_ms: sorted[n - 1]};
}

export class AndroidMouse {
    constructor() {
        this._signals = [];
        this._cooldown = 0;
        this._buttons = 0;
        this._sessions = 0;
        this._escapes = 0;
        this._events = {};
        this._rtts = [];
        this._gaps = [];
        this._inflight = this._peakInflight = 0;
        this._motion = [0, 0];
        this._lastError = '';
        this._config = {};
        try { this._init(); }
        catch (error) { this.destroy(); throw error; }
    }

    _init() {
        try {
            const file = Gio.File.new_for_path(`${GLib.get_user_config_dir()}/workstation-setup/android-mouse.json`);
            const [ok, data] = file.load_contents(null);
            if (ok) this._config = JSON.parse(new TextDecoder().decode(data));
        } catch (error) { console.log(`android-mouse: config unavailable ${error.message}`); }
        this._armed = Boolean(this._config.auto_enter);
        this._edge = new St.Widget({name: 'android-mouse-edge', reactive: true, height: 2});
        Main.layoutManager.addChrome(this._edge, {affectsStruts: false});
        this._connect(this._edge, 'enter-event', () => { this._schedule(); return Clutter.EVENT_PROPAGATE; });
        this._connect(this._edge, 'leave-event', () => { this._cancelDwell(); return Clutter.EVENT_PROPAGATE; });
        this._connect(Main.layoutManager, 'monitors-changed', () => { this._leave(); this._update(); });
        this._connect(Main.layoutManager, 'startup-complete', () => this._update());
        this._connect(Main.extensionManager, 'extension-state-changed', (_manager, extension) => {
            if (extension.uuid === 'ubuntu-dock@ubuntu.com' && extension.state === ExtensionState.ACTIVE) this._update();
        });
        this._connect(Main.sessionMode, 'updated', () => { if (Main.sessionMode.isLocked) this._leave(); });
        this._connect(Main.overview, 'showing', () => this._leave());
        this._watch = getPointerWatcher().addWatch(16, (x, y) => this._preview(x, y));
        this._positionSignal = Gio.DBus.session.signal_subscribe(NAME, NAME, 'Position', PATH, null,
            Gio.DBusSignalFlags.NONE, (_bus, _sender, _path, _iface, _signal, params) => {
                if (!this._active && !this._pending) return;
                const [fraction, width] = params.deepUnpack();
                this._phoneWidth = width;
                this._mark(fraction);
            });
        this._subscription = Gio.DBus.session.signal_subscribe(NAME, NAME, 'Stopped', PATH, null,
            Gio.DBusSignalFlags.NONE, (_bus, _sender, _path, _iface, _signal, params) => this._stopped(params));
        this._api = Gio.DBusExportedObject.wrapJSObject(XML, {
            GetStatus: () => JSON.stringify({version: 20, armed: this._armed, active: Boolean(this._active), pending: Boolean(this._pending),
                region: this._rect, monitor: this._monitor ? {index: this._monitor.index, x: this._monitor.x, y: this._monitor.y, width: this._monitor.width, height: this._monitor.height} : null,
                dock: this._dockRect, pointer: global.get_pointer().slice(0, 2),
                sessions: this._sessions, escapes: this._escapes, events: this._events, lastMotion: this._lastMotion,
                ruler: this._ruler ? {fraction: this._fraction, position: this._ruler.get_transformed_position(), size: this._ruler.get_transformed_size()} : null,
                hint: this._hint ? {icon: 'android', state: this._active ? 'active' : 'connecting', position: this._hint.get_transformed_position(), size: this._hint.get_transformed_size()} : null,
                layer: this._layer ? {visible: this._layer.visible, mapped: this._layer.mapped, width: this._layer.width, height: this._layer.height} : null,
                timing: {rtt: summary(this._rtts), motion_gaps: summary(this._gaps), peak_inflight: this._peakInflight},
                error: this._lastError}),
            Leave: () => this._leave(),
            SetEnabled: enabled => { this._armed = enabled; if (!enabled) this._leave(); this._update(); },
            ProbeEscape: () => {
                if (this._active || this._pending || this._escapeAction) return false;
                this._grabEscape();
                this._deadline = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 3000, () => {
                    this._deadline = 0; this._leave(); return GLib.SOURCE_REMOVE;
                });
                return true;
            },
            TestAsync: async (_parameters, invocation) => {
                try { await this._begin(true); invocation.return_value(new GLib.Variant('(b)', [Boolean(this._active)])); }
                catch (error) { invocation.return_dbus_error('org.gnome.Shell.Extensions.AndroidMouse.Error', error.message); }
            },
            ReloadAsync: async ([version], invocation) => {
                try { await this._reload(version); invocation.return_value(new GLib.Variant('(b)', [true])); }
                catch (error) { invocation.return_dbus_error('org.gnome.Shell.Extensions.AndroidMouse.Error', error.message); }
            },
        });
        this._api.export(Gio.DBus.session, '/org/gnome/Shell/Extensions/AndroidMouse');
        this._update();
    }

    _connect(object, signal, callback) {
        this._signals.push([object, object.connect(signal, callback)]);
    }

    _call(method, parameters = null) {
        return new Promise((resolve, reject) => Gio.DBus.session.call(NAME, PATH, NAME, method,
            parameters, null, Gio.DBusCallFlags.NONE, ['BeginAt', 'Prepare'].includes(method) ? 6500 : 1000, null,
            (connection, result) => { try { resolve(connection.call_finish(result)); } catch (error) { reject(error); } }));
    }

    _seat() { return global.stage.get_context().get_backend().get_default_seat(); }

    _grabEscape() {
        this._escapeAction = global.display.grab_accelerator('Escape', Meta.KeyBindingFlags.NONE);
        if (!this._escapeAction) throw new Error('Independent Escape binding is unavailable; capture refused');
        this._escapeName = Meta.external_binding_name_for_action(this._escapeAction);
        Main.wm.allowKeybinding(this._escapeName, Shell.ActionMode.ALL);
        this._escapeSignal = global.display.connect('accelerator-activated', (_display, action) => {
            if (action === this._escapeAction) { this._escapes++; this._leave(); }
        });
    }

    async _reload(version) {
        if (!Number.isInteger(version) || version < 1 || version > 99) throw new Error('Unsupported controller revision');
        const path = `${GLib.get_user_data_dir()}/gnome-shell/extensions/android-mouse@workstation-setup/control-v${version}.js`;
        const {AndroidMouse: Controller} = await import(`file://${path}`);
        const state = Main.extensionManager.lookup('android-mouse@workstation-setup')?.stateObj;
        if (!state || state._controller !== this) throw new Error('Android Mouse is not the active controller');
        const previous = this.constructor;
        this._return = null;
        state.disable();
        try { state._controller = new Controller(); }
        catch (error) { state._controller = new previous(); throw error; }
        state.enable = function () { this._controller = new Controller(); };
    }

    _update() {
        if (this._destroyed) return;
        const index = global.backend.get_monitor_manager().get_monitor_for_connector(this._config.monitor_connector || 'DP-2');
        this._monitor = Main.layoutManager.monitors.find(m => m.index === index);
        const dock = DockManager.getDefault()?.getDockByMonitor(index);
        if (dock?._box !== this._dockActor) {
            this._unwatchDock();
            this._dockActor = dock?._box;
            this._dockSignal = this._dockActor?.connect('notify::allocation', () => this._update());
            this._dockDestroySignal = this._dockActor?.connect('destroy', () => {
                this._dockActor = null;
                this._dockSignal = this._dockDestroySignal = 0;
                this._dockRect = this._rect = null;
                this._edge.visible = false;
                if (!this._layer) this._hideRuler();
            });
        }
        this._dockRect = null;
        if (this._dockActor) {
            const [x, y] = this._dockActor.get_transformed_position();
            const [width, height] = this._dockActor.get_transformed_size();
            this._dockRect = {x, y, width, height};
        }
        this._rect = index === Main.layoutManager.primaryIndex ? edgeRect(this._monitor, this._dockRect) : null;
        if (this._rect) {
            this._edge.set_position(this._rect.x, this._rect.y);
            this._edge.set_size(this._rect.width, this._rect.height);
        }
        if (!this._layer && this._ruler) this._preview(...global.get_pointer());
        this._edge.visible = this._armed && Boolean(this._rect) && !this._active;
    }

    _unwatchDock() {
        if (this._dockActor) {
            for (const id of [this._dockSignal, this._dockDestroySignal])
                if (id) this._dockActor.disconnect(id);
        }
        this._dockActor = null;
        this._dockSignal = this._dockDestroySignal = 0;
    }

    _hideRuler() {
        this._ruler?.destroy();
        this._ruler = null;
    }

    _mark(fraction) {
        if (fraction === this._fraction) return;
        this._fraction = fraction;
        this._ruler?.queue_repaint();
    }

    _showRuler(rect, fraction) {
        if (!this._ruler) {
            const area = this._ruler = new St.DrawingArea({reactive: false, name: 'android-mouse-ruler'});
            area.connect('repaint', actor => {
                const cr = actor.get_context();
                try {
                    const [width, height] = actor.get_surface_size();
                    cr.scale(width / actor.width, height / 32);
                    drawRuler(cr, actor.width, this._fraction);
                } finally { cr.$dispose(); }
            });
            (this._layer ?? Main.uiGroup).add_child(area);
        }
        this._ruler.set_position(rect.x - 10, rect.y + rect.height - 34);
        this._ruler.set_size(rect.width + 20, 32);
        this._mark(fraction);
    }

    _preview(x, y) {
        if (this._pending || this._active) return;
        const rect = this._rect;
        if (!rect || x < rect.x || x >= rect.x + rect.width || y < rect.y + rect.height - 24 ||
            y >= rect.y + rect.height || !this._armed || Main.sessionMode.isLocked || Main.overview.visible ||
            GLib.get_monotonic_time() < this._cooldown || (global.get_pointer()[2] & heldButtons)) {
            if (this._ruler) this._hideRuler();
            return;
        }
        this._showRuler(rect, (x - rect.x) / (rect.width - 1));
    }

    _cancelDwell() {
        this._preparing = null;
        if (this._dwell) GLib.source_remove(this._dwell);
        this._dwell = 0;
    }

    _schedule() {
        this._cancelDwell();
        if (!this._armed || this._active || this._pending || this._starting || this._destroyed || Main.sessionMode.isLocked || Main.overview.visible ||
            GLib.get_monotonic_time() < this._cooldown || (global.get_pointer()[2] & heldButtons)) return;
        this._dwell = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 55, () => {
            this._dwell = 0;
            const [x, y, modifiers] = global.get_pointer();
            if (contains(this._rect, x, y) && !(modifiers & heldButtons)) this._prepare();
            return GLib.SOURCE_REMOVE;
        });
    }

    async _prepare() {
        const request = this._preparing = {};
        try {
            await this._call('Prepare');
            if (this._preparing !== request) return;
            const [x, y, modifiers] = global.get_pointer();
            if (this._armed && !Main.sessionMode.isLocked && !Main.overview.visible &&
                contains(this._rect, x, y) && !(modifiers & heldButtons)) this._begin();
        } catch (error) {
            if (this._preparing !== request) return;
            this._lastError = error.message;
            this._cooldown = GLib.get_monotonic_time() + 5000000;
            Main.notifyError('Android Mouse', error.message);
        } finally {
            if (this._preparing === request) this._preparing = null;
        }
    }

    _stopped(params) {
        const [reason, fraction] = params.deepUnpack();
        if (reason === 'android-top-edge' && this._active && this._return && this._returnEdge && fraction >= 0 && fraction <= 1)
            this._return[0] = this._returnEdge.x + Math.round(fraction * (this._returnEdge.width - 1));
        this._leave(false);
    }

    async _begin(test = false) {
        if (this._pending || this._starting || this._active || this._destroyed) return;
        this._starting = true;
        this._pending = true;
        try {
            const duration = test ? 3 : Math.trunc(Math.min(60, Math.max(3, Number(this._config.capture_seconds) || 30)));
            const [x, y] = global.get_pointer();
            this._phoneWidth = 0;
            this._returnEdge = test ? null : this._rect;
            const fraction = test ? .5 : Math.max(0, Math.min(1, (x - this._rect.x) / (this._rect.width - 1)));
            this._return = test ? [x, y] : [x, this._monitor.y + this._monitor.height - 24];
            this._anchor = [Math.round(this._monitor.x + this._monitor.width / 2), Math.round(this._monitor.y + this._monitor.height / 2)];
            this._hideRuler();
            this._layer = new ModalDialog.ModalDialog({shellReactive: true, shouldFadeIn: false, shouldFadeOut: false, destroyOnClose: false});
            const icon = new St.DrawingArea({reactive: false, accessible_name: 'Android Mouse'});
            icon.connect('repaint', area => {
                const cr = area.get_context();
                try {
                    const [width, height] = area.get_surface_size();
                    cr.scale(width / 36, height / 36);
                    drawAndroid(cr, this._active);
                } finally { cr.$dispose(); }
            });
            this._layer.add_child(icon);
            this._hint = icon;
            this._grabEscape();
            this._grab = this._layer.open();
            if (!this._grab)
                throw new Error('GNOME did not grant the mouse and Escape key grab');
            this._layer.dialogLayout.opacity = 0;
            icon.set_size(36, 36);
            icon.set_position(this._rect.x + this._rect.width - 36, this._rect.y + this._rect.height - 100);
            this._showRuler(this._rect, fraction);
            this._buttons = 0;
            this._motion = [0, 0];
            this._eventSignal = this._layer.connect('event', (_actor, event) => {
                try { return this._event(event); }
                catch (error) { this._lastError = error.message; this._leave(); return Clutter.EVENT_STOP; }
            });
            this._layer.cursor_type = Clutter.CursorType.NONE;
            this._seat().warp_pointer(...this._anchor);
            this._edge.hide();
            this._deadline = GLib.timeout_add(GLib.PRIORITY_DEFAULT, duration * 1000, () => {
                this._deadline = 0; this._leave(); return GLib.SOURCE_REMOVE;
            });
            await this._call('BeginAt', new GLib.Variant('(ud)', [duration, fraction]));
            if (!this._pending || this._destroyed || Main.sessionMode.isLocked) {
                this._call('End').catch(() => {});
                return;
            }
            this._active = true;
            this._sessions++;
            icon.queue_repaint();
            this._heartbeat = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 500, () => {
                this._call('Heartbeat').then(value => { if (!value.deepUnpack()[0]) this._leave(false); }).catch(() => this._leave(false));
                return this._active ? GLib.SOURCE_CONTINUE : GLib.SOURCE_REMOVE;
            });
            this._lastError = '';
            console.log('android-mouse: pointer handed to Android');
        } catch (error) {
            this._lastError = error.message;
            this._leave();
            this._cooldown = GLib.get_monotonic_time() + 5000000;
            if (!this._destroyed) Main.notifyError('Android Mouse', error.message);
        } finally { this._pending = false; this._starting = false; }
    }

    _send(dx = 0, dy = 0, wheel = 0, pan = 0) {
        const start = GLib.get_monotonic_time() / 1000;
        this._inflight++;
        this._peakInflight = Math.max(this._peakInflight, this._inflight);
        if (dx || dy) {
            const gap = start - (this._lastSent || start);
            if (gap > 0 && gap < 100) { this._gaps.push(gap); if (this._gaps.length > 512) this._gaps.shift(); }
            this._lastSent = start;
        }
        this._call('Input', new GLib.Variant('(iiiiu)', [dx, dy, wheel, pan, this._buttons]))
            .then(() => { this._inflight--; this._rtts.push(GLib.get_monotonic_time() / 1000 - start); if (this._rtts.length > 512) this._rtts.shift(); })
            .catch(error => { this._inflight--; if (!this._destroyed) { this._lastError = error.message; this._leave(); } });
    }

    _flush() {
        const dx = Math.round(this._motion[0]), dy = Math.round(this._motion[1]);
        if (dx || dy) this._send(dx, dy);
        if (dx && this._phoneWidth > 1)
            this._mark(Math.max(0, Math.min(1, this._fraction + dx / (this._phoneWidth - 1))));
        this._motion[0] -= dx;
        this._motion[1] -= dy;
    }

    _event(event) {
        if (!this._active && !this._pending) return Clutter.EVENT_PROPAGATE;
        const type = event.type();
        this._events[type] = (this._events[type] || 0) + 1;
        if (type === Clutter.EventType.ENTER || type === Clutter.EventType.LEAVE) return Clutter.EVENT_PROPAGATE;
        if (type === Clutter.EventType.KEY_PRESS && event.get_key_symbol() === Clutter.KEY_Escape) {
            this._leave();
            return Clutter.EVENT_STOP;
        }
        if (!this._active) return Clutter.EVENT_STOP;
        if (type === Clutter.EventType.MOTION) {
            const [x, y] = event.get_coords();
            const speed = Math.max(.2, Math.min(3, this._config.speed || 1));
            const dx = (x - this._anchor[0]) * speed, dy = (y - this._anchor[1]) * speed;
            this._lastMotion = {x, y, dx, dy};
            if (Math.abs(dx) + Math.abs(dy) > .00001) {
                this._motion[0] = Math.max(-30000, Math.min(30000, this._motion[0] + dx));
                this._motion[1] = Math.max(-30000, Math.min(30000, this._motion[1] + dy));
                this._seat().warp_pointer(...this._anchor);
                this._flush();
            }
        } else if (type === Clutter.EventType.BUTTON_PRESS || type === Clutter.EventType.BUTTON_RELEASE) {
            this._flush();
            const bit = {1: 1, 2: 4, 3: 2, 8: 8, 9: 16}[event.get_button()] || 0;
            if (type === Clutter.EventType.BUTTON_PRESS) this._buttons |= bit; else this._buttons &= ~bit;
            this._send();
        } else if (type === Clutter.EventType.SCROLL) {
            this._flush();
            const direction = event.get_scroll_direction();
            let wheel = 0, pan = 0;
            if (direction === Clutter.ScrollDirection.UP) wheel = 1;
            else if (direction === Clutter.ScrollDirection.DOWN) wheel = -1;
            else if (direction === Clutter.ScrollDirection.LEFT) pan = -1;
            else if (direction === Clutter.ScrollDirection.RIGHT) pan = 1;
            else {
                const [dx, dy] = event.get_scroll_delta();
                this._scroll = [(this._scroll?.[0] || 0) + dx, (this._scroll?.[1] || 0) - dy];
                pan = Math.trunc(this._scroll[0]); wheel = Math.trunc(this._scroll[1]);
                this._scroll[0] -= pan; this._scroll[1] -= wheel;
            }
            if (wheel || pan) this._send(0, 0, Math.max(-127, Math.min(127, wheel)), Math.max(-127, Math.min(127, pan)));
        }
        return Clutter.EVENT_STOP;
    }

    _leave(stopRemote = true) {
        this._cancelDwell();
        this._pending = false;
        this._active = false;
        this._cooldown = GLib.get_monotonic_time() + 300000;
        if (this._eventSignal) this._layer?.disconnect(this._eventSignal);
        this._eventSignal = 0;
        for (const key of ['_heartbeat', '_deadline']) {
            if (this[key]) GLib.source_remove(this[key]);
            this[key] = 0;
        }
        this._motion = [0, 0];
        if (this._escapeSignal) global.display.disconnect(this._escapeSignal);
        this._escapeSignal = 0;
        if (this._escapeAction) global.display.ungrab_accelerator(this._escapeAction);
        this._escapeAction = 0;
        if (this._escapeName) Main.wm.allowKeybinding(this._escapeName, Shell.ActionMode.NONE);
        this._escapeName = null;
        if (this._cursorHidden) this._tracker.uninhibit_cursor_visibility();
        this._cursorHidden = false;
        if (this._grab) this._layer.close();
        this._grab = null;
        this._hideRuler();
        this._layer?.destroy();
        this._layer = null;
        this._hint = null;
        const point = this._return;
        this._return = null;
        if (point) {
            try { this._seat().warp_pointer(...point); }
            catch (error) { this._lastError = error.message; }
        }
        if (stopRemote) this._call('End').catch(() => {});
        if (!this._destroyed) this._update();
    }

    destroy() {
        this._destroyed = true;
        this._leave();
        this._unwatchDock();
        for (const [object, id] of this._signals) object.disconnect(id);
        this._watch?.remove();
        if (this._positionSignal) Gio.DBus.session.signal_unsubscribe(this._positionSignal);
        if (this._subscription) Gio.DBus.session.signal_unsubscribe(this._subscription);
        this._api?.unexport();
        if (this._edge) Main.layoutManager.removeChrome(this._edge);
        this._edge?.destroy();
    }
}
