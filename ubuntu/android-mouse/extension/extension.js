import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import {AndroidMouse} from './control-v17.js';

export default class AndroidMouseExtension extends Extension {
    enable() { this._controller = new AndroidMouse(); }
    disable() { this._controller?.destroy(); this._controller = null; }
}
