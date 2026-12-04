import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {ExtensionState} from 'resource:///org/gnome/shell/misc/extensionUtils.js';
import {AndroidMouse} from './control-v18.js';
import {apply as initialApply} from './apply.js';

export async function apply() {
    const uuid = 'android-mouse@workstation-setup';
    const manager = Main.extensionManager;
    let extension = manager.lookup(uuid);
    if (!extension) return initialApply();
    const state = extension.stateObj;
    if (!state) throw new Error('Android Mouse extension did not initialize');
    if (extension.state === ExtensionState.ACTIVE && state._controller instanceof AndroidMouse)
        return 'Android Mouse v18 загружено';
    if (state._controller) state._controller._return = null;
    state.disable();
    for (const actor of Main.uiGroup.get_children())
        if (actor.name === 'android-mouse-edge') actor.destroy();
    state.enable = function () { this._controller = new AndroidMouse(); };
    state.disable = function () { this._controller?.destroy(); this._controller = null; };
    extension.error = '';
    manager._extensionOrder = manager._extensionOrder.filter(value => value !== uuid);
    manager._changeExtensionState(extension, ExtensionState.INACTIVE);
    return initialApply();
}
