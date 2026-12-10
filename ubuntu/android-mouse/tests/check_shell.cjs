const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = name => fs.readFileSync(path.join(__dirname, '../extension', name), 'utf8').replace(/^import .*;\n/gm, '').replace(/export /g, '');

function fixture() {
    let pointer = [100, 1439, 0], next = 1, hidden = 0, grabs = 0;
    const calls = [], timers = new Map(), signals = new Map();
    const context = {
        console: {log() {}}, TextDecoder, getPointerWatcher: () => ({addWatch: () => ({remove() {}})}),
        GLib: {PRIORITY_DEFAULT: 0, SOURCE_REMOVE: false, SOURCE_CONTINUE: true,
            get_monotonic_time: () => 10000000,
            timeout_add: (_priority, _delay, fn) => { const id = next++; timers.set(id, fn); return id; },
            source_remove: id => timers.delete(id),
            Variant: function (_type, value) { this.unpack = () => value; }},
        Gio: {DBus: {session: {signal_unsubscribe() {}}}},
        Clutter: {EVENT_STOP: true, EVENT_PROPAGATE: false, KEY_Escape: 27, GrabState: {ALL: 3}, CursorType: {NONE: 1},
            ModifierType: {BUTTON1_MASK: 1, BUTTON2_MASK: 2, BUTTON3_MASK: 4, BUTTON4_MASK: 8, BUTTON5_MASK: 16},
            EventType: {KEY_PRESS: 1, MOTION: 2, BUTTON_PRESS: 3, BUTTON_RELEASE: 4, SCROLL: 5},
            ScrollDirection: {UP: 1, DOWN: 2, LEFT: 3, RIGHT: 4}},
        ExtensionState: {ACTIVE: 1},
        Shell: {ActionMode: {POPUP: 1, ALL: 255, NONE: 0}},
        Meta: {KeyBindingFlags: {NONE: 0}, external_binding_name_for_action: action => 'external-' + action},
        St: {Widget: class {add_child() {} destroy() {} connect(_signal, fn) { const id = next++; signals.set(id, fn); return id; } disconnect(id) { signals.delete(id); }}, DrawingArea: class {
            connect(name, fn) { assert.equal(name, 'repaint'); this.paint = fn; }
            set_position(...position) { this.position = position; }
            set_size(...size) { this.size = size; }
            destroy() { this.destroyed = true; }
            queue_repaint() { this.queued = true; }
        }},
        Main: {extensionManager: {}, sessionMode: {isLocked: false}, overview: {visible: false}, uiGroup: {add_child() {}},
            pushModal() { grabs++; return {get_seat_state: () => 3}; }, popModal() { grabs--; }, notifyError() {},
            layoutManager: {removeChrome() {}}, wm: {allowKeybinding() {}}},
        global: {get_pointer: () => pointer,
            display: {grab_accelerator: () => 55, ungrab_accelerator() {},
                connect: (_signal, fn) => { const id = next++; signals.set(id, fn); return id; }, disconnect: id => signals.delete(id)},
            stage: {width: 4480, height: 1440,
            connect: (_signal, fn) => { const id = next++; signals.set(id, fn); return id; }, disconnect: id => signals.delete(id)},
            backend: {get_cursor_tracker: () => ({inhibit_cursor_visibility() { hidden++; }, uninhibit_cursor_visibility() { hidden--; }}),
                get_default_seat: () => ({warp_pointer: (x, y) => pointer = [x, y, 0]})}},
    };
    vm.createContext(context);
    context.ModalDialog = {ModalDialog: class extends context.St.Widget {
        constructor() { super(); this.dialogLayout = {}; this.contentLayout = {add_child() {}}; }
        open() { grabs++; this.opened = true; return true; }
        close() { if (this.opened) grabs--; this.opened = false; }
    }};
    context.global.stage.get_context = () => ({get_backend: () => ({get_default_seat: () => ({warp_pointer: (x, y) => pointer = [x, y, 0]})})});
    delete context.global.backend.get_default_seat;
    vm.runInContext(source('geometry-v7.js') + '\n' + source('control-v20.js') + '\nthis.Controller = AndroidMouse;', context);
    const c = Object.create(context.Controller.prototype);
    Object.assign(c, {_signals: [], _motion: [0, 0], _config: {}, _sessions: 0, _cooldown: 0, _armed: true, _events: {}, _rtts: [], _gaps: [], _inflight: 0, _peakInflight: 0,
        _monitor: {x: 0, y: 0, width: 2560, height: 1440}, _rect: {x: 0, y: 1438, width: 800, height: 2},
        _edge: {hide() {}, destroy() {}}, _api: {unexport() {}}});
    c._call = async (method, args) => { calls.push([method, args?.unpack()]); return {unpack: () => [true]}; };
    c._update = () => {};
    return {c, context, calls, timers, signals, pointer: () => pointer, setPointer: p => pointer = p, hidden: () => hidden, grabs: () => grabs};
}

(async () => {
    {
        const f = fixture(), chrome = new Set(), handlers = new Map();
        const actor = f.context.St.Widget.prototype;
        actor.connect = () => 1; actor.disconnect = () => {};
        actor.set_position = () => {}; actor.set_size = () => {};
        for (const object of [f.context.Main.layoutManager, f.context.Main.sessionMode, f.context.Main.overview, f.context.Main.extensionManager]) {
            object.connect = (name, callback) => { handlers.set(name, callback); return 1; }; object.disconnect = () => {};
        }
        Object.assign(f.context.Main.layoutManager, {primaryIndex: 0, monitors: [{index: 0, x: 0, y: 0, width: 2560, height: 1440}],
            addChrome: (value, params) => { assert(Object.keys(params).every(key => ['affectsStruts', 'trackFullscreen'].includes(key))); chrome.add(value); },
            removeChrome: value => chrome.delete(value)});
        f.context.global.backend.get_monitor_manager = () => ({get_monitor_for_connector: () => 0});
        let dockManager = null;
        f.context.DockManager = {getDefault: () => dockManager};
        f.context.Gio.DBusSignalFlags = {NONE: 0};
        f.context.Gio.DBus.session.signal_subscribe = () => 1;
        f.context.Gio.DBusExportedObject = {wrapJSObject: () => ({export() {}, unexport() {}})};
        const initialized = new f.context.Controller();
        assert.equal(chrome.size, 1); assert.equal(initialized._rect, null);
        let disposed = false, dockId = 0;
        const dockHandlers = new Map();
        const dockActor = {
            connect: (name, callback) => { dockHandlers.set(name, callback); return ++dockId; },
            disconnect() { assert(!disposed, 'must not access a disposed dock actor'); },
            get_transformed_position: () => [800, 1400], get_transformed_size: () => [960, 40]
        };
        dockManager = {getDockByMonitor: () => ({_box: dockActor})};
        assert.equal(typeof handlers.get('startup-complete'), 'function');
        handlers.get('startup-complete')();
        assert.equal(initialized._rect.width, 453);
        initialized._rect = null;
        handlers.get('extension-state-changed')(null, {uuid: 'unrelated', state: 1});
        assert.equal(initialized._rect, null);
        handlers.get('extension-state-changed')(null, {uuid: 'ubuntu-dock@ubuntu.com', state: 1});
        assert.equal(initialized._rect.width, 453);
        assert.equal(typeof dockHandlers.get('destroy'), 'function');
        dockHandlers.get('destroy')(); disposed = true;
        assert.equal(initialized._dockActor, null); assert.equal(initialized._rect, null);
        initialized.destroy(); assert.equal(chrome.size, 0);
        f.context.global.backend.get_monitor_manager = () => { throw new Error('injected initialization failure'); };
        assert.throws(() => new f.context.Controller(), /injected initialization failure/);
        assert.equal(chrome.size, 0);
    }
    {
        const f = fixture();
        const rect = f.context.edgeRect({x: 100, y: 30, width: 2560, height: 1440}, {x: 900, width: 1000});
        assert.deepEqual(JSON.parse(JSON.stringify(rect)), {x: 1906, y: 1458, width: 413, height: 12});
        assert(f.context.contains(rect, 2318, 1469));
        assert(!f.context.contains(rect, 900, 1469));
        assert(!f.context.contains(rect, 2319, 1469));
        assert(!f.context.contains(rect, 2659, 1469));
        assert.equal(f.context.edgeRect(null, {x: 900, width: 1000}), null);
        assert.equal(f.context.edgeRect({x: 0, y: 0, width: 2560, height: 1440}, {x: 0, width: 2560}), null);
    }
    {
        const f = fixture();
        f.c._rect = {x: 1838, y: 1428, width: 381, height: 12};
        f.c._preview(1838, 1415);
        assert(!f.c._ruler);
        f.c._preview(1838, 1416);
        assert.equal(f.c._fraction, 0);
        const ruler = f.c._ruler;
        assert.deepEqual(ruler.position, [1828, 1406]);
        assert.deepEqual(ruler.size, [401, 32]);
        f.c._preview(2028, 1420);
        assert.equal(f.c._fraction, .5);
        f.c._preview(2218, 1420);
        assert.equal(f.c._fraction, 1);
        assert.equal(f.c._ruler, ruler);
        assert.equal(f.grabs(), 0);
        f.c._preview(2219, 1420);
        assert(ruler.destroyed);
        f.setPointer([2000, 1420, 1]);
        f.c._preview(2000, 1420);
        assert(!f.c._ruler);
    }
    {
        const f = fixture(); await f.c._begin();
        assert.equal(f.hidden(), 0); assert.equal(f.grabs(), 1);
        assert.deepEqual(f.c._hint.size, [36, 36]);
        assert.deepEqual(f.c._hint.position, [764, 1340]);
        assert.equal(f.c._hint.queued, true);
        assert.equal(f.c._hint.text, undefined);
        const center = f.pointer();
        f.c._phoneWidth = 1560;
        const before = f.c._fraction;
        f.c._event({type: () => 2, get_coords: () => [center[0] + 30, center[1] - 20]});
        assert.equal(f.calls.at(-1)[0], 'Input');
        assert.equal(f.c._fraction, before + 30 / 1559);
        f.c._event({type: () => 3, get_button: () => 1});
        assert(f.calls.some(([name, value]) => name === 'Input' && value[0] === 30 && value[1] === -20));
        assert(f.calls.some(([name, value]) => name === 'Input' && value[4] === 1));
        assert.equal(f.c._event({type: () => 1, get_key_symbol: () => 65}), true);
        f.c._event({type: () => 1, get_key_symbol: () => 27});
        assert.equal(f.hidden(), 0); assert.equal(f.grabs(), 0); assert.equal(f.signals.size, 0); assert.equal(f.timers.size, 0);
        assert.equal(f.c._hint, null);
        assert.equal(f.c._ruler, null);
        assert.deepEqual(f.pointer().slice(0, 2), [100, 1416]);
        assert(f.calls.some(([name]) => name === 'End'));
    }
    {
        const f = fixture(); let complete;
        f.c._call = method => { f.calls.push([method]); return method === 'BeginAt' ? new Promise(resolve => complete = resolve) : Promise.resolve(); };
        const start = f.c._begin(); f.c._leave();
        await f.c._begin(); assert.equal(f.calls.filter(([name]) => name === 'BeginAt').length, 1);
        complete(); await start;
        assert.equal(f.grabs(), 0); assert.equal(f.hidden(), 0); assert(!f.c._starting);
    }
    {
        const f = fixture(); f.c._seat = () => { throw new Error('injected failure'); };
        await f.c._begin();
        assert.equal(f.grabs(), 0); assert.equal(f.hidden(), 0); assert.equal(f.signals.size, 0); assert(!f.c._active);
    }
    {
        const f = fixture(); await f.c._begin(); f.c.destroy();
        assert.equal(f.grabs(), 0); assert.equal(f.hidden(), 0); assert.equal(f.timers.size, 0); assert.equal(f.signals.size, 0);
    }
    {
        const f = fixture(); f.setPointer([100, 1439, 1]); f.c._schedule(); assert.equal(f.timers.size, 0);
        f.setPointer([100, 1439, 0]); f.context.Main.overview.visible = true; f.c._schedule(); assert.equal(f.timers.size, 0);
    }
    {
        const f = fixture();
        for (const version of [0, -1, 100, '4', '../other'])
            await assert.rejects(() => f.c._reload(version), /Unsupported controller revision/);
    }
    {
        const f = fixture(); f.c._armed = false; f.c._schedule(); assert.equal(f.timers.size, 0);
        await f.c._begin(true);
        const deadline = f.timers.get(f.c._deadline); assert(deadline);
        deadline(); assert.equal(f.hidden(), 0); assert.equal(f.grabs(), 0); assert(!f.c._active);
        assert(f.calls.some(([name]) => name === 'End'));
    }
    {
        const f = fixture(); await f.c._begin(true);
        const escape = f.signals.get(f.c._escapeSignal);
        escape(null, 55);
        assert.equal(f.grabs(), 0); assert.equal(f.hidden(), 0); assert.equal(f.signals.size, 0);
    }
    {
        const f = fixture(); await f.c._begin(true);
        const [x, y] = f.pointer();
        for (let i = 0; i < 20; i++) {
            f.c._event({type: () => 2, get_coords: () => [x + .4, y + .8]});
            f.c._flush();
        }
        const reports = f.calls.filter(([name]) => name === 'Input').map(([, value]) => value);
        const total = reports.reduce((sum, value) => [sum[0] + value[0], sum[1] + value[1]], [0, 0]);
        f.c._leave();
        assert(Math.abs(total[0] - 8) <= .51 && Math.abs(total[1] - 16) <= .51,
            `fractional diagonal motion must be preserved: got ${total}, expected 8,16`);
    }
    {
        const f = fixture();
        f.c._rect = {x: 1800, width: 721, y: 1428, height: 12};
        f.setPointer([1980, 1439, 0]);
        await f.c._begin();
        assert.equal(f.calls.find(([name]) => name === 'BeginAt')[1][1], .25);
        f.c._stopped({deepUnpack: () => ['android-top-edge', .75]});
        assert.deepEqual(f.pointer().slice(0, 2), [2340, 1416]);
        await f.c._begin(true);
        f.c._stopped({deepUnpack: () => ['android-top-edge', .1]});
        assert.deepEqual(f.pointer().slice(0, 2), [2340, 1416]);
    }
    {
        const f = fixture(); let ready;
        f.c._call = method => { assert.equal(method, 'Prepare'); return new Promise(resolve => ready = resolve); };
        const pending = f.c._prepare();
        assert.equal(f.grabs(), 0);
        f.c._cancelDwell();
        ready(); await pending;
        assert.equal(f.grabs(), 0); assert(!f.c._active);
    }
    console.log('PASS: GNOME 50 initialization and cleanup, dock-relative edge, mouse routing, Escape, cancelled startup, failure cleanup and drag/overview guards');
})().catch(error => { console.error(error); process.exitCode = 1; });
