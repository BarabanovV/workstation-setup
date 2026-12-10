import json
import os
import subprocess as sp
import time
from pathlib import Path

import gi
import numpy as np
from compare import clean

gi.require_version("Gtk", "4.0")

from gi.repository import GLib, Gtk

mic = json.loads(Path(__file__).with_name("devices.json").read_text())["microphone"]
normal = "Сегодня утром я открыл окно. В комнате было тихо, только за окном шелестели листья. Сейчас я проверяю, как звучит мой голос. Раз, два, три, четыре, пять."
quiet = "А теперь я говорю чуть тише… Слышно каждое слово."
app = Gtk.Application(application_id="local.studio.SoloProfiles")


class Test:
    def __init__(self, app):
        w = self.w = Gtk.ApplicationWindow(
            application=app, title="SoloCast · Проверка голоса"
        )
        w.set_default_size(830, 520)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        for edge in ["start", "end", "top", "bottom"]:
            getattr(box, "set_margin_" + edge)(28)
        w.set_child(box)

        def label():
            l = Gtk.Label(xalign=0, wrap=True)
            l.set_max_width_chars(55)
            l.set_selectable(False)
            box.append(l)
            return l

        self.title = label()
        self.note = label()
        self.bar = Gtk.ProgressBar()
        box.append(self.bar)
        self.main = label()
        self.end = label()
        self.status = label()
        buttons = Gtk.Box(spacing=10)
        box.append(buttons)
        self.btn = []
        for i, name in enumerate(
            ["Начать", "Исходный", "Тёплый", "Мягкий", "Сильнее", "Стоп"]
        ):
            b = Gtk.Button(label=name)
            b.connect("clicked", self.action, i)
            buttons.append(b)
            self.btn.append(b)
        marker = Path(__file__).with_name("Quiet")
        if marker.exists():
            self.btn[2].set_label(
                "В эфире · "
                + ("Сильнее" if marker.read_text().strip() == "strong" else "Мягкий")
            )
            self.btn[3].set_visible(False)
            self.btn[4].set_visible(False)
        self.btn[0].add_css_class("suggested-action")
        self.procs = []
        self.files = []
        self.samples = []
        self.timer = 0
        self.heading(
            "Проверка голоса",
            "Микрофон в 15–20 см. После отсчёта помолчи 3 секунды. Читай по подсказкам.",
        )
        self.texts(0)
        self.status.set_text(
            "Запись длится 23 секунды. Запись хранится в памяти до закрытия окна."
        )
        self.ready()
        w.connect("close-request", self.close)
        w.present()

    def heading(self, title, note):
        self.title.set_markup(
            '<span size="xx-large" weight="bold">' + title + "</span>"
        )
        self.note.set_markup('<span size="large">' + note + "</span>")

    def texts(self, stage):
        for i, (l, t) in enumerate([(self.main, normal), (self.end, quiet)], 1):
            l.set_markup(
                '<span size="x-large" weight="'
                + ("bold" if i == stage else "normal")
                + '" alpha="'
                + ("55%" if stage and stage != i else "100%")
                + '">'
                + t
                + "</span>"
            )

    def ready(self, busy=False):
        for b, s in zip(
            self.btn,
            [
                not busy,
                bool(self.samples) and not busy,
                bool(self.samples) and not busy,
                len(self.samples) > 2 and not busy,
                len(self.samples) > 3 and not busy,
                busy,
            ],
        ):
            b.set_sensitive(s)

    def halt(self):
        for p in self.procs:
            if p.poll() is None:
                p.terminate()
            try:
                p.wait(timeout=0.4)
            except sp.TimeoutExpired:
                p.kill()
                p.wait()
        self.procs = []

    def close(self, *_):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0
        self.halt()
        for f in self.files:
            f.close()
        self.files = []
        self.ready()
        return False

    def action(self, b, i):
        if i == 5:
            self.close()
            self.heading("Остановлено", "Можно начать заново.")
            self.texts(0)
            self.status.set_text("")
            return
        self.ready(True)
        self.start = time.monotonic()
        self.bar.set_fraction(0)
        if i == 0:
            self.samples = []
            self.texts(0)
            self.status.set_text("Запись ещё не началась.")
            self.timer = GLib.timeout_add(60, self.tick)
        else:
            a = self.samples[i - 1]
            self.duration = len(a) / 48000
            f = os.fdopen(os.memfd_create("preview"), "w+b")
            self.files = [f]
            ref = self.samples[1] if i > 1 else a
            gain = min(
                0.45 / max(0.001, float(np.max(abs(ref)))),
                30,
                0.8 / max(0.001, float(np.max(abs(a)))),
            )
            f.write((a * gain).astype("f").tobytes())
            f.seek(0)
            self.procs = [
                sp.Popen(
                    [
                        "pw-cat",
                        "-p",
                        "--raw",
                        "--format",
                        "f32",
                        "--channels",
                        "1",
                        "--rate",
                        "48000",
                        "-",
                    ],
                    stdin=f,
                )
            ]
            self.heading(
                "Прослушивание · " + b.get_label(),
                "Усиление для всех вариантов обработки одинаковое.",
            )
            self.timer = GLib.timeout_add(100, self.play)

    def play(self):
        self.bar.set_fraction(min(1, (time.monotonic() - self.start) / self.duration))
        if self.procs[0].poll() is None:
            return True
        self.timer = 0
        self.close()
        self.heading("Сравни звучание", "Послушай паузы, шипящие и последние слова.")
        return False

    def capture(self):
        links = sp.check_output(["pw-link", "-l"], text=True)
        if (
            mic + ":capture_MONO" not in links
            or "studio.solo.stream:input_MONO" not in links
        ):
            raise RuntimeError("Нет SoloCast или фильтра")
        for key in ["raw", "warm"]:
            f = os.fdopen(os.memfd_create(key), "w+b")
            self.files.append(f)
            self.procs.append(
                sp.Popen(
                    [
                        "pw-cat",
                        "-r",
                        "--raw",
                        "--format",
                        "f32",
                        "--channels",
                        "1",
                        "--channel-map",
                        "mono",
                        "--rate",
                        "48000",
                        "--latency",
                        "256",
                        "--target",
                        "0",
                        "--properties",
                        '{"node.name":"voice-test-' + key + '"}',
                        "-",
                    ],
                    stdout=f,
                )
            )
        for _ in range(25):
            ports = sp.check_output(["pw-link", "-i"], text=True)
            if all("voice-test-" + k + ":input_MONO" in ports for k in ["raw", "warm"]):
                break
            time.sleep(0.025)
        for key, source in [("raw", mic), ("warm", "studio.solo")]:
            sp.run(
                [
                    "pw-link",
                    source + ":capture_MONO",
                    "voice-test-" + key + ":input_MONO",
                ],
                check=True,
            )
        self.start = time.monotonic() - 4

    def tick(self):
        try:
            return self.step()
        except (OSError, RuntimeError, sp.SubprocessError, MemoryError) as e:
            self.timer = 0
            self.close()
            self.heading("Не удалось записать", "Проверь подключение SoloCast.")
            self.status.set_text(str(e)[:110])
            return False

    def step(self):
        t = time.monotonic() - self.start
        if t < 4:
            self.heading(
                "Приготовься · " + str(4 - int(t)),
                "Пока молчи. Сядь удобно, микрофон в 15–20 см.",
            )
            return True
        if not self.procs:
            self.capture()
            t = 4
            self.status.set_text("Идёт запись с SoloCast. «Стоп» прервёт запись.")
        t -= 4
        self.bar.set_fraction(min(1, t / 23))
        if t < 3:
            self.heading(
                "Тишина · " + str(3 - int(t)), "Пока не говори. Замеряем фон комнаты."
            )
        elif t < 16:
            self.heading(
                "Читай обычным голосом · " + str(16 - int(t)),
                "Первый абзац. Если закончишь раньше, дождись следующей подсказки.",
            )
            self.texts(1)
        elif t < 21:
            self.heading(
                "Теперь тише · " + str(21 - int(t)),
                "Прочитай второй абзац мягко, без шёпота.",
            )
            self.texts(2)
        elif t < 23:
            self.heading("Тишина · " + str(23 - int(t)), "Осталось немного.")
            self.texts(0)
        else:
            self.halt()
            for f in self.files:
                f.seek(0)
                a = np.frombuffer(f.read(), dtype="f")
                if len(a) < 48000 * 21:
                    raise RuntimeError("Неполная запись")
                self.samples.append(a)

            if not Path(__file__).with_name("Quiet").exists():
                self.samples.extend(
                    [clean(self.samples[1]), clean(self.samples[1], gentle=False)]
                )
            levels = [
                round(
                    float(10 * np.log10(1e-14 + np.mean(sample[48000:96000] ** 2))), 1
                )
                for sample in self.samples
            ]
            self.timer = 0
            self.close()
            self.heading(
                "Запись готова",
                "Начни с «Тёплого», затем «Мягкий» и «Сильнее». Сравни шипящие и тихую фразу."
                if len(levels) > 2
                else "Сравни исходный голос с действующим профилем микрофона.",
            )
            self.status.set_text(
                (
                    f"Фон в паузе, дБFS · Тёплый {levels[1]} · Мягкий {levels[2]} · Сильнее {levels[3]}"
                )
                if len(levels) > 2
                else "Шумоподавление уже включено в живой микрофон."
            )
            self.btn[0].set_label("Повторить")
            return False
        return True


def activate(app):
    if app.get_active_window():
        app.get_active_window().present()
    else:
        app.test = Test(app)


app.connect("activate", activate)
app.run()
