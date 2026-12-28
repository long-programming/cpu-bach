"""Score, keyboard, gallery and note-driven geometric displays."""
from math import cos, sin, pi
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PyQt6.QtWidgets import QWidget

VIEWS = ('Musical analysis', 'In concert', 'Musical kaleidoscope', 'Picture gallery', 'Optical medley')
COLORS = ('#217666', '#c46c40', '#5761a0', '#b58c24')
NO = Qt.PenStyle.NoPen
CENTER = Qt.AlignmentFlag.AlignCenter


class Stage(QWidget):
    seek = pyqtSignal(float)

    def __init__(self):
        super().__init__()
        self.setMinimumSize(420, 210)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip('Click to seek to any point in the piece')
        self.dark = 0
        self.score = None
        self.view = self.position = 0
        self.cache = None
        self.pictures = []
        for folder in sorted(Path('/usr/share/wallpapers').glob('*/contents/images')):
            candidates = sorted(p for p in folder.glob('*x*.*')
                                if p.suffix.lower() in ('.jpg','.png','.webp') and
                                p.name.split('x')[0].isdigit() and 800 <= int(p.name.split('x')[0]) <= 1920)
            if candidates:
                self.pictures.append(candidates[0])

    def mousePressEvent(self, e):
        self.seek.emit(min(0.999, max(0, (e.position().x()-40)/(self.width()-56))))

    def display(self, score, view, fraction):
        if score is not self.score or view != self.view:
            self.cache = None
        self.score, self.view, self.position = score, view, fraction
        self.update()

    def resizeEvent(self, e):
        self.cache = None

    def paintEvent(self, event):
        if not self.score:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        box = QPainterPath()
        box.addRoundedRect(QRectF(self.rect()), 10, 10)
        p.setClipPath(box)
        w, h = self.width(), self.height()
        s = self.score
        t = self.position * s.total
        bar = int(t // s.bar)
        active = {n.pitch: n.voice for n in s.notes if n.start <= t < n.start+n.duration}
        mode = self.view if self.view != 4 else (bar//3)%4
        p.fillRect(self.rect(), QColor('#153b38'))
        if mode == 0:
            if self.cache is None:
                ratio = self.devicePixelRatioF()
                self.cache = QPixmap(round(w*ratio), round(h*ratio))
                self.cache.setDevicePixelRatio(ratio)
                self.cache.fill(QColor(('#fffcf5','#152c29','#000000')[self.dark]))
                q = QPainter(self.cache)
                self.roll(q, w, h)
                q.end()
            p.drawPixmap(0, 0, self.cache)
            x = 40 + (w-56)*self.position
            p.setPen(QPen(QColor('#dc764a'), 2))
            p.drawLine(QPointF(x, 30), QPointF(x, h-9))
            p.setBrush(QColor('#dc764a'))
            p.drawPolygon(QPolygonF([QPointF(x-4, 28), QPointF(x+4, 28), QPointF(x, 34)]))
        elif mode == 1:
            self.keyboard(p, w, h, active)
        elif mode == 3 and self.pictures:
            path = self.pictures[(s.seed + bar//3) % len(self.pictures)]
            if getattr(self, 'current', None) != (path,w,h):
                self.picture = QPixmap(str(path))
                self.current = (path,w,h)
                self.scaled = self.picture.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                      Qt.TransformationMode.SmoothTransformation)
            pic = self.scaled
            p.drawPixmap((w-pic.width())//2, (h-pic.height())//2, pic)
        else:
            self.rose(p, w, h, active)
        p.end()

    def roll(self, p, w, h):
        s = self.score
        p.setFont(QFont('Inter', 9))
        low, high = min(n.pitch for n in s.notes)-3, max(n.pitch for n in s.notes)+3
        dy = (h-52)/(high-low+1)
        dx = (w-56)/s.total
        for pitch in range(low, high+1):
            y = 36 + (high-pitch)*dy
            if pitch%12 == 0:
                p.setPen(QColor('#31504a' if self.dark else '#dcded4'))
                p.drawLine(36, round(y+dy/2), w-16, round(y+dy/2))
                p.setPen(QColor('#b5cdc6' if self.dark else '#627873'))
                p.drawText(QRectF(5,y-8+dy/2,30,16), CENTER, f'C{pitch//12-1}')
        for i in range(len(s.decisions)+1):
            x = 40+i*s.bar*dx
            strong = any(i == a for a, _ in s.sections)
            p.setPen(QColor(('#57756e' if strong else '#29433f') if self.dark else ('#b7c7bb' if strong else '#e9e7dd')))
            p.drawLine(round(x), 29, round(x), h-10)
            if i < len(s.decisions) and (strong or s.bar*dx >= 29 or i % (4 if s.bar*dx >= 7 else 8) == 0):
                p.setPen(QColor('#4b6761' if strong else '#828b84'))
                p.drawText(QRectF(x-12, 5, 24, 20), CENTER, str(i+1))
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(NO)
        for n in s.notes:
            p.setBrush(QColor((('#91d9c3','#ffb58d','#b2bdf3','#ffda80') if self.dark else COLORS)[n.voice%4]))
            p.drawRoundedRect(QRectF(40+n.start*dx, 36+(high-n.pitch)*dy,
                                     max(1.8,n.duration*dx-1), max(3, dy*.92)), 1.3, 1.3)

    def keyboard(self, p, w, h, active):
        p.setPen(QColor('#fffcf5'))
        p.setFont(QFont('Noto Serif', 19))
        names = 'C C♯ D E♭ E F F♯ G A♭ A B♭ B'.split()
        label = '     '.join(f'{names[k%12]}{k//12-1}' for k in sorted(active))
        p.drawText(QRectF(0, 0, w, h*.38), CENTER, label)
        whites = [n for n in range(24, 97) if n%12 in (0, 2, 4, 5, 7, 9, 11)]
        unit = (w-48)/len(whites)
        p.setPen(NO)
        for black in (False, True):
            for k in range(24, 97):
                if (k not in whites) != black:
                    continue
                x = 24+sum(n<k for n in whites)*unit
                col = COLORS[active[k]%4] if k in active else ('#122826' if black else '#fffaed')
                p.setBrush(QColor(col))
                p.drawRoundedRect(QRectF(x-(unit*.32 if black else 0), h*.38,
                                         unit*(.64 if black else .94), h*(.31 if black else .5)), 2, 2)

    def rose(self, p, w, h, active):
        p.translate(w/2, h/2)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for i, pitch in enumerate(sorted(active) or [48]):
            p.setPen(QPen(QColor(('#91d1ab','#f7b370','#c0bcfc','#fbdb80')[i%4]), 1.5))
            petals = pitch%8+3
            points = []
            for j in range(481):
                a = j*pi/240
                r = min(h,w)*(.25 + .2*cos(petals*a + pitch))
                points.append(QPointF(r*cos(a+i), r*sin(a+i)))
            p.drawPolyline(QPolygonF(points))
