const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');

class Signals {
    _handlers = new Map();
    _next = 1;
    connect(signal, callback) {
        const id = this._next++;
        this._handlers.set(id, {signal, callback});
        return id;
    }
    disconnect(id) { assert(this._handlers.delete(id)); }
    emit(signal) {
        for (const handler of [...this._handlers.values()]) {
            if (handler.signal === signal)
                handler.callback(this);
        }
    }
}

function setup({initialModifiers = 12} = {}) {
    let modifiers = initialModifiers;
    let pointerX = 1280;
    let pointerY = 720;
    let sourceId = 1;
    let originalDisplayCalls = 0;
    let easeCalls = 0;
    let blockedWorkspaces = 0;
    const timers = new Map();
    const logs = [];
    class Actor extends Signals {
        constructor(...args) { super(); this._init(...args); }
        _init(props = {}) {
            this.visible = props.visible ?? true;
            this.children = [];
            this.destroyed = false;
            Object.assign(this, props);
        }
        add_child(actor) { this.children.push(actor); }
        add_constraint() {}
        add_style_class_name() {}
        show() { assert(!this.destroyed); this.visible = true; this.shows = (this.shows ?? 0) + 1; }
        hide() { this.visible = false; }
        remove_all_transitions() {}
        ease() { easeCalls++; }
        destroy() {
            assert(!this.destroyed, 'never destroy a popup twice');
            this.destroyed = true;
            this.hide();
            this.emit('destroy');
            for (const child of this.children)
                child.destroy();
        }
    }
    class MonitorPopup extends Actor {
        _init() { super._init(); this._list = new Actor(); this.add_child(this._list); }
        redisplay() {}
    }
    class NativePopup extends Actor {
        _init() {
            super._init({visible: false});
            this._timeoutId = 0;
            this.add_child(new MonitorPopup());
        }
        _redisplayAllPopups() {
            for (const child of this.children)
                child.redisplay(this._activeWorkspaceIndex);
        }
        display() { originalDisplayCalls++; this.ease(); }
        _onTimeout() { this.ease(); this.destroy(); }
    }
    class InjectionManager {
        originals = [];
        overrideMethod(object, name, factory) {
            const original = object[name];
            this.originals.push({object, name, original});
            object[name] = factory(original);
        }
        clear() {
            for (const {object, name, original} of this.originals.reverse())
                object[name] = original;
            this.originals = [];
        }
    }
    const layout = Object.assign(new Signals(), {
        monitors: [{index: 0, x: 1920, y: 120, width: 1280, height: 720},
            {index: 1, x: 0, y: 0, width: 1920, height: 1080}],
    });
    layout.primaryMonitor = layout.monitors[1];
    layout.primaryIndex = 1;
    const main = {
        layoutManager: layout, sessionMode: Object.assign(new Signals(), {isLocked: false}),
        overview: {visible: false}, wm: {_workspaceSwitcherPopup: null},
        uiGroup: {add_child() {}},
    };
    const secondaryState = {connector: 'external', activeIndex: 0, size: 4, windowsOn: () => []};
    const extension = {_registry: {forMonitorIndex: index => index === 0 ? secondaryState : null},
        _popup: {_destroyPopups() {}, show() {}},
        _settings: {get_boolean: () => true}};
    const theme = {load_stylesheet() {}, unload_stylesheet() {}};
    const context = vm.createContext({
        console: {log: message => logs.push(message)},
        Clutter: {Actor, BinLayout: class {}, ModifierType: {CONTROL_MASK: 4, MOD1_MASK: 8},
            ActorAlign: {FILL: 0, CENTER: 2, END: 3}},
        GObject: {registerClass: klass => klass},
        Gio: {File: {new_for_uri: uri => ({uri})}},
        GLib: {PRIORITY_DEFAULT: 0, SOURCE_CONTINUE: true, SOURCE_REMOVE: false,
            timeout_add(_priority, ms, callback) {
                const id = sourceId++;
                timers.set(id, {ms, callback});
                return id;
            },
            Source: {remove(id) { assert(timers.delete(id), 'remove only a live source'); }},
        },
        Meta: {prefs_get_workspaces_only_on_primary: () => true,
            prefs_get_dynamic_workspaces: () => true},
        Shell: {}, St: {Widget: Actor, BoxLayout: Actor,
            ThemeContext: {get_for_stage: () => ({get_theme: () => theme})}},
        Layout: {MonitorConstraint: class {}}, Background: {}, Main: main, InjectionManager,
        NativePopup: {MonitorWorkspaceSwitcherPopup: MonitorPopup, WorkspaceSwitcherPopup: NativePopup},
        global: {stage: {}, get_pointer: () => [pointerX, pointerY, modifiers],
            backend: {get_monitor_manager: () => ({get_monitor_for_connector: () => 0})},
            workspace_manager: {n_workspaces: 3, activeIndex: 0,
                get_active_workspace_index() { return this.activeIndex; },
                get_workspace_by_index: () => ({list_windows: () => []})}},
    });
    const source = fs.readFileSync(path.join(process.argv[2], `workspace-previews-v7.js`), 'utf8')
        .replace(/^import .*;\n/gm, '').replace(/^export /gm, '')
        .replaceAll('import.meta.url', `'file:///workspace-previews-v7.js'`);
    vm.runInContext(source + `
        globalThis.renders = [];
        render = (_list, monitor, active, count) => renders.push({monitor: monitor.index, active, count});
        verifyPlacement = () => {};
        globalThis.Controller = WorkspacePreviews;
        globalThis.held = ctrlAltHeld;
    `, context);
    const controller = new context.Controller(extension);
    function native() {
        const popup = new NativePopup();
        blockedWorkspaces++;
        main.wm._workspaceSwitcherPopup = popup;
        popup.connect('destroy', () => {
            blockedWorkspaces--;
            main.wm._workspaceSwitcherPopup = null;
        });
        return popup;
    }
    function tick(times = 1) {
        for (let n = 0; n < times; n++) {
            for (const [id, timer] of [...timers]) {
                assert.equal(timer.ms, 32, 'only modifier observer remains');
                if (!timer.callback())
                    timers.delete(id);
            }
        }
    }
    return {context, controller, main, native, tick, timers, extension, logs, secondaryState,
        manager: context.global.workspace_manager, renders: context.renders,
        setModifiers(value) { modifiers = value; },
        setPointer(x, y) { pointerX = x; pointerY = y; },
        get blocked() { return blockedWorkspaces; },
        get oldCalls() { return originalDisplayCalls; }, get easeCalls() { return easeCalls; }};
}

for (const released of [0, 4, 8]) {
    const t = setup({initialModifiers: 0});
    assert.equal(t.controller._popups.size, 0);
    t.setModifiers(12);
    t.tick();
    const popup = t.controller._popups.get(1);
    assert(popup.visible, 'Ctrl+Alt alone opens the primary preview');
    assert.deepEqual({...t.renders.at(-1)}, {monitor: 1, active: 0, count: 3});
    t.tick(200);
    assert.equal(t.renders.length, 1, 'holding does not continually rebuild textures');
    assert(popup.visible && !popup.destroyed);
    assert.equal(t.blocked, 0, 'modifier-only display never blocks workspace updates');
    t.setModifiers(released);
    t.tick();
    assert(popup.destroyed);
    assert.equal(t.controller._popups.size, 0);
    assert.equal(t.timers.size, 1, 'the chord observer stays ready for the next modifier-only press');
    t.tick(100);
    assert.equal(t.controller._popups.size, 0, 'no post-release flash');
    t.setModifiers(12);
    t.tick();
    assert(t.controller._popups.get(1).visible, 'Ctrl+Alt alone can reopen without an arrow');
    t.controller.destroy();
    t.controller.destroy();
    assert.equal(t.timers.size, 0, 'disable is idempotent and removes the observer');
}
console.log('PASS: modifier-only open/reopen, Ctrl/Alt release, long hold, no texture polling or delayed reappearance');

{
    const t = setup({initialModifiers: 12});
    const primary = t.controller._popups.get(1);
    t.manager.activeIndex = 1;
    const native = t.native();
    native.display(1);
    assert(native.destroyed && (native.shows ?? 0) === 0);
    assert.equal(t.blocked, 0);
    assert.deepEqual({...t.renders.at(-1)}, {monitor: 1, active: 1, count: 3});
    t.manager.n_workspaces = 4;
    t.tick();
    assert.equal(t.renders.at(-1).count, 4, 'dynamic count changes while the chord is held');
    t.setPointer(2800, 400);
    t.tick();
    assert(primary.destroyed);
    assert.equal(t.controller._popups.size, 1);
    assert(t.controller._popups.get(0).visible);
    assert.deepEqual({...t.renders.at(-1)}, {monitor: 0, active: 0, count: 4});
    t.secondaryState.activeIndex = 2;
    t.extension._popup.show(t.secondaryState);
    assert.equal(t.renders.at(-1).active, 2);
    t.setModifiers(0);
    t.tick();
    t.extension._popup.show(t.secondaryState);
    const lateNative = t.native();
    lateNative.display(2);
    assert(lateNative.destroyed && (lateNative.shows ?? 0) === 0);
    assert.equal(t.controller._popups.size, 0);
    assert.equal(t.oldCalls, 0);
    assert.equal(t.easeCalls, 0);
    t.controller.destroy();
}
console.log('PASS: pointer selects monitor; native/secondary arrows refresh; dynamic spare updates; late callbacks stay hidden');

for (const blocked of ['lock', 'overview']) {
    const t = setup();
    assert.equal(t.controller._popups.size, 1);
    if (blocked === 'lock') t.main.sessionMode.isLocked = true;
    if (blocked === 'overview') t.main.overview.visible = true;
    t.tick();
    assert.equal(t.controller._popups.size, 0);
    if (blocked === 'lock') t.main.sessionMode.isLocked = false;
    if (blocked === 'overview') t.main.overview.visible = false;
    t.tick();
    assert.equal(t.controller._popups.size, 1, 'held chord becomes visible again after blocked mode');
    t.controller.destroy();
    assert.equal(t.timers.size, 0);
}
console.log('PASS: lock/overview suppress display; disabling removes every popup and timer');

{
    const t = setup();
    t.setPointer(2800, 400);
    t.extension._slide = {_session: {state: t.secondaryState, gesture: false, targetIndex: 2}};
    t.tick();
    assert.equal(t.renders.at(-1).active, 2, 'highlight the intended destination before the slide finishes');
    const rendered = t.renders.length;
    t.extension._slide._session = null;
    t.secondaryState.activeIndex = 2;
    t.extension._popup.show(t.secondaryState);
    assert.equal(t.renders.length, rendered, 'completion does not rebuild an identical preview strip');
    t.controller.destroy();
}
console.log('PASS: Secondary preview follows pending destination immediately without rebuilding again at completion');
