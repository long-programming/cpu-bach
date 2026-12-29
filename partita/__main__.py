from pathlib import Path
import json
import os
import secrets
import sys

from PyQt6.QtCore import QSettings, QTimer, Qt, QProcess
from PyQt6.QtGui import QIcon, QShortcut, QKeySequence
from PyQt6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog,
    QFileDialog, QFrame, QHBoxLayout, QLabel, QListWidget, QMenu, QMessageBox,
    QPushButton, QSlider, QSizePolicy, QSpinBox, QVBoxLayout, QWidget)

from . import audio, midi
from .concert import (BANK, PRESETS, FORMS, INSTRUMENTS, MENU, TEMPOS, arrange, concert_choice,
                      defaults, programs)
from .desktop import Desktop, SERVICE
from .listening import Listening
from .music import GROUPS, LABELS, MODES, PPQ, compose, Score, Note, title as score_title
from .options import Mixer
from .views import Stage, VIEWS

HERE = Path(__file__).parent


def label(text, name='muted'):
    item = QLabel(text)
    item.setObjectName(name)
    return item


def button(text, action=None, name=''):
    item = QPushButton(text)
    item.setObjectName(name)
    item.setCursor(Qt.CursorShape.PointingHandCursor)
    if action:
        item.clicked.connect(action)
    return item


def combo(items):
    item = QComboBox()
    item.addItems(list(items))
    return item


def row(layout, spacing=12):
    group = QHBoxLayout()
    group.setSpacing(spacing)
    layout.addLayout(group)
    return group


def field(layout, text, item, stretch=1):
    box = QVBoxLayout()
    box.setSpacing(5)
    box.addWidget(label(text, 'category'))
    box.addWidget(item)
    layout.addLayout(box, stretch)


def clock(seconds):
    return f'{int(seconds)//60}:{int(seconds)%60:02d}'


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName('root')
        self.setWindowTitle('Partita  ·  Algorithmic music')
        self.setWindowIcon(QIcon(str(HERE/'partita.svg')))
        self.resize(1160, 744)
        self.settings = QSettings('long-programming','Partita')
        from .sound import Sound, font_path
        self.sound_settings = Sound.decode(self.settings.value('sound',Sound(font=os.environ.get('PARTITA_SF2','')).encode()))
        if self.sound_settings.font and not font_path(self.sound_settings.font):
            from dataclasses import replace
            self.sound_settings=replace(self.sound_settings,font='')
        self.index = 0
        self.home = None
        self.bank = defaults()
        for i in range(7):
            if self.settings.contains(f'concert/{i}'):
                self.bank[i] = json.loads(self.settings.value(f'concert/{i}'))
        self.saved = json.loads(self.settings.value('classics', '[]'))
        self.queue = []
        self.mode = 'fugato'
        self.job = None
        self.replay = False
        self.original = False
        self.cache = {}
        self.native = (HERE.parent / 'local/standalone/libclassic.so').is_file()
        self.disc = BANK.with_name('disc-path').is_file() and (HERE.parent/'.venv/bin/python').is_file()
        self.player = self.pcm = None
        self.output = None
        self.fraction = 0
        self.timer = QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self.pulse)
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0,0,0,0)
        outer.setSpacing(0)
        rail = QWidget()
        rail.setObjectName('rail')
        rail.setFixedWidth(243)
        outer.addWidget(rail)
        left = QVBoxLayout(rail)
        left.setContentsMargins(18,30,18,24)
        left.setSpacing(7)
        brand = row(left)
        logo = label('')
        logo.setPixmap(self.windowIcon().pixmap(42,42))
        brand.addWidget(logo)
        brand.addWidget(label('Partita', 'brand'))
        brand.addStretch()
        left.addSpacing(33)
        self.engines = QButtonGroup(self)
        self.nav = {}
        self.families = {}
        self.family_of = {}
        self.family_buttons = QButtonGroup(self)
        for family, modes in GROUPS:
            header = button(family, lambda _, key=family: self.expand(key), 'family')
            header.setCheckable(True)
            self.family_buttons.addButton(header)
            left.addWidget(header)
            choices = QWidget()
            rows = QVBoxLayout(choices)
            rows.setContentsMargins(0,0,0,3)
            rows.setSpacing(2)
            left.addWidget(choices)
            self.families[family] = header, choices
            for mode in modes:
                self.family_of[mode] = family
                text = 'C.P.U. Bach · Classic' if mode == 'arm' and self.native else LABELS[mode]
                b = button(text, lambda _, k=mode: self.switch(k), 'engine')
                b.setCheckable(True)
                self.engines.addButton(b)
                self.nav[mode] = b
                if mode == 'arm' and not (self.native or self.disc):
                    b.setToolTip('Choose your US 3DO disc image to enable Classic.')
                elif mode in MODES:
                    b.setToolTip(MODES[mode][5])
                rows.addWidget(b)
        left.addStretch()
        self.preferences=button('Listening settings',lambda: self.listening.settings_dialog(),'classic')
        left.addWidget(button('Sound and tempo',self.sound_dialog,'classic'))
        left.addWidget(self.preferences)
        left.addWidget(button('Listening history',lambda: self.listening.history(),'classic'))
        left.addWidget(button('Classics  ·  Saved pieces', self.classics, 'classic'))
        main = QVBoxLayout()
        main.setContentsMargins(33,26,33,26)
        main.setSpacing(13)
        outer.addLayout(main, 1)
        heading = row(main)
        title = QVBoxLayout()
        title.setSpacing(1)
        self.over = label('', 'category')
        self.title = label('', 'title')
        title.addWidget(self.over)
        title.addWidget(self.title)
        heading.addLayout(title, 1)
        self.favorite = button('Save to Classics', self.save)
        heading.addWidget(self.favorite)
        self.export_button = export = button('Export')
        menu = QMenu(export)
        for kind in ('MIDI','WAV','FLAC','MP3','MP4'):
            menu.addAction(kind+'…', lambda k=kind: self.export(k))
        export.setMenu(menu)
        heading.addWidget(export)
        self.cast_button = button('Cast', self.cast_dialog)
        self.cast_button.setToolTip('Play on a Google Cast device')
        self.cast_button.setIcon(QIcon(str(HERE/'cast.svg')))
        heading.addWidget(self.cast_button)
        self.about = label('')
        self.about.setWordWrap(True)
        main.addWidget(self.about)
        self.panel = QWidget()
        controls = QHBoxLayout(self.panel)
        controls.setContentsMargins(0,0,0,0)
        controls.setSpacing(12)
        self.preset = combo(PRESETS[i] for i in MENU)
        self.forms = combo(['Weighted choice', *FORMS])
        self.forms.setCurrentIndex(3)
        field(controls, 'CONCERT', self.preset, 2)
        field(controls, 'FORM', self.forms, 3)
        self.edit = button('Edit weights…', self.edit_weights)
        controls.addWidget(self.edit, 0, Qt.AlignmentFlag.AlignBottom)
        main.addWidget(self.panel)
        params = row(main)
        self.instrument = combo(['Weighted choice', *INSTRUMENTS])
        self.instrument.setCurrentIndex(2)
        self.seed = QSpinBox()
        self.seed.setRange(0, 65535)
        previous=self.settings.value('launchSeed',-1,type=int)
        seed=secrets.randbelow(65536) if previous<0 else (previous+1+secrets.randbelow(65535))%65536
        self.seed.setValue(seed)
        self.settings.setValue('launchSeed',seed)
        self.seed.setKeyboardTracking(False)
        self.bpm = QSpinBox()
        self.bpm.setRange(36, 200)
        self.bpm.setKeyboardTracking(False)
        self.bpm.setSuffix(' bpm')
        self.view = combo(VIEWS)
        field(params,'INSTRUMENT',self.instrument, 4)
        field(params,'TEMPO',self.bpm, 3)
        field(params,'SEED', self.seed, 3)
        field(params,'DISPLAY', self.view, 5)
        main.addSpacing(2)
        self.waiting = label('The score will appear here when composition finishes.')
        self.waiting.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.waiting.hide()
        main.addWidget(self.waiting, 1)
        self.stage = Stage()
        main.addWidget(self.stage, 1)
        detail = row(main)
        self.detail = label('', 'readout')
        self.stats = label('')
        detail.addWidget(self.detail, 1)
        detail.addWidget(self.stats)
        separator = QFrame()
        separator.setObjectName('divider')
        separator.setFixedHeight(1)
        main.addWidget(separator)
        progress = row(main)
        self.elapsed = label('')
        self.length = label('')
        self.seekbar = QSlider(Qt.Orientation.Horizontal)
        self.seekbar.setRange(0, 10000)
        self.seekbar.setAccessibleName('Playback position')
        progress.addWidget(self.elapsed)
        progress.addWidget(self.seekbar, 1)
        progress.addWidget(self.length)
        transport = row(main)
        self.play = button('▶   Play',self.toggle,'primary')
        self.play.setMinimumWidth(126)
        transport.addWidget(self.play)
        transport.addWidget(button('Restart',lambda: self.seek(0)))
        transport.addWidget(button('New piece',self.new))
        transport.addStretch()
        self.auto = QCheckBox('Continuous play')
        transport.addWidget(self.auto)
        self.seed.valueChanged.connect(lambda: self.generate())
        self.forms.currentIndexChanged.connect(lambda: self.generate(tempo=True))
        self.instrument.currentIndexChanged.connect(lambda: self.generate())
        self.bpm.valueChanged.connect(self.retime)
        self.view.currentIndexChanged.connect(self.refresh)
        self.preset.activated.connect(self.use_preset)
        self.stage.seek.connect(self.seek)
        self.seekbar.sliderReleased.connect(lambda: self.seek(self.seekbar.value()/10000))
        self.seekbar.valueChanged.connect(self.slider)
        QShortcut(QKeySequence('Space'), self, activated=self.toggle)
        QShortcut(QKeySequence('Ctrl+N'), self, activated=self.new)
        QShortcut(QKeySequence('Ctrl+S'), self, activated=self.save)
        self.listening=Listening(self)
        # Qt may use a taller fallback font for accidentals. Reserve that line
        # even in bars without accidentals so the roll never changes height.
        self.detail.setTextFormat(Qt.TextFormat.PlainText)
        self.detail.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.detail.setText('Bar 88    /    C♯m°   B♭   F♮')
        self.detail.ensurePolished()
        self.detail.setFixedHeight(self.detail.sizeHint().height())
        self.detail.clear()
        self.elapsed.ensurePolished()
        metrics = self.elapsed.fontMetrics()
        self.elapsed.setFixedWidth(4 * max(metrics.horizontalAdvance(str(i)) for i in range(10))
                                   + metrics.horizontalAdvance(':') + 2)
        self.auto.setChecked(self.settings.value('continuous',False,type=bool))
        self.auto.toggled.connect(self.continuous)
        if not (self.listening.resume and self.listening.restore()):
            self.switch('arm' if self.native or self.disc else 'fugato')

    def continuous(self, enabled):
        self.settings.setValue('continuous',enabled)
        self.listening.replan()

    @property
    def selected(self):
        return MENU[self.preset.currentIndex()]

    def assign(self, control, value):
        control.blockSignals(True)
        if isinstance(control, QComboBox):
            control.setCurrentIndex(value)
        else:
            control.setValue(value)
        control.blockSignals(False)

    def expand(self, selected):
        for name, (header, choices) in self.families.items():
            active = name == selected
            header.setChecked(active)
            header.setText(('▾  ' if active else '▸  ') + name)
            choices.setVisible(active)

    def enable_classic(self):
        if self.native or self.disc:
            return True
        if not (HERE.parent/'.venv/bin/python').exists():
            QMessageBox.information(self, 'C.P.U. Bach Classic',
                'This build requires the 3DO worker. Follow “Enable the original 3DO composer” '
                'in README.md or use the standalone Classic edition.')
            return False
        return self.import_disc()

    def import_disc(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Choose your US C.P.U. Bach disc',
                                               '', 'Disc images (*.bin *.BIN *.zip *.ZIP)')
        if not path:
            return False
        from research.import_presets import import_disc
        from zipfile import BadZipFile
        from struct import error as StructError
        try:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                weights = import_disc(Path(path))
            finally:
                QApplication.restoreOverrideCursor()
        except (OSError, ValueError, BadZipFile, StructError, RuntimeError, EOFError) as exc:
            QMessageBox.warning(self, 'Unable to import disc', str(exc))
            return False
        for i, row in enumerate(weights):
            if not self.settings.contains(f'concert/{i}'):
                self.bank[i] = row
        self.disc = (HERE.parent/'.venv/bin/python').is_file()
        if self.native or self.disc:
            self.nav['arm'].setToolTip('')
        return True

    def switch(self, mode, home=None):
        if mode == 'arm' and not self.enable_classic():
            self.nav[self.mode].setChecked(True)
            return
        self.expand(self.family_of[mode])
        self.nav[mode].setChecked(True)
        self.original = mode == 'arm'
        self.mode = 'fugato' if self.original else mode
        self.panel.setVisible(self.mode=='fugato')
        self.index = 0
        self.generate(tempo=True, home=home)

    def use_preset(self):
        self.index = 0
        self.assign(self.forms, 0)
        self.assign(self.instrument, 0)
        self.generate(tempo=True)

    def edit_weights(self):
        i = self.selected
        d = Mixer(self, i, self.bank[i])
        if d.exec():
            self.bank[i] = d.rows
            self.settings.setValue(f'concert/{i}', json.dumps(d.rows))
            self.use_preset()

    def generate(self, tempo=False, previous=-1, home=None):
        self.listening.entry=None
        self.saved_tempo=None
        self.home = home
        self.queue.clear()
        self.cancel()
        self.stop()
        self.fraction = 0
        self.pcm = None
        seed = self.seed.value()
        name, author, era, meter, bpm, description = MODES[self.mode]
        classic = self.mode == 'fugato'
        self.form = 2
        if classic:
            fixed = self.forms.currentIndex()-1
            self.form, instrument, tonic = concert_choice(
                seed, self.bank[self.selected], previous, fixed if fixed >= 0 else None, self.index)
            if self.original and fixed < 0:
                self.home = tonic
            if not self.original:
                self.score = arrange(seed, self.form)
            name, bpm = FORMS[self.form], TEMPOS[self.form]
            if self.form != 2:
                description = 'New arrangement using the recovered key planner. Select a concert to draw forms and instruments by weight.'
            source = 'Disc presets' if BANK.exists() else 'Studio presets'
            self.edit.setToolTip(source+'  ·  Choose a form to edit its instrument mix')
        else:
            self.score = compose(self.mode, seed)
            instrument = 1
        self.instrument.setItemText(0, 'Weighted choice' if classic else 'Harpsichord (auto)')
        if self.instrument.currentIndex():
            instrument = self.instrument.currentIndex()-1
        self.patch = instrument
        self.programs = programs(instrument, self.form)
        if tempo:
            self.assign(self.bpm, bpm)
        if self.original:
            author, era = 'C.P.U. Bach', '3DO  ·  1994'
            if self.native:
                era = 'Classic  ·  1994'
        elif classic:
            author, era = 'Studio variations', 'Modern'
        self.over.setText(f'{author.upper()}    /    {era}')
        if not self.original:
            self.title.setText(score_title(name, self.score))
            self.about.setText(description)
            self.stats.setText(f'{INSTRUMENTS[instrument]}   ·   {len(self.score.decisions)} bars')
        else:
            key = (seed, self.form, self.home)
            if key in self.cache:
                self.finish_original(self.cache[key])
                return
            self.title.setText(name)
            self.about.setText('Composing… Switch composers to cancel.')
            self.busy(True)
            job = self.job = QProcess(self)
            job.setWorkingDirectory(str(HERE.parent))
            job.finished.connect(lambda code, status: self.completed(job, key, code))
            job.errorOccurred.connect(lambda error: self.failed(job, job.errorString())
                                      if error == QProcess.ProcessError.FailedToStart else None)
            python, module = ((sys.executable, 'partita.classic') if self.native else
                              (str(HERE.parent/'.venv/bin/python'), 'research.original'))
            job.start(python, ['-m', module, str(seed), str(self.form)] +
                      ([] if self.home is None else [str(self.home)]))
            return
        self.refresh()

    def busy(self, waiting):
        for widget in (self.play, self.export_button, self.cast_button, self.favorite, self.seekbar):
            widget.setEnabled(not waiting)
        self.waiting.setVisible(waiting)
        self.stage.setVisible(not waiting)
        self.detail.setVisible(not waiting)
        self.stats.setVisible(not waiting)
        self.play.setText('Composing…' if waiting else '▶   Play')

    def cancel(self):
        if self.job:
            old, self.job = self.job, None
            old.kill()
            old.waitForFinished(1000)
            old.deleteLater()
            self.busy(False)
            self.replay = False

    def failed(self, job, error):
        if self.job is job:
            self.job = None
            job.deleteLater()
            self.busy(False)
            self.replay = False
            self.switch('fugato')
            QMessageBox.warning(self, 'Composition incomplete',
                                'Returned to Studio variations.\n'+error[-400:])

    def completed(self, job, key, code):
        if self.job is not job:
            return
        if code:
            self.failed(job, bytes(job.readAllStandardError()).decode(errors='replace'))
            return
        doc = json.loads(bytes(job.readAllStandardOutput()))
        score = doc['score']
        score['notes'] = [Note(**n) for n in score['notes']]
        if len(self.cache) >= 12:
            del self.cache[next(iter(self.cache))]
        self.cache[key] = Score(**score)
        self.job = None
        job.deleteLater()
        self.busy(False)
        self.finish_original(self.cache[key])

    def finish_original(self, score):
        self.score = score
        if self.sound_settings.original and score.original_bpm:
            self.assign(self.bpm,score.original_bpm)
        if getattr(self,'saved_tempo',None) is not None:
            self.assign(self.bpm,self.saved_tempo)
            self.saved_tempo=None
        self.title.setText(f'{FORMS[self.form]} in {score.tonic}')
        source = 'Reconstructed C composer' if self.native else 'Original ARM composer'
        self.about.setText(source + ' with modern playback. The roll groups four beats per bar.')
        self.stats.setText(f'{INSTRUMENTS[self.patch]}   ·   {len(score.notes)} notes')
        self.refresh()
        if self.replay:
            self.replay = False
            self.toggle()

    def retime(self):
        self.stop()
        self.listening.entry=None
        self.pcm = None
        self.refresh()

    def new(self, checked=False, resume=False):
        play = resume or self.player is not None
        if self.listening.saver and not self.job:
            cached=self.listening.cached(advance=True)
            if cached:
                self.stop()
                self.queue.clear()
                self.listening.adopt(cached,None)
                if play:self.toggle()
                return
        self.assign(self.seed, (self.seed.value()+1+secrets.randbelow(65535))%65536)
        self.index = (self.index+1) % 48
        self.generate(tempo=self.mode=='fugato' and not self.forms.currentIndex(), previous=self.form)
        if play:
            if self.job:
                self.replay = True
            else:
                self.toggle()

    @property
    def seconds(self):
        return self.score.total*6000/(self.bpm.value()*PPQ*self.sound_settings.speed)

    def refresh(self):
        # The first Classic score may still be composing when the window opens.
        if self.job:
            return
        self.stage.display(self.score, self.view.currentIndex(), self.fraction)
        bar = min(len(self.score.decisions)-1, int(self.fraction*len(self.score.decisions)))
        for widget, text in [(self.detail, f'Bar {bar+1}    /    {self.score.decisions[bar]}'),
                             (self.elapsed, clock(self.seconds*self.fraction)),
                             (self.length, clock(self.seconds))]:
            if text != widget.text():
                widget.setText(text)
        if not self.seekbar.isSliderDown():
            self.assign(self.seekbar, round(10000*self.fraction))

    def slider(self, value):
        if not self.seekbar.isSliderDown():
            self.seek(value/10000)

    def seek(self, fraction):
        playing = self.player is not None
        self.stop()
        self.fraction = fraction
        self.listening.checkpoint(True)
        self.refresh()
        if playing:
            self.toggle()

    def restore_classic(self):
        if not self.enable_classic():
            return
        from .sound import Sound
        self.sound_settings = Sound()
        self.settings.setValue('sound', self.sound_settings.encode())
        self.assign(self.preset, 0)
        self.assign(self.forms, 3)       # Fugue
        self.assign(self.instrument, 2)  # Harpsichord
        self.switch('arm')

    def cast_dialog(self):
        from .cast import Output
        from .cast_dialog import choose
        if self.output:
            self.disconnect_cast()
            return
        device = choose(self)
        if device and not self.job:
            if self.player:
                self.toggle()
            self.output = Output(device)
            self.cast_button.setText('Stop casting')
            self.cast_button.setIcon(QIcon(str(HERE/'cast-on.svg')))
            self.cast_button.setToolTip(f'Casting to {self.output.name}')
            self.toggle()
            if not self.player:
                self.disconnect_cast()

    def disconnect_cast(self):
        if self.player:
            self.toggle()
        self.output.close()
        self.output = None
        self.cast_button.setText('Cast')
        self.cast_button.setIcon(QIcon(str(HERE/'cast.svg')))
        self.cast_button.setToolTip('Play on a Google Cast device')

    def sound_dialog(self):
        from .sound_dialog import edit_sound
        updated=edit_sound(self,self.sound_settings)
        if updated is None or updated==self.sound_settings:
            return
        playing=bool(self.player)
        if playing: self.toggle()
        changed=updated.original!=self.sound_settings.original
        self.sound_settings=updated
        self.settings.setValue('sound',updated.encode())
        self.pcm=None
        if changed and self.original and not self.job and self.score.original_bpm:
            self.assign(self.bpm,self.score.original_bpm if updated.original else TEMPOS[self.form])
        self.refresh()
        if playing: self.toggle()

    def sound(self):
        if self.pcm is None:
            self.pcm = audio.render(self.score, self.bpm.value(), self.programs,self.sound_settings)
        return self.pcm

    def toggle(self):
        if self.job:
            return
        if self.player:
            self.fraction = min(1, self.player.elapsed()/self.seconds)
            self.stop()
            self.refresh()
            return
        if self.fraction >= 1:
            self.fraction = 0
        try:
            pcm = self.sound()
            if self.output:
                from .cast import Player
                self.player = Player(self.output, self.title.text())
            else:
                self.player = audio.Player()
            if self.auto.isChecked() or self.queue:
                pcm=pcm[:-audio.RATE*audio.FRAME]
            self.boundary=len(pcm)/(audio.RATE*audio.FRAME)
            self.player.play(pcm, self.fraction*self.seconds)
        except (OSError, RuntimeError) as exc:
            self.stop()
            QMessageBox.warning(self, 'Unable to play', str(exc))
            return
        self.listening.started()
        self.play.setText('Ⅱ   Pause')
        self.timer.start()

    def stop(self):
        self.timer.stop()
        self.listening.discard()
        if self.player:
            self.listening.checkpoint(True)
            self.player.close()
            self.player = None
        self.play.setText('▶   Play')

    def pulse(self):
        if not self.player:
            return
        elapsed = self.player.elapsed()
        self.fraction = min(1, elapsed/self.seconds)
        if self.output and self.player.error:
            error = self.player.error
            self.disconnect_cast()
            QMessageBox.warning(self, 'Casting stopped', f'{error}\nPress Play to continue locally.')
            return
        self.listening.checkpoint()
        if self.listening.transition(elapsed):
            return
        if elapsed >= self.boundary:
            self.stop()
            if self.queue:
                self.load_saved(self.queue, play=True)
                return
            if self.auto.isChecked():
                self.new(resume=True)
                return
        if self.isVisible():
            self.refresh()

    def closeEvent(self,event):
        self.shutdown()
        super().closeEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()

    def export(self, kind):
        self.stop()
        suffix = '.mid' if kind == 'MIDI' else '.'+kind.lower()
        path, _ = QFileDialog.getSaveFileName(self, 'Export '+kind,
                  f'{self.title.text()} - {self.seed.value()}{suffix}', f'{kind} (*{suffix})')
        if not path:
            return
        if not path.lower().endswith(suffix):
            path += suffix
            if Path(path).exists() and QMessageBox.question(self, 'Replace file?', path) != QMessageBox.StandardButton.Yes:
                return
        try:
            if kind == 'MP4':
                from .qtvideo import save
                save(self, path, self.score, self.title.text(), INSTRUMENTS[self.patch],
                     self.bpm.value(), self.programs, self.sound_settings)
            elif kind=='MIDI':
                Path(path).write_bytes(midi.encode(self.score, self.bpm.value(), self.programs))
            else:
                audio.encode(path,kind,[self.sound()])
        except (OSError, RuntimeError) as exc:
            QMessageBox.warning(self,'Unable to export', str(exc))

    def save(self):
        if self.job:
            return
        item = ['arm' if self.original else self.mode, self.seed.value(), self.form, self.patch, self.bpm.value(),
                self.preset.currentIndex(), self.title.text(), self.home]
        if item not in self.saved:
            self.saved.insert(0,item)
            self.settings.setValue('classics', json.dumps(self.saved))
        self.classics()

    def classics(self):
        d = QDialog(self)
        d.setWindowTitle('Classics')
        d.resize(570,400)
        layout = QVBoxLayout(d)
        entries = QListWidget()
        layout.addWidget(label('Saved pieces  ·  Double-click to load' if self.saved else 'Use Save to Classics to keep a piece here.'))
        layout.addWidget(entries)
        for mode, seed, form, patch, bpm, preset, title, *_ in self.saved:
            prefix = ('Classic   ·   ' if self.native else '3DO   ·   ') if mode == 'arm' else ''
            entries.addItem(f'{prefix}{title}    ·    {INSTRUMENTS[patch]}    ·    {bpm} bpm    ·    #{seed}')
        entries.setCurrentRow(0)

        def remove(all_items=False):
            i = entries.currentRow()
            if i < 0:
                return
            msg = 'Remove every saved piece?' if all_items else 'Remove the selected piece?'
            if QMessageBox.question(d, 'Classics', msg) == QMessageBox.StandardButton.Yes:
                if all_items:
                    self.saved.clear()
                    entries.clear()
                else:
                    self.saved.pop(i)
                    entries.takeItem(i)
                self.settings.setValue('classics', json.dumps(self.saved))

        controls = row(layout)
        controls.addWidget(button('Remove', lambda: remove()))
        controls.addWidget(button('Clear all', lambda: remove(True)))
        controls.addStretch()
        controls.addWidget(button('Close',d.reject))
        controls.addWidget(button('Play all', lambda: d.done(2)))
        controls.addWidget(button('Load',d.accept,'primary'))
        entries.itemDoubleClicked.connect(d.accept)
        result = d.exec()
        if result == 2 and self.saved:
            self.auto.setChecked(False)
            self.load_saved(self.saved, play=True)
        elif result == 1 and entries.currentRow() >= 0:
            self.load_saved([self.saved[entries.currentRow()]])

    def load_saved(self, pieces, play=False):
        current, *rest = pieces
        mode, seed, form, patch, bpm, preset, _, *extra = current
        if mode == 'arm' and not (self.native or self.disc):
            QMessageBox.warning(self, 'Classics', 'This piece needs the original 3DO disc.')
            self.queue.clear()
            return
        for widget, value in [(self.seed,seed), (self.forms,form+1),
                              (self.instrument,patch+1), (self.preset,preset)]:
            self.assign(widget, value)
        self.switch(mode, extra[0] if extra else None)
        self.queue = rest
        if self.job:
            self.saved_tempo=bpm
        else:
            self.bpm.setValue(bpm)
        if play:
            if self.job:
                self.replay = True
            else:
                self.toggle()

    def shutdown(self):
        self.listening.close()
        self.queue.clear()
        self.cancel()
        self.stop()
        if self.output:
            self.disconnect_cast()
        self.settings.sync()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setApplicationName('Partita')
    app.setDesktopFileName(SERVICE)
    desktop = Desktop(Window)
    if desktop.start():
        sys.exit(app.exec())
