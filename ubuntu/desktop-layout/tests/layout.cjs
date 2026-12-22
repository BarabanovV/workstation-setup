const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const read = file => fs.readFileSync(path.join(__dirname, '..', file), 'utf8');
const config = JSON.parse(read('layout.example.json'));
let active = true;
let focus = 0;
let disabled = 0;
let lookup;
const state = {size: 4, activeIndex: 0};
const islands = {
    _registry: {forMonitorIndex: n => n === 1 ? state : null},
    _dropWindow() {},
    _requestSwitch(s, index) {
        this._slide = {_session: {state: s, slide: {
            connect(event, done) { assert.equal(event, 'destroy'); lookup = done; return 42; },
            disconnect(n) {assert.equal(n, 42); disabled++;},
        }}};
    },
};
const layout = {primaryIndex: 0, monitors: [{index: 0}, {index: 1}]};
const Main = {layoutManager: layout, sessionMode: {}, extensionManager: {
    lookup: () => ({stateObj: active ? islands : null}),
}};
const context = {
    Extension: class {}, Main,
    global: {backend: {get_monitor_manager: () => ({})}, get_window_actors: () => []},
    Shell: {AppSystem: {get_default: () => ({lookup_app: () => ({activate: () => focus++})})}},
};
const source = name => read('extension/' + name + '.js')
    .replace(/^import .*;\n/gm, '').replace(/export (default )?/g, '');
vm.runInNewContext(source('layout') + '\n' + source('extension') +
    '\nthis.controller = new DesktopLayout();', context);
const {controller, selectMonitor, validate, frameFor, identify} = context;
controller.config = validate(config);
assert.throws(() => validate({...config, connector: ''}));
assert.throws(() => validate({...config, apps: {a: config.apps.slack, b: config.apps.slack}}));
assert.throws(() => validate({...config, apps: {a: {...config.apps.spotify, workspace: 0}}}));
const area = {x: -1201, y: -700, width: 1201, height: 680};
const left = frameFor(area, 'left'), right = frameFor(area, 'right');
assert.equal(left.x + left.width, right.x);
assert.equal(right.x + right.width, 0);
assert.equal(right.y, -700);
assert.equal(identify(config.apps, '', ['TelegramDesktop']), 'telegram');
assert.equal(identify(config.apps, 'google-chrome.desktop', ['Chrome']), null);
assert.equal(identify(config.apps, 'spotify.desktop', []), 'spotify');
assert.equal(identify(config.apps, null, ['slack-helper']), null);
assert.equal(selectMonitor(layout, null).index, 1);
assert.equal(selectMonitor(layout, 'port', {get_monitor_for_connector: () => 0}), null);
layout.monitors.push({index: 2});
assert.equal(selectMonitor(layout, null), null);
assert.equal(selectMonitor(layout, 'port', {get_monitor_for_connector: () => 2}).index, 2);
layout.monitors.pop();
assert.equal(controller._activate('constructor'), false);
assert.equal(controller._activate('spotify'), true);
assert.equal(focus, 0);
controller._activate('youtube');
assert.equal(disabled, 1);
state.activeIndex = 2;
lookup();
assert.equal(focus, 1);
controller._activate('telegram');
lookup();
assert.equal(focus, 1);
islands._slide._session.gesture = true;
assert.equal(controller._activate('slack'), false);
islands._slide = null;
Main.sessionMode.isLocked = true;
assert.equal(controller._activate('spotify'), false);
Main.sessionMode.isLocked = false;
state.size = 1;
assert.equal(controller._activate('spotify'), false);
active = false;
assert.equal(controller._activate('telegram'), false);
layout.monitors.pop();
assert.equal(selectMonitor(layout, null), null);
console.log('PASS desktop layout, monitor choice, launch guards and slide completion');
