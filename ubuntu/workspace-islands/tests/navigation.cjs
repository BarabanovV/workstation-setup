const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const path = require('node:path');
const dir = process.argv[2];
const preview = fs.readFileSync(path.join(dir, 'workspace-previews-v7.js'), 'utf8');
const wrap = fs.readFileSync(path.join(dir, 'workspace-navigation.js'), 'utf8');
const primarySource = preview.slice(preview.indexOf('export function primaryCount'),
    preview.indexOf('\nconst Thumbnail')).replace('export ', '');
const wrapSource = wrap.slice(wrap.indexOf('export function targetIndex'),
    wrap.indexOf('\nexport function installNativeWorkspaceKeys')).replace('export ', '');
const target = vm.runInNewContext(`(${wrapSource.trim()})`);
const cases = [
    {total: 3, active: 0, prev: 2, next: 1},
    {total: 3, active: 1, prev: 0, next: 2},
    {total: 3, active: 2, prev: 1, next: 0},
    {total: 4, active: 2, prev: 1, next: 3},
    {total: 4, active: 3, prev: 2, next: 0},
    {total: 1, active: 0, prev: 0, next: 0},
    {total: 2, active: 0, prev: 1, next: 1},
    {total: 2, active: 1, prev: 0, next: 0},
    {total: 4, active: 0, prev: 3, next: 1},
    {total: 12, active: 11, prev: 10, next: 0},
];
for (const c of cases) {
    const manager = {n_workspaces: c.total};
    const count = vm.runInNewContext(`(${primarySource.trim()})`, {
        global: {workspace_manager: manager},
    })();
    assert.equal(count, c.total, 'OSD must include every native workspace, including the spare');
    for (const delta of [-1, 1]) {
        const next = target(c.active, c.total, delta);
        assert.equal(next, delta === -1 ? c.prev : c.next, JSON.stringify(c));
        assert(next >= 0 && next < count, 'Wrap target must have a displayed thumbnail');
    }
}
console.log(`PASS: ${cases.length} spare-workspace accessibility and wrap/count agreement cases`);
const indicesSource = preview.slice(preview.indexOf('export function previewIndices'),
    preview.indexOf('\nfunction render')).replace('export ', '');
const indicesFor = vm.runInNewContext(`(${indicesSource.trim()})`);
for (let count = 1; count <= 40; count++) {
    for (let active = 0; active < count; active++) {
        const indices = Array.from(indicesFor(count, active));
        assert(indices.includes(active), 'Current workspace must remain visible');
        assert.equal(indices.at(-1), count - 1, 'Last spare must always be the last thumbnail');
        assert(indices.length <= 7);
        assert.equal(new Set(indices).size, indices.length);
        assert(indices.every((index, position) => index >= 0 && index < count &&
            (position === 0 || index > indices[position - 1])));
    }
}
console.log('PASS: active and last thumbnails remain visible for 1..40 workspaces');

const keys = new Map();
const calls = [];
let pointer = 1;
const state = {size: 4, activeIndex: 3};
const wm = {
    _showWorkspaceSwitcher(...args) { calls.push(args.at(-1).get_name()); },
    setCustomKeybindingHandler(name, modes, handler) {
        assert.equal(modes, 3);
        keys.set(name, handler);
    },
};
const context = vm.createContext({
    Main: {wm, layoutManager: {primaryIndex: 1}},
    Shell: {ActionMode: {NORMAL: 1, OVERVIEW: 2}},
    global: {
        display: {get_current_monitor: () => pointer},
        workspace_manager: {n_workspaces: 5, get_active_workspace_index: () => 0},
    },
});
vm.runInContext(wrap.replace(/^import .*;$/gm, '').replace(/^export /gm, ''), context);
const restore = context.installNativeWorkspaceKeys({
    _registry: {forMonitorIndex: index => index === 0 ? state : null},
    _requestSwitch(s, index, forward) {
        assert.equal(s, state);
        calls.push([index, forward]);
    },
});
const left = 'switch-to-workspace-left';
const right = 'switch-to-workspace-right';
keys.get(left)();
keys.get(right)();
pointer = 0;
keys.get(left)();
keys.get(right)();
pointer = -1;
keys.get(right)();
assert.deepEqual(calls, ['switch-to-workspace-5', 'switch-to-workspace-2', [2, false], [0, true]]);
restore();
for (const name of [left, right])
    keys.get(name)({get_name: () => name});
assert.deepEqual(calls.slice(-2), [left, right]);
console.log('PASS: pointer routing, secondary wrap, unknown monitor and native handler restoration');
