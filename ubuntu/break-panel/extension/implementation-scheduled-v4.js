import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import {Extension, InjectionManager} from 'resource:///org/gnome/shell/extensions/extension.js';
import {positionTimer} from './position-secondary.js';

export function formatTime(seconds) {
    const n = Math.max(0, Math.ceil(seconds));
    return `${Math.floor(n / 60).toString().padStart(2, '0')}:${(n % 60).toString().padStart(2, '0')}`;
}
export default class BreakPanel extends Extension {
    enable() {
        this._settings = this.getSettings();
        this._breaks = new Gio.Settings({schema_id: 'org.gnome.desktop.break-reminders'});
        this._manager = Main.breakManager;
        this._signals = [];
        this._testUntil = 0;
        this._finishUntil = 0;
        this._movement = null;
        this._movementDeadline = 0;
        this._lastMovementDue = 0;
        this._disabling = false;
        this._soundInjection = new InjectionManager();
        this._soundInjection.overrideMethod(Main.breakManagerDispatcher,
            '_maybePlayCompleteSound', original => function () {
                if (this._previousBreakType !== 'movement')
                    original.call(this);
            });
        const panel = this;
        for (const method of ['skipBreak', 'delayBreak']) {
            this._soundInjection.overrideMethod(this._manager, method, original => function (...args) {
                panel._cancelMovement();
                return original.apply(this, args);
            });
        }
        this._button = new PanelMenu.Button(0.0, 'Перерывы');
        this._buttonLabel = new St.Label({text: 'Перерывы', y_align: Clutter.ActorAlign.CENTER});
        this._button.add_child(this._buttonLabel);
        Main.panel.addToStatusArea(this.uuid, this._button);
        for (const minutes of [15, 30, 60])
            this._button.menu.addAction(`Отложить на ${minutes} мин`, () => this._pause(minutes));
        this._resumeItem = this._button.menu.addAction('Возобновить напоминания', () => this._resume());
        this._button.menu.addAction('Проверить таймер — 10 секунд', () => this.startTest());
        this._box = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL, reactive: false,
            style: 'background-color: rgba(24,28,36,0.96); color: white; border: 2px solid #8ab4f8; border-radius: 22px; padding: 20px 36px; min-width: 280px;', visible: false});
        this._title = new St.Label({text: '', x_align: Clutter.ActorAlign.CENTER,
            style: 'font-size: 23px; font-weight: bold;'});
        this._time = new St.Label({text: '', x_align: Clutter.ActorAlign.CENTER,
            style: 'font-size: 76px; font-weight: bold; font-family: monospace;'});
        this._hint = new St.Label({text: '', x_align: Clutter.ActorAlign.CENTER,
            style: 'font-size: 17px; color: #d7dfef;'});
        this._box.add_child(this._title);
        this._box.add_child(this._time);
        this._box.add_child(this._hint);
        Main.layoutManager.addChrome(this._box, {affectsStruts: false, trackFullscreen: false});
        this._connect(this._manager, 'notify::state', () => this._update());
        this._connect(this._manager, 'notify::next-break-due-time', () => this._update());
        this._connect(this._manager, 'break-finished', () => {
            if (this._manager.currentBreakType !== 'movement' &&
                !this._settings.get_double('pause-until')) {
                this._finishUntil = this._now() + 5;
                this._update();
            }
        });
        this._connect(Main.layoutManager, 'monitors-changed', () => this._position());
        this._connect(this._box, 'notify::width', () => this._position());
        this._connect(this._box, 'notify::height', () => this._position());
        this._connect(this._settings, 'changed::test-request', () => this.startTest());
        this._connect(this._breaks, 'changed::selected-breaks', () => {
            if (this._settings.get_double('pause-until') && this._breaks.get_strv('selected-breaks').length)
                this._clearPause();
        });
        this._timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 200, () => {
            this._update();
            return GLib.SOURCE_CONTINUE;
        });
        this._update();

    }
    _connect(object, signal, fn) {
        this._signals.push([object, object.connect(signal, fn)]);
    }
    _now() { return GLib.get_real_time() / 1000000; }
    _clearPause() {
        this._settings.set_double('pause-until', 0);
        this._settings.set_strv('restore-breaks', []);
    }
    _pause(minutes) {
        if (!this._settings.get_double('pause-until')) {
            const selected = this._breaks.get_strv('selected-breaks');
            if (!selected.length) {
                Main.notify('Перерывы', 'Напоминания уже выключены в настройках Ubuntu.');
                return;
            }
            this._settings.set_strv('restore-breaks', selected);
        }
        this._settings.set_double('pause-until', this._now() + minutes * 60);
        Gio.Settings.sync();
        this._testUntil = this._finishUntil = 0;
        this._breaks.set_strv('selected-breaks', []);
        this._update();
    }
    _resume() {
        if (!this._settings.get_double('pause-until'))
            return;
        const restore = this._settings.get_strv('restore-breaks');
        if (!this._breaks.get_strv('selected-breaks').length && restore.length)
            this._breaks.set_strv('selected-breaks', restore);
        this._clearPause();
        this._update();
    }
    startTest() {
        if (this._movement) {
            Main.notify('Перерывы', 'Проверку можно запустить после текущей разминки.');
            return;
        }
        this._testUntil = this._now() + 10;
        this._finishUntil = 0;
        this._update();
    }
    _show(title, seconds, hint) {
        this._title.text = title;
        this._time.text = seconds === null ? '✓' : formatTime(seconds);
        this._hint.text = hint;
        this._box.show();
        this._position();
    }
    _position() {
        positionTimer(this);
    }
    _monotonicNow() { return GLib.get_monotonic_time() / 1000000; }
    _cancelMovement() {
        if (this._movementDeadline)
            GLib.Source.remove(this._movementDeadline);
        this._movementDeadline = 0;
        this._movement = null;
    }
    _startMovement(dueAt) {
        const duration = this._manager.getDurationForBreakType('movement');
        if (duration <= 0)
            return;
        this._testUntil = this._finishUntil = 0;
        this._lastMovementDue = dueAt;
        this._movement = {dueAt, until: this._monotonicNow() + duration};
        this._movementDeadline = GLib.timeout_add(GLib.PRIORITY_DEFAULT,
            Math.ceil(duration * 1000), () => {
                this._movementDeadline = 0;
                this._completeMovement();
                return GLib.SOURCE_REMOVE;
            });
        console.log('[break-panel-scheduled] ' + JSON.stringify({
            event: 'started', dueAt, duration, at: this._now(),
        }));
    }
    _playCompleteSound(description) {
        try {
            global.display.get_sound_player().play_from_theme('complete', description, null);
        } catch (error) {
            console.error('[break-panel-scheduled] Failed to play completion sound', error);
        }
    }
    _completeMovement() {
        if (!this._movement)
            return;
        const {dueAt} = this._movement;
        this._cancelMovement();
        this._finishUntil = this._now() + 5;
        this._show('Перерыв завершён', null, 'Можно возвращаться к работе');
        if (this._manager.breakTypeShouldPlaySound('movement'))
            this._playCompleteSound('Разминка завершена');
        const [type, currentDue] = this._manager.getNextBreakDue(this._manager.getCurrentTime());
        if (type === 'movement' && currentDue === dueAt)
            this._manager.skipBreak();
        console.log('[break-panel-scheduled] ' + JSON.stringify({
            event: 'completed', dueAt, at: this._now(),
        }));
    }
    _updateMovement(paused) {
        if (paused || this._disabling || this._manager.getDurationForBreakType('movement') <= 0) {
            this._cancelMovement();
            return;
        }
        if (this._movement) {
            if (this._monotonicNow() >= this._movement.until)
                this._completeMovement();
            return;
        }
        const now = this._manager.getCurrentTime();
        const [type, dueAt] = this._manager.getNextBreakDue(now);
        const isDue = type === 'movement' && dueAt <= now;
        if (!this._movement && isDue && dueAt !== this._lastMovementDue)
            this._startMovement(dueAt);
    }
    _update() {
        const now = this._now();
        let paused = this._settings.get_double('pause-until');
        if (paused && paused <= now) { this._resume(); return; }
        this._resumeItem.visible = Boolean(paused);
        this._buttonLabel.text = paused ? `Отложено · ${formatTime(paused - now)}` : 'Перерывы';
        this._updateMovement(Boolean(paused));
        if (this._testUntil) {
            if (now < this._testUntil) {
                this._show('Тест таймера', this._testUntil - now, 'В конце прозвучит сигнал');
                return;
            }
            this._testUntil = 0;
            this._finishUntil = now + 5;
            this._playCompleteSound('Тест завершён');
        }
        if (this._movement) {
            this._show('Разминка', this._movement.until - this._monotonicNow(),
                'Осталось до конца перерыва');
            return;
        }
        if (this._finishUntil > now && !paused) {
            this._show('Перерыв завершён', null, 'Можно возвращаться к работе');
            return;
        }
        if (!paused && this._manager.state === 3 && this._manager.currentBreakType !== 'movement') {
            const remaining = this._manager.getDurationForBreakType(this._manager.currentBreakType)
                - (this._manager.getCurrentTime() - this._manager.currentBreakStartTime);
            if (remaining > 0) {
                this._show(this._manager.currentBreakType === 'movement' ? 'Разминка' : 'Отдых для глаз', remaining, 'Осталось до конца перерыва');
                return;
            }
        }
        this._box.hide();
    }
    disable() {
        this._disabling = true;
        this._cancelMovement();
        this._soundInjection?.clear();
        this._soundInjection = null;
        if (this._testStartId) GLib.Source.remove(this._testStartId);
        this._testStartId = 0;
        if (this._timer) GLib.Source.remove(this._timer);
        this._timer = 0;
        for (const [object, id] of this._signals ?? []) object.disconnect(id);
        this._signals = [];
        const enabled = global.settings.get_strv('enabled-extensions').includes(this.uuid);
        const disabled = global.settings.get_strv('disabled-extensions').includes(this.uuid);
        if (this._settings && (!enabled || disabled || global.settings.get_boolean('disable-user-extensions')))
            this._resume();
        if (this._box) Main.layoutManager.removeChrome(this._box);
        this._box?.destroy();
        this._button?.destroy();
        this._box = this._button = this._buttonLabel = this._time = this._title = this._hint = null;
        this._resumeItem = this._settings = this._breaks = this._manager = null;
    }
}
