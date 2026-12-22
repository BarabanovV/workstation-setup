const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const before = process.argv[2];
const slideSource = fs.readFileSync(path.join(before, 'slide.js'), 'utf8');
const extensionSource = fs.readFileSync(path.join(before, 'extension.js'), 'utf8');

function method(source, name, endMarker, globals = {}) {
    const start = source.indexOf(`    ${name}(`);
    const end = source.indexOf(endMarker, start);
    assert(start >= 0 && end > start);
    return vm.runInNewContext(`(function ${source.slice(start, end).trim()})`, globals);
}
const originalAnimate = method(slideSource, 'animateSwitch', '\n    destroy()', {
    WINDOW_ANIMATION_TIME: 250, Clutter: {AnimationMode: {EASE_OUT_CUBIC: 1}},
});
const originalFinish = method(slideSource, '_finish', '\n    /**\n     * Drop a slide in flight');
const originalRequest = method(extensionSource, '_requestSwitch', '\n    /**\n     * Apply the switch');

function setup(fixed) {
    const callbacks = [];
    const commits = [];
    const state = {activeIndex: 0, size: 4, allWindows: []};
    const extension = {_registry: {states: [state]}, _trackWindow() {}, _disconnectWindow() {},
        _commitSwitch(s, index, info = {}) {
            if (s.activeIndex === index)
                return;
            s.activeIndex = index;
            commits.push({index, fallback: info.slid === false});
        }, _requestSwitch: originalRequest};
    const slide = {_settings: {get_boolean: () => true}, _session: null,
        _onProgress(_state, index) { this.previewIndex = index; },
        _onCommit(s, index) { extension._commitSwitch(s, index); },
        _settle() {}, _teardown(session) { session.destroyed = true; },
        _finish: originalFinish, animateSwitch: originalAnimate,
        cancel() { this._session = null; },
        _prepare(s, pages, gesture) {
            const session = {state: s, gesture, slide: {
                progressFor: index => pages.indexOf(index),
                ease_property(_property, _end, options) { callbacks.push({session, options}); },
                remove_all_transitions() { session.cancelled = true; },
            }};
            this._session = session;
            return session;
        },
    };
    extension._slide = slide;
    let context;
    if (fixed) {
        context = vm.createContext({console: {log() {}},
            Clutter: {AnimationMode: {EASE_OUT_CUBIC: 1}},
            Meta: {WindowType: {NORMAL: 0, DESKTOP: 1, DOCK: 2, DIALOG: 3}},
            Main: {}, WINDOW_ANIMATION_TIME: 250,
            isHiddenByUs: window => !!window.hidden,
            show: window => { window.hidden = false; }, forget: window => { window.hidden = false; },
        });
        const source = fs.readFileSync(path.join(before, 'workspace-slide-navigation.js'), 'utf8')
            .replace(/^import .*;\n/gm, '').replace(/^export /gm, '');
        vm.runInContext(source + '\nglobalThis.install = installSlideNavigation;', context);
        context.install(extension);
    }
    function press(delta) {
        extension._requestSwitch(state, (state.activeIndex + delta + state.size) % state.size, delta > 0);
    }
    function finishAllIncludingCancelled() {

        for (const {options} of callbacks)
            options.onComplete();
    }
    return {state, slide, extension, press, callbacks, commits, context, finishAllIncludingCancelled};
}

const old = setup(false);
old.press(1); old.press(1); old.press(1);
old.finishAllIncludingCancelled();
assert.equal(old.state.activeIndex, 1);
assert(old.commits.some(c => c.fallback));
console.log('REPRODUCED: three rapid right presses end on workspace 2 instead of 4 in the original handler');

for (const deltas of [[1], [1, 1, 1], [1, 1, 1, 1], [-1, -1, -1], [1, -1],
    [1, 1, -1, -1], [1, -1, -1, 1, 1]]) {
    const t = setup(true);
    let expected = 0;
    for (const delta of deltas) {
        t.press(delta);
        expected = (expected + delta + 4) % 4;
        assert.equal(t.slide._session?.targetIndex ?? t.state.activeIndex, expected,
            'logical target must count every press immediately');
        assert.equal(t.slide.previewIndex, expected, 'panel feedback must follow the pending target');
    }
    t.finishAllIncludingCancelled();
    assert.equal(t.state.activeIndex, expected, JSON.stringify(deltas));
    assert(!t.commits.some(c => c.fallback), 'rapid presses never run competing minimize animations');
    assert.equal(t.slide._session, null);
    assert(t.callbacks.every(c => c.session.destroyed));
}
console.log('PASS: rapid forward/backward presses, wrapping and direction reversal survive stale completions');

{
    const t = setup(true);
    t.press(1);
    t.extension._requestSwitch(t.state, 3);
    t.finishAllIncludingCancelled();
    assert.equal(t.state.activeIndex, 3);
    const gesture = {state: t.state, gesture: true};
    t.slide._session = gesture;
    t.press(1);
    assert.equal(t.slide._session, gesture, 'keyboard cannot alter a gesture-owned cover');
    assert.equal(t.state.activeIndex, 3);
}
console.log('PASS: absolute target supersedes running keyboard slide; active gesture is not overwritten');

{
    const t = setup(true);
    const surfaces = [1, 2].map(type => ({hidden: true,
        get_window_type: () => type, is_override_redirect: () => false}));
    const normal = {get_window_type: () => 0, is_override_redirect: () => false};
    const dialog = {get_window_type: () => 3, is_override_redirect: () => false};
    const untracked = [];
    t.state.allWindows = [...surfaces, normal, dialog];
    t.state.untrack = window => {
        untracked.push(window);
        t.state.allWindows = t.state.allWindows.filter(w => w !== window);
    };
    t.press(1);
    assert.deepEqual(untracked, surfaces);
    assert.deepEqual(t.state.allWindows, [normal, dialog]);
    assert(surfaces.every(w => !w.hidden));
}
console.log('PASS: desktop/dock surfaces are removed from virtual groups; normal windows and dialogs stay managed');
