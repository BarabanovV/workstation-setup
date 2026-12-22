// SPDX-License-Identifier: GPL-2.0-or-later

import Clutter from 'gi://Clutter';
import Meta from 'gi://Meta';
import {WINDOW_ANIMATION_TIME} from 'resource:///org/gnome/shell/ui/workspaceAnimation.js';
import {isHiddenByUs, show, forget} from './visibility.js';

const FILTER = Symbol.for('local.workspace-slide.window-filter-v1');
const PATCH = Symbol.for('local.workspace-slide.navigation-v1');

function shellSurface(window) {
    const type = window.get_window_type();
    return type === Meta.WindowType.DESKTOP || type === Meta.WindowType.DOCK ||
        window.is_override_redirect();
}

function pruneShellSurfaces(extension) {
    let removed = 0;
    for (const state of extension._registry?.states ?? []) {
        for (const window of state.allWindows) {
            if (!shellSurface(window))
                continue;
            state.untrack(window);
            extension._disconnectWindow(window);
            if (isHiddenByUs(window))
                show(window, {animate: false});
            forget(window);
            removed++;
        }
    }
    if (removed)
        console.log(`workspace-slide: excluded ${removed} desktop/dock surface(s)`);
}

export function installWindowFilter(extension) {
    if (!extension[FILTER]) {
        const original = extension._trackWindow;
        extension._trackWindow = function (window, ...args) {
            if (!shellSurface(window))
                return original.call(this, window, ...args);
        };
        extension[FILTER] = true;
    }
    pruneShellSurfaces(extension);
}

function animateSwitch(state, index, forward) {
    if (!this._settings?.get_boolean('switch-animation'))
        return false;
    if (this._session)
        return true;
    const pages = forward === undefined
        ? [state.activeIndex, index].sort((a, b) => a - b)
        : forward ? [state.activeIndex, index] : [index, state.activeIndex];
    const session = this._prepare(state, pages, false);
    if (!session)
        return false;
    session.targetIndex = index;
    this._onProgress(state, index);
    session.slide.ease_property('progress', session.slide.progressFor(index), {
        duration: WINDOW_ANIMATION_TIME,
        mode: Clutter.AnimationMode.EASE_OUT_CUBIC,
        onComplete: () => {
            if (this._session === session && !session.gesture)
                this._finish(index);
        },
    });
    return true;
}

function requestSwitch(state, index, forward) {
    pruneShellSurfaces(this);
    const pending = this._slide?._session;
    if (pending) {
        if (pending.gesture)
            return;

        if (pending.state === state && typeof forward === 'boolean')
            index = (pending.targetIndex + (forward ? 1 : -1) + state.size) % state.size;
        pending.slide.remove_all_transitions();
        this._slide._finish(pending.targetIndex);
        console.log('workspace-slide: rapid input completed previous target before next switch');
    }
    if (index < 0 || index >= state.size || index === state.activeIndex)
        return;
    if (this._slide?.animateSwitch(state, index, forward))
        return;
    this._commitSwitch(state, index, {slid: false});
}

export function installSlideNavigation(extension) {
    installWindowFilter(extension);
    const slide = extension._slide;
    if (!slide || slide[PATCH])
        return;
    slide.cancel();
    slide.animateSwitch = animateSwitch;
    slide[PATCH] = true;
    extension._requestSwitch = requestSwitch;
    console.log('workspace-slide: keyboard target serialization enabled');
}
