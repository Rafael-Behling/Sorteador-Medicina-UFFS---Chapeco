#!/usr/bin/env python3
"""CampeANATO - Sorteador de temas/números e painel de ranking (PyQt5)."""

import html
import random
import re
import sys
from pathlib import Path
from urllib.parse import quote, unquote

from PyQt5.QtCore import (
    QEasingCurve,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    QTimer,
    QUrl,
    pyqtProperty,
    pyqtSignal,
)
from PyQt5.QtGui import (
    QColor,
    QFont,
    QGuiApplication,
    QImageReader,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PyQt5.QtWidgets import (
    QApplication,
    QFrame,
    QGraphicsDropShadowEffect,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

try:
    from PyQt5.QtMultimedia import QSoundEffect
except Exception:
    QSoundEffect = None

BASE = Path(__file__).resolve().parent
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp"}


def natural_key(name):
    parts = re.split(r"(\d+)", name.lower())
    return [(0, int(part)) if part.isdigit() else (1, part) for part in parts]


def find_folder(names):
    for name in names:
        folder = BASE / name
        if folder.is_dir():
            return folder
    return None


def list_images(names):
    folder = find_folder(names)
    if folder is None:
        return []
    files = [path for path in folder.iterdir() if path.is_file() and path.suffix.lower() in IMAGE_EXTS]
    files.sort(key=lambda path: natural_key(path.name))
    return files


def read_name_overrides():
    path = BASE / "nomes_tipos.txt"
    names = []
    if path.exists():
        for raw in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            names.append(line)
    return names


def derive_theme_name(path):
    stem = path.stem
    stem = re.sub(r"^[0-9\s_\-\.]+", "", stem)
    stem = re.sub(r"[\s_\-\.]+$", "", stem)
    stem = re.sub(r"[_\-]+", " ", stem)
    stem = re.sub(r"\s+", " ", stem).strip()
    return stem


def theme_names(images):
    overrides = read_name_overrides()
    result = []
    for index, image in enumerate(images):
        name = overrides[index].strip() if index < len(overrides) else ""
        if not name:
            name = derive_theme_name(image) or f"Tema {index + 1}"
        result.append(name)
    return result


class State:
    def __init__(self):
        self.temas = []
        self.numeros = []
        self.nomes = []
        self.fundo = []
        self.drawn = []
        self.remaining = []
        self.groups = []
        self.next_gid = 1
        self.som_mudo = False
        self.reload_assets()
        self.load_progress()
        self.load_groups()
        self.som_mudo = self.read_mute()

    def reload_assets(self):
        self.temas = list_images(["TOPICOS", "TIPOS", "TOPIC", "TEMAS"])
        self.numeros = list_images(["NUMEROS", "NUMERO", "NÚMEROS", "NÃºMEROS"])
        self.fundo = list_images(["FUNDO", "FUNDOS", "BACKGROUND"])
        self.nomes = theme_names(self.temas)

    def load_progress(self):
        self.drawn = []
        path = BASE / "progresso.txt"
        if path.exists():
            for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
                match = re.search(r"(\d+)\s*,\s*(\d+)", line)
                if not match:
                    continue
                tema = int(match.group(1))
                numero = int(match.group(2))
                if tema < len(self.temas) and numero < len(self.numeros):
                    self.drawn.append((tema, numero))
        self.build_remaining()

    def save_progress(self):
        try:
            text = "".join(f"{tema},{numero}\n" for tema, numero in self.drawn)
            (BASE / "progresso.txt").write_text(text, encoding="utf-8")
        except OSError:
            pass

    def build_remaining(self):
        used = set(self.drawn)
        self.remaining = [
            (tema, numero)
            for tema in range(len(self.temas))
            for numero in range(len(self.numeros))
            if (tema, numero) not in used
        ]

    def total_pairs(self):
        return len(self.temas) * len(self.numeros)

    def draw(self):
        if not self.remaining:
            return None
        pair = random.choice(self.remaining)
        self.remaining.remove(pair)
        self.drawn.append(pair)
        self.save_progress()
        return pair

    def reset_draws(self):
        self.drawn = []
        self.save_progress()
        self.build_remaining()

    def load_groups(self):
        self.groups = []
        self.next_gid = 1
        path = BASE / "ranking.txt"
        if not path.exists():
            return
        for raw in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            line = raw.lstrip("\ufeff")
            if not line.strip() or line.startswith("#"):
                continue
            separator = line.rfind("|")
            if separator < 0:
                continue
            try:
                nome = unquote(line[:separator])
            except Exception:
                nome = line[:separator]
            try:
                pontos = int(line[separator + 1 :].strip())
            except ValueError:
                pontos = 0
            if pontos < 0:
                pontos = 0
            if nome:
                self.groups.append({"id": self.next_gid, "nome": nome, "pontos": pontos})
                self.next_gid += 1

    def save_groups(self):
        try:
            text = "".join(
                f"{quote(group['nome'], safe='')}|{group['pontos']}\n" for group in self.groups
            )
            (BASE / "ranking.txt").write_text(text, encoding="utf-8")
        except OSError:
            pass

    def find_group(self, gid):
        for group in self.groups:
            if group["id"] == gid:
                return group
        return None

    def ranking(self):
        return sorted(self.groups, key=lambda group: (-group["pontos"], group["id"]))

    def ranking_with_positions(self):
        ordered = self.ranking()
        result = []
        position = 1
        for index, group in enumerate(ordered):
            if index > 0 and group["pontos"] != ordered[index - 1]["pontos"]:
                position = index + 1
            result.append((position, group))
        return result

    def read_mute(self):
        path = BASE / "_som_mudo.txt"
        if path.exists():
            try:
                return path.read_text(encoding="utf-8", errors="replace").strip() == "1"
            except OSError:
                pass
        return False

    def save_mute(self):
        try:
            (BASE / "_som_mudo.txt").write_text("1\n" if self.som_mudo else "0\n", encoding="utf-8")
        except OSError:
            pass


class Sounds:
    FILES = {
        "spin": "som da roleta girando.wav",
        "question": "pergunta_trunc.wav",
        "bell": "sino.wav",
    }

    def __init__(self):
        self.effects = {}
        if QSoundEffect is None:
            return
        for key, filename in self.FILES.items():
            path = BASE / "SONS" / filename
            if not path.exists():
                continue
            try:
                effect = QSoundEffect()
                effect.setSource(QUrl.fromLocalFile(str(path)))
                effect.setVolume(1.0)
                self.effects[key] = effect
            except Exception:
                pass

    def play(self, key, muted=False):
        if muted:
            return
        effect = self.effects.get(key)
        if effect is None:
            return
        try:
            effect.stop()
            effect.play()
        except Exception:
            pass

    def stop(self, key):
        effect = self.effects.get(key)
        if effect is None:
            return
        try:
            effect.stop()
        except Exception:
            pass


APP_QSS = """
QWidget { color: #ffffff; font-family: 'Segoe UI', 'DejaVu Sans', sans-serif; }
QPushButton { border: none; color: #ffffff; font-weight: 700; font-size: 16px;
  padding: 11px 20px; border-radius: 10px;
  background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #2a7de1, stop:1 #0b4ea0); }
QPushButton:hover { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #3b8ef0, stop:1 #0c5cb8); }
QPushButton[small="true"] { font-size: 12px; padding: 8px 13px; border-radius: 8px; }
QPushButton[big="true"] { font-size: 26px; padding: 17px 56px; border-radius: 16px; }
QPushButton[ghost="true"] { background: rgba(255,255,255,30); border: 1px solid rgba(255,255,255,90); }
QPushButton[ghost="true"]:hover { background: rgba(255,255,255,61); }
QPushButton[green="true"] { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #2fae5a, stop:1 #177a38); }
QPushButton[green="true"]:hover { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #39c768, stop:1 #1c8f42); }
QPushButton:disabled { color: rgba(255,255,255,110); background: rgba(255,255,255,20);
  border: 1px solid rgba(255,255,255,40); }
QLineEdit { background: rgba(0,0,0,115); border: 2px solid rgba(255,255,255,77);
  color: #ffffff; border-radius: 9px; padding: 8px 12px; font-size: 15px; }
QLineEdit:focus { border-color: #2a7de1; }
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget > QWidget { background: transparent; }
QDialog, QMessageBox, QInputDialog { background: #101a2e; }
QMessageBox QLabel, QInputDialog QLabel { color: #ffffff; }
"""


def make_button(text, parent=None, small=False, big=False, ghost=False, green=False, slot=None):
    button = QPushButton(text, parent)
    button.setCursor(Qt.PointingHandCursor)
    button.setFocusPolicy(Qt.NoFocus)
    button.setProperty("small", small)
    button.setProperty("big", big)
    button.setProperty("ghost", ghost)
    button.setProperty("green", green)
    if slot is not None:
        button.clicked.connect(slot)
    return button


def make_label(text, parent=None, size=None, bold=False, color=None, spacing=None, align=None):
    label = QLabel(text, parent)
    label.setTextFormat(Qt.PlainText)
    label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
    font = label.font()
    if size is not None:
        font.setPixelSize(size)
    if bold:
        font.setBold(True)
    if spacing is not None:
        font.setLetterSpacing(QFont.AbsoluteSpacing, spacing)
    label.setFont(font)
    if color:
        label.setStyleSheet(f"color: {color};")
    if align is not None:
        label.setAlignment(align)
    return label


def fade_in(widget, duration=550):
    previous = getattr(widget, "_fade_animation", None)
    if previous is not None:
        previous.stop()
    effect = QGraphicsOpacityEffect(widget)
    effect.setOpacity(0.0)
    widget.setGraphicsEffect(effect)
    animation = QPropertyAnimation(effect, b"opacity", widget)
    animation.setDuration(duration)
    animation.setStartValue(0.0)
    animation.setEndValue(1.0)

    def finished():
        if widget.graphicsEffect() is effect:
            widget.setGraphicsEffect(None)

    animation.finished.connect(finished)
    animation.start()
    widget._fade_animation = animation


class Reel(QWidget):
    def __init__(self, images, parent=None):
        super().__init__(parent)
        self.images = list(images)
        self._pixmaps = []
        self._cache_key = None
        self._offset = 0.0
        self._seeded = False
        self._animation = None
        self._resize_timer = QTimer(self)
        self._resize_timer.setSingleShot(True)
        self._resize_timer.timeout.connect(self._after_resize)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setMinimumHeight(220)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def _get_offset(self):
        return self._offset

    def _set_offset(self, value):
        self._offset = float(value)
        self.update()

    offset = pyqtProperty(float, fget=_get_offset, fset=_set_offset)

    def _total(self):
        if not self._pixmaps:
            return 0
        return len(self._pixmaps) * max(1, self.height())

    def _after_resize(self):
        self._cache_key = None
        self.update()

    def invalidate(self):
        self._cache_key = None
        self.update()

    def _rebuild(self):
        if self._animation is not None and self._animation.state() == QPropertyAnimation.Running:
            return
        size = (max(1, self.width()), max(1, self.height()))
        if size == self._cache_key:
            return
        self._cache_key = size
        width, height = size
        pixmaps = []
        for path in self.images:
            pixmap = None
            try:
                reader = QImageReader(str(path))
                reader.setAutoTransform(True)
                source_size = reader.size()
                if source_size.isValid():
                    reader.setScaledSize(source_size.scaled(QSize(width, height), Qt.KeepAspectRatio))
                    image = reader.read()
                    if not image.isNull():
                        pixmap = QPixmap.fromImage(image)
            except Exception:
                pixmap = None
            if pixmap is None or pixmap.isNull():
                pixmap = QPixmap(str(path))
            if pixmap.isNull():
                pixmap = QPixmap(1, 1)
                pixmap.fill(Qt.transparent)
            if pixmap.width() > width or pixmap.height() > height:
                pixmap = pixmap.scaled(width, height, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            pixmaps.append(pixmap)
        self._pixmaps = pixmaps
        if not self._seeded and pixmaps:
            self._offset = float(random.randrange(len(pixmaps)) * height)
            self._seeded = True
        total = self._total()
        if total:
            self._offset %= total
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._pixmaps:
            self._resize_timer.start(180)

    def paintEvent(self, event):
        if not self._resize_timer.isActive():
            self._rebuild()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        rect = QRectF(self.rect())
        path = QPainterPath()
        path.addRoundedRect(rect, 16, 16)
        painter.setClipPath(path)
        painter.fillRect(rect, QColor(0, 0, 0, 97))
        height = self.height()
        count = len(self._pixmaps)
        if count and height > 0:
            total = count * height
            offset = self._offset % total
            first = int(offset // height)
            start = -(offset - first * height)
            index = 0
            while start + index * height < height:
                pixmap = self._pixmaps[(first + index) % count]
                x = (self.width() - pixmap.width()) / 2.0
                y = start + index * height + (height - pixmap.height()) / 2.0
                painter.drawPixmap(QPointF(x, y), pixmap)
                index += 1
        gradient = QLinearGradient(0, 0, 0, height)
        gradient.setColorAt(0.0, QColor(0, 0, 0, 115))
        gradient.setColorAt(0.22, QColor(0, 0, 0, 0))
        gradient.setColorAt(0.78, QColor(0, 0, 0, 0))
        gradient.setColorAt(1.0, QColor(0, 0, 0, 115))
        painter.fillRect(rect, gradient)
        painter.setClipping(False)
        pen = QPen(QColor(255, 255, 255, 71))
        pen.setWidth(2)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), 16, 16)

    def spin_to(self, index, duration, delay, callback):
        def begin():
            count = len(self._pixmaps)
            height = self.height()
            if not count or height <= 0:
                callback()
                return
            total = count * height
            current = self._offset % total
            target = (index % count) * height
            distance = (target - current) % total
            end = current + 3 * total + distance
            animation = QPropertyAnimation(self, b"offset", self)
            animation.setDuration(max(1, int(duration)))
            animation.setStartValue(current)
            animation.setEndValue(end)
            animation.setEasingCurve(QEasingCurve.OutCubic)

            def finished():
                self._offset = float(target)
                self.update()
                callback()

            animation.finished.connect(finished)
            self._animation = animation
            animation.start()

        if delay:
            QTimer.singleShot(int(delay), begin)
        else:
            begin()


class BoardPage(QWidget):
    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app = app
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 74, 40, 22)
        layout.setSpacing(8)

        reels = QHBoxLayout()
        reels.setSpacing(32)
        left = QVBoxLayout()
        right = QVBoxLayout()

        self.tema_title = make_label("TEMA", size=15, color="#d9dde6", spacing=5, align=Qt.AlignCenter)
        self.num_title = make_label(
            "NÚMERO DA PERGUNTA", size=15, color="#d9dde6", spacing=5, align=Qt.AlignCenter
        )
        self.tema_reel = Reel(app.state.temas)
        self.num_reel = Reel(app.state.numeros)
        self.cap_tema = make_label(" ", size=27, bold=True, align=Qt.AlignCenter)
        self.cap_tema.setMinimumHeight(40)
        self.cap_num = make_label(" ", size=27, bold=True, align=Qt.AlignCenter)
        self.cap_num.setMinimumHeight(40)

        left.addWidget(self.tema_title)
        left.addWidget(self.tema_reel, 1)
        left.addWidget(self.cap_tema)
        right.addWidget(self.num_title)
        right.addWidget(self.num_reel, 1)
        right.addWidget(self.cap_num)
        reels.addLayout(left, 1)
        reels.addLayout(right, 1)
        layout.addLayout(reels, 1)

        controls = QVBoxLayout()
        controls.setSpacing(10)
        self.draw_button = make_button(
            "SORTEAR", big=True, slot=lambda: self.app.projector.start_spin()
        )
        controls.addWidget(self.draw_button, 0, Qt.AlignHCenter)
        self.count_label = make_label("", size=15, color="#cfd6e4", align=Qt.AlignCenter)
        self.count_label.setMinimumHeight(22)
        controls.addWidget(self.count_label)
        layout.addLayout(controls)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.app.projector.start_spin()
        super().mousePressEvent(event)


class ConfigPage(QWidget):
    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app = app
        layout = QVBoxLayout(self)
        layout.setContentsMargins(60, 90, 60, 40)
        layout.addStretch(1)
        layout.addWidget(
            make_label("CONFIGURAR", size=52, bold=True, spacing=8, align=Qt.AlignCenter)
        )
        layout.addSpacing(18)
        self.message = make_label("", size=17, color="#d9dde6", align=Qt.AlignCenter)
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        layout.addStretch(1)

    def refresh(self):
        self.message.setText(
            "Coloque as imagens dos temas na pasta TOPICOS e as imagens dos números na pasta NUMEROS.\n\n"
            f"Encontrado agora → TOPICOS: {len(self.app.state.temas)} imagem(ns) | "
            f"NUMEROS: {len(self.app.state.numeros)} imagem(ns)."
        )


class ResultsPage(QWidget):
    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app = app
        self._timers = []
        self._pulse = None
        self._names = {}
        self._boxes = {}
        self._has_entry = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(30, 64, 30, 16)
        root.setSpacing(6)
        root.addWidget(
            make_label("RESULTADO FINAL", size=32, bold=True, spacing=4, align=Qt.AlignCenter)
        )
        self.reveal_label = make_label(
            " ", size=28, bold=True, color="#ffd34d", spacing=3, align=Qt.AlignCenter
        )
        self.reveal_label.setMinimumHeight(40)
        root.addWidget(self.reveal_label)

        self.podium = QWidget()
        self.podium.setFixedHeight(240)
        self.podium_layout = QHBoxLayout(self.podium)
        self.podium_layout.setContentsMargins(0, 0, 0, 0)
        self.podium_layout.setSpacing(16)
        root.addWidget(self.podium, 0)

        self.list_scroll = QScrollArea()
        self.list_scroll.setWidgetResizable(True)
        self.list_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list_host = QWidget()
        self.list_layout = QVBoxLayout(self.list_host)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(8)
        self.list_scroll.setWidget(self.list_host)
        root.addWidget(self.list_scroll, 1)

        self.final_label = make_label("", size=21, bold=True, align=Qt.AlignCenter)
        self.final_label.setWordWrap(True)
        root.addWidget(self.final_label)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(make_button("Repetir animação", ghost=True, slot=self.replay))
        buttons.addWidget(
            make_button("Voltar ao jogo", ghost=True, slot=lambda: self.app.projector.show_board())
        )
        buttons.addStretch(1)
        root.addLayout(buttons)

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def clear(self):
        self.stop_reveal()
        self._clear_layout(self.podium_layout)
        self._clear_layout(self.list_layout)
        self._names = {}
        self._boxes = {}
        self._has_entry = {}
        self.reveal_label.setText(" ")

    def stop_reveal(self):
        for timer in self._timers:
            timer.stop()
        self._timers = []
        if self._pulse is not None:
            self._pulse.stop()
            self._pulse = None

    def at(self, milliseconds, callback):
        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.timeout.connect(callback)
        timer.start(milliseconds)
        self._timers.append(timer)

    def render(self):
        self.clear()
        ordered = self.app.state.ranking_with_positions()
        cards = {
            1: "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #caa62b, stop:1 #8a6d10);",
            2: "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #b9bcc4, stop:1 #777b85);",
            3: "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #c07f36, stop:1 #7f4f1c);",
        }
        columns = [(2, 1, 110), (1, 0, 170), (3, 2, 90)]
        for place, ordered_index, height in columns:
            column = QWidget()
            column_layout = QVBoxLayout(column)
            column_layout.setContentsMargins(6, 0, 6, 0)
            column_layout.setSpacing(6)
            column_layout.addStretch(1)

            name_label = make_label("", size=19, bold=True, align=Qt.AlignCenter)
            name_label.setWordWrap(True)
            name_label.setMinimumHeight(28)
            name_label.setVisible(False)
            column_layout.addWidget(name_label, 0)

            box = QFrame()
            box.setFixedHeight(height)
            box.setProperty("podiumBox", True)
            box.setStyleSheet(
                'QFrame[podiumBox="true"] { border: 2px solid rgba(255,255,255,90);'
                " border-bottom: none; border-top-left-radius: 14px;"
                " border-top-right-radius: 14px; border-bottom-left-radius: 0;"
                " border-bottom-right-radius: 0; " + cards[place] + " }"
            )
            box_layout = QVBoxLayout(box)
            box_layout.setContentsMargins(6, 10, 6, 6)
            box_layout.setSpacing(2)
            medal = make_label(f"{place}º", size=32, bold=True, align=Qt.AlignCenter)
            points = make_label("", size=21, bold=True, align=Qt.AlignCenter)
            box_layout.addWidget(medal)
            box_layout.addWidget(points)
            box.setVisible(False)
            column_layout.addWidget(box, 0)

            self.podium_layout.addWidget(column, 1)
            entry = ordered[ordered_index] if len(ordered) > ordered_index else None
            if entry is not None:
                position, group = entry
                medal.setText(f"{position}º")
                name_label.setText(group["nome"])
                points.setText(str(group["pontos"]))
            self._names[place] = name_label
            self._boxes[place] = box
            self._has_entry[place] = entry is not None

        self._build_list(ordered)
        self._build_message(ordered)
        self.list_scroll.setVisible(False)
        self.final_label.setVisible(False)

    def _build_list(self, ordered):
        if not ordered:
            self.list_layout.addWidget(
                make_label(
                    "Nenhum grupo cadastrado.",
                    size=16,
                    color="#b8c0d0",
                    align=Qt.AlignCenter,
                )
            )
            self.list_layout.addStretch(1)
            return
        podium_styles = {
            1: "background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(255,196,0,77),"
            " stop:1 rgba(0,0,0,77)); border: 2px solid rgba(255,196,0,140);",
            2: "background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(192,192,192,66),"
            " stop:1 rgba(0,0,0,77)); border: 2px solid rgba(200,200,200,128);",
            3: "background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(205,127,50,66),"
            " stop:1 rgba(0,0,0,77)); border: 2px solid rgba(205,127,50,128);",
        }
        for position, group in ordered:
            row = QFrame()
            row.setFixedHeight(50)
            row.setProperty("rankRow", True)
            style = podium_styles.get(
                position, "background: rgba(0,0,0,97); border: 2px solid rgba(255,255,255,36);"
            )
            row.setStyleSheet('QFrame[rankRow="true"] { ' + style + " border-radius: 12px; }")
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(12, 6, 12, 6)
            row_layout.setSpacing(10)
            pos_label = make_label(f"{position}º", size=18, bold=True, color="#9fd0ff")
            pos_label.setFixedWidth(48)
            pos_label.setAlignment(Qt.AlignCenter)
            row_layout.addWidget(pos_label)
            name_label = make_label(group["nome"], size=17, bold=True)
            row_layout.addWidget(name_label, 1)
            points_label = make_label(str(group["pontos"]), size=21, bold=True, color="#ffd34d")
            points_label.setFixedWidth(70)
            points_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            row_layout.addWidget(points_label)
            self.list_layout.addWidget(row)
        self.list_layout.addStretch(1)

    def _build_message(self, ordered):
        if not ordered:
            self.final_label.setText("")
            return
        top_points = ordered[0][1]["pontos"]
        winners = [group["nome"] for _, group in ordered if group["pontos"] == top_points]
        if len(winners) > 1:
            text = "Parabéns aos vencedores: <b>" + html.escape(", ".join(winners)) + "</b>!"
        else:
            text = (
                "Parabéns ao grupo <b>"
                + html.escape(winners[0])
                + "</b>, campeão com "
                + str(top_points)
                + " pontos!"
            )
        self.final_label.setTextFormat(Qt.RichText)
        self.final_label.setText(text)

    def reveal(self):
        self.stop_reveal()

        def show_place(place):
            if not self._has_entry.get(place):
                return
            self._names[place].setVisible(True)
            self._boxes[place].setVisible(True)
            fade_in(self._names[place], 500)
            fade_in(self._boxes[place], 500)

        def third():
            self.reveal_label.setText("3º LUGAR")
            show_place(3)

        def second():
            self.reveal_label.setText("2º LUGAR")
            show_place(2)

        def champion():
            self.reveal_label.setText("CAMPEÃO!")
            show_place(1)

        def glow():
            box = self._boxes.get(1)
            if box is None or not box.isVisible():
                return
            effect = QGraphicsDropShadowEffect(box)
            effect.setOffset(0, 0)
            effect.setColor(QColor(255, 196, 0, 210))
            effect.setBlurRadius(18)
            box.setGraphicsEffect(effect)
            pulse = QPropertyAnimation(effect, b"blurRadius", box)
            pulse.setDuration(1200)
            pulse.setStartValue(14)
            pulse.setEndValue(50)
            pulse.setEasingCurve(QEasingCurve.InOutQuad)
            pulse.setLoopCount(-1)
            pulse.start()
            self._pulse = pulse

        def final_list():
            self.reveal_label.setText("CLASSIFICAÇÃO FINAL")
            self.list_scroll.setVisible(True)
            self.final_label.setVisible(True)
            fade_in(self.list_scroll, 550)
            fade_in(self.final_label, 550)

        self.at(450, third)
        self.at(1500, second)
        self.at(2550, champion)
        self.at(3100, glow)
        self.at(3600, final_list)

    def replay(self):
        self.render()
        self.reveal()


class ProjectorWindow(QWidget):
    spinning_changed = pyqtSignal(bool)

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.spinning = False
        self.clean = False
        self.is_full = False
        self._pending_spins = 0
        self._hint_timer = QTimer(self)
        self._hint_timer.setSingleShot(True)
        self.setWindowTitle("CampeANATO - Sorteador")
        self.setMinimumSize(900, 600)
        self.setObjectName("projectorRoot")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet("#projectorRoot { background: #0b1220; }")

        self.stack = QStackedWidget(self)
        self.stack.setStyleSheet("QStackedWidget { background: transparent; }")
        self.board = BoardPage(app, self)
        self.results = ResultsPage(app, self)
        self.config_page = ConfigPage(app, self)
        self.stack.addWidget(self.board)
        self.stack.addWidget(self.results)
        self.stack.addWidget(self.config_page)

        self.hud = QWidget(self)
        self.hud.setAttribute(Qt.WA_StyledBackground, True)
        self.hud.setStyleSheet("background: transparent;")
        hud_layout = QHBoxLayout(self.hud)
        hud_layout.setContentsMargins(20, 10, 14, 8)
        hud_layout.setSpacing(6)
        self.brand = make_label("CAMPEANATO • SORTEADOR", size=16, bold=True, spacing=2)
        self.hud_count = make_label("", size=13, color="#c3cad8")
        hud_layout.addWidget(self.brand)
        hud_layout.addWidget(self.hud_count)
        hud_layout.addStretch(1)
        self.som_button = make_button("Som: ON", small=True, ghost=True, slot=self.app.toggle_mute)
        self.final_button = make_button("Finalizar", small=True, slot=self.finalizar)
        self.panel_button = make_button("Painel", small=True, ghost=True, slot=self.app.show_panel)
        self.reset_button = make_button(
            "Reiniciar", small=True, ghost=True, slot=lambda: self.reset_all(True)
        )
        self.exit_button = make_button("Sair", small=True, ghost=True, slot=self.app.quit)
        for button in (
            self.som_button,
            self.final_button,
            self.panel_button,
            self.reset_button,
            self.exit_button,
        ):
            hud_layout.addWidget(button)

        self.hint = QLabel("", self)
        self.hint.setAlignment(Qt.AlignCenter)
        self.hint.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.hint.setStyleSheet(
            "background: rgba(0,0,0,158); color: #ffffff; border-radius: 16px;"
            " padding: 8px 16px; font-size: 14px;"
        )
        self.hint.hide()
        self._hint_timer.timeout.connect(self.hint.hide)

        self._background = QPixmap(str(app.state.fundo[0])) if app.state.fundo else QPixmap()
        self._background_scaled = None
        self._background_key = None

        self.config_page.refresh()
        if app.state.temas and app.state.numeros:
            self.stack.setCurrentWidget(self.board)
        else:
            self.stack.setCurrentWidget(self.config_page)
        self.update_counts()
        self.show_hint("Bem-vindo! Clique em SORTEAR ou pressione espaço.")

    def show_hint(self, text):
        self.hint.setText(text)
        self.hint.show()
        self.hint.adjustSize()
        self._position_hint()
        self.hint.raise_()
        self._hint_timer.start(2200)

    def _position_hint(self):
        self.hint.adjustSize()
        x = (self.width() - self.hint.width()) // 2
        y = self.height() - self.hint.height() - 24
        self.hint.move(max(10, x), max(10, y))

    def update_counts(self):
        state = self.app.state
        remaining = len(state.remaining)
        total = state.total_pairs()
        self.hud_count.setText(f"Restam: {remaining}")
        if remaining == 0:
            self.board.count_label.setStyleSheet("color: #ffd34d; font-weight: 700;")
            self.board.count_label.setText("FIM! Todas as combinações foram sorteadas. Use Reiniciar.")
        else:
            self.board.count_label.setStyleSheet("color: #cfd6e4;")
            self.board.count_label.setText(f"{remaining} de {total} combinações disponíveis")
        if not self.spinning:
            self.board.draw_button.setEnabled(remaining > 0)
            if remaining > 0:
                self.board.draw_button.setText("SORTEAR")

    def start_spin(self, from_panel=False):
        if self.spinning:
            return
        if from_panel and self.stack.currentWidget() is not self.board:
            self.show_board()
        if self.stack.currentWidget() is not self.board:
            return
        pair = self.app.state.draw()
        if pair is None:
            self.update_counts()
            self.show_hint("Todas as combinações foram sorteadas.")
            return
        tema, numero = pair
        self.spinning = True
        self.spinning_changed.emit(True)
        self.board.draw_button.setEnabled(False)
        self.board.draw_button.setText("Sorteando...")
        self.board.cap_tema.setText(" ")
        self.board.cap_num.setText(" ")
        self.board.count_label.setStyleSheet("color: #cfd6e4;")
        self.board.count_label.setText("Sorteando...")
        self.app.sounds.play("spin", muted=self.app.state.som_mudo)
        self._pending_spins = 2

        def one_done():
            self._pending_spins -= 1
            if self._pending_spins == 0:
                self.finish_spin(tema, numero)

        self.board.tema_reel.spin_to(tema, 12330, 0, one_done)
        self.board.num_reel.spin_to(numero, 12110, 220, one_done)

    def finish_spin(self, tema, numero):
        self.spinning = False
        self.spinning_changed.emit(False)
        name = (
            self.app.state.nomes[tema]
            if tema < len(self.app.state.nomes)
            else f"Tema {tema + 1}"
        )
        self.set_caption(self.board.cap_tema, name)
        self.set_caption(self.board.cap_num, f"Nº {numero + 1}")
        self.app.refresh_status()

    @staticmethod
    def set_caption(label, text):
        label.setText(text)
        fade_in(label, 550)

    def show_board(self):
        self.results.stop_reveal()
        self.stack.setCurrentWidget(self.board)
        self.update_counts()

    def finalizar(self):
        self.app.state.load_groups()
        if not self.app.state.groups:
            QMessageBox.information(self, "CampeANATO", "Nenhum grupo cadastrado no painel.")
            return
        self.results.render()
        self.stack.setCurrentWidget(self.results)
        self.results.reveal()
        self.update_counts()

    def replay_reveal(self):
        self.app.state.load_groups()
        if not self.app.state.groups:
            return
        self.results.render()
        self.stack.setCurrentWidget(self.results)
        self.results.reveal()

    def reset_all(self, ask):
        if self.spinning:
            return
        if ask:
            answer = QMessageBox.question(
                self,
                "CampeANATO",
                "Reiniciar todos os sorteios?\nAs combinações voltam a ficar disponíveis.",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return
        self.app.state.reset_draws()
        self.board.cap_tema.setText(" ")
        self.board.cap_num.setText(" ")
        self.show_board()
        self.app.refresh_status()

    def toggle_full(self):
        if self.is_full:
            self.showNormal()
            self.is_full = False
            self.show_hint("F11 para tela cheia")
        else:
            self.showFullScreen()
            self.is_full = True
            self.show_hint("TELA CHEIA • F11 para sair")
        self._apply_hud_visibility()
        QTimer.singleShot(120, self.refresh_layout)

    def toggle_clean(self):
        self.clean = not self.clean
        self._apply_hud_visibility()
        self.show_hint("MODO LIMPO • F10 para sair" if self.clean else "F10 para modo limpo")

    def _apply_hud_visibility(self):
        self.hud.setVisible(not self.is_full and not self.clean)

    def refresh_layout(self):
        self.board.tema_reel.invalidate()
        self.board.num_reel.invalidate()
        self._background_key = None
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.stack.setGeometry(self.rect())
        self.hud.setGeometry(0, 0, self.width(), 54)
        self.hud.raise_()
        if hasattr(self, "hint"):
            self.hint.raise_()
            self._position_hint()
        self._background_key = None
        self.repaint()

    def paintEvent(self, event):
        painter = QPainter(self)
        if not self._background.isNull():
            if self._background_key != self.size():
                self._background_scaled = self._background.scaled(
                    self.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
                )
                self._background_key = self.size()
            if self._background_scaled is not None:
                x = (self.width() - self._background_scaled.width()) // 2
                y = (self.height() - self._background_scaled.height()) // 2
                painter.drawPixmap(x, y, self._background_scaled)
        painter.fillRect(self.rect(), QColor(4, 10, 25, 148))

    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key_F11:
            self.toggle_full()
        elif key == Qt.Key_F10:
            self.toggle_clean()
        elif key == Qt.Key_Escape:
            if self.is_full:
                self.toggle_full()
            elif self.clean:
                self.toggle_clean()
        elif key in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            if self.stack.currentWidget() is self.board:
                self.start_spin()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        event.accept()
        QApplication.quit()


class PanelWindow(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.timer_remaining = 0
        self.timer_running = False
        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.tick_timer)
        self.bell_timer = QTimer(self)
        self.bell_timer.setSingleShot(True)
        self.bell_timer.timeout.connect(lambda: self.app.sounds.stop("bell"))
        self.tip_timer = QTimer(self)
        self.tip_timer.setSingleShot(True)
        self.tip_timer.timeout.connect(self._clear_tip)

        self.setWindowTitle("CampeANATO - Painel de Grupos")
        self.resize(1020, 800)
        self.setObjectName("panelRoot")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet("#panelRoot { background: #0b1220; }")

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        header = QWidget()
        header.setFixedHeight(56)
        header.setAttribute(Qt.WA_StyledBackground, True)
        header.setStyleSheet(
            "background: rgba(0,0,0,97); border-bottom: 1px solid rgba(255,255,255,26);"
        )
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(18, 8, 14, 8)
        header_layout.setSpacing(10)
        header_layout.addWidget(
            make_label("CAMPEANATO • PAINEL", size=15, bold=True, spacing=2)
        )
        self.status = make_label("", size=12, color="#c3cad8")
        header_layout.addWidget(self.status)
        header_layout.addStretch(1)
        self.som_button = make_button(
            "Som: ON", small=True, ghost=True, slot=self.app.toggle_mute
        )
        header_layout.addWidget(self.som_button)
        header_layout.addWidget(
            make_button("Abrir projetor", small=True, ghost=True, slot=self.app.show_projector)
        )
        header_layout.addWidget(make_button("Sair", small=True, ghost=True, slot=self.app.quit))
        root.addWidget(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        host = QWidget()
        content = QVBoxLayout(host)
        content.setContentsMargins(24, 18, 24, 22)
        content.setSpacing(14)
        scroll.setWidget(host)
        root.addWidget(scroll, 1)

        draw_box = QFrame()
        draw_box.setObjectName("drawBox")
        draw_box.setStyleSheet(
            "QFrame#drawBox { border-bottom: 1px solid rgba(255,255,255,26); }"
        )
        draw_layout = QHBoxLayout(draw_box)
        draw_layout.setContentsMargins(0, 0, 0, 16)
        draw_layout.setSpacing(8)
        draw_layout.addStretch(1)
        self.draw_button = make_button("SORTEAR", big=True, green=True, slot=self.sortear)
        draw_layout.addWidget(self.draw_button)
        draw_layout.addWidget(
            make_button(
                "Tela cheia (F11)",
                ghost=True,
                slot=lambda: self.app.projector.toggle_full(),
            )
        )
        draw_layout.addWidget(
            make_button(
                "Modo limpo (F10)",
                ghost=True,
                slot=lambda: self.app.projector.toggle_clean(),
            )
        )
        draw_layout.addWidget(
            make_button("Reiniciar sorteio", ghost=True, slot=self.reset_draws)
        )
        draw_layout.addStretch(1)
        content.addWidget(draw_box)

        timer_box = QFrame()
        timer_box.setObjectName("timerBox")
        timer_box.setStyleSheet(
            "QFrame#timerBox { border-bottom: 1px solid rgba(255,255,255,26); }"
        )
        timer_layout = QHBoxLayout(timer_box)
        timer_layout.setContentsMargins(0, 0, 0, 16)
        timer_layout.setSpacing(10)
        timer_layout.addStretch(1)
        timer_layout.addWidget(make_label("Tempo (segundos):", size=15, color="#d5dbe8"))
        self.tempo_input = QLineEdit("30")
        self.tempo_input.setFixedWidth(90)
        self.tempo_input.setAlignment(Qt.AlignCenter)
        self.tempo_input.returnPressed.connect(self.toggle_timer)
        self.tempo_input.editingFinished.connect(self.sync_timer_display)
        timer_layout.addWidget(self.tempo_input)
        self.timer_button = make_button("Iniciar tempo", green=True, slot=self.toggle_timer)
        timer_layout.addWidget(self.timer_button)
        self.timer_display = make_label("30", size=32, bold=True, color="#ffd34d")
        self.timer_display.setMinimumWidth(80)
        self.timer_display.setAlignment(Qt.AlignCenter)
        timer_layout.addWidget(self.timer_display)
        timer_layout.addStretch(1)
        content.addWidget(timer_box)

        self.pages = QStackedWidget()
        self.setup_page = QWidget()
        self.score_page = QWidget()
        self.pages.addWidget(self.setup_page)
        self.pages.addWidget(self.score_page)
        content.addWidget(self.pages, 1)

        setup_layout = QVBoxLayout(self.setup_page)
        setup_layout.setContentsMargins(0, 0, 0, 0)
        setup_layout.setSpacing(12)
        setup_layout.addWidget(
            make_label("CONFIGURAR GRUPOS", size=25, bold=True, spacing=3, align=Qt.AlignCenter)
        )
        row1 = QHBoxLayout()
        row1.addStretch(1)
        row1.addWidget(make_label("Quantidade de grupos:", size=15, color="#d5dbe8"))
        self.qtd_input = QLineEdit("3")
        self.qtd_input.setFixedWidth(90)
        self.qtd_input.setAlignment(Qt.AlignCenter)
        self.qtd_input.returnPressed.connect(self.create_groups)
        row1.addWidget(self.qtd_input)
        row1.addWidget(make_button("Criar", small=True, slot=self.create_groups))
        row1.addStretch(1)
        setup_layout.addLayout(row1)
        row2 = QHBoxLayout()
        row2.addStretch(1)
        row2.addWidget(make_label("Nome do grupo:", size=15, color="#d5dbe8"))
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Ex.: Grupo 1")
        self.name_input.setMinimumWidth(280)
        self.name_input.returnPressed.connect(self.add_group)
        row2.addWidget(self.name_input)
        row2.addWidget(make_button("Adicionar", small=True, slot=self.add_group))
        row2.addStretch(1)
        setup_layout.addLayout(row2)
        self.setup_list = QVBoxLayout()
        self.setup_list.setSpacing(8)
        setup_layout.addLayout(self.setup_list)
        setup_layout.addStretch(1)
        setup_layout.addWidget(
            make_button("INICIAR JOGO", big=True, green=True, slot=self.start_game),
            0,
            Qt.AlignHCenter,
        )

        score_layout = QVBoxLayout(self.score_page)
        score_layout.setContentsMargins(0, 0, 0, 0)
        score_layout.setSpacing(12)
        score_layout.addWidget(
            make_label("RANKING & PONTOS", size=25, bold=True, spacing=3, align=Qt.AlignCenter)
        )
        score_row1 = QHBoxLayout()
        score_row1.addStretch(1)
        score_row1.addWidget(make_label("Pontos por acerto:", size=15, color="#d5dbe8"))
        self.points_input = QLineEdit("10")
        self.points_input.setFixedWidth(90)
        self.points_input.setAlignment(Qt.AlignCenter)
        score_row1.addWidget(self.points_input)
        score_row1.addWidget(make_button("Editar grupos", small=True, ghost=True, slot=self.show_setup))
        score_row1.addStretch(1)
        score_layout.addLayout(score_row1)
        score_row2 = QHBoxLayout()
        score_row2.addStretch(1)
        score_row2.addWidget(make_button("Finalizar", green=True, slot=self.finalizar_game))
        score_row2.addWidget(
            make_button("Repetir animação", ghost=True, slot=self.replay_reveal)
        )
        score_row2.addWidget(
            make_button("Voltar ao sorteio", ghost=True, slot=self.back_to_draw)
        )
        score_row2.addWidget(make_button("Novo jogo (zerar)", ghost=True, slot=self.new_game))
        score_row2.addStretch(1)
        score_layout.addLayout(score_row2)
        self.score_list = QVBoxLayout()
        self.score_list.setSpacing(8)
        score_layout.addLayout(self.score_list)
        score_layout.addWidget(
            make_label(
                "Ao clicar em Finalizar, o pódio com suspense aparece na tela do projetor.",
                size=13,
                color="#b8c0d0",
                align=Qt.AlignCenter,
            )
        )
        score_layout.addStretch(1)

        self.tip = QLabel("", self)
        self.tip.setAlignment(Qt.AlignCenter)
        self.tip.setFixedHeight(26)
        self.tip.setStyleSheet("background: rgba(0,0,0,140); color: #e6ebf5; font-size: 13px;")
        root.addWidget(self.tip)

    def _clear_tip(self):
        self.tip.setText("")

    def show_tip(self, text):
        self.tip.setText(text)
        self.tip_timer.start(2000)

    def render_setup(self):
        self.clear_layout(self.setup_list)
        if not self.app.state.groups:
            self.setup_list.addWidget(
                make_label(
                    "Nenhum grupo ainda. Defina a quantidade e clique em Criar, ou adicione um por vez.",
                    size=15,
                    color="#b8c0d0",
                    align=Qt.AlignCenter,
                )
            )
            return
        for index, group in enumerate(self.app.state.groups):
            row = QFrame()
            row.setProperty("setupRow", True)
            row.setStyleSheet(
                'QFrame[setupRow="true"] { background: rgba(0,0,0,97);'
                " border: 2px solid rgba(255,255,255,36); border-radius: 12px; }"
            )
            row.setFixedHeight(54)
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(12, 6, 10, 6)
            row_layout.setSpacing(10)
            pos_label = make_label(str(index + 1), size=16, bold=True, color="#9fd0ff")
            pos_label.setFixedWidth(38)
            pos_label.setAlignment(Qt.AlignCenter)
            row_layout.addWidget(pos_label)
            edit = QLineEdit(group["nome"])
            edit.setStyleSheet(
                "QLineEdit { background: transparent; border: 1px solid transparent;"
                " font-size: 17px; padding: 4px 8px; }"
                " QLineEdit:focus { border: 1px solid #2a7de1; border-radius: 8px; }"
            )
            edit.editingFinished.connect(
                lambda gid=group["id"], field=edit: self.rename_group(gid, field.text())
            )
            row_layout.addWidget(edit, 1)
            row_layout.addWidget(
                make_button(
                    "remover",
                    small=True,
                    ghost=True,
                    slot=lambda gid=group["id"]: self.remove_group(gid),
                )
            )
            self.setup_list.addWidget(row)

    def render_score(self):
        self.clear_layout(self.score_list)
        ordered = self.app.state.ranking_with_positions()
        if not ordered:
            self.score_list.addWidget(
                make_label(
                    "Nenhum grupo cadastrado.",
                    size=15,
                    color="#b8c0d0",
                    align=Qt.AlignCenter,
                )
            )
            return
        podium_styles = {
            1: "background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(255,196,0,77),"
            " stop:1 rgba(255,255,255,8)); border: 2px solid rgba(255,196,0,140);",
            2: "background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(192,192,192,66),"
            " stop:1 rgba(255,255,255,8)); border: 2px solid rgba(200,200,200,128);",
            3: "background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(205,127,50,66),"
            " stop:1 rgba(255,255,255,8)); border: 2px solid rgba(205,127,50,128);",
        }
        for position, group in ordered:
            row = QFrame()
            row.setFixedHeight(54)
            row.setProperty("scoreRow", True)
            style = podium_styles.get(
                position, "background: rgba(255,255,255,13); border: 2px solid rgba(255,255,255,36);"
            )
            row.setStyleSheet('QFrame[scoreRow="true"] { ' + style + " border-radius: 12px; }")
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(12, 6, 10, 6)
            row_layout.setSpacing(10)
            pos_label = make_label(f"{position}º", size=18, bold=True, color="#9fd0ff")
            pos_label.setFixedWidth(48)
            pos_label.setAlignment(Qt.AlignCenter)
            row_layout.addWidget(pos_label)
            name_label = make_label(group["nome"], size=18, bold=True)
            row_layout.addWidget(name_label, 1)
            points_label = make_label(str(group["pontos"]), size=23, bold=True, color="#ffd34d")
            points_label.setFixedWidth(70)
            points_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            row_layout.addWidget(points_label)
            gid = group["id"]
            row_layout.addWidget(
                make_button("+", small=True, slot=lambda gid=gid: self.add_points(gid, 1))
            )
            row_layout.addWidget(
                make_button("−", small=True, ghost=True, slot=lambda gid=gid: self.add_points(gid, -1))
            )
            row_layout.addWidget(
                make_button(
                    "definir", small=True, ghost=True, slot=lambda gid=gid: self.define_points(gid)
                )
            )
            self.score_list.addWidget(row)

    def clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def validate_name(self, nome, ignore_id):
        if not nome:
            return "O nome do grupo não pode ficar vazio."
        lowered = nome.lower()
        for group in self.app.state.groups:
            if group["id"] != ignore_id and group["nome"].strip().lower() == lowered:
                return "Já existe um grupo com esse nome."
        return ""

    def refresh_lists(self):
        self.app.state.save_groups()
        self.render_setup()
        self.render_score()
        self.app.refresh_status()

    def add_group(self):
        nome = self.name_input.text().strip()
        error = self.validate_name(nome, None)
        if error:
            QMessageBox.warning(self, "CampeANATO", error)
            self.name_input.setFocus()
            return
        self.app.state.groups.append(
            {"id": self.app.state.next_gid, "nome": nome, "pontos": 0}
        )
        self.app.state.next_gid += 1
        self.name_input.clear()
        self.name_input.setFocus()
        self.refresh_lists()

    def create_groups(self):
        try:
            quantity = int(self.qtd_input.text().strip())
        except ValueError:
            quantity = -1
        if quantity < 1 or quantity > 30:
            QMessageBox.warning(
                self, "CampeANATO", "Informe uma quantidade entre 1 e 30 grupos."
            )
            return
        if self.app.state.groups:
            answer = QMessageBox.question(
                self,
                "CampeANATO",
                "Isso substitui os grupos atuais. Continuar?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return
        self.app.state.groups = [
            {"id": index + 1, "nome": f"Grupo {index + 1}", "pontos": 0}
            for index in range(quantity)
        ]
        self.app.state.next_gid = quantity + 1
        self.refresh_lists()

    def remove_group(self, gid):
        group = self.app.state.find_group(gid)
        if group is None:
            return
        answer = QMessageBox.question(
            self,
            "CampeANATO",
            f'Remover o grupo "{group["nome"]}"?',
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        self.app.state.groups = [
            item for item in self.app.state.groups if item["id"] != gid
        ]
        self.refresh_lists()

    def rename_group(self, gid, value):
        group = self.app.state.find_group(gid)
        if group is None:
            return
        nome = value.strip()
        error = self.validate_name(nome, gid)
        if error:
            QMessageBox.warning(self, "CampeANATO", error)
            self.render_setup()
            return
        group["nome"] = nome
        self.app.state.save_groups()
        self.render_score()
        self.app.refresh_status()

    def points_value(self):
        try:
            value = int(self.points_input.text().strip())
        except ValueError:
            return -1
        return value if value >= 0 else -1

    def add_points(self, gid, sign):
        value = self.points_value()
        if value < 0:
            QMessageBox.warning(self, "CampeANATO", "Valor de pontos inválido.")
            return
        group = self.app.state.find_group(gid)
        if group is None:
            return
        if sign < 0 and group["pontos"] - value < 0:
            QMessageBox.warning(
                self, "CampeANATO", "A pontuação não pode ficar negativa."
            )
            return
        group["pontos"] += sign * value
        self.app.state.save_groups()
        self.render_score()
        self.render_setup()
        self.app.refresh_status()

    def define_points(self, gid):
        group = self.app.state.find_group(gid)
        if group is None:
            return
        value, ok = QInputDialog.getInt(
            self,
            "Corrigir pontuação",
            f'Pontuação de "{group["nome"]}":',
            group["pontos"],
            0,
            1000000000,
        )
        if not ok:
            return
        group["pontos"] = value
        self.app.state.save_groups()
        self.render_score()
        self.render_setup()
        self.app.refresh_status()

    def show_setup(self):
        self.render_setup()
        self.pages.setCurrentWidget(self.setup_page)

    def show_score(self):
        self.render_score()
        self.pages.setCurrentWidget(self.score_page)

    def start_game(self):
        if not self.app.state.groups:
            QMessageBox.warning(
                self, "CampeANATO", "Cadastre pelo menos um grupo para iniciar."
            )
            return
        self.app.state.save_groups()
        self.show_score()

    def sortear(self):
        self.app.projector.start_spin(from_panel=True)

    def set_spinning(self, spinning):
        self.draw_button.setEnabled(not spinning)
        self.draw_button.setText("Sorteando..." if spinning else "SORTEAR")

    def finalizar_game(self):
        if not self.app.state.groups:
            QMessageBox.warning(self, "CampeANATO", "Cadastre pelo menos um grupo.")
            return
        self.app.state.save_groups()
        self.app.projector.finalizar()

    def replay_reveal(self):
        self.app.projector.replay_reveal()

    def back_to_draw(self):
        self.app.projector.show_board()

    def new_game(self):
        answer = QMessageBox.question(
            self,
            "CampeANATO",
            "Zerar a pontuação de todos os grupos?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        for group in self.app.state.groups:
            group["pontos"] = 0
        self.app.state.save_groups()
        self.render_setup()
        self.render_score()
        self.app.projector.show_board()
        self.app.refresh_status()

    def reset_draws(self):
        answer = QMessageBox.question(
            self,
            "CampeANATO",
            "Reiniciar o sorteio?\nTodas as combinações voltam a ficar disponíveis.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        self.app.state.reset_draws()
        self.app.projector.show_board()
        self.app.refresh_status()

    def sync_timer_display(self):
        if self.timer_running:
            return
        try:
            value = int(self.tempo_input.text().strip())
        except ValueError:
            return
        if 0 <= value <= 3600:
            self.timer_remaining = value
            self.update_timer_display()

    def update_timer_display(self):
        self.timer_display.setText(str(self.timer_remaining))
        if self.app.state.som_mudo:
            color = "#7d8594"
        elif self.timer_running:
            color = "#7cfc9b"
        else:
            color = "#ffd34d"
        self.timer_display.setStyleSheet(f"color: {color};")

    def toggle_timer(self):
        if self.timer_running:
            self.stop_timer()
        else:
            self.start_timer()

    def start_timer(self):
        try:
            value = int(self.tempo_input.text().strip())
        except ValueError:
            value = 0
        if value < 1 or value > 3600:
            QMessageBox.warning(
                self, "CampeANATO", "Informe um tempo em segundos (1 a 3600)."
            )
            return
        self.timer_remaining = value
        self.timer_running = True
        self.timer.start()
        self.timer_button.setText("Parar")
        self.update_timer_display()
        if value > 2:
            self.app.sounds.play("question", muted=self.app.state.som_mudo)
        else:
            self.play_bell(value * 1000)

    def play_bell(self, milliseconds):
        self.app.sounds.play("bell", muted=self.app.state.som_mudo)
        self.bell_timer.start(max(1, int(milliseconds)))

    def tick_timer(self):
        if not self.timer_running:
            return
        self.timer_remaining -= 1
        if self.timer_remaining == 2:
            self.app.sounds.stop("question")
            self.play_bell(2000)
        if self.timer_remaining <= 0:
            self.timer_remaining = 0
            self.stop_timer()
            return
        self.update_timer_display()

    def stop_timer(self):
        self.timer.stop()
        self.timer_running = False
        self.app.sounds.stop("question")
        self.app.sounds.stop("bell")
        self.bell_timer.stop()
        self.timer_button.setText("Iniciar tempo")
        self.update_timer_display()

    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key_F11:
            self.app.projector.toggle_full()
        elif key == Qt.Key_F10:
            self.app.projector.toggle_clean()
        elif key == Qt.Key_Space:
            self.sortear()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        event.accept()
        QApplication.quit()


class App:
    def __init__(self):
        self.state = State()
        self.sounds = Sounds()
        self.projector = ProjectorWindow(self)
        self.panel = PanelWindow(self)
        self.projector.spinning_changed.connect(self.panel.set_spinning)

    def set_mute(self, muted):
        self.state.som_mudo = bool(muted)
        self.state.save_mute()
        self.sync_sound_ui()

    def toggle_mute(self):
        self.set_mute(not self.state.som_mudo)

    def sync_sound_ui(self):
        label = "Som: OFF" if self.state.som_mudo else "Som: ON"
        self.projector.som_button.setText(label)
        self.panel.som_button.setText(label)
        self.panel.update_timer_display()

    def refresh_status(self):
        self.projector.update_counts()
        remaining = len(self.state.remaining)
        total = self.state.total_pairs()
        self.panel.status.setText(f"Restam {remaining} de {total} combinações")

    def show_panel(self):
        self.panel.show()
        self.panel.raise_()
        self.panel.activateWindow()

    def show_projector(self):
        self.projector.show()
        self.projector.raise_()

    def quit(self):
        QApplication.quit()

    def start(self):
        screens = QGuiApplication.screens()
        primary = QGuiApplication.primaryScreen()
        target = screens[1] if len(screens) > 1 else primary
        self.projector.setGeometry(target.availableGeometry())
        panel_geometry = primary.availableGeometry()
        width = min(1020, max(760, panel_geometry.width() - 80))
        height = min(800, max(560, panel_geometry.height() - 80))
        self.panel.resize(width, height)
        self.panel.move(
            panel_geometry.x() + (panel_geometry.width() - width) // 2,
            panel_geometry.y() + max(30, (panel_geometry.height() - height) // 2),
        )
        self.projector.show()
        self.panel.show()
        self.panel.raise_()
        self.sync_sound_ui()
        self.refresh_status()
        self.panel.sync_timer_display()
        if not self.state.groups:
            self.panel.show_setup()
        else:
            self.panel.show_score()
        if not self.state.temas or not self.state.numeros:
            QTimer.singleShot(300, self._warn_assets)

    def _warn_assets(self):
        QMessageBox.warning(
            self.projector,
            "CampeANATO",
            "Não encontrei imagens em TOPICOS e/ou NUMEROS.\n"
            "Coloque as imagens nessas pastas ao lado do sorteador.py.",
        )


def main():
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    app.setApplicationName("CampeANATO")
    app.setStyle("Fusion")
    app.setStyleSheet(APP_QSS)
    campe = App()
    campe.start()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
