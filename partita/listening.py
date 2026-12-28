"""Offline score snapshots and one-piece lookahead for the Linux player."""

import gzip
import json
import secrets
import sqlite3
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path
from threading import Event

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QPalette
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QListWidget,
    QVBoxLayout,
)

from . import audio, classic, concert, music

LIMIT = 100
HOURS = (2, 4, 8, 12)
SLEEP = (0, 15, 30, 60, 90)


def plugged_in():
    # Battery-powered peripherals do not determine system power.
    for battery in Path("/sys/class/power_supply").glob("*"):
        try:
            if (battery / "type").read_text().strip() != "Battery":
                continue
            if (battery / "scope").exists() and (
                battery / "scope"
            ).read_text().strip() == "Device":
                continue
            if (battery / "status").read_text().strip() == "Discharging":
                return False
        except OSError:
            continue
    return True


def score_from(data):
    data["notes"] = [music.Note(**n) for n in data["notes"]]
    data["sections"] = [tuple(s) for s in data["sections"]]
    return music.Score(**data)


@dataclass
class Track:
    mode: str
    score: music.Score
    form: int
    patch: int
    bpm: int
    preset: int
    home: int | None
    index: int
    form_control: int
    instrument_control: int

    @property
    def name(self):
        name = (
            concert.FORMS[self.form]
            if self.mode in ("arm", "fugato")
            else music.MODES[self.mode][0]
        )
        return music.title(name, self.score)

    @property
    def duration(self):
        return self.score.total * 60 / (music.PPQ * self.bpm)

    def encode(self):
        return gzip.compress(
            json.dumps(asdict(self), separators=(",", ":")).encode(), compresslevel=2
        )

    @classmethod
    def decode(cls, blob):
        fields = json.loads(gzip.decompress(blob))
        fields["score"] = score_from(fields["score"])
        return cls(**fields)

    def render(self, sound, stop):
        return audio.render(
            self.score, self.bpm, concert.programs(self.patch, self.form), sound, stop
        )


def create(
    mode,
    seed,
    form,
    patch,
    bpm,
    preset,
    home,
    index,
    forms,
    instruments,
    native,
    cancel,
):
    if mode == "arm":
        if native:
            data = classic.generate(seed, form, home, cancelled=cancel.is_set)
        else:
            root = Path(__file__).resolve().parents[1]
            args = [
                root / ".venv/bin/python",
                "-m",
                "research.original",
                str(seed),
                str(form),
            ]
            if home is not None:
                args.append(str(home))
            data = json.loads(subprocess.check_output(args, cwd=root, timeout=65))
        score = score_from(data["score"])
    elif mode == "fugato":
        score = concert.arrange(seed, form)
    else:
        score = music.compose(mode, seed)
    return Track(mode, score, form, patch, bpm, preset, home, index, forms, instruments)


def following(current, bank, native, cancel):
    seed = (current.score.seed + 1 + secrets.randbelow(65535)) % 65536
    index = (current.index + 1) % 48
    form, patch, bpm, home = current.form, current.patch, current.bpm, None
    if current.mode in ("arm", "fugato"):
        weighted = current.form_control == 0
        form, chosen, key = concert.concert_choice(
            seed,
            bank,
            current.form,
            None if weighted else current.form_control - 1,
            index,
        )
        if not current.instrument_control:
            patch = chosen
        if weighted:
            bpm = concert.TEMPOS[form]
            if current.mode == "arm":
                home = key
    return create(
        current.mode,
        seed,
        form,
        patch,
        bpm,
        current.preset,
        home,
        index,
        current.form_control,
        current.instrument_control,
        native,
        cancel,
    )


class Library:
    """One SQLite transaction per score. Only the Qt thread touches this store."""

    def __init__(self, folder):
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.db = sqlite3.connect(folder / "listening.sqlite3")
        self.db.execute("""CREATE TABLE IF NOT EXISTS pieces (
            id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, label TEXT, seconds REAL, data BLOB)""")

    def add(self, kind, track):
        label = f"{time.strftime('%d %b %H:%M')}   ·   {track.name}   ·   #{track.score.seed}"
        with self.db:
            cursor = self.db.execute(
                "INSERT INTO pieces(kind,label,seconds,data) VALUES(?,?,?,?)",
                (kind, label, track.duration, track.encode()),
            )
            if kind == "history":
                self.db.execute(
                    "DELETE FROM pieces WHERE kind='history' AND id NOT IN (SELECT id FROM pieces WHERE kind='history' ORDER BY id DESC LIMIT ?)",
                    (LIMIT,),
                )
            return cursor.lastrowid

    def get(self, key):
        row = self.db.execute("SELECT data FROM pieces WHERE id=?", (key,)).fetchone()
        return Track.decode(row[0]) if row else None

    def rows(self, kind):
        return self.db.execute(
            "SELECT id,label,seconds FROM pieces WHERE kind=? ORDER BY id DESC", (kind,)
        ).fetchall()

    def clear(self, kind):
        with self.db:
            self.db.execute("DELETE FROM pieces WHERE kind=?", (kind,))

    def trim(self, hours):
        seconds = 0
        with self.db:
            for i, (key, _, duration) in enumerate(reversed(self.rows("queue"))):
                if seconds >= hours * 3600 or i >= 120 * hours:
                    self.db.execute(
                        "DELETE FROM pieces WHERE kind='queue' AND id>=?", (key,)
                    )
                    break
                seconds += duration


def prepare(track, bank, native, cancel, source, sound):
    if source == "generate":
        track = following(track, bank, native, cancel)
    elif isinstance(source, list):
        mode, seed, form, patch, bpm, preset, _, *home = source
        track = create(
            mode,
            seed,
            form,
            patch,
            bpm,
            preset,
            home[0] if home else None,
            0,
            form + 1,
            patch + 1,
            native,
            cancel,
        )
    if cancel.is_set():
        raise InterruptedError
    if track.mode=="arm" and track.score.original_bpm and not isinstance(source,list):
        track.bpm=track.score.original_bpm if sound.original else concert.TEMPOS[track.form]
    return track, track.render(sound,cancel.is_set)


class Listening:
    def __init__(self, w):
        self.w = w
        self.settings = w.settings
        self.library = Library(Path(self.settings.fileName()).parent / "Partita")
        self.pool = ThreadPoolExecutor(2, thread_name_prefix="Partita")
        self.entry = None
        self.last = 0
        self.hours = self.settings.value("hours", 2, type=int)
        self.saver = self.settings.value("saver", False, type=bool)
        self.resume = self.settings.value("resume", False, type=bool)
        self.theme = self.settings.value("appearance", -1, type=int)
        QApplication.styleHints().colorSchemeChanged.connect(self.scheme_changed)
        self.style()
        self.sleep = QTimer(w)
        self.sleep.setSingleShot(True)
        self.sleep.timeout.connect(self.expire)
        self.fill = QTimer(w)
        self.fill.setInterval(600)
        self.fill.timeout.connect(self.refill)
        self.pending = self.prepared = self.filling = None
        self.cancel = Event()
        self.fill_cancel = Event()
        self.closed = False
        self.problem = ""
        if self.saver:
            self.fill.start()

    def scheme_changed(self, scheme):
        if self.theme == -1:
            self.style(scheme)

    def style(self, scheme=None):
        effective = self.theme
        if effective == -1:
            scheme = scheme or QApplication.styleHints().colorScheme()
            if scheme == Qt.ColorScheme.Unknown:
                effective = int(
                    QApplication.palette().color(QPalette.ColorRole.Window).lightness()
                    < 128
                )
            else:
                effective = int(scheme == Qt.ColorScheme.Dark)
        css = (Path(__file__).parent / "theme.qss").read_text()
        if effective:
            css += (Path(__file__).parent / "night.qss").read_text()
            if effective == 2:
                css = css.replace("#10201e", "#000000").replace("#133d37", "#000000")
        self.w.setStyleSheet(css.replace("@assets", str(Path(__file__).parent)))
        self.w.stage.dark = effective
        self.w.stage.cache = None
        self.w.stage.update()

    def expire(self):
        self.w.replay = False
        if self.w.player:
            self.w.toggle()
        self.w.preferences.setText("Listening settings")

    def track(self):
        w = self.w
        return Track(
            "arm" if w.original else w.mode,
            w.score,
            w.form,
            w.patch,
            w.bpm.value(),
            w.preset.currentIndex(),
            w.home,
            w.index,
            w.forms.currentIndex(),
            w.instrument.currentIndex(),
        )

    def checkpoint(self, force=False):
        if self.entry is None:
            return
        now = time.monotonic()
        if not force and now - self.last < 2.5:
            return
        self.last = now
        fraction = self.w.fraction
        if self.w.player:
            fraction = min(1, self.w.player.elapsed() / self.w.seconds)
        self.settings.setValue("lastTrack", self.entry)
        self.settings.setValue("lastPosition", fraction if fraction < 1 else 0)
        if force:
            self.settings.sync()

    def restore(self):
        key = self.settings.value("lastTrack", 0, type=int)
        track = self.library.get(key)
        if not track:
            return False
        if track.mode == "arm" and not (self.w.native or self.w.disc):
            return False
        self.w.stop()
        self.w.queue.clear()
        self.adopt(track, None)
        self.entry = key
        self.w.fraction = self.settings.value("lastPosition", 0.0, type=float)
        self.w.refresh()
        return True

    def started(self):
        if self.entry is None:
            self.entry = self.library.add("history", self.track())
        self.checkpoint(True)
        self.plan()

    def adopt(self, t, pcm):
        w = self.w
        w.cancel()
        self.entry = None
        w.original = t.mode == "arm"
        w.mode = "fugato" if w.original else t.mode
        w.expand(w.family_of[t.mode])
        w.nav[t.mode].setChecked(True)
        w.panel.setVisible(w.mode == "fugato")
        for control, value in (
            (w.seed, t.score.seed),
            (w.forms, t.form_control),
            (w.instrument, t.instrument_control),
            (w.bpm, t.bpm),
            (w.preset, t.preset),
        ):
            w.assign(control, value)
        w.score, w.pcm, w.home, w.index = t.score, pcm, t.home, t.index
        w.form, w.patch, w.fraction = t.form, t.patch, 0
        w.programs = concert.programs(t.patch, t.form)
        w.title.setText(t.name)
        w.over.setText(w.nav[t.mode].text().upper())
        w.about.setText(
            "Saved C.P.U. Bach score" if w.original else music.MODES[t.score.mode][5]
        )
        w.stats.setText(
            f"{concert.INSTRUMENTS[t.patch]}   ·   {len(t.score.decisions)} bars"
        )
        w.instrument.setItemText(
            0, "Weighted choice" if w.mode == "fugato" else "Harpsichord (auto)"
        )
        w.refresh()

    def history(self):
        w = self.w
        d = QDialog(w)
        d.setWindowTitle("Listening history")
        d.resize(610, 420)
        layout = QVBoxLayout(d)
        items = QListWidget()
        rows = self.library.rows("history")
        for _, name, _ in rows:
            items.addItem(name)
        layout.addWidget(
            QLabel("Last 100 played scores" if rows else "Play a piece to add it here.")
        )
        layout.addWidget(items)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        load = buttons.addButton("Load", QDialogButtonBox.ButtonRole.AcceptRole)
        resume = buttons.addButton("Resume last", QDialogButtonBox.ButtonRole.ActionRole)
        resume.setEnabled(bool(rows) and self.settings.contains("lastTrack"))
        def restore_last():
            d.reject()
            self.restore()
        resume.clicked.connect(restore_last)
        clear = buttons.addButton("Clear…", QDialogButtonBox.ButtonRole.ActionRole)
        load.setEnabled(bool(rows))
        clear.setEnabled(bool(rows))

        def erase():
            from PyQt6.QtWidgets import QMessageBox

            if (
                QMessageBox.question(
                    d,
                    "Clear history",
                    "Clear listening history? Your Classics will stay saved.",
                )
                == QMessageBox.StandardButton.Yes
            ):
                self.library.clear("history")
                self.entry = None
                d.reject()

        clear.clicked.connect(erase)
        items.setCurrentRow(0)
        items.itemDoubleClicked.connect(d.accept)
        buttons.accepted.connect(d.accept)
        buttons.rejected.connect(d.reject)
        layout.addWidget(buttons)
        if d.exec() and 0 <= items.currentRow() < len(rows):
            track = self.library.get(rows[items.currentRow()][0])
            if track:
                playing = w.player is not None
                w.stop()
                w.queue.clear()
                self.adopt(track, None)
                if playing:
                    w.toggle()

    def profile(self):
        w = self.w
        form = w.forms.currentIndex() if w.mode == "fugato" else -1
        return json.dumps(
            [
                "arm" if w.original else w.mode,
                form,
                w.instrument.currentIndex(),
                w.selected,
                w.bpm.value() if form and not (w.original and w.sound_settings.original) else 0,
                w.bank[w.selected] if w.mode == "fugato" else None,
            ]
        )

    def reset_fill(self):
        self.fill_cancel.set()
        self.fill_cancel = Event()
        self.filling = None
        self.problem = ""

    def cached(self, advance=False):
        if not self.saver:
            return None
        profile = self.profile()
        if profile != self.settings.value("profile"):
            self.reset_fill()
            self.library.clear("queue")
            self.settings.setValue("profile", profile)
            self.settings.setValue("cursor", 0)
        rows = self.library.rows("queue")[::-1]
        if rows:
            i = self.settings.value("cursor", 0, type=int) % len(rows)
            if advance:
                self.settings.setValue("cursor", i + 1)
            return self.library.get(rows[i][0])
        return None if plugged_in() else self.track()

    def refill(self):
        if self.closed or self.w.job or not self.saver:
            return
        if not plugged_in():
            if self.filling:
                self.reset_fill()
            return
        if self.settings.value("profile") != self.profile():
            self.cached()
        if self.filling:
            if not self.filling.done():
                return
            task, self.filling = self.filling, None
            try:
                track = task.result()
                if track.mode=="arm" and track.score.original_bpm and self.w.sound_settings.original:
                    track.bpm=track.score.original_bpm
                self.library.add("queue", track)
            except Exception as exc:
                self.problem = str(exc)
                self.fill.stop()
                return
        rows = self.library.rows("queue")
        if (
            sum(row[2] for row in rows) >= self.hours * 3600
            or len(rows) >= 120 * self.hours
        ):
            return
        base = self.library.get(rows[0][0]) if rows else self.track()
        self.filling = self.pool.submit(
            following,
            base,
            self.w.bank[self.w.selected],
            self.w.native,
            self.fill_cancel,
        )

    def settings_dialog(self):
        w = self.w
        d = QDialog(w)
        d.setWindowTitle("Listening settings")
        form = QFormLayout(d)

        def combo(name, items, index):
            widget = QComboBox()
            widget.addItems(items)
            widget.setCurrentIndex(index)
            form.addRow(name, widget)
            return widget

        appearance = combo(
            "Appearance",
            ["System default", "Light", "Dark", "OLED black"],
            self.theme + 1,
        )
        timers = ["Off"] + [f"{m} minutes" for m in SLEEP[1:]]
        active = self.sleep.isActive()
        if active:
            timers.append(
                f"Keep timer ({(self.sleep.remainingTime() + 59999) // 60000} min left)"
            )
        timer = combo("Sleep timer", timers, len(SLEEP) if active else 0)
        resume = QCheckBox("Start with the last piece instead of a random seed")
        resume.setChecked(self.resume)
        form.addRow(resume)
        saver = QCheckBox("Prepare scores on external power")
        saver.setChecked(self.saver)
        form.addRow(saver)
        hours = combo(
            "Battery saver", [f"{n} hours" for n in HOURS], HOURS.index(self.hours)
        )
        hours.setEnabled(self.saver)
        saver.toggled.connect(hours.setEnabled)
        status = QLabel()

        def update():
            rows = self.library.rows("queue")
            minutes = round(sum(row[2] for row in rows) / 60)
            status.setText(
                self.problem
                or f"{len(rows)} saved   ·   {minutes} min   ·   "
                + ("Plugged in" if plugged_in() else "On battery")
            )

        update()
        poll = QTimer(d)
        poll.timeout.connect(update)
        poll.start(1000)
        form.addRow(status)
        refresh = QCheckBox("Replace the current queue")
        form.addRow(refresh)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(d.accept)
        buttons.rejected.connect(d.reject)
        form.addRow(buttons)
        result = d.exec()
        poll.stop()
        d.deleteLater()
        if not result:
            return
        self.theme = appearance.currentIndex() - 1
        self.style()
        if timer.currentIndex() < len(SLEEP):
            self.sleep.stop()
            mins = SLEEP[timer.currentIndex()]
            if mins:
                self.sleep.start(mins * 60000)
            w.preferences.setText(
                "Sleep timer active" if mins else "Listening settings"
            )
        self.resume = resume.isChecked()
        self.saver = saver.isChecked()
        self.hours = HOURS[hours.currentIndex()]
        for k, v in [
            ("appearance", self.theme),
            ("hours", self.hours),
            ("resume", self.resume),
            ("saver", self.saver),
        ]:
            self.settings.setValue(k, v)
        self.reset_fill()
        if refresh.isChecked():
            self.library.clear("queue")
            self.settings.setValue("cursor", 0)
        self.library.trim(self.hours)
        if self.saver:
            self.fill.start()
        else:
            self.fill.stop()
        self.replan()

    def discard(self):
        self.cancel.set()
        if self.pending:
            self.pending.cancel()
        self.pending = self.prepared = None

    def replan(self):
        # Changing a profile must also remove PCM already queued in SDL.
        w = self.w
        if w.player:
            w.fraction = min(1, w.player.elapsed() / w.seconds)
            w.stop()
            w.toggle()

    def plan(self):
        w = self.w
        self.discard()
        if not (w.queue or w.auto.isChecked()):
            return
        self.cancel = Event()
        cached = self.cached() if not w.queue else None
        source = w.queue[0] if w.queue else "cached" if cached else "generate"
        self.source = source
        self.pending = self.pool.submit(
            prepare,
            cached or self.track(),
            w.bank[w.selected],
            w.native,
            self.cancel,
            source,
            w.sound_settings,
        )

    def transition(self, elapsed):
        w = self.w
        if self.pending and self.pending.done():
            task, self.pending = self.pending, None
            try:
                track, pcm = task.result()
                w.player.append(
                    pcm[: -audio.RATE * audio.FRAME]
                    if w.auto.isChecked() or len(w.queue) > 1
                    else pcm
                )
                self.prepared = track, pcm
            except Exception as exc:
                self.problem = str(exc)
        if elapsed < w.boundary or not self.prepared:
            return False
        track, pcm = self.prepared
        self.prepared = None
        if w.queue:
            w.queue.pop(0)
        elif self.source == "cached":
            self.cached(advance=True)
        if w.output:
            w.player.title = track.name
        w.player.advance()
        self.adopt(track, pcm)
        w.boundary = (
            w.seconds
            if w.auto.isChecked() or w.queue
            else len(pcm) / (audio.RATE * audio.FRAME)
        )
        self.started()
        return True

    def close(self):
        if self.closed:
            return
        self.closed = True
        QApplication.styleHints().colorSchemeChanged.disconnect(self.scheme_changed)
        self.checkpoint(True)
        self.sleep.stop()
        self.fill.stop()
        self.reset_fill()
        self.discard()
        self.pool.shutdown(wait=False, cancel_futures=True)
        self.library.db.close()
