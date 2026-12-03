import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {ExtensionType, ExtensionState} from 'resource:///org/gnome/shell/misc/extensionUtils.js';

export async function apply() {
    const uuid = 'android-mouse@workstation-setup';
    const manager = Main.extensionManager;
    if (!manager.lookup(uuid)) {
        const directory = Gio.File.new_for_path(`${GLib.get_user_data_dir()}/gnome-shell/extensions/${uuid}`);
        await manager.loadExtension(manager.createExtensionObject(uuid, directory, ExtensionType.PER_USER));
    }
    manager.enableExtension(uuid);
    await manager._callExtensionEnable(uuid);
    for (let attempt = 0; attempt < 40; attempt++) {
        const extension = manager.lookup(uuid);
        if (extension.state === ExtensionState.ACTIVE)
            return 'Диагностика Android Mouse активна; автоматический вход выключен';
        if (extension.state === ExtensionState.ERROR) throw new Error(extension.error || 'Android Mouse failed to enable');
        await new Promise(resolve => GLib.timeout_add(GLib.PRIORITY_DEFAULT, 50, () => { resolve(); return GLib.SOURCE_REMOVE; }));
    }
    throw new Error('Android Mouse did not become active');
}
