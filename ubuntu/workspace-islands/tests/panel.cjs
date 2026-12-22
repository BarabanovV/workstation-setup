const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {EventEmitter} = require('node:events');

const dir = process.argv[2];
const source = name => fs.readFileSync(path.join(dir, name + '.js'), 'utf8');

class Signals extends EventEmitter {
    connect(name, fn) { this.on(name, fn); return [name, fn]; }
    disconnect([name, fn]) { this.off(name, fn); }
}

class Widget extends Signals {
    constructor(props) { super(); Object.assign(this, props); }
    children = [];
    visible = true;
    get_parent() { return this.parent; }
    get_children() { return this.children; }
    insert_child_at_index(child, index) {
        this.children.splice(index, 0, child);
        child.parent = this;
    }
    add_child(child) { this.insert_child_at_index(child, this.children.length); }
    show() { this.visible = true; }
    hide() { this.visible = false; }
    destroy() {
        this.emit('destroy');
        this.parent.children.splice(this.parent.children.indexOf(this), 1);
        this.parent = null;
    }
}
class Dots extends Widget {
    set(upper, value) { this.adjustment = {upper, value}; }
}

const activities = new Widget();
const native = new Widget();
activities.add_child(native);
const display = Object.assign(new Signals(), {get_current_monitor: () => 0});
const adjustment = Object.assign(new Signals(), {upper: 5, value: 0});
const layout = Object.assign(new Signals(), {primaryIndex: 1, monitors: [{index: 0}, {index: 1}]});
const manager = {
    get_monitors: () => layout.monitors.map(({index}) => ({
        is_active: () => true,
        get_connector: () => String(index),
        get_vendor: () => index === layout.primaryIndex ? 'AOC' : 'ACR',
    })),
    get_monitor_for_connector: Number,
};
const extension = {};
const context = vm.createContext({
    console, Dots, St: {Widget, Label: Widget, BoxLayout: Widget},
    Clutter: {ActorAlign: {CENTER: 2}},
    Main: {layoutManager: layout, sessionMode: new Signals(), panel: {statusArea: {activities}},
        createWorkspacesAdjustment: () => adjustment, extensionManager: {lookup: () => ({stateObj: extension})}},
    global: {display, backend: {get_monitor_manager: () => manager}},
});
function load(code) {
    vm.runInContext(code.replace(/^import .*;$/gm, '').replace(/^export /gm, ''), context);
}
load(source('monitorState'));
const indicatorSource = source('indicator');
load(indicatorSource.slice(indicatorSource.indexOf('export class Indicator')));
load(source('workspace-panel-v1'));
const registry = extension._registry = vm.runInContext('new Registry(4, false)', context);
registry.syncMonitors();
const secondary = registry.forMonitorIndex(0);
secondary.switchTo(3);
extension.enable = () => {
    extension._indicator = vm.runInContext(
        'new Indicator({getFocusedState: () => registry.forFocusedMonitor()})',
        Object.assign(context, {registry}));
};
extension.enable();
const original = extension._indicator._dots;
function focus(index) {
    display.focus_window = index === null ? null : {get_monitor: () => index};
    display.emit('notify::focus-window');
}
function values() {
    return activities.children[0].children.map(child => child.adjustment
        ? [child.adjustment.upper, child.adjustment.value] : child.text ?? '|');
}

focus(0);
assert.deepEqual(original.adjustment, {upper: 4, value: 3});
focus(1);
assert.deepEqual(original.adjustment, {upper: 5, value: 0});
assert.equal(secondary.activeIndex, 3);
console.log('Reproduced the focus-only 4/4 -> 1/5 change with the original Indicator');

const expected = ['AOC', [5, 0], '|', 'Acer', [4, 3]];
assert.equal(context.apply(), 'AOC 1/5 | Acer 4/4');
const row = activities.children[0];
context.apply();
for (const index of [0, null, 1]) {
    focus(index);
    assert.deepEqual(values(), expected);
    assert.equal(activities.children[0], row);
}
assert.equal(layout.listenerCount('monitors-changed'), 1);
extension._indicator.setPreview(secondary, 1.5);
adjustment.upper = 6;
adjustment.emit('notify::upper');
adjustment.value = 2.25;
adjustment.emit('notify::value');
focus(1);
assert.deepEqual(values(), ['AOC', [6, 2.25], '|', 'Acer', [4, 1.5]]);
extension._indicator.setPreview(secondary, 2);
assert.deepEqual(values()[4], [4, 2]);
secondary.switchTo(2);
extension._indicator.setPreview(secondary, null);
assert.deepEqual(values()[4], [4, 2]);

layout.monitors = [{index: 0}];
layout.primaryIndex = 0;
layout.emit('monitors-changed');
assert.equal(activities.children[0], original);
assert(original.visible);
layout.monitors.push({index: 1});
registry.syncMonitors();
layout.emit('monitors-changed');
assert.deepEqual(values(), ['AOC', [6, 2.25], '|', 'Acer', [4, 0]]);
context.undo();
assert.equal(layout.listenerCount('monitors-changed'), 0);
assert.equal(activities.children[0], original);
context.apply();
extension._indicator.destroy();
assert.equal(activities.children.length, 1);
assert(native.visible);
extension.enable();
assert.deepEqual(values(), ['AOC', [6, 2.25], '|', 'Acer', [4, 0]]);
extension._indicator.destroy();
assert.equal(layout.listenerCount('monitors-changed'), 0);
assert.equal(display.listenerCount('notify::focus-window'), 0);
assert.equal(activities.children[0], native);
console.log('PASS: independent groups, focus, previews, dynamic count, unplug, reorder, undo, re-enable and cleanup');
