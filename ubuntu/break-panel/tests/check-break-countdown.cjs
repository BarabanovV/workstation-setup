const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const extension = path.join(__dirname, '..', 'extension');
const readModule = file => fs.readFileSync(path.join(extension, file), 'utf8').replace(/^import .*;\r?\n/gm, '');
const source = readModule('position-secondary.js').replace('export function positionTimer', 'function positionTimer')
    + '\n' + readModule('implementation-scheduled-v4.js')
    .replace('export function formatTime', 'function formatTime')
    .replace('export default class BreakPanel', 'class BreakPanel');

function harness() {
    const clock = {mono: 0, wallOffset: 0};
    const now = () => 1700000000 + clock.mono + clock.wallOffset;
    const timers = new Map();
    let nextTimer = 1;
    const sounds = [];
    let panel;
    class Signals {
        constructor() { this.signals = new Map(); this.nextSignal = 1; }
        connect(name, callback) { const id = this.nextSignal++; this.signals.set(id, {name, callback}); return id; }
        disconnect(id) { this.signals.delete(id); }
        emit(name) { for (const entry of [...this.signals.values()]) if (entry.name === name) entry.callback(); }
    }
    class Settings extends Signals {
        constructor() { super(); this.values = {'pause-until': 0, 'restore-breaks': [], 'selected-breaks': ['eyesight', 'movement']}; }
        get_double(key) { return this.values[key]; }
        set_double(key, value) { this.values[key] = value; }
        get_strv(key) { return this.values[key]; }
        set_strv(key, value) { this.values[key] = value; this.emit(`changed::${key}`); }
    }
    const settings = new Settings();
    const breaks = new Settings();
    const dispatcher = {_previousBreakType: 'movement', calls: 0,
        _maybePlayCompleteSound() { this.calls++; }};
    const originalSound = dispatcher._maybePlayCompleteSound;
    const manager = Object.assign(new Signals(), {
        state: 1, currentBreakType: 'movement', currentBreakStartTime: now() + 10,
        due: now() + 10, type: 'movement', skips: 0, delays: 0, soundEnabled: true,
        getCurrentTime: now,
        getNextBreakDue() { return [this.type, this.due]; },
        getDurationForBreakType(type) { return breaks.get_strv('selected-breaks').includes(type) ? (type === 'movement' ? 180 : 20) : 0; },
        breakTypeShouldPlaySound() { return this.soundEnabled; },
        skipBreak() {
            this.skips++;
            if (this.state === 3) dispatcher._maybePlayCompleteSound();
            this.due = now() + 1800;
            this.state = 1;
            this.emit('notify::state');
        },
        delayBreak() { this.delays++; this.due += 180; this.emit('notify::state'); },
    });
    const originalSkip = manager.skipBreak;
    class Actor extends Signals {
        constructor(props = {}) { super(); Object.assign(this, {width: 356, height: 182, visible: true}, props); }
        add_child() {}
        set_position(x, y) { this.position = [x, y]; }
        show() { this.visible = true; }
        hide() { this.visible = false; }
        destroy() { this.destroyed = true; }
    }
    class Button extends Actor {
        constructor() { super(); this.menu = {addAction: () => ({visible: true})}; }
    }
    class Extension {
        constructor() { this.uuid = 'break-panel@local'; }
        getSettings() { return settings; }
    }
    class InjectionManager {
        constructor() { this.restore = []; }
        overrideMethod(object, name, wrapper) {
            const original = object[name];
            this.restore.push(() => { object[name] = original; });
            object[name] = wrapper(original);
        }
        clear() { for (const restore of this.restore.reverse()) restore(); this.restore = []; }
    }
    const addTimer = (_priority, delay, callback) => { const id = nextTimer++; timers.set(id, {delay, callback}); return id; };
    const GLib = {PRIORITY_DEFAULT: 0, SOURCE_CONTINUE: true, SOURCE_REMOVE: false,
        get_real_time: () => now() * 1000000, get_monotonic_time: () => clock.mono * 1000000,
        timeout_add: addTimer, Source: {remove: id => timers.delete(id)}};
    const Gio = {Settings: class { constructor() { return breaks; } }};
    Gio.Settings.sync = () => {};
    const primaryMonitor = {index: 1, x: 0, y: 0, width: 1280, height: 720};
    const secondary = {index: 0, x: -1024, y: 100, width: 1024, height: 768};
    const layoutManager = Object.assign(new Signals(), {
        primaryMonitor, primaryIndex: primaryMonitor.index, monitors: [primaryMonitor, secondary],
        addChrome() {}, removeChrome() {},
    });
    const Main = {breakManager: manager, breakManagerDispatcher: dispatcher, notify() {},
        panel: {addToStatusArea() {}}, layoutManager};
    const global = {settings: {get_strv: name => name === 'enabled-extensions' ? ['break-panel@local'] : [], get_boolean: () => false},
        display: {get_sound_player: () => ({play_from_theme: () => sounds.push({at: clock.mono, visible: panel._box.visible, text: panel._time.text})})}};
    const Clutter = {ActorAlign: {CENTER: 1}, Orientation: {VERTICAL: 1}};
    const Type = new Function('Clutter', 'Gio', 'GLib', 'St', 'Main', 'PanelMenu', 'Extension',
        'InjectionManager', 'global', 'console', source + '\nreturn BreakPanel;')(
        Clutter, Gio, GLib, {Label: Actor, BoxLayout: Actor}, Main, {Button}, Extension,
        InjectionManager, global, {log() {}, error: (...args) => { throw new Error(args.join(' ')); }});
    panel = new Type();
    panel.enable();
    return {panel, clock, timers, sounds, manager, settings, dispatcher, originalSound, originalSkip, breaks, layoutManager,
        advance(seconds) { clock.mono += seconds; },
        start() { clock.mono = 10; panel._update(); },
        deadline() { const id = panel._movementDeadline; const timer = timers.get(id); timers.delete(id); timer.callback(); }};
}

const checks = [];
function check(name, callback) { callback(); checks.push(name); }

check('Centers on the secondary monitor and follows monitor removal and resizing', () => {
    const h = harness();
    h.start();
    const box = h.panel._box;
    assert.deepEqual(box.position, [-690, 393]);
    h.layoutManager.monitors = [h.layoutManager.primaryMonitor];
    h.layoutManager.emit('monitors-changed');
    assert.deepEqual(box.position, [462, 269]);
    box.width = 400;
    box.emit('notify::width');
    assert.deepEqual(box.position, [440, 269]);
});

check('Restores the original reminders when a pause expires unless the user changed them', () => {
    for (const changeSelection of [false, true]) {
        const h = harness();
        h.panel._pause(15);
        assert.deepEqual(h.breaks.get_strv('selected-breaks'), []);
        if (changeSelection)
            h.breaks.set_strv('selected-breaks', ['eyesight']);
        h.advance(900);
        h.panel._update();
        assert.deepEqual(h.breaks.get_strv('selected-breaks'), changeSelection ? ['eyesight'] : ['eyesight', 'movement']);
        assert.equal(h.settings.get_double('pause-until'), 0);
        assert.deepEqual(h.settings.get_strv('restore-breaks'), []);
    }
});

check('Shows the remaining GNOME eyesight break instead of starting a new timer', () => {
    const h = harness();
    h.manager.currentBreakType = h.manager.type = 'eyesight';
    h.manager.state = 3;
    h.advance(15);
    h.panel._update();
    assert.equal(h.panel._time.text, '00:15');
    assert.equal(h.panel._movement, null);
});

check('Starts at 3:00 while input is active; keeps counting through idle changes', () => {
    const h = harness();
    assert.equal(h.panel._box.visible, false);
    h.start();
    assert.equal(h.panel._time.text, '03:00');
    h.advance(90);
    h.manager.state = 4;
    h.panel._update();
    assert.equal(h.panel._time.text, '01:30');
    h.manager.state = 2;
    h.manager.due += 1800;
    h.clock.wallOffset += 3600;
    h.advance(30);
    h.panel._update();
    assert.equal(h.panel._time.text, '01:00');
});

check('One completion and sound at zero, including duplicate native/deadline events', () => {
    const h = harness(); h.start();
    const lateCallback = h.timers.get(h.panel._movementDeadline).callback;
    h.advance(180); h.manager.state = 3; h.panel._update();
    assert.deepEqual(h.sounds, [{at: 190, visible: true, text: '✓'}]);
    assert.equal(h.manager.skips, 1);
    h.manager.emit('break-finished');
    h.dispatcher._maybePlayCompleteSound();
    lateCallback(); h.panel._update();
    assert.equal(h.sounds.length, 1);
    assert.equal(h.dispatcher.calls, 0);
    h.advance(5.1); h.panel._update();
    assert.equal(h.panel._box.visible, false);
});

check('Exact deadline callback finishes without waiting for the display polling timer', () => {
    const h = harness(); h.start(); h.advance(180); h.deadline();
    assert.equal(h.panel._time.text, '✓');
    assert.equal(h.sounds.length, 1);
});

check('Pause cancels the running countdown without a completion sound', () => {
    const h = harness(); h.start(); h.panel._pause(15);
    assert.equal(h.panel._movement, null);
    assert.equal(h.panel._movementDeadline, 0);
    h.advance(200); h.panel._update();
    assert.equal(h.sounds.length, 0);
    assert.equal(h.panel._box.visible, false);
});

check('Native skip/delay and deselecting movement cancel the countdown', () => {
    for (const method of ['skipBreak', 'delayBreak']) {
        const h = harness(); h.start(); h.manager[method]();
        assert.equal(h.panel._movement, null);
        h.advance(20); h.panel._update();
        assert.equal(h.sounds.length, 0);
    }
    const h = harness(); h.start(); h.breaks.set_strv('selected-breaks', ['eyesight']); h.panel._update();
    assert.equal(h.panel._movement, null);
});

check('Sound preference is respected; eyesight sound path is retained', () => {
    const h = harness(); h.manager.soundEnabled = false; h.start(); h.advance(180); h.deadline();
    assert.equal(h.sounds.length, 0);
    assert.equal(h.panel._time.text, '✓');
    h.dispatcher._previousBreakType = 'eyesight'; h.dispatcher._maybePlayCompleteSound();
    assert.equal(h.dispatcher.calls, 1);
});

check('Ten-second test uses one completion sound and leaves the reminder schedule alone', () => {
    const h = harness(); const due = h.manager.due; h.manager.due += 1000;
    h.panel.startTest(); assert.equal(h.panel._time.text, '00:10');
    h.advance(10); h.panel._update();
    assert.equal(h.sounds.length, 1);
    assert.equal(h.manager.skips, 0);
    assert.equal(h.manager.due, due + 1000);
    const active = harness(); active.start(); active.panel.startTest();
    assert.equal(active.panel._testUntil, 0);
    assert.equal(active.panel._time.text, '03:00');
    const imminent = harness(); imminent.panel.startTest(); imminent.start();
    assert.equal(imminent.panel._testUntil, 0);
    assert.equal(imminent.panel._time.text, '03:00');
});

check('Disabling removes timers, signal handlers and method overrides', () => {
    const h = harness(); h.start(); h.panel.disable();
    assert.equal(h.timers.size, 0);
    assert.equal(h.manager.signals.size, 0);
    assert.equal(h.dispatcher._maybePlayCompleteSound, h.originalSound);
    assert.equal(h.manager.skipBreak, h.originalSkip);
});

console.log(JSON.stringify({passed: checks.length, checks}, null, 2));
