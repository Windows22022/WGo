import os
import math
import random
import ctypes
import time
import winreg
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QRectF, QSize, QPoint, QPointF
from PyQt6.QtGui import (
    QFont, QColor, QPainter, QPainterPath, QPen, QCursor, QAction, QFontMetrics, QImage, QPixmap, QLinearGradient
)
from PyQt6.QtWidgets import (
    QWidget, QFrame, QLabel, QPushButton, QVBoxLayout, QHBoxLayout,
    QScrollArea, QTextEdit, QLineEdit, QMenu, QStackedWidget
)

def detect_system_dark():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            val, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            return val == 0
    except Exception:
        return True

def apply_dwm_titlebar_theme(widget, dark=True):
    try:
        hwnd = int(widget.winId())
        val = ctypes.c_int(1 if dark else 0)
        dwmapi = ctypes.windll.dwmapi
        res = dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(val), ctypes.sizeof(val))
        if res != 0:
            dwmapi.DwmSetWindowAttribute(hwnd, 19, ctypes.byref(val), ctypes.sizeof(val))
    except Exception:
        pass

def make_font(family, size_px, weight=None):
    f = QFont(family)
    f.setPixelSize(int(size_px))
    if weight == "bold":
        f.setBold(True)
    return f

def contrast_text_color(hex_color):
    c = QColor(hex_color)
    if not c.isValid():
        return "#ffffff"
    lum = 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()
    return "#111111" if lum > 165 else "#ffffff"

def _th(app, role, dark_fb, light_fb):
    fn = getattr(app, "theme_color", None)
    if fn is not None:
        val = fn(role)
        if val:
            return val
    return dark_fb if app.is_dark() else light_fb

class ObservableVar:
    def __init__(self, value=None):
        self._value = value
        self._callbacks = []

    def get(self):
        return self._value

    def set(self, value):
        changed = (self._value != value)
        self._value = value
        if changed:
            for cb in list(self._callbacks):
                try:
                    cb()
                except Exception:
                    pass

    def trace_add(self, mode, callback):
        if callback not in self._callbacks:
            self._callbacks.append(callback)

class RoundedFrame(QFrame):
    def __init__(self, app, parent=None, fg_color="transparent", border_color=None, border_width=0, corner_radius=0):
        super().__init__(parent)
        self._app = app
        self._fg_color = fg_color
        self._border_color = border_color
        self._border_width = border_width
        self._corner_radius = corner_radius
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.refresh_theme()

    def configure(self, fg_color=None, border_color=None, border_width=None, corner_radius=None):
        if fg_color is not None:
            self._fg_color = fg_color
        if border_color is not None:
            self._border_color = border_color
        if border_width is not None:
            self._border_width = border_width
        if corner_radius is not None:
            self._corner_radius = corner_radius
        self.refresh_theme()

    def refresh_theme(self):
        bg = self._app.tc(self._fg_color) if self._fg_color else "transparent"
        bc = self._app.tc(self._border_color) if self._border_color else "transparent"
        bw = self._border_width if self._border_color else 0
        self.setStyleSheet(
            f"RoundedFrame {{ background-color: {bg}; border: {bw}px solid {bc}; border-radius: {self._corner_radius}px; }}"
        )

class ThemedLabel(QLabel):
    clicked = pyqtSignal()

    def __init__(self, app, text="", parent=None, font_spec=("Segoe UI", 13), text_color=("#000000", "#ffffff"),
                 fg_color="transparent", corner_radius=0, pad_x=0, pad_y=0, align=Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                 wrap=False, cursor=None):
        super().__init__(text, parent)
        self._app = app
        self._text_color = text_color
        self._fg_color = fg_color
        self._corner_radius = corner_radius
        self._pad_x = pad_x
        self._pad_y = pad_y
        self.setFont(make_font(*font_spec))
        self.setAlignment(align)
        self.setWordWrap(wrap)
        if cursor == "hand2":
            self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.refresh_theme()

    def configure(self, text=None, text_color=None, fg_color=None, font=None):
        if text is not None:
            self.setText(text)
        if text_color is not None:
            self._text_color = text_color
        if fg_color is not None:
            self._fg_color = fg_color
        if font is not None:
            self.setFont(make_font(*font))
        self.refresh_theme()

    def refresh_theme(self):
        tc = self._app.tc(self._text_color)
        bg = self._app.tc(self._fg_color) if self._fg_color else "transparent"
        self.setStyleSheet(
            f"QLabel {{ color: {tc}; background-color: {bg}; border-radius: {self._corner_radius}px; "
            f"padding: {self._pad_y}px {self._pad_x}px; border: none; }}"
        )

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

class HoverIconLabel(QLabel):
    def __init__(self, app, text, font_spec, hover_text_color, default_text_color="#555555",
                 command=None, width=44, height=44, corner_radius=10, parent=None,
                 icon_path=None, icon_size=26):
        super().__init__(text, parent)
        self._app = app
        self._hover_text_color = hover_text_color
        self._default_text_color = default_text_color
        self._command = command
        self._corner_radius = corner_radius
        self._hovered = False
        self._icon_size = int(icon_size)
        self._icon_img = None
        self._tinted_cache = {}
        if icon_path and os.path.exists(icon_path):
            img = QImage(icon_path)
            if not img.isNull():
                self._icon_img = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
                self.setText("")
        if self._icon_img is None:
            self.setFont(make_font(*font_spec))
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedSize(width, height)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.refresh_theme()

    def _get_tinted_pixmap(self, color_hex):
        pix = self._tinted_cache.get(color_hex)
        if pix is not None:
            return pix
        sz = self._icon_size
        scaled = self._icon_img.scaled(
            sz, sz, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
        )
        tinted = QImage(scaled.size(), QImage.Format.Format_ARGB32_Premultiplied)
        tinted.fill(Qt.GlobalColor.transparent)
        p = QPainter(tinted)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        p.drawImage(0, 0, scaled)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        p.fillRect(tinted.rect(), QColor(color_hex))
        p.end()

        pix = QPixmap.fromImage(tinted)
        if len(self._tinted_cache) > 16:
            self._tinted_cache.clear()
        self._tinted_cache[color_hex] = pix
        return pix

    def refresh_theme(self):
        if self._hovered:
            bg = self._app.tc(("#e1e1e1", "#222228"))
            tc_raw = self._hover_text_color() if callable(self._hover_text_color) else self._hover_text_color
            tc = self._app.tc(tc_raw)
        else:
            bg = "transparent"
            tc_raw = self._default_text_color() if callable(self._default_text_color) else self._default_text_color
            tc = self._app.tc(tc_raw)
        self.setStyleSheet(
            f"QLabel {{ background-color: {bg}; color: {tc}; border-radius: {self._corner_radius}px; border: none; }}"
        )
        if self._icon_img is not None:
            self.setPixmap(self._get_tinted_pixmap(tc))

    def enterEvent(self, event):
        self._hovered = True
        self.refresh_theme()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.refresh_theme()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._command:
            self._command()
        super().mousePressEvent(event)

class StyledButton(QPushButton):
    def __init__(self, app, text="", command=None, parent=None,
                 fg_color="transparent", hover_color=("#e5e5e5", "#1a1a1a"),
                 border_width=0, border_color="transparent",
                 text_color=("#000000", "#ffffff"), text_color_disabled=None,
                 height=36, width=None, corner_radius=8,
                 font_spec=("Segoe UI", 13), state="normal"):
        super().__init__(text, parent)
        self._app = app
        self._command = None
        self._fg_color = fg_color
        self._hover_color = hover_color
        self._border_width = border_width
        self._border_color = border_color
        self._text_color = text_color
        self._text_color_disabled = text_color_disabled
        self._corner_radius = corner_radius
        self.setFont(make_font(*font_spec))
        if height:
            self.setFixedHeight(height)
        if width:
            self.setFixedWidth(width)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.clicked.connect(self._on_clicked)
        self._command = command
        self.setEnabled(state != "disabled")
        self.refresh_theme()

    def _on_clicked(self):
        if self._command and self.isEnabled():
            self._command()

    def configure(self, text=None, command=None, fg_color=None, hover_color=None,
                  border_width=None, border_color=None, text_color=None,
                  text_color_disabled=None, font=None, state=None):
        if text is not None:
            self.setText(text)
        if command is not None:
            self._command = command
        if fg_color is not None:
            self._fg_color = fg_color
        if hover_color is not None:
            self._hover_color = hover_color
        if border_width is not None:
            self._border_width = border_width
        if border_color is not None:
            self._border_color = border_color
        if text_color is not None:
            self._text_color = text_color
        if text_color_disabled is not None:
            self._text_color_disabled = text_color_disabled
        if font is not None:
            self.setFont(make_font(*font))
        if state is not None:
            enabled = (state != "disabled")
            self.setEnabled(enabled)
            self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor if enabled else Qt.CursorShape.ArrowCursor))
        self.refresh_theme()

    def refresh_theme(self):
        bg = self._app.tc(self._fg_color)
        hov = self._app.tc(self._hover_color)
        bc = self._app.tc(self._border_color)
        tc = self._app.tc(self._text_color)
        tcd = self._app.tc(self._text_color_disabled) if self._text_color_disabled else tc
        bw = self._border_width
        cr = self._corner_radius
        border_css = f"{bw}px solid {bc}" if bw > 0 else "none"
        self.setStyleSheet(
            f"QPushButton {{ background-color: {bg}; color: {tc}; border: {border_css}; border-radius: {cr}px; padding: 0px 8px 2px 8px; }}"
            f"QPushButton:hover {{ background-color: {hov}; }}"
            f"QPushButton:pressed {{ background-color: {hov}; padding: 1px 8px 1px 8px; }}"
            f"QPushButton:disabled {{ background-color: {bg}; color: {tcd}; border: {border_css}; }}"
        )

class _DropdownPopup(QWidget):
    closed = pyqtSignal()

    def __init__(self, app, owner, values, current_value, fg_color, hover_color, text_color, accent_color, on_select):
        super().__init__(owner, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._app = app
        self._owner = owner
        self._on_select = on_select

        outer_lay = QVBoxLayout(self)
        outer_lay.setContentsMargins(0, 0, 0, 0)

        frame = RoundedFrame(app, self, fg_color=fg_color, border_color=("#c0c0c0", "#2a2a2a"), border_width=1, corner_radius=10)
        f_lay = QVBoxLayout(frame)
        f_lay.setContentsMargins(4, 4, 4, 4)
        f_lay.setSpacing(0)

        scroll = SmoothScrollArea(app, frame, thumb_color=("#b0b0b0", "#2f2f2f"), hover_color=accent_color)
        content = QWidget(scroll)
        content.setStyleSheet("background: transparent;")
        c_lay = QVBoxLayout(content)
        c_lay.setContentsMargins(2, 2, 2, 2)
        c_lay.setSpacing(2)

        hov_c = app.tc(hover_color)
        txt_c = app.tc(text_color)
        acc_c = app.tc(accent_color)
        sel_bg = app.tc(("#d0d0d0", "#242428"))
        sep_c = app.tc(("#c8c8d2", "#26262e"))
        hdr_c = app.tc(("#6e6e7c", "#70707e"))
        selected_btn = None
        total_h = 12

        for idx, val in enumerate(values):
            if isinstance(val, tuple) and len(val) == 2 and val[0] == "__section__":
                if idx > 0:
                    line = QFrame(content)
                    line.setFixedHeight(1)
                    line.setStyleSheet(f"background-color: {sep_c}; border: none; margin: 2px 6px;")
                    c_lay.addWidget(line)
                    total_h += 5
                lbl = QLabel(str(val[1]), content)
                lbl.setFont(make_font("Segoe UI", 10, "bold"))
                lbl.setFixedHeight(22)
                lbl.setStyleSheet(f"color: {hdr_c}; background: transparent; padding: 2px 10px 0px 10px; border: none;")
                c_lay.addWidget(lbl)
                total_h += 24
                continue
            btn = QPushButton(val, content)
            btn.setFont(make_font("Segoe UI", 13, "bold" if val == current_value else None))
            btn.setFixedHeight(30)
            btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            if val == current_value:
                selected_btn = btn
                btn.setStyleSheet(
                    f"QPushButton {{ background-color: {sel_bg}; color: {acc_c}; border: none; border-radius: 6px; text-align: left; padding: 0px 10px; }}"
                    f"QPushButton:hover {{ background-color: {hov_c}; }}"
                )
            else:
                btn.setStyleSheet(
                    f"QPushButton {{ background-color: transparent; color: {txt_c}; border: none; border-radius: 6px; text-align: left; padding: 0px 10px; }}"
                    f"QPushButton:hover {{ background-color: {hov_c}; }}"
                )
            btn.clicked.connect(lambda checked=False, v=val: self._pick(v))
            c_lay.addWidget(btn)
            total_h += 32

        scroll.setWidget(content)
        f_lay.addWidget(scroll)
        outer_lay.addWidget(frame)

        popup_h = min(260, max(44, total_h))
        popup_w = owner.width()
        self.setFixedSize(popup_w, popup_h)

        if selected_btn is not None:
            QTimer.singleShot(0, lambda: scroll.ensureWidgetVisible(selected_btn, 0, 20))

    def _pick(self, val):
        self.close()
        self._on_select(val)

    def hideEvent(self, event):
        super().hideEvent(event)
        self.closed.emit()

class OptionMenuWidget(QWidget):
    def __init__(self, app, values, variable, command=None, parent=None,
                 fg_color=("#e5e5e5", "#1a1a1a"), text_color=("#000000", "#ffffff"),
                 button_color="#2eb82e", button_hover_color="#248f24",
                 dropdown_fg_color=("#dcdcdc", "#1a1a1a"), dropdown_hover_color=("#cfcfcf", "#252525"),
                 corner_radius=10, height=38, width=None, font_spec=("Segoe UI", 13)):
        super().__init__(parent)
        self._app = app
        self._values = list(values) if values else [""]
        self._variable = variable
        self._command = command
        self._fg_color = fg_color
        self._text_color = text_color
        self._button_color = button_color
        self._button_hover_color = button_hover_color
        self._dropdown_fg_color = dropdown_fg_color
        self._dropdown_hover_color = dropdown_hover_color
        self._corner_radius = corner_radius
        self._font = make_font(*font_spec)
        self._hovered = False
        self._enabled = True
        self._is_open = False
        self._popup = None
        self._last_close_time = 0.0
        self.setFixedHeight(height)
        if width:
            self.setFixedWidth(width)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setMouseTracking(True)
        self._variable.trace_add("write", self.update)

    def get(self):
        return self._variable.get()

    def set(self, val):
        self._variable.set(val)
        self.update()

    def configure(self, values=None, fg_color=None, text_color=None, button_color=None,
                  button_hover_color=None, state=None):
        if values is not None:
            self._values = list(values) if values else [""]
        if fg_color is not None:
            self._fg_color = fg_color
        if text_color is not None:
            self._text_color = text_color
        if button_color is not None:
            self._button_color = button_color
        if button_hover_color is not None:
            self._button_hover_color = button_hover_color
        if state is not None:
            self._enabled = (state != "disabled")
            self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor if self._enabled else Qt.CursorShape.ArrowCursor))
        self.update()

    def refresh_theme(self):
        self.update()

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if not self._enabled or event.button() != Qt.MouseButton.LeftButton:
            return
        if self._is_open and self._popup is not None:
            self._popup.close()
            return
        if time.monotonic() - self._last_close_time < 0.25:
            return

        self._is_open = True
        self.update()

        popup = _DropdownPopup(
            self._app, self, self._values, self._variable.get(),
            self._dropdown_fg_color, self._dropdown_hover_color,
            self._text_color, self._button_color, self._select
        )
        self._popup = popup
        popup.closed.connect(self._on_popup_closed)

        below = self.mapToGlobal(QPoint(0, self.height() + 4))
        above = self.mapToGlobal(QPoint(0, -popup.height() - 4))
        screen = self.screen()
        if screen is not None:
            avail = screen.availableGeometry()
            if below.y() + popup.height() <= avail.bottom():
                pos = below
            else:
                pos = above
        else:
            pos = below

        popup.move(pos)
        popup.show()

    def _on_popup_closed(self):
        self._is_open = False
        self._popup = None
        self._last_close_time = time.monotonic()
        self.update()

    def _select(self, val):
        self._variable.set(val)
        self.update()
        if self._command:
            self._command(val)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        r = self._corner_radius
        cap_w = min(36, h)

        outer_path = QPainterPath()
        outer_path.addRoundedRect(QRectF(0, 0, w, h), r, r)
        p.setClipPath(outer_path)

        p.fillRect(QRectF(0, 0, w, h), QColor(self._app.tc(self._fg_color)))

        btn_col_str = self._app.tc(self._button_hover_color if (self._hovered and self._enabled) else self._button_color)
        p.fillRect(QRectF(w - cap_w, 0, cap_w, h), QColor(btn_col_str))

        cx = w - cap_w / 2.0
        cy = h / 2.0
        chev = QPainterPath()
        if self._is_open:
            chev.moveTo(cx - 2.2, cy - 5.0)
            chev.lineTo(cx + 2.8, cy)
            chev.lineTo(cx - 2.2, cy + 5.0)
        else:
            chev.moveTo(cx - 5.0, cy - 2.2)
            chev.lineTo(cx, cy + 2.8)
            chev.lineTo(cx + 5.0, cy - 2.2)
        chev_col = contrast_text_color(btn_col_str) if self._enabled else "#888888"
        pen = QPen(QColor(chev_col), 2.2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.drawPath(chev)

        p.setFont(self._font)
        p.setPen(QColor(self._app.tc(self._text_color)))
        text_rect = QRectF(14, 0, w - cap_w - 18, h)
        elided = p.fontMetrics().elidedText(str(self._variable.get() or ""), Qt.TextElideMode.ElideRight, int(text_rect.width()))
        p.drawText(text_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, elided)
        p.end()

class ToggleSwitch(QWidget):
    def __init__(self, app, text, variable, command=None, parent=None,
                 font_size=13, progress_color="#2eb82e", onvalue=True, offvalue=False):
        super().__init__(parent)
        self._app = app
        self._text = text
        self._variable = variable
        self._command = command
        self._progress_color = progress_color
        self._onvalue = onvalue
        self._offvalue = offvalue
        self._font = make_font("Segoe UI", font_size, "bold")
        self._hovered = False
        self._anim_pos = 1.0 if self._is_checked() else 0.0
        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(12)
        self._anim_timer.timeout.connect(self._step_anim)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setFixedHeight(24)
        self._variable.trace_add("write", self._on_var_changed)

    def _is_checked(self):
        return self._variable.get() == self._onvalue

    def _on_var_changed(self):
        target = 1.0 if self._is_checked() else 0.0
        if getattr(self._app, "no_animation_var", None) and self._app.no_animation_var.get():
            self._anim_pos = target
            self.update()
        else:
            if not self._anim_timer.isActive():
                self._anim_timer.start()

    def _step_anim(self):
        target = 1.0 if self._is_checked() else 0.0
        diff = target - self._anim_pos
        step = 0.20
        if abs(diff) <= step:
            self._anim_pos = target
            self._anim_timer.stop()
        else:
            self._anim_pos += step if diff > 0 else -step
        self.update()

    def configure(self, progress_color=None):
        if progress_color is not None:
            self._progress_color = progress_color
        self.update()

    def refresh_theme(self):
        self.update()

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            new_val = self._offvalue if self._is_checked() else self._onvalue
            self._variable.set(new_val)
            if self._command:
                self._command()
        super().mousePressEvent(event)

    def sizeHint(self):
        w = 33 + 10 + QFontMetrics(self._font).horizontalAdvance(self._text) + 6
        return QSize(w, 24)

    def minimumSizeHint(self):
        return self.sizeHint()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        switch_w = 33
        track_h = 12
        knob_d = 18
        ty = (self.height() - track_h) / 2.0
        ky = (self.height() - knob_d) / 2.0

        off_col = QColor(self._app.tc(("#939BA2", "#4A4D50")))
        on_col = QColor(self._app.tc(self._progress_color))
        t = max(0.0, min(1.0, self._anim_pos))
        r = int(off_col.red() + (on_col.red() - off_col.red()) * t)
        g = int(off_col.green() + (on_col.green() - off_col.green()) * t)
        b = int(off_col.blue() + (on_col.blue() - off_col.blue()) * t)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(r, g, b))
        p.drawRoundedRect(QRectF(1.0, ty, switch_w - 2.0, track_h), track_h / 2.0, track_h / 2.0)

        kx = (switch_w - knob_d) * t
        if self._hovered:
            knob_col = QColor(self._app.tc(("#202020", "#FFFFFF")))
        else:
            knob_col = QColor(self._app.tc(("#363636", "#D5D9DE")))
        p.setBrush(knob_col)
        p.drawEllipse(QRectF(kx, ky, knob_d, knob_d))

        p.setFont(self._font)
        p.setPen(QColor(self._app.tc(("#1a1a1a", "#dce4ee"))))
        p.drawText(QRectF(switch_w + 10, 0, self.width() - switch_w - 10, self.height()),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self._text)
        p.end()

class StyledCheckBox(QWidget):
    def __init__(self, app, text, variable, command=None, parent=None,
                 fg_color="#2eb82e", hover_color="#248f24", font_size=12):
        super().__init__(parent)
        self._app = app
        self._text = text
        self._variable = variable
        self._command = command
        self._fg_color = fg_color
        self._hover_color = hover_color
        self._text_color = ("#1a1a1a", "#ffffff")
        self._font = make_font("Segoe UI", font_size)
        self._enabled = True
        self._hovered = False
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setFixedHeight(26)
        self._variable.trace_add("write", self.update)

    def configure(self, fg_color=None, hover_color=None, state=None, text_color=None):
        if fg_color is not None:
            self._fg_color = fg_color
        if hover_color is not None:
            self._hover_color = hover_color
        if text_color is not None:
            self._text_color = text_color
        if state is not None:
            self._enabled = (state != "disabled")
            self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor if self._enabled else Qt.CursorShape.ArrowCursor))
        self.update()

    def refresh_theme(self):
        self.update()

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if self._enabled and event.button() == Qt.MouseButton.LeftButton:
            self._variable.set(not bool(self._variable.get()))
            if self._command:
                self._command()
        super().mousePressEvent(event)

    def sizeHint(self):
        w = 24 + 8 + QFontMetrics(self._font).horizontalAdvance(self._text) + 6
        return QSize(w, 26)

    def minimumSizeHint(self):
        return self.sizeHint()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        box = 24
        by = (self.height() - box) / 2.0
        checked = bool(self._variable.get())

        if checked:
            col = self._hover_color if (self._hovered and self._enabled) else self._fg_color
            if not self._enabled:
                col = ("#b5b5b5", "#3a3a3a")
            col_str = self._app.tc(col)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(col_str))
            p.drawRoundedRect(QRectF(0, by, box, box), 6, 6)
            path = QPainterPath()
            path.moveTo(6.2, by + 12.4)
            path.lineTo(10.2, by + 16.4)
            path.lineTo(17.8, by + 8.0)
            chk_col = contrast_text_color(col_str)
            pen = QPen(QColor(chk_col), 2.8)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)
        else:
            bcol = self._app.tc(("#3E454A", "#949A9F") if self._enabled else ("#b5b5b5", "#3a3a3a"))
            p.setPen(QPen(QColor(bcol), 3.0))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(1.5, by + 1.5, box - 3.0, box - 3.0), 5.5, 5.5)

        p.setFont(self._font)
        p.setPen(QColor(self._app.tc(self._text_color)))
        p.drawText(QRectF(box + 8, 0, self.width() - box - 8, self.height()),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self._text)
        p.end()

class StyledEntry(QLineEdit):
    def __init__(self, app, variable, parent=None, font_spec=("Segoe UI", 13),
                 width=85, height=30, corner_radius=8,
                 fg_color=("#dcdcdc", "#1a1a1a"), border_color=("#c0c0c0", "#2a2a2a"),
                 text_color=("#1a1a1a", "#ffffff"), on_focus_out=None):
        super().__init__(str(variable.get()), parent)
        self._app = app
        self._variable = variable
        self._fg_color = fg_color
        self._border_color = border_color
        self._text_color = text_color
        self._corner_radius = corner_radius
        self._on_focus_out = on_focus_out
        self._syncing = False
        self.setFont(make_font(*font_spec))
        self.setFixedSize(width, height)
        self.textChanged.connect(self._on_text_changed)
        self._variable.trace_add("write", self._on_var_changed)
        self.refresh_theme()

    def _on_text_changed(self, text):
        if not self._syncing:
            self._syncing = True
            self._variable.set(text)
            self._syncing = False

    def _on_var_changed(self):
        if not self._syncing:
            self._syncing = True
            val = str(self._variable.get())
            if self.text() != val:
                self.setText(val)
                if self.isReadOnly():
                    self.setCursorPosition(0)
            self._syncing = False

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        if self._on_focus_out:
            self._on_focus_out()

    def configure(self, state=None, text_color=None):
        if state is not None:
            self.setEnabled(state != "disabled")
        if text_color is not None:
            self._text_color = text_color
        self.refresh_theme()

    def refresh_theme(self):
        bg = self._app.tc(self._fg_color)
        bc = self._app.tc(self._border_color)
        tc = self._app.tc(self._text_color)
        self.setStyleSheet(
            f"QLineEdit {{ background-color: {bg}; color: {tc}; border: 1px solid {bc}; "
            f"border-radius: {self._corner_radius}px; padding: 0px 8px; }}"
        )

class SmoothScrollArea(QScrollArea):
    def __init__(self, app, parent=None, thumb_color="#1f1f1f", hover_color="#0ea5e9"):
        super().__init__(parent)
        self._app = app
        self._thumb_color = thumb_color
        self._hover_color = hover_color
        self._target_y = 0.0
        self._cur_y = 0.0
        self._scroll_timer = QTimer(self)
        self._scroll_timer.setInterval(8)
        self._scroll_timer.timeout.connect(self._scroll_step)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.viewport().setAutoFillBackground(False)
        self.refresh_theme()

    def set_hover_color(self, color):
        self._hover_color = color
        self.refresh_theme()

    def refresh_theme(self):
        th = self._app.tc(self._thumb_color)
        hov = self._app.tc(self._hover_color)
        self.setStyleSheet(
            f"QScrollArea {{ background: transparent; border: none; }}"
            f"QScrollArea > QWidget > QWidget {{ background: transparent; }}"
            f"QScrollBar:vertical {{ background: transparent; width: 12px; margin: 4px 2px 4px 2px; }}"
            f"QScrollBar::handle:vertical {{ background: {th}; border-radius: 4px; min-height: 36px; }}"
            f"QScrollBar::handle:vertical:hover {{ background: {hov}; }}"
            f"QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; background: none; }}"
            f"QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: none; }}"
        )

    def wheelEvent(self, event):
        sb = self.verticalScrollBar()
        delta = -event.angleDelta().y() / 120.0
        if delta == 0:
            return
        if getattr(self._app, "no_animation_var", None) and self._app.no_animation_var.get():
            sb.setValue(int(sb.value() + delta * 80))
            event.accept()
            return
        if not self._scroll_timer.isActive():
            self._cur_y = float(sb.value())
            self._target_y = self._cur_y
        self._target_y = max(float(sb.minimum()), min(float(sb.maximum()), self._target_y + delta * 95.0))
        if not self._scroll_timer.isActive():
            self._scroll_timer.start()
        event.accept()

    def _scroll_step(self):
        sb = self.verticalScrollBar()
        diff = self._target_y - self._cur_y
        if abs(diff) < 0.6:
            self._cur_y = self._target_y
            sb.setValue(int(round(self._cur_y)))
            self._scroll_timer.stop()
            return
        self._cur_y += diff * 0.22
        sb.setValue(int(round(self._cur_y)))

class SmoothLogTextEdit(QTextEdit):
    def __init__(self, app, parent=None):
        super().__init__(parent)
        self._app = app
        self._scroll_dist = 0.0
        self._scroll_timer = QTimer(self)
        self._scroll_timer.setInterval(12)
        self._scroll_timer.timeout.connect(self._scroll_step)
        self.setReadOnly(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.refresh_theme()

    def refresh_theme(self):
        th = self._app.tc(("#c0c0c0", "#2a2a2a"))
        hov = self._app.tc(("#a0a0a0", "#444444"))
        self.setStyleSheet(
            f"QTextEdit {{ background: transparent; color: #cccccc; border: none; padding: 4px 6px; }}"
            f"QScrollBar:vertical {{ background: transparent; width: 7px; margin: 2px 1px 2px 1px; }}"
            f"QScrollBar::handle:vertical {{ background: {th}; border-radius: 3px; min-height: 20px; }}"
            f"QScrollBar::handle:vertical:hover {{ background: {hov}; }}"
            f"QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}"
            f"QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: none; }}"
        )

    def wheelEvent(self, event):
        delta = -event.angleDelta().y() / 120.0
        if getattr(self._app, "no_animation_var", None) and self._app.no_animation_var.get():
            sb = self.verticalScrollBar()
            sb.setValue(int(sb.value() + delta * 40))
            event.accept()
            return
        self._scroll_dist = max(-300.0, min(300.0, self._scroll_dist + delta * 45.0))
        if not self._scroll_timer.isActive():
            self._scroll_timer.start()
        event.accept()

    def _scroll_step(self):
        sb = self.verticalScrollBar()
        if (sb.value() <= sb.minimum() and self._scroll_dist < 0) or (sb.value() >= sb.maximum() and self._scroll_dist > 0):
            self._scroll_dist = 0.0
            self._scroll_timer.stop()
            return
        if abs(self._scroll_dist) < 2.0:
            move = int(round(self._scroll_dist))
            self._scroll_dist = 0.0
        else:
            move = int(self._scroll_dist * 0.25)
            if move == 0:
                move = 1 if self._scroll_dist > 0 else -1
            self._scroll_dist -= move
        sb.setValue(sb.value() + move)
        if self._scroll_dist == 0.0:
            self._scroll_timer.stop()

class LogContainerFrame(RoundedFrame):
    def __init__(self, app, parent=None, **kwargs):
        super().__init__(app, parent=parent, **kwargs)
        self._overlay_widget = None

    def set_overlay_buttons(self, w):
        self._overlay_widget = w
        self._reposition_overlay()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._reposition_overlay()

    def _reposition_overlay(self):
        if self._overlay_widget:
            self._overlay_widget.adjustSize()
            ow = self._overlay_widget.width()
            oh = self._overlay_widget.height()
            self._overlay_widget.move(self.width() - ow - 20, self.height() - oh - 10)
            self._overlay_widget.raise_()

class TreeConnectorRow(QWidget):
    def __init__(self, app, is_last=False, parent=None):
        super().__init__(parent)
        self._app = app
        self._is_last = is_last
        self._line_color = ("#d0d0d0", "#222222")
        self.content = QWidget(self)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(15, 3, 0, 3)
        lay.setSpacing(0)
        lay.addWidget(self.content)

    def set_line_color(self, color):
        self._line_color = color
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        col = QColor(self._app.tc(self._line_color))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(col)
        h = self.height()
        vh = h / 2.0 if self._is_last else h
        p.drawRect(QRectF(0, 0, 2, vh))
        p.drawRect(QRectF(0, h / 2.0 - 1.0, 10, 2))
        p.end()

class TeamTile(QFrame):
    def __init__(self, app, accent_color="#0ea5e9", is_vip=False, corner_radius=16, parent=None):
        super().__init__(parent)
        self._app = app
        self._accent = accent_color
        self._is_vip = is_vip
        self._corner_radius = corner_radius
        self._hovered = False
        self._anim_val = 0.0
        self._anim_target = 0.0
        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(16)
        self._anim_timer.timeout.connect(self._step_anim)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def set_accent(self, color):
        self._accent = color
        self.update()

    def refresh_theme(self):
        self.update()

    def _step_anim(self):
        diff = self._anim_target - self._anim_val
        step = 0.16
        if abs(diff) <= step:
            self._anim_val = self._anim_target
            self._anim_timer.stop()
        else:
            self._anim_val += step if diff > 0 else -step
        self.update()

    def enterEvent(self, event):
        self._hovered = True
        self._anim_target = 1.0
        if getattr(self._app, "no_animation_var", None) and self._app.no_animation_var.get():
            self._anim_val = 1.0
            self.update()
        elif not self._anim_timer.isActive():
            self._anim_timer.start()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self._anim_target = 0.0
        if getattr(self._app, "no_animation_var", None) and self._app.no_animation_var.get():
            self._anim_val = 0.0
            self.update()
        elif not self._anim_timer.isActive():
            self._anim_timer.start()
        super().leaveEvent(event)

    def paintEvent(self, event):
        from PyQt6.QtGui import QLinearGradient
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        r = self._corner_radius
        is_dark = self._app.is_dark()
        t = self._anim_val

        acc = QColor(self._app.tc(self._accent))
        if self._is_vip:
            bg_base = QColor("#181409" if is_dark else "#fffdf0")
            bg_hov = QColor("#211b0b" if is_dark else "#fef7d6")
            b_base = QColor("#5c4a12" if is_dark else "#e6cc6e")
        else:
            bg_base = QColor(_th(self._app, "card", "#0c0c0e", "#e9e9ed"))
            bg_hov = QColor(_th(self._app, "surface", "#121216", "#e2e2e8"))
            b_base = QColor(_th(self._app, "border", "#1f1f26", "#d2d2dc"))

        bg = QColor(
            int(bg_base.red() + (bg_hov.red() - bg_base.red()) * t),
            int(bg_base.green() + (bg_hov.green() - bg_base.green()) * t),
            int(bg_base.blue() + (bg_hov.blue() - bg_base.blue()) * t)
        )
        border = QColor(
            int(b_base.red() + (acc.red() - b_base.red()) * (0.25 + 0.75 * t)),
            int(b_base.green() + (acc.green() - b_base.green()) * (0.25 + 0.75 * t)),
            int(b_base.blue() + (acc.blue() - b_base.blue()) * (0.25 + 0.75 * t))
        )

        rect = QRectF(1.0, 1.0, w - 2.0, h - 2.0)
        path = QPainterPath()
        path.addRoundedRect(rect, r, r)
        p.setClipPath(path)

        p.fillRect(rect, bg)

        grad = QLinearGradient(0, 0, w, h)
        g1 = QColor(acc.red(), acc.green(), acc.blue(), int((26 if self._is_vip else 18) + 22 * t))
        g2 = QColor(acc.red(), acc.green(), acc.blue(), 0)
        grad.setColorAt(0.0, g1)
        grad.setColorAt(0.55, g2)
        p.fillRect(rect, grad)

        p.setClipping(False)
        p.setPen(QPen(border, 1.5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(rect, r, r)
        p.end()

class BadgeAvatar(QWidget):
    def __init__(self, app, icon="code", accent_color="#0ea5e9", size=42, parent=None):
        super().__init__(parent)
        self._app = app
        self._icon = icon
        self._accent = accent_color
        self.setFixedSize(size, size)

    def refresh_theme(self):
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        acc = QColor(self._app.tc(self._accent))
        is_dark = self._app.is_dark()

        bg = QColor(acc.red(), acc.green(), acc.blue(), 36 if is_dark else 28)
        border = QColor(acc.red(), acc.green(), acc.blue(), 130)
        rect = QRectF(1.0, 1.0, w - 2.0, h - 2.0)

        p.setPen(QPen(border, 1.4))
        p.setBrush(bg)
        p.drawRoundedRect(rect, 11, 11)

        cx, cy = w / 2.0, h / 2.0
        sc = w / 42.0

        if self._icon == "crown":
            path = QPainterPath()
            path.moveTo(cx - 9 * sc, cy + 5 * sc)
            path.lineTo(cx - 10 * sc, cy - 4 * sc)
            path.lineTo(cx - 4.5 * sc, cy + 0.5 * sc)
            path.lineTo(cx, cy - 6.5 * sc)
            path.lineTo(cx + 4.5 * sc, cy + 0.5 * sc)
            path.lineTo(cx + 10 * sc, cy - 4 * sc)
            path.lineTo(cx + 9 * sc, cy + 5 * sc)
            path.closeSubpath()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(acc)
            p.drawPath(path)
            p.drawRoundedRect(QRectF(cx - 9 * sc, cy + 6.5 * sc, 18 * sc, 2.2 * sc), 1.1 * sc, 1.1 * sc)
        elif self._icon == "code":
            pen = QPen(acc, 2.2 * sc)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            left = QPainterPath()
            left.moveTo(cx - 5.5 * sc, cy - 5.5 * sc)
            left.lineTo(cx - 10.5 * sc, cy)
            left.lineTo(cx - 5.5 * sc, cy + 5.5 * sc)
            p.drawPath(left)
            right = QPainterPath()
            right.moveTo(cx + 5.5 * sc, cy - 5.5 * sc)
            right.lineTo(cx + 10.5 * sc, cy)
            right.lineTo(cx + 5.5 * sc, cy + 5.5 * sc)
            p.drawPath(right)
            p.drawLine(QPointF(cx + 2.0 * sc, cy - 7.0 * sc), QPointF(cx - 2.0 * sc, cy + 7.0 * sc))
        elif self._icon == "megaphone":
            pen = QPen(acc, 2.0 * sc)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            body = QPainterPath()
            body.moveTo(cx - 8.5 * sc, cy - 2.5 * sc)
            body.lineTo(cx - 3.5 * sc, cy - 2.5 * sc)
            body.lineTo(cx + 6.5 * sc, cy - 7.5 * sc)
            body.lineTo(cx + 6.5 * sc, cy + 6.5 * sc)
            body.lineTo(cx - 3.5 * sc, cy + 2.0 * sc)
            body.lineTo(cx - 8.5 * sc, cy + 2.0 * sc)
            body.closeSubpath()
            p.drawPath(body)
            p.drawLine(QPointF(cx - 5.0 * sc, cy + 2.2 * sc), QPointF(cx - 3.5 * sc, cy + 7.5 * sc))
            p.drawLine(QPointF(cx + 9.5 * sc, cy - 2.5 * sc), QPointF(cx + 11.2 * sc, cy - 3.5 * sc))
            p.drawLine(QPointF(cx + 9.5 * sc, cy + 1.5 * sc), QPointF(cx + 11.2 * sc, cy + 2.5 * sc))
        elif self._icon == "pen":
            pen = QPen(acc, 2.0 * sc)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            nib = QPainterPath()
            nib.moveTo(cx, cy - 9.0 * sc)
            nib.lineTo(cx + 7.5 * sc, cy + 1.5 * sc)
            nib.lineTo(cx + 4.0 * sc, cy + 8.5 * sc)
            nib.lineTo(cx - 4.0 * sc, cy + 8.5 * sc)
            nib.lineTo(cx - 7.5 * sc, cy + 1.5 * sc)
            nib.closeSubpath()
            p.drawPath(nib)
            p.drawLine(QPointF(cx, cy - 9.0 * sc), QPointF(cx, cy + 0.5 * sc))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(acc)
            p.drawEllipse(QPointF(cx, cy + 1.5 * sc), 2.1 * sc, 2.1 * sc)
        p.end()

class ListTileButton(QWidget):
    def __init__(self, app, title, subtitle, command=None, accent_color="#0ea5e9", parent=None):
        super().__init__(parent)
        self._app = app
        self._title = title
        self._subtitle = subtitle
        self._command = command
        self._accent = accent_color
        self._hovered = False
        self._title_font = make_font("Segoe UI", 13, "bold")
        self._sub_font = make_font("Consolas", 11)
        self.setFixedHeight(52)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setMouseTracking(True)

    def set_accent(self, color):
        self._accent = color
        self.update()

    def refresh_theme(self):
        self.update()

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._command:
            self._command()
        super().mousePressEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        is_dark = self._app.is_dark()
        acc = QColor(self._app.tc(self._accent))

        if self._hovered:
            bg = QColor(_th(self._app, "surface_hover", "#1b1b22", "#f5f5fa"))
            border = acc
            chev_col = acc
        else:
            bg = QColor(_th(self._app, "surface", "#141418", "#ffffff"))
            border = QColor(_th(self._app, "border", "#22222a", "#d4d4dc"))
            chev_col = QColor(_th(self._app, "text_dim", "#55555e", "#9a9aa4"))

        rect = QRectF(0.75, 0.75, w - 1.5, h - 1.5)
        p.setPen(QPen(border, 1.3 if self._hovered else 1.0))
        p.setBrush(bg)
        p.drawRoundedRect(rect, 11, 11)

        text_w = w - 34
        p.setFont(self._title_font)
        p.setPen(QColor(_th(self._app, "text", "#f4f4f6", "#18181b")))
        title_elided = p.fontMetrics().elidedText(self._title, Qt.TextElideMode.ElideRight, text_w)
        p.drawText(QRectF(12, 7, text_w, 20), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, title_elided)

        p.setFont(self._sub_font)
        p.setPen(QColor(_th(self._app, "text_muted", "#7e7e8a", "#6e6e78")))
        sub_elided = p.fontMetrics().elidedText(self._subtitle, Qt.TextElideMode.ElideRight, text_w)
        p.drawText(QRectF(12, 27, text_w, 17), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, sub_elided)

        cx = w - 15.0
        cy = h / 2.0
        chev = QPainterPath()
        chev.moveTo(cx - 2.5, cy - 4.5)
        chev.lineTo(cx + 2.5, cy)
        chev.lineTo(cx - 2.5, cy + 4.5)
        pen = QPen(chev_col, 1.9)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(chev)
        p.end()

class SidebarNavButton(QWidget):
    clicked = pyqtSignal()

    def __init__(self, app, text, icon_kind="home", icon_path=None, accent_color="#0ea5e9",
                 active_icon_color=None, parent=None, height=38, corner_radius=10):
        super().__init__(parent)
        self._app = app
        self._text = text
        self._icon_kind = icon_kind
        self._accent = accent_color
        self._active_icon_color = active_icon_color
        self._corner_radius = corner_radius
        self._active = False
        self._hovered = False
        self._act_anim = 0.0
        self._hov_anim = 0.0
        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(12)
        self._anim_timer.timeout.connect(self._step_anim)
        self._font = make_font("Segoe UI", 13, "bold")
        self._icon_img = None
        self._tinted_cache = {}
        if icon_path and os.path.exists(icon_path):
            img = QImage(icon_path)
            if not img.isNull():
                self._icon_img = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        self.setFixedHeight(height)
        self.setMouseTracking(True)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

    def _start_anim(self):
        if getattr(self._app, "no_animation_var", None) and self._app.no_animation_var.get():
            self._act_anim = 1.0 if self._active else 0.0
            self._hov_anim = 1.0 if self._hovered else 0.0
            self.update()
        elif not self._anim_timer.isActive():
            self._anim_timer.start()

    def _step_anim(self):
        ta = 1.0 if self._active else 0.0
        th = 1.0 if self._hovered else 0.0
        done = True
        for attr, tgt in (("_act_anim", ta), ("_hov_anim", th)):
            val = getattr(self, attr)
            diff = tgt - val
            if abs(diff) <= 0.16:
                setattr(self, attr, tgt)
            else:
                setattr(self, attr, val + (0.16 if diff > 0 else -0.16))
                done = False
        self.update()
        if done:
            self._anim_timer.stop()

    def set_active(self, active):
        val = bool(active)
        if self._active != val:
            self._active = val
            self._start_anim()

    def set_accent(self, color):
        self._accent = color
        self.update()

    def refresh_theme(self):
        self.update()

    def enterEvent(self, event):
        self._hovered = True
        self._start_anim()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self._start_anim()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def _get_tinted_icon(self, color_hex, sz=17):
        key = (color_hex, sz)
        pix = self._tinted_cache.get(key)
        if pix is not None:
            return pix
        scaled = self._icon_img.scaled(sz, sz, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        tinted = QImage(scaled.size(), QImage.Format.Format_ARGB32_Premultiplied)
        tinted.fill(Qt.GlobalColor.transparent)
        p = QPainter(tinted)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        p.drawImage(0, 0, scaled)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        p.fillRect(tinted.rect(), QColor(color_hex))
        p.end()

        pix = QPixmap.fromImage(tinted)
        if len(self._tinted_cache) > 12:
            self._tinted_cache.clear()
        self._tinted_cache[key] = pix
        return pix

    def _draw_vector_icon(self, p, cx, cy, color):
        pen = QPen(color, 1.75)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        k = self._icon_kind
        if k == "home":
            path = QPainterPath()
            path.moveTo(cx - 7.0, cy - 0.5)
            path.lineTo(cx, cy - 7.0)
            path.lineTo(cx + 7.0, cy - 0.5)
            p.drawPath(path)
            body = QPainterPath()
            body.moveTo(cx - 5.0, cy - 1.5)
            body.lineTo(cx - 5.0, cy + 6.0)
            body.lineTo(cx + 5.0, cy + 6.0)
            body.lineTo(cx + 5.0, cy - 1.5)
            p.drawPath(body)
        elif k == "tune":
            for dy, kx in ((-4.5, -2.5), (0.0, 2.5), (4.5, -1.0)):
                p.drawLine(QPointF(cx - 6.5, cy + dy), QPointF(cx + 6.5, cy + dy))
                p.setBrush(color)
                p.drawEllipse(QPointF(cx + kx, cy + dy), 2.0, 2.0)
                p.setBrush(Qt.BrushStyle.NoBrush)
        elif k == "sites":
            p.drawEllipse(QPointF(cx, cy), 6.5, 6.5)
            p.drawEllipse(QPointF(cx, cy), 2.8, 6.5)
            p.drawLine(QPointF(cx - 6.3, cy), QPointF(cx + 6.3, cy))
        elif k == "diag":
            path = QPainterPath()
            path.moveTo(cx - 7.0, cy + 0.5)
            path.lineTo(cx - 3.2, cy + 0.5)
            path.lineTo(cx - 1.2, cy - 5.5)
            path.lineTo(cx + 1.4, cy + 5.5)
            path.lineTo(cx + 3.4, cy + 0.5)
            path.lineTo(cx + 7.0, cy + 0.5)
            p.drawPath(path)
        elif k == "logs":
            p.drawRoundedRect(QRectF(cx - 6.5, cy - 5.5, 13.0, 11.0), 2.2, 2.2)
            path = QPainterPath()
            path.moveTo(cx - 3.8, cy - 2.0)
            path.lineTo(cx - 1.2, cy + 0.2)
            path.lineTo(cx - 3.8, cy + 2.4)
            p.drawPath(path)
            p.drawLine(QPointF(cx + 0.4, cy + 2.2), QPointF(cx + 3.8, cy + 2.2))
        elif k == "heart":
            path = QPainterPath()
            path.moveTo(cx, cy + 5.5)
            path.cubicTo(cx - 8.5, cy + 0.5, cx - 7.0, cy - 6.5, cx, cy - 2.2)
            path.cubicTo(cx + 7.0, cy - 6.5, cx + 8.5, cy + 0.5, cx, cy + 5.5)
            p.drawPath(path)
        elif k == "gear":
            p.drawEllipse(QPointF(cx, cy), 3.2, 3.2)
            p.drawEllipse(QPointF(cx, cy), 6.2, 6.2)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        is_dark = self._app.is_dark()
        acc_str = self._app.tc(self._accent)
        acc = QColor(acc_str)

        a = self._act_anim
        hv = self._hov_anim * (1.0 - a)
        if a > 0.01 or hv > 0.01:
            ca = QColor(_th(self._app, "nav_active", "#17171b", "#e3e3e9"))
            ch = QColor(_th(self._app, "nav_hover", "#131317", "#ececf0"))
            bg_a = QColor(ca.red(), ca.green(), ca.blue(), int(255 * a))
            bg_h = QColor(ch.red(), ch.green(), ch.blue(), int(255 * hv))
            p.setPen(Qt.PenStyle.NoPen)
            if hv > 0.01:
                p.setBrush(bg_h)
                p.drawRoundedRect(QRectF(0, 0, w, h), self._corner_radius, self._corner_radius)
            if a > 0.01:
                p.setBrush(bg_a)
                p.drawRoundedRect(QRectF(0, 0, w, h), self._corner_radius, self._corner_radius)
                bar_h = max(4.0, (h - 16.0) * a)
                bar_y = (h - bar_h) / 2.0
                p.setBrush(acc)
                p.drawRoundedRect(QRectF(0, bar_y, 3.0, bar_h), 1.5, 1.5)

        if a > 0.5:
            txt_col = QColor(_th(self._app, "text", "#ffffff", "#111111"))
            if self._active_icon_color:
                ic_str = self._app.tc(self._active_icon_color)
            else:
                ic_str = acc_str if is_dark else _th(self._app, "text", "#ffffff", "#111111")
        elif self._hovered:
            txt_col = QColor(_th(self._app, "text", "#e4e4e8", "#1f1f23"))
            ic_str = _th(self._app, "text_muted", "#b0b0b8", "#44444a")
        else:
            txt_col = QColor(_th(self._app, "text_muted", "#8a8a94", "#55555e"))
            ic_str = _th(self._app, "text_dim", "#666670", "#6e6e78")

        if self._icon_img is not None:
            pix = self._get_tinted_icon(ic_str, 17)
            ix = int(14 + (18 - pix.width()) / 2)
            iy = int((h - pix.height()) / 2)
            p.drawPixmap(ix, iy, pix)
        else:
            self._draw_vector_icon(p, 23.0, h / 2.0, QColor(ic_str))

        p.setFont(self._font)
        p.setPen(txt_col)
        p.drawText(QRectF(42, 0, w - 50, h), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self._text)
        p.end()

class ActionPopupMenu(QWidget):
    closed = pyqtSignal()

    def __init__(self, app, owner, title, actions, accent_color="#0ea5e9"):
        super().__init__(owner, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._app = app

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        is_dark = app.is_dark()
        fg = _th(app, "surface", "#141418", "#ffffff")
        br = _th(app, "border_strong", "#2a2a32", "#c8c8d0")
        hov = _th(app, "surface_hover", "#202028", "#ececf2")
        txt = _th(app, "text", "#f4f4f6", "#18181b")
        acc = app.tc(accent_color)

        frame = RoundedFrame(app, self, fg_color=fg, border_color=br, border_width=1, corner_radius=12)
        fl = QVBoxLayout(frame)
        fl.setContentsMargins(6, 6, 6, 6)
        fl.setSpacing(2)

        if title:
            hdr = ThemedLabel(app, title, frame, font_spec=("Segoe UI", 11, "bold"), text_color=("#70707a", "#787886"), pad_x=10, pad_y=4)
            fl.addWidget(hdr)

        for item in actions:
            if item is None:
                sep = RoundedFrame(app, frame, fg_color=("#e2e2e8", "#23232a"))
                sep.setFixedHeight(1)
                fl.addSpacing(2)
                fl.addWidget(sep)
                fl.addSpacing(2)
                continue
            label, cb, style = item
            btn = QPushButton(label, frame)
            btn.setFont(make_font("Segoe UI", 12, "bold" if style == "accent" else None))
            btn.setFixedHeight(32)
            btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            col = txt
            if style == "danger":
                col = "#ff4b4b" if is_dark else "#dc2626"
            elif style == "accent":
                col = acc if is_dark else "#111111"
            elif style == "muted":
                col = "#888892"
            btn.setStyleSheet(
                f"QPushButton {{ background-color: transparent; color: {col}; border: none; border-radius: 7px; text-align: left; padding: 0px 10px; }}"
                f"QPushButton:hover {{ background-color: {hov}; }}"
            )
            btn.clicked.connect(lambda checked=False, f=cb: self._run(f))
            fl.addWidget(btn)

        outer.addWidget(frame)
        self.setMinimumWidth(226)
        self.adjustSize()

    def _run(self, fn):
        self.close()
        if fn:
            fn()

    def hideEvent(self, event):
        super().hideEvent(event)
        self.closed.emit()

class DropZoneWidget(QWidget):
    dropped = pyqtSignal(str)

    def __init__(self, app, text, tone="danger", parent=None, width=152, height=30):
        super().__init__(parent)
        self._app = app
        self._text = text
        self._tone = tone
        self._drag_over = False
        self._font = make_font("Segoe UI", 11, "bold")
        self.setFixedSize(width, height)
        self.setAcceptDrops(True)

    def set_text(self, text):
        if self._text != text:
            self._text = text
            self.update()

    def set_drag_over(self, active):
        active = bool(active)
        if self._drag_over != active:
            self._drag_over = active
            self.update()

    def refresh_theme(self):
        self.update()

    def dragEnterEvent(self, event):
        if event.mimeData().hasText() and event.mimeData().text().startswith("wgo-tile:"):
            self._drag_over = True
            self.update()
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, event):
        self._drag_over = False
        self.update()
        super().dragLeaveEvent(event)

    def dropEvent(self, event):
        self._drag_over = False
        self.update()
        txt = event.mimeData().text()
        if txt.startswith("wgo-tile:"):
            event.acceptProposedAction()
            self.dropped.emit(txt[len("wgo-tile:"):])
        else:
            event.ignore()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        is_dark = self._app.is_dark()
        if self._tone == "danger":
            col = QColor("#ff4b4b")
            bg = QColor("#351418" if is_dark else "#fee2e2") if self._drag_over else QColor("#150d0e" if is_dark else "#fff5f5")
        else:
            col = QColor(self._app.tc(self._app.temp_accent_color))
            bg = QColor(col.red(), col.green(), col.blue(), 52 if self._drag_over else 18)
        pen = QPen(col, 1.6 if self._drag_over else 1.2, Qt.PenStyle.SolidLine if self._drag_over else Qt.PenStyle.DashLine)
        p.setPen(pen)
        p.setBrush(bg)
        p.drawRoundedRect(QRectF(1.0, 1.0, w - 2.0, h - 2.0), 8, 8)
        p.setFont(self._font)
        txt_col = col if (is_dark or self._tone == "danger") else QColor("#18181b")
        p.setPen(txt_col)
        p.drawText(QRectF(4, 0, w - 8, h), Qt.AlignmentFlag.AlignCenter, self._text)
        p.end()

class ServiceTileWidget(QWidget):
    clicked = pyqtSignal()
    context_requested = pyqtSignal(QPoint)
    drag_started = pyqtSignal(str, QPoint, QPoint)
    drag_moved = pyqtSignal(str, QPoint)
    drag_ended = pyqtSignal(str, QPoint)

    def __init__(self, app, service_id, title, brand_color="#0ea5e9", logo_path=None,
                 enabled=True, is_add=False, invert_in_light=False, parent=None):
        super().__init__(parent)
        self._app = app
        self.service_id = service_id
        self._title = title
        self._brand = brand_color
        self._enabled = enabled
        self._is_add = is_add
        self._invert_in_light = invert_in_light
        self._status_text = ""
        self._status_ok = None
        self._status_color = None
        self._hovered = False
        self._is_placeholder = False
        self._press_pos = None
        self._press_global = None
        self._dragging = False
        self._last_popup_close_time = 0.0
        self._anim = 0.0
        self._anim_target = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(14)
        self._timer.timeout.connect(self._step)
        self._title_font = make_font("Segoe UI", 12, "bold")
        self._sub_font = make_font("Segoe UI", 10)
        self._logo_img = None
        self._logo_cache = {}
        if logo_path and os.path.exists(logo_path):
            im = QImage(logo_path)
            if not im.isNull():
                self._logo_img = im.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        self.setFixedSize(110, 104)
        self.setMouseTracking(True)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

    def set_placeholder(self, flag):
        flag = bool(flag)
        if self._is_placeholder != flag:
            self._is_placeholder = flag
            self.update()

    def render_drag_pixmap(self):
        was_ph = self._is_placeholder
        self._is_placeholder = False
        pix = self.grab()
        self._is_placeholder = was_ph
        out = QPixmap(pix.size())
        out.fill(Qt.GlobalColor.transparent)
        p = QPainter(out)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(0.5, 0.5, pix.width() - 1.0, pix.height() - 1.0), 14, 14)
        p.setClipPath(path)
        p.setOpacity(0.92)
        p.drawPixmap(0, 0, pix)
        p.setClipping(False)
        p.setOpacity(1.0)
        acc = QColor(self._app.tc(self._app.temp_accent_color))
        p.setPen(QPen(acc, 1.5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(1.0, 1.0, pix.width() - 2.0, pix.height() - 2.0), 14, 14)
        p.end()

        return out

    def set_logo_path(self, logo_path):
        if logo_path and os.path.exists(logo_path):
            im = QImage(logo_path)
            if not im.isNull():
                self._logo_img = im.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
                self._logo_cache.clear()
                self.update()

    def is_service_enabled(self):
        return self._enabled

    def set_service_enabled(self, enabled):
        self._enabled = bool(enabled)
        if not self._enabled and self.service_id != "telegram":
            self._status_text = ""
            self._status_ok = None
        self.update()

    def set_probe_status(self, text="", ok=None, color=None):
        self._status_text = text
        self._status_ok = ok
        self._status_color = color
        self.update()

    def refresh_theme(self):
        self.update()

    def _step(self):
        diff = self._anim_target - self._anim
        if abs(diff) <= 0.14:
            self._anim = self._anim_target
            self._timer.stop()
        else:
            self._anim += 0.14 if diff > 0 else -0.14
        self.update()

    def enterEvent(self, event):
        self._hovered = True
        self._anim_target = 1.0
        if getattr(self._app, "no_animation_var", None) and self._app.no_animation_var.get():
            self._anim = 1.0
            self.update()
        elif not self._timer.isActive():
            self._timer.start()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self._anim_target = 0.0
        if getattr(self._app, "no_animation_var", None) and self._app.no_animation_var.get():
            self._anim = 0.0
            self.update()
        elif not self._timer.isActive():
            self._timer.start()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton and not self._is_add:
            self.context_requested.emit(event.globalPosition().toPoint())
            event.accept()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_pos = event.position().toPoint()
            self._press_global = event.globalPosition().toPoint()
            self._dragging = False
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if not self._is_add and self._press_global is not None:
            gpos = event.globalPosition().toPoint()
            if event.buttons() & Qt.MouseButton.LeftButton:
                if not self._dragging:
                    if (gpos - self._press_global).manhattanLength() >= 8:
                        self._dragging = True
                        self._hovered = False
                        self._anim = 0.0
                        self._anim_target = 0.0
                        self.setCursor(QCursor(Qt.CursorShape.ClosedHandCursor))
                        self.drag_started.emit(self.service_id, gpos, self._press_pos)
                else:
                    self.drag_moved.emit(self.service_id, gpos)
                event.accept()
                return
            elif self._dragging:
                self._dragging = False
                self._press_pos = None
                self._press_global = None
                self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
                self.drag_ended.emit(self.service_id, gpos)
                event.accept()
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            gpos = event.globalPosition().toPoint()
            if self._dragging:
                self._dragging = False
                self._press_pos = None
                self._press_global = None
                self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
                self.drag_ended.emit(self.service_id, gpos)
                event.accept()
                return
            if self._press_pos is not None:
                self._press_pos = None
                self._press_global = None
                if self.rect().contains(event.position().toPoint()):
                    self.clicked.emit()
        super().mouseReleaseEvent(event)

    def _get_logo_pixmap(self, is_dark, active):
        key = (is_dark, active)
        pix = self._logo_cache.get(key)
        if pix is not None:
            return pix
        sz = 36
        scaled = self._logo_img.scaled(sz, sz, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        if self._invert_in_light and not is_dark:
            tinted = QImage(scaled.size(), QImage.Format.Format_ARGB32_Premultiplied)
            tinted.fill(Qt.GlobalColor.transparent)
            tp = QPainter(tinted)
            tp.drawImage(0, 0, scaled)
            tp.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
            tp.fillRect(tinted.rect(), QColor("#18181b"))
            tp.end()
            scaled = tinted
        if not active and self.service_id != "telegram":
            dim = QImage(scaled.size(), QImage.Format.Format_ARGB32_Premultiplied)
            dim.fill(Qt.GlobalColor.transparent)
            dp = QPainter(dim)
            dp.setOpacity(0.38)
            dp.drawImage(0, 0, scaled)
            dp.end()
            scaled = dim
        pix = QPixmap.fromImage(scaled)
        self._logo_cache[key] = pix
        return pix

    def _draw_brand_icon(self, p, cx, cy, is_dark):
        if self._is_add:
            bg = QColor(_th(self._app, "surface_hover", "#16161b", "#ececf2"))
            p.setPen(QPen(QColor(_th(self._app, "border_strong", "#32323a", "#c6c6ce")), 1.3, Qt.PenStyle.DashLine))
            p.setBrush(bg)
            p.drawRoundedRect(QRectF(cx - 18, cy - 18, 36, 36), 11, 11)
            pen = QPen(QColor(_th(self._app, "text_muted", "#9a9aa6", "#55555e")), 2.1)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawLine(QPointF(cx - 6, cy), QPointF(cx + 6, cy))
            p.drawLine(QPointF(cx, cy - 6), QPointF(cx, cy + 6))
            return

        if self._logo_img is not None:
            pix = self._get_logo_pixmap(is_dark, self._enabled)
            p.drawPixmap(int(cx - pix.width() / 2), int(cy - pix.height() / 2), pix)
            return

        bc = QColor(self._brand)
        pen = QPen(bc, 2.0)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(cx, cy), 9.0, 9.0)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        is_dark = self._app.is_dark()

        if self._is_placeholder:
            acc = QColor(self._app.tc(self._app.temp_accent_color))
            fill = QColor(acc.red(), acc.green(), acc.blue(), 16 if is_dark else 24)
            br_col = QColor(acc.red(), acc.green(), acc.blue(), 135)
            p.setPen(QPen(br_col, 1.4, Qt.PenStyle.DashLine))
            p.setBrush(fill)
            p.drawRoundedRect(QRectF(1.2, 1.2, w - 2.4, h - 2.4), 14, 14)
            p.end()

            return

        t = self._anim

        bg_n = QColor(_th(self._app, "surface" if not self._is_add else "card", "#141418" if not self._is_add else "#101014", "#ffffff" if not self._is_add else "#f4f4f8"))
        bg_h = QColor(_th(self._app, "surface_hover", "#1c1c23", "#f5f5fa"))
        br_n = QColor(_th(self._app, "border", "#212128", "#d4d4dc"))
        br_h = QColor(self._app.tc(self._app.temp_accent_color)) if self._is_add else QColor(_th(self._app, "border_strong", "#363642", "#a8a8b4"))

        bg = QColor(
            int(bg_n.red() + (bg_h.red() - bg_n.red()) * t),
            int(bg_n.green() + (bg_h.green() - bg_n.green()) * t),
            int(bg_n.blue() + (bg_h.blue() - bg_n.blue()) * t)
        )
        br = QColor(
            int(br_n.red() + (br_h.red() - br_n.red()) * t),
            int(br_n.green() + (br_h.green() - br_n.green()) * t),
            int(br_n.blue() + (br_h.blue() - br_n.blue()) * t)
        )
        bw = 1.3 if t > 0.2 else 1.0

        rect = QRectF(0.9, 0.9, w - 1.8, h - 1.8)
        p.setPen(QPen(br, bw))
        p.setBrush(bg)
        p.drawRoundedRect(rect, 14, 14)

        self._draw_brand_icon(p, w / 2.0, 32.0, is_dark)

        p.setFont(self._title_font)
        if self._enabled or self._is_add or self.service_id == "telegram":
            tc = QColor(_th(self._app, "text", "#f4f4f6", "#18181b"))
        else:
            tc = QColor(_th(self._app, "text_dim", "#686872", "#8e8e98"))
        p.setPen(tc)
        title_elided = p.fontMetrics().elidedText(self._title, Qt.TextElideMode.ElideRight, w - 12)
        p.drawText(QRectF(6, 56, w - 12, 18), Qt.AlignmentFlag.AlignCenter, title_elided)

        if self._is_add:
            p.setFont(self._sub_font)
            p.setPen(QColor("#666670" if is_dark else "#787882"))
            p.drawText(QRectF(6, 76, w - 12, 16), Qt.AlignmentFlag.AlignCenter, "Добавить")
        else:
            if self._status_text:
                sub = self._status_text
                if self._status_color:
                    dot_col = QColor(self._status_color)
                    sub_col = QColor(self._status_color)
                elif self._status_ok is True:
                    dot_col = QColor("#2eb82e")
                    sub_col = QColor("#2eb82e")
                elif self._status_ok is False:
                    dot_col = QColor("#ff4b4b")
                    sub_col = QColor("#ff4b4b")
                else:
                    dot_col = QColor("#f1c40f")
                    sub_col = QColor("#9a9aa4")
            elif self.service_id == "telegram":
                if self._enabled:
                    sub = "В сети"
                    dot_col = QColor("#00d4ff")
                    sub_col = QColor("#00d4ff")
                else:
                    sub = "Оффлайн"
                    dot_col = QColor("#45454e" if is_dark else "#b4b4be")
                    sub_col = QColor("#666670" if is_dark else "#8e8e98")
            elif self._enabled:
                sub = "Обход"
                dot_col = QColor("#2eb82e")
                sub_col = QColor("#7e7e88" if is_dark else "#666670")
            else:
                sub = "Исключен"
                dot_col = QColor("#45454e" if is_dark else "#b4b4be")
                sub_col = QColor("#55555e" if is_dark else "#9a9aa4")

            p.setFont(self._sub_font)
            fm = p.fontMetrics()
            sub_elided = fm.elidedText(sub, Qt.TextElideMode.ElideRight, w - 24)
            tw = fm.horizontalAdvance(sub_elided)
            dot_d = 6.0
            gap = 5.0
            total_w = dot_d + gap + tw
            sx = (w - total_w) / 2.0
            sy = 76.0
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(dot_col)
            p.drawEllipse(QPointF(sx + dot_d / 2.0, sy + 8.0), dot_d / 2.0, dot_d / 2.0)
            p.setPen(sub_col)
            p.drawText(QRectF(sx + dot_d + gap, sy, tw + 4, 16), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, sub_elided)

        p.end()

class SmoothServicesGrid(QWidget):
    def __init__(self, app, cols=6, tile_w=110, tile_h=104, gap=10, parent=None):
        super().__init__(parent)
        self._app = app
        self._cols = cols
        self._tile_w = tile_w
        self._tile_h = tile_h
        self._gap = gap
        self._movable = []
        self._add_tile = None
        self._cur_pos = {}
        self._target_pos = {}
        self._timer = QTimer(self)
        self._timer.setInterval(12)
        self._timer.timeout.connect(self._tick)
        self.setStyleSheet("background: transparent;")

    def slot_pos(self, idx):
        col = idx % self._cols
        row = idx // self._cols
        return float(col * (self._tile_w + self._gap)), float(row * (self._tile_h + self._gap))

    def _update_height(self):
        total = len(self._movable) + (1 if self._add_tile is not None else 0)
        rows = max(1, (total + self._cols - 1) // self._cols)
        h = rows * self._tile_h + max(0, rows - 1) * self._gap + 4
        self.setMinimumHeight(h)

    def clear_tiles(self):
        self._timer.stop()
        for t in self._movable:
            t.hide()
            t.setParent(None)
            t.deleteLater()
        if self._add_tile is not None:
            self._add_tile.hide()
            self._add_tile.setParent(None)
            self._add_tile.deleteLater()
        self._movable = []
        self._add_tile = None
        self._cur_pos.clear()
        self._target_pos.clear()

    def set_tiles(self, movable_tiles, add_tile=None):
        self.clear_tiles()
        self._movable = list(movable_tiles)
        self._add_tile = add_tile
        all_tiles = self._movable + ([self._add_tile] if self._add_tile is not None else [])
        for idx, t in enumerate(all_tiles):
            if t.parent() is not self:
                t.setParent(self)
            tx, ty = self.slot_pos(idx)
            self._cur_pos[t] = [tx, ty]
            self._target_pos[t] = (tx, ty)
            t.move(int(tx), int(ty))
            t.show()
        self._update_height()

    def _retarget(self, animate=True):
        all_tiles = self._movable + ([self._add_tile] if self._add_tile is not None else [])
        no_anim = bool(getattr(self._app, "no_animation_var", None) and self._app.no_animation_var.get())
        need_anim = False
        for idx, t in enumerate(all_tiles):
            tx, ty = self.slot_pos(idx)
            self._target_pos[t] = (tx, ty)
            if not animate or no_anim or t not in self._cur_pos:
                self._cur_pos[t] = [tx, ty]
                t.move(int(round(tx)), int(round(ty)))
            else:
                cx, cy = self._cur_pos[t]
                if abs(tx - cx) > 0.5 or abs(ty - cy) > 0.5:
                    need_anim = True
        self._update_height()
        if need_anim and not self._timer.isActive():
            self._timer.start()

    def _tick(self):
        still = False
        for t, (tx, ty) in list(self._target_pos.items()):
            cur = self._cur_pos.get(t)
            if cur is None:
                continue
            dx = tx - cur[0]
            dy = ty - cur[1]
            if abs(dx) <= 0.6 and abs(dy) <= 0.6:
                cur[0], cur[1] = tx, ty
                t.move(int(round(tx)), int(round(ty)))
            else:
                cur[0] += dx * 0.28
                cur[1] += dy * 0.28
                t.move(int(round(cur[0])), int(round(cur[1])))
                still = True
        if not still:
            self._timer.stop()

    def preview_insert(self, sid, local_pt):
        if not self._movable:
            return False
        cur_idx = next((i for i, t in enumerate(self._movable) if t.service_id == sid), -1)
        if cur_idx < 0:
            return False
        step_x = self._tile_w + self._gap
        step_y = self._tile_h + self._gap
        col = max(0, min(self._cols - 1, int(round((local_pt.x() - self._tile_w * 0.5) / step_x))))
        row = max(0, int(round((local_pt.y() - self._tile_h * 0.5) / step_y)))
        target_idx = max(0, min(len(self._movable) - 1, row * self._cols + col))
        if target_idx == cur_idx:
            return False
        tile = self._movable.pop(cur_idx)
        self._movable.insert(target_idx, tile)
        self._retarget(animate=True)
        return True

    def set_order(self, ordered_ids, animate=True):
        rank = {s: i for i, s in enumerate(ordered_ids)}
        self._movable.sort(key=lambda t: (0, rank[t.service_id]) if t.service_id in rank else (1, 0))
        self._retarget(animate=animate)

    def remove_tile_animated(self, sid):
        idx = next((i for i, t in enumerate(self._movable) if t.service_id == sid), -1)
        if idx < 0:
            return
        tile = self._movable.pop(idx)
        self._cur_pos.pop(tile, None)
        self._target_pos.pop(tile, None)
        tile.hide()
        tile.setParent(None)
        tile.deleteLater()
        self._retarget(animate=True)

    def get_order(self):
        return [t.service_id for t in self._movable]

    def target_pos_for(self, sid):
        for idx, t in enumerate(self._movable):
            if t.service_id == sid:
                tx, ty = self.slot_pos(idx)
                return QPoint(int(round(tx)), int(round(ty)))
        return None

class SegmentedControl(QWidget):
    changed = pyqtSignal(str)

    def __init__(self, app, items, accent_color="#0ea5e9", parent=None, height=34):
        super().__init__(parent)
        self._app = app
        self._items = list(items)
        self._accent = accent_color
        self._current = self._items[0][0] if self._items else ""
        self._hovered = -1
        self._pill_pos = 0.0
        self._pill_target = 0.0
        self._pill_timer = QTimer(self)
        self._pill_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._pill_timer.setInterval(10)
        self._pill_timer.timeout.connect(self._tick_pill)
        self._font = make_font("Segoe UI", 12, "bold")
        self.setFixedHeight(height)
        self.setMouseTracking(True)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

    def _key_index(self, key):
        for i, (k, _) in enumerate(self._items):
            if k == key:
                return i
        return 0

    def set_items(self, items):
        self._items = list(items)
        idx = self._key_index(self._current)
        self._pill_target = float(idx)
        self._pill_pos = float(idx)
        self._pill_timer.stop()
        self.update()

    def set_current(self, key, emit=False):
        if self._current != key:
            self._current = key
            idx = self._key_index(key)
            self._pill_target = float(idx)
            no_anim = bool(getattr(self._app, "no_animation_var", None) and self._app.no_animation_var.get())
            if no_anim or not self.isVisible():
                self._pill_pos = self._pill_target
                self._pill_timer.stop()
                self.update()
            elif not self._pill_timer.isActive():
                self._pill_timer.start()
            if emit:
                self.changed.emit(key)

    def _tick_pill(self):
        diff = self._pill_target - self._pill_pos
        if abs(diff) <= 0.012:
            self._pill_pos = self._pill_target
            self._pill_timer.stop()
        else:
            self._pill_pos += diff * 0.28
        self.update()

    def current_key(self):
        return self._current

    def set_accent(self, color):
        self._accent = color
        self.update()

    def refresh_theme(self):
        self.update()

    def _index_at(self, x):
        if not self._items:
            return -1
        inner_w = max(1, self.width() - 6)
        rel = x - 3
        if rel < 0 or rel > inner_w:
            return -1
        return max(0, min(len(self._items) - 1, int(rel / (inner_w / len(self._items)))))

    def mouseMoveEvent(self, event):
        idx = self._index_at(event.position().x())
        if idx != self._hovered:
            self._hovered = idx
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        if self._hovered != -1:
            self._hovered = -1
            self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            idx = self._index_at(event.position().x())
            if idx != -1:
                self.set_current(self._items[idx][0], emit=True)
        super().mousePressEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        is_dark = self._app.is_dark()

        track_bg = QColor(_th(self._app, "track", "#0b0b0e", "#e6e6ec"))
        track_br = QColor(_th(self._app, "border", "#1e1e24", "#d2d2dc"))
        p.setPen(QPen(track_br, 1.0))
        p.setBrush(track_bg)
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 10, 10)

        n = len(self._items)
        if n == 0:
            p.end()

            return

        pad = 3.0
        seg_w = (w - pad * 2) / n
        seg_h = h - pad * 2
        p.setFont(self._font)
        acc = QColor(self._app.tc(self._accent))

        if self._hovered >= 0 and self._hovered < n:
            if self._items[self._hovered][0] != self._current:
                hx = pad + self._hovered * seg_w
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(_th(self._app, "surface", "#141418", "#efeff4")))
                p.drawRoundedRect(QRectF(hx, pad, seg_w, seg_h), 7.5, 7.5)

        px = pad + max(0.0, min(float(n - 1), self._pill_pos)) * seg_w
        pill_rect = QRectF(px, pad, seg_w, seg_h)
        pill_bg = QColor(_th(self._app, "surface_hover", "#1b1b21", "#ffffff"))
        p.setPen(QPen(QColor(_th(self._app, "border_strong", "#2c2c35", "#d0d0da")), 1.0))
        p.setBrush(pill_bg)
        p.drawRoundedRect(pill_rect, 7.5, 7.5)
        dot_w = min(28.0, pill_rect.width() * 0.34)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(acc)
        p.drawRoundedRect(QRectF(pill_rect.center().x() - dot_w / 2.0, pill_rect.bottom() - 2.6, dot_w, 2.2), 1.1, 1.1)

        for i, (key, label) in enumerate(self._items):
            rx = pad + i * seg_w
            rect = QRectF(rx, pad, seg_w, seg_h)
            is_cur = (key == self._current)
            is_hov = (i == self._hovered and not is_cur)
            if is_cur:
                p.setPen(QColor(_th(self._app, "text", "#ffffff", "#111111")))
            elif is_hov:
                p.setPen(QColor(_th(self._app, "text", "#c8c8d2", "#33333a")))
            else:
                p.setPen(QColor(_th(self._app, "text_muted", "#7e7e8a", "#666670")))
            p.drawText(QRectF(rect.x() + 4, rect.y() - 0.5, rect.width() - 8, rect.height()), Qt.AlignmentFlag.AlignCenter, label)

        p.end()

class DomainListRow(QWidget):
    pin_clicked = pyqtSignal()
    delete_clicked = pyqtSignal()

    def __init__(self, app, domain, subtitle="", show_pin=False, pinned=False, can_delete=True, parent=None):
        super().__init__(parent)
        self._app = app
        self._domain = domain
        self._subtitle = subtitle
        self._show_pin = show_pin
        self._pinned = pinned
        self._can_delete = can_delete
        self._hovered = False
        self._hov_btn = None
        self._font = make_font("Consolas", 12)
        self._sub_font = make_font("Segoe UI", 11)
        self.setFixedHeight(36)
        self.setMouseTracking(True)

    def refresh_theme(self):
        self.update()

    def _del_rect(self):
        return QRectF(self.width() - 34, 5, 26, 26)

    def _pin_rect(self):
        right = (self.width() - 40) if self._can_delete else (self.width() - 8)
        return QRectF(right - 88, 5, 84, 26)

    def _hit_btn(self, pos):
        if self._can_delete and self._del_rect().contains(pos):
            return "del"
        if self._show_pin and not self._pinned and self._pin_rect().contains(pos):
            return "pin"
        return None

    def mouseMoveEvent(self, event):
        hb = self._hit_btn(event.position())
        if hb != self._hov_btn:
            self._hov_btn = hb
            self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor if hb else Qt.CursorShape.ArrowCursor))
            self.update()
        super().mouseMoveEvent(event)

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self._hov_btn = None
        self.setCursor(QCursor(Qt.CursorShape.ArrowCursor))
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            hb = self._hit_btn(event.position())
            if hb == "del":
                self.delete_clicked.emit()
            elif hb == "pin":
                self.pin_clicked.emit()
        super().mousePressEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        is_dark = self._app.is_dark()

        if self._hovered:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(_th(self._app, "surface", "#17171c", "#ededf3")))
            p.drawRoundedRect(QRectF(0, 1, w, h - 2), 8, 8)

        p.setPen(QPen(QColor(_th(self._app, "border", "#1a1a20", "#e6e6ec")), 1.0))
        p.drawLine(QPointF(10, h - 0.5), QPointF(w - 10, h - 0.5))

        right_limit = w - 12
        if self._can_delete:
            right_limit = w - 42
        if self._show_pin:
            right_limit -= 94

        p.setFont(self._font)
        p.setPen(QColor(_th(self._app, "text", "#e8e8ee", "#18181b")))
        elided = p.fontMetrics().elidedText(self._domain, Qt.TextElideMode.ElideRight, max(40, int(right_limit - 14)))
        p.drawText(QRectF(12, 0, max(40, right_limit - 14), h), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, elided)

        if self._subtitle:
            tw = p.fontMetrics().horizontalAdvance(elided)
            sx = 12 + tw + 10
            if sx + 50 < right_limit:
                p.setFont(self._sub_font)
                p.setPen(QColor(_th(self._app, "text_muted", "#666672", "#82828e")))
                p.drawText(QRectF(sx, 0, right_limit - sx, h), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self._subtitle)

        if self._show_pin:
            pr = self._pin_rect()
            if self._pinned:
                p.setFont(self._sub_font)
                p.setPen(QColor(_th(self._app, "text_dim", "#52525e", "#9a9aa6")))
                p.drawText(pr, Qt.AlignmentFlag.AlignCenter, "На Главной")
            elif self._hovered or self._hov_btn == "pin":
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(_th(self._app, "surface_strong" if self._hov_btn == "pin" else "surface_hover", "#23232c" if self._hov_btn == "pin" else "#1d1d24", "#d6d6e0" if self._hov_btn == "pin" else "#e0e0e8")))
                p.drawRoundedRect(pr, 6, 6)
                p.setFont(self._sub_font)
                p.setPen(QColor(_th(self._app, "text" if self._hov_btn == "pin" else "text_muted", "#e4e4ec" if self._hov_btn == "pin" else "#9a9aa6", "#18181b" if self._hov_btn == "pin" else "#44444e")))
                p.drawText(pr, Qt.AlignmentFlag.AlignCenter, "+ На Главную")

        if self._can_delete:
            dr = self._del_rect()
            if self._hov_btn == "del":
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor("#321619" if is_dark else "#fee2e2"))
                p.drawRoundedRect(dr, 6, 6)
                x_col = QColor("#ff4b4b")
            else:
                x_col = QColor("#666672" if self._hovered else ("#3f3f48" if is_dark else "#b4b4be"))
            pen = QPen(x_col, 1.7)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            cx, cy = dr.center().x(), dr.center().y()
            p.drawLine(QPointF(cx - 4.0, cy - 4.0), QPointF(cx + 4.0, cy + 4.0))
            p.drawLine(QPointF(cx + 4.0, cy - 4.0), QPointF(cx - 4.0, cy + 4.0))

        p.end()

class AppPickerRow(QWidget):
    clicked = pyqtSignal()

    def __init__(self, app, key, title, pixmap=None, is_all=False, has_net=False, selected=False, parent=None):
        super().__init__(parent)
        self._app = app
        self.key = key
        self._title = title
        self._pixmap = pixmap
        self._is_all = is_all
        self._has_net = has_net
        self._selected = selected
        self._hovered = False
        self._font = make_font("Segoe UI", 13, "bold" if is_all else None)
        self.setFixedHeight(38)
        self.setMouseTracking(True)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

    def set_selected(self, val):
        val = bool(val)
        if self._selected != val:
            self._selected = val
            self.update()

    def refresh_theme(self):
        self.update()

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        is_dark = self._app.is_dark()
        acc = QColor(self._app.tc(self._app.temp_accent_color))

        if self._selected:
            bg = QColor(_th(self._app, "surface_hover", "#181820", "#dcdce6"))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(bg)
            p.drawRoundedRect(QRectF(0, 1, w, h - 2), 8, 8)
            p.setBrush(acc)
            p.drawRoundedRect(QRectF(0, 8, 3, h - 16), 1.5, 1.5)
        elif self._hovered:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(_th(self._app, "surface", "#14141a", "#e2e2ea")))
            p.drawRoundedRect(QRectF(0, 1, w, h - 2), 8, 8)

        ix, iy = 10, (h - 20) // 2
        if self._is_all:
            col = acc if (self._selected and is_dark) else QColor(_th(self._app, "text_muted", "#9a9aa8", "#444450"))
            pen = QPen(col, 1.6)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            cx, cy = ix + 10.0, h / 2.0
            p.drawEllipse(QPointF(cx, cy), 7.2, 7.2)
            p.drawEllipse(QPointF(cx, cy), 3.1, 7.2)
            p.drawLine(QPointF(cx - 7.0, cy), QPointF(cx + 7.0, cy))
        elif self._pixmap is not None and not self._pixmap.isNull():
            p.drawPixmap(ix, iy, 20, 20, self._pixmap)
        else:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(_th(self._app, "surface_strong", "#22222c", "#d2d2dc")))
            p.drawRoundedRect(QRectF(ix, iy, 20, 20), 5, 5)

        right_pad = 18 if self._has_net else 8
        p.setFont(self._font)
        if self._selected or self._hovered:
            tc = QColor(_th(self._app, "text", "#ffffff", "#111111"))
        else:
            tc = QColor(_th(self._app, "text_muted", "#b4b4c2", "#444450"))
        p.setPen(tc)
        elided = p.fontMetrics().elidedText(self._title, Qt.TextElideMode.ElideRight, max(30, w - 38 - right_pad))
        p.drawText(QRectF(38, 0, max(30, w - 38 - right_pad), h), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, elided)

        if self._has_net:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#2eb82e"))
            p.drawEllipse(QPointF(w - 10.0, h / 2.0), 2.8, 2.8)
        p.end()

class TrackedDomainRow(QWidget):
    add_clicked = pyqtSignal()
    analyze_clicked = pyqtSignal()

    def __init__(self, app, domain, proc_name="", app_pixmap=None, show_app=False,
                 status_text="...", status_tone="muted", in_bypass=False, parent=None):
        super().__init__(parent)
        self._app = app
        self._domain = domain
        self._proc = proc_name
        self._pixmap = app_pixmap
        self._show_app = show_app
        self._status_text = status_text
        self._status_tone = status_tone
        self._in_bypass = in_bypass
        self._hovered = False
        self._hov_btn = None
        self._font = make_font("Consolas", 13)
        self._sub_font = make_font("Segoe UI", 11)
        self._badge_font = make_font("Segoe UI", 11, "bold")
        self.setFixedHeight(44)
        self.setMouseTracking(True)

    def set_status(self, text, tone):
        self._status_text = text
        self._status_tone = tone
        self.update()

    def set_in_bypass(self, val):
        self._in_bypass = bool(val)
        self.update()

    def set_row_data(self, status_text, tone, in_bypass, app_pixmap=None, proc_name=None, show_app=None):
        self._status_text = status_text
        self._status_tone = tone
        self._in_bypass = bool(in_bypass)
        if app_pixmap is not None:
            self._pixmap = app_pixmap
        if proc_name is not None:
            self._proc = proc_name
        if show_app is not None:
            self._show_app = bool(show_app)
        self.update()

    def refresh_theme(self):
        self.update()

    def _analyze_rect(self):
        return QRectF(self.width() - 34, 8, 28, 28)

    def _add_rect(self):
        return QRectF(self.width() - 124, 8, 84, 28)

    def _hit_btn(self, pos):
        if self._analyze_rect().contains(pos):
            return "analyze"
        if not self._in_bypass and self._add_rect().contains(pos):
            return "add"
        return None

    def mouseMoveEvent(self, event):
        hb = self._hit_btn(event.position())
        if hb != self._hov_btn:
            self._hov_btn = hb
            self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor if hb else Qt.CursorShape.ArrowCursor))
            if hb == "analyze":
                self.setToolTip("Подробный анализ сайта (РФ или снаружи)")
            elif hb == "add":
                self.setToolTip("Добавить домен в список обхода")
            else:
                self.setToolTip(f"{self._domain}" + (f" ({self._proc})" if self._proc else ""))
            self.update()
        super().mouseMoveEvent(event)

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self._hov_btn = None
        self.setCursor(QCursor(Qt.CursorShape.ArrowCursor))
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            hb = self._hit_btn(event.position())
            if hb == "add":
                self.add_clicked.emit()
            elif hb == "analyze":
                self.analyze_clicked.emit()
        super().mousePressEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        is_dark = self._app.is_dark()

        if self._hovered:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(_th(self._app, "surface", "#14141a", "#e2e2ea")))
            p.drawRoundedRect(QRectF(0, 1, w, h - 2), 8, 8)

        p.setPen(QPen(QColor(_th(self._app, "border", "#17171d", "#dadAE2")), 1.0))
        p.drawLine(QPointF(8, h - 0.5), QPointF(w - 8, h - 0.5))

        tone_map = {
            "ok": ("#15803d", "#2eb82e", "#e6ffe6", "#102114"),
            "rf": ("#dc2626", "#ff4b4b", "#fee2e2", "#261013"),
            "geo": ("#b45309", "#f59e0b", "#fef3c7", "#261c0c"),
            "muted": ("#666672", "#787886", "#e4e4ec", "#16161c"),
        }
        tl, td, bl, bd = tone_map.get(self._status_tone, tone_map["muted"])
        st_col = QColor(td if is_dark else tl)
        st_bg = QColor(bd if is_dark else bl)

        p.setFont(self._badge_font)
        st_w = min(104, max(58, p.fontMetrics().horizontalAdvance(self._status_text) + 18))
        st_rect = QRectF(w - 132 - st_w, 9, st_w, 26)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(st_bg)
        p.drawRoundedRect(st_rect, 6, 6)
        p.setPen(st_col)
        p.drawText(st_rect, Qt.AlignmentFlag.AlignCenter, self._status_text)

        left_x = 10
        if self._show_app and self._pixmap is not None and not self._pixmap.isNull():
            p.drawPixmap(10, (h - 18) // 2, 18, 18, self._pixmap)
            left_x = 34

        left_limit = st_rect.x() - 8
        p.setFont(self._font)
        p.setPen(QColor(_th(self._app, "text", "#ececf2", "#18181b")))
        dom_elided = p.fontMetrics().elidedText(self._domain, Qt.TextElideMode.ElideRight, max(50, int(left_limit - left_x)))
        p.drawText(QRectF(left_x, 0, max(50, left_limit - left_x), h), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, dom_elided)

        ar = self._add_rect()
        p.setFont(self._badge_font)
        if self._in_bypass:
            p.setPen(QColor("#2eb82e" if is_dark else "#15803d"))
            p.drawText(ar, Qt.AlignmentFlag.AlignCenter, "В обходе")
        else:
            hov_a = self._hov_btn == "add"
            bg_a = _th(self._app, "surface_strong" if hov_a else "surface_hover", "#252532" if hov_a else "#1a1a22", "#d2d2de" if hov_a else "#dedee8")
            br_a = _th(self._app, "border_strong" if hov_a else "border", "#363646" if hov_a else "#252530", "#c6c6d4")
            p.setPen(QPen(QColor(br_a), 1.0))
            p.setBrush(QColor(bg_a))
            p.drawRoundedRect(ar, 7, 7)
            p.setPen(QColor(_th(self._app, "text", "#ffffff", "#18181b")))
            p.drawText(ar, Qt.AlignmentFlag.AlignCenter, "+ В обход")

        anr = self._analyze_rect()
        hov_an = self._hov_btn == "analyze"
        if hov_an:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(_th(self._app, "surface_strong", "#22222e", "#d6d6e2")))
            p.drawRoundedRect(anr, 7, 7)
        ic_col = QColor(_th(self._app, "text" if hov_an else "text_muted", "#e8e8f2" if hov_an else "#7c7c8a", "#18181b" if hov_an else "#555562"))
        pen = QPen(ic_col, 1.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        cx, cy = anr.center().x() - 1.5, anr.center().y() - 1.5
        p.drawEllipse(QPointF(cx, cy), 4.2, 4.2)
        p.drawLine(QPointF(cx + 3.0, cy + 3.0), QPointF(cx + 6.2, cy + 6.2))

        p.end()

class ThinProgressBar(QWidget):
    def __init__(self, app, accent_color="#0ea5e9", parent=None, height=6):
        super().__init__(parent)
        self._app = app
        self._accent = accent_color
        self._target = 0.0
        self._current = 0.0
        self._indeterminate = False
        self._pulse = 0.0
        self.setFixedHeight(height)
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)

    def set_accent(self, color):
        self._accent = color
        self.update()

    def refresh_theme(self):
        self.update()

    def set_progress(self, value):
        if value is None or value < 0:
            self._indeterminate = True
            if not self._timer.isActive():
                self._timer.start()
            self.update()
            return
        self._indeterminate = False
        self._target = max(0.0, min(1.0, float(value)))
        no_anim = bool(getattr(self._app, "no_animation_var", None) and self._app.no_animation_var.get())
        if no_anim or abs(self._target - self._current) < 0.002:
            self._current = self._target
            self._timer.stop()
        elif not self._timer.isActive():
            self._timer.start()
        self.update()

    def _tick(self):
        if self._indeterminate:
            self._pulse = (self._pulse + 0.024) % 1.0
            self.update()
            return
        diff = self._target - self._current
        if abs(diff) <= 0.004:
            self._current = self._target
            self._timer.stop()
        else:
            self._current += diff * 0.22
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        r = h / 2.0
        is_dark = self._app.is_dark()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(_th(self._app, "surface_hover", "#181820", "#dadae2")))
        p.drawRoundedRect(QRectF(0, 0, w, h), r, r)

        col = QColor(self._accent)
        p.setBrush(col)
        if self._indeterminate:
            seg = max(48.0, w * 0.24)
            x = -seg + self._pulse * (w + seg)
            p.setClipRect(QRectF(0, 0, w, h))
            p.drawRoundedRect(QRectF(x, 0, seg, h), r, r)
        elif self._current > 0.001:
            fw = max(h, w * self._current)
            p.drawRoundedRect(QRectF(0, 0, fw, h), r, r)
        p.end()

class CustomMethodRow(QWidget):
    activate_clicked = pyqtSignal()
    share_clicked = pyqtSignal()
    edit_clicked = pyqtSignal()
    delete_clicked = pyqtSignal()

    def __init__(self, app, name, summary="", active=False, parent=None):
        super().__init__(parent)
        self._app = app
        self._name = name
        self._summary = summary
        self._active = bool(active)
        self._hovered = False
        self._hov_btn = None
        self._copied = False
        self._name_font = make_font("Segoe UI", 14, "bold")
        self._sub_font = make_font("Consolas", 11)
        self._btn_font = make_font("Segoe UI", 12, "bold")
        self.setFixedHeight(54)
        self.setMouseTracking(True)

    def refresh_theme(self):
        self.update()

    def set_active(self, active):
        if self._active != bool(active):
            self._active = bool(active)
            self.update()

    def flash_copied(self):
        self._copied = True
        self.update()
        QTimer.singleShot(1300, self._clear_copied)

    def _clear_copied(self):
        self._copied = False
        self.update()

    def _del_rect(self):
        return QRectF(self.width() - 34, 13, 28, 28)

    def _edit_rect(self):
        return QRectF(self.width() - 68, 13, 28, 28)

    def _share_rect(self):
        return QRectF(self.width() - 74 - 96, 13, 96, 28)

    def _act_rect(self):
        sr = self._share_rect()
        return QRectF(sr.x() - 94, 13, 86, 28)

    def _hit_btn(self, pos):
        if self._del_rect().contains(pos):
            return "delete"
        if self._edit_rect().contains(pos):
            return "edit"
        if self._share_rect().contains(pos):
            return "share"
        if self._act_rect().contains(pos):
            return "activate"
        return None

    def mouseMoveEvent(self, event):
        hb = self._hit_btn(event.position())
        if hb != self._hov_btn:
            self._hov_btn = hb
            self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor if hb else Qt.CursorShape.ArrowCursor))
            tips = {
                "activate": "Выбрать и запустить этот метод" if not self._active else "Текущий выбранный метод",
                "share": "Скопировать короткий код WGO-...",
                "edit": "Изменить название или параметры",
                "delete": "Удалить метод"
            }
            self.setToolTip(tips.get(hb, self._name))
            self.update()
        super().mouseMoveEvent(event)

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self._hov_btn = None
        self.setCursor(QCursor(Qt.CursorShape.ArrowCursor))
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            hb = self._hit_btn(event.position())
            if hb == "activate":
                self.activate_clicked.emit()
            elif hb == "share":
                self.share_clicked.emit()
            elif hb == "edit":
                self.edit_clicked.emit()
            elif hb == "delete":
                self.delete_clicked.emit()
        super().mousePressEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        is_dark = self._app.is_dark()

        if self._hovered:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(_th(self._app, "surface", "#14141a", "#e2e2ea")))
            p.drawRoundedRect(QRectF(0, 1, w, h - 2), 10, 10)

        p.setPen(QPen(QColor(_th(self._app, "border", "#17171d", "#dadAE2")), 1.0))
        p.drawLine(QPointF(8, h - 0.5), QPointF(w - 8, h - 0.5))

        dot_col = QColor("#2eb82e" if self._active else _th(self._app, "text_dim", "#3d3d4a", "#b4b4c2"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(dot_col)
        p.drawEllipse(QPointF(16, h / 2.0), 4.0, 4.0)

        ar = self._act_rect()
        text_w = max(60, int(ar.x() - 36))
        p.setFont(self._name_font)
        p.setPen(QColor(_th(self._app, "text", "#ffffff", "#111111")))
        name_el = p.fontMetrics().elidedText(self._name, Qt.TextElideMode.ElideRight, text_w)
        p.drawText(QRectF(30, 8, text_w, 20), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, name_el)

        p.setFont(self._sub_font)
        p.setPen(QColor(_th(self._app, "text_muted", "#828292", "#666674")))
        sub_el = p.fontMetrics().elidedText(self._summary, Qt.TextElideMode.ElideRight, text_w)
        p.drawText(QRectF(30, 29, text_w, 16), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, sub_el)

        p.setFont(self._btn_font)
        if self._active:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#102415" if is_dark else "#dcfce7"))
            p.drawRoundedRect(ar, 7, 7)
            p.setPen(QColor("#2eb82e" if is_dark else "#15803d"))
            p.drawText(ar, Qt.AlignmentFlag.AlignCenter, "Активен")
        else:
            hov_a = self._hov_btn == "activate"
            bg_a = _th(self._app, "surface_strong" if hov_a else "surface_hover", "#262633" if hov_a else "#1b1b24", "#d2d2de" if hov_a else "#dedee8")
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(bg_a))
            p.drawRoundedRect(ar, 7, 7)
            p.setPen(QColor(_th(self._app, "text", "#ffffff", "#18181b")))
            p.drawText(ar, Qt.AlignmentFlag.AlignCenter, "Выбрать")

        sr = self._share_rect()
        hov_s = self._hov_btn == "share"
        if self._copied:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#102415" if is_dark else "#dcfce7"))
            p.drawRoundedRect(sr, 7, 7)
            p.setPen(QColor("#2eb82e" if is_dark else "#15803d"))
            p.drawText(sr, Qt.AlignmentFlag.AlignCenter, "Скопирован")
        else:
            bg_s = _th(self._app, "surface_strong" if hov_s else "surface", "#252532" if hov_s else "#16161e", "#d2d2de" if hov_s else "#e4e4ee")
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(bg_s))
            p.drawRoundedRect(sr, 7, 7)
            p.setPen(QColor(_th(self._app, "text" if hov_s else "text_muted", "#ffffff" if hov_s else "#b8b8c8", "#18181b" if hov_s else "#33333e")))
            p.drawText(sr, Qt.AlignmentFlag.AlignCenter, "Копировать")

        er = self._edit_rect()
        hov_e = self._hov_btn == "edit"
        if hov_e:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(_th(self._app, "surface_strong", "#22222e", "#d6d6e2")))
            p.drawRoundedRect(er, 7, 7)
        ec = QColor(_th(self._app, "text" if hov_e else "text_muted", "#ececf6" if hov_e else "#7c7c8c", "#18181b" if hov_e else "#555562"))
        pen_e = QPen(ec, 1.35)
        pen_e.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen_e.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen_e)
        p.setBrush(Qt.BrushStyle.NoBrush)
        ex, ey = er.center().x(), er.center().y()
        pen_path = QPainterPath()
        pen_path.moveTo(ex - 5.0, ey + 5.0)
        pen_path.lineTo(ex - 4.2, ey + 1.6)
        pen_path.lineTo(ex + 2.4, ey - 5.0)
        pen_path.lineTo(ex + 5.0, ey - 2.4)
        pen_path.lineTo(ex - 1.6, ey + 4.2)
        pen_path.closeSubpath()
        p.drawPath(pen_path)
        p.drawLine(QPointF(ex + 0.8, ey - 3.4), QPointF(ex + 3.4, ey - 0.8))

        dr = self._del_rect()
        hov_d = self._hov_btn == "delete"
        if hov_d:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#2b1417" if is_dark else "#fee2e2"))
            p.drawRoundedRect(dr, 7, 7)
        dc = QColor("#ff4b4b" if hov_d else ("#6c6c7c" if is_dark else "#70707e"))
        pen_d = QPen(dc, 1.6)
        pen_d.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen_d)
        dx, dy = dr.center().x(), dr.center().y()
        p.drawLine(QPointF(dx - 4.0, dy - 4.0), QPointF(dx + 4.0, dy + 4.0))
        p.drawLine(QPointF(dx + 4.0, dy - 4.0), QPointF(dx - 4.0, dy + 4.0))

        p.end()

class _SlideCanvas(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._old_pix = None
        self._new_pix = None
        self._progress = 1.0
        self._direction = 1
        self._orientation = "vertical"
        self._bg_hex = "#080808"

    def set_frame(self, old_pix, new_pix, progress, direction, orientation, bg_hex):
        self._old_pix = old_pix
        self._new_pix = new_pix
        self._progress = progress
        self._direction = direction
        self._orientation = orientation
        self._bg_hex = bg_hex
        self.update()

    def clear_pixmaps(self):
        self._old_pix = None
        self._new_pix = None

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        w, h = self.width(), self.height()
        parent = self.parent()
        app = getattr(parent, "_app", None)
        paint_wp = getattr(app, "paint_wallpaper_slice", None) if app is not None else None
        if paint_wp is not None and getattr(app, "has_wallpaper", lambda: False)():
            paint_wp(p, self, w, h)
        else:
            p.fillRect(0, 0, w, h, QColor(self._bg_hex))

        t = max(0.0, min(1.0, self._progress))
        ease = 1.0 - ((1.0 - t) ** 4)
        d = self._direction
        old_op = max(0.0, 1.0 - ease * 1.45)
        new_op = min(1.0, ease * 1.25)

        if self._orientation == "vertical":
            old_dy = int(round(-d * 10.0 * ease))
            new_dy = int(round(d * 22.0 * (1.0 - ease)))
            if self._old_pix is not None and not self._old_pix.isNull() and old_op > 0.01:
                p.setOpacity(old_op)
                p.drawPixmap(0, old_dy, self._old_pix)
            if self._new_pix is not None and not self._new_pix.isNull() and new_op > 0.01:
                p.setOpacity(new_op)
                p.drawPixmap(0, new_dy, self._new_pix)
        else:
            old_dx = int(round(-d * 12.0 * ease))
            new_dx = int(round(d * 26.0 * (1.0 - ease)))
            if self._old_pix is not None and not self._old_pix.isNull() and old_op > 0.01:
                p.setOpacity(old_op)
                p.drawPixmap(old_dx, 0, self._old_pix)
            if self._new_pix is not None and not self._new_pix.isNull() and new_op > 0.01:
                p.setOpacity(new_op)
                p.drawPixmap(new_dx, 0, self._new_pix)
        p.end()

class SlidingStackedWidget(QStackedWidget):
    def __init__(self, app, parent=None, orientation="vertical", duration_ms=185, bg_color=("#f2f2f2", "#080808")):
        super().__init__(parent)
        self._app = app
        self._orientation = orientation
        self._duration = max(80, int(duration_ms)) / 1000.0
        self._bg_color = bg_color
        self._canvas = _SlideCanvas(self)
        self._canvas.hide()
        self._old_pix = None
        self._new_pix = None
        self._start_ts = 0.0
        self._direction = 1
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(10)
        self._timer.timeout.connect(self._tick)

    def refresh_theme(self):
        if self._canvas.isVisible():
            self._finish()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._canvas.setGeometry(0, 0, self.width(), self.height())

    def _activate_tree(self, root):
        root.ensurePolished()
        if root.layout() is not None:
            root.layout().activate()
        for child in root.findChildren(QWidget):
            if child.layout() is not None:
                child.layout().activate()

    def slide_to(self, new_idx):
        if new_idx < 0 or new_idx >= self.count():
            return
        old_idx = self.currentIndex()
        if new_idx == old_idx:
            return
        no_anim = bool(getattr(self._app, "no_animation_var", None) and self._app.no_animation_var.get())
        if no_anim or not self.isVisible() or self.width() <= 10 or self.height() <= 10 or old_idx < 0:
            self._finish()
            super().setCurrentIndex(new_idx)
            return

        bg_hex = self._app.tc(self._bg_color)
        if self._canvas.isVisible():
            self._timer.stop()
            old_pix = self._canvas.grab()
            self._canvas.hide()
        else:
            old_w = self.widget(old_idx)
            old_pix = old_w.grab() if old_w is not None else None

        self._direction = 1 if new_idx > old_idx else -1
        super().setCurrentIndex(new_idx)
        new_w = self.widget(new_idx)
        if new_w is not None:
            new_w.setGeometry(0, 0, self.width(), self.height())
            self._activate_tree(new_w)
            new_pix = new_w.grab()
        else:
            new_pix = None

        self._old_pix = old_pix
        self._new_pix = new_pix
        self._start_ts = time.perf_counter()
        self._canvas.setGeometry(0, 0, self.width(), self.height())
        self._canvas.set_frame(self._old_pix, self._new_pix, 0.0, self._direction, self._orientation, bg_hex)
        self._canvas.show()
        self._canvas.raise_()
        self._timer.start()

    def _tick(self):
        elapsed = time.perf_counter() - self._start_ts
        prog = elapsed / self._duration
        if prog >= 1.0:
            self._finish()
            return
        bg_hex = self._app.tc(self._bg_color)
        self._canvas.set_frame(self._old_pix, self._new_pix, prog, self._direction, self._orientation, bg_hex)

    def _finish(self):
        if self._timer.isActive():
            self._timer.stop()
        self._canvas.hide()
        self._canvas.clear_pixmaps()
        self._old_pix = None
        self._new_pix = None

class WGoLogoWidget(QWidget):
    clicked = pyqtSignal()

    def __init__(self, app, accent_color="#0ea5e9", parent=None):
        super().__init__(parent)
        self._app = app
        self._accent = accent_color
        self._hovered = False
        self._angle = 35.0
        self._spin_vel = 0.0
        self._geom_cache = None
        self._geom_size = None
        self.setFixedHeight(80)
        self.setStyleSheet("background: transparent;")
        self.setMouseTracking(True)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        self._anim_timer = QTimer(self)
        self._anim_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._anim_timer.setInterval(33)
        self._anim_timer.timeout.connect(self._tick)

        nla = getattr(app, "no_logo_animation_var", None)
        if nla is not None:
            nla.trace_add("write", self._on_anim_pref_changed)

    def set_accent(self, color):
        self._accent = color
        self.update()

    def set_status(self, dpi_on, tg_on):
        return

    def refresh_theme(self):
        self._sync_timer()
        self.update()

    def trigger_sweep(self):
        if self._anim_disabled():
            return
        self._spin_vel = max(self._spin_vel, 11.0)
        self._sync_timer()

    def _anim_disabled(self):
        return bool(getattr(self._app, "no_logo_animation_var", None) and self._app.no_logo_animation_var.get())

    def _on_anim_pref_changed(self):
        if self._anim_disabled():
            self._spin_vel = 0.0
            self._anim_timer.stop()
        else:
            self._sync_timer()
        self.update()

    def _sync_timer(self):
        if self._anim_disabled() or not self.isVisible():
            self._anim_timer.stop()
            return
        fast = self._spin_vel > 0.25 or self._hovered
        interval = 16 if fast else 33
        if self._anim_timer.interval() != interval:
            self._anim_timer.setInterval(interval)
        if not self._anim_timer.isActive():
            self._anim_timer.start()

    def showEvent(self, event):
        super().showEvent(event)
        self._sync_timer()

    def hideEvent(self, event):
        self._anim_timer.stop()
        super().hideEvent(event)

    def enterEvent(self, event):
        self._hovered = True
        if not self._anim_disabled():
            self._spin_vel = max(self._spin_vel, 9.5)
            self._sync_timer()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self._sync_timer()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if not self._anim_disabled():
                self._spin_vel = max(self._spin_vel, 16.0)
                self._sync_timer()
            self.clicked.emit()
        super().mousePressEvent(event)

    def _tick(self):
        if self._anim_disabled() or not self.isVisible():
            self._anim_timer.stop()
            return
        if self._spin_vel > 0.25:
            self._angle = (self._angle - self._spin_vel) % 360.0
            self._spin_vel *= 0.92
            if self._spin_vel <= 0.25:
                self._spin_vel = 0.0
        else:
            step = 1.45 if self._hovered else 1.15
            self._angle = (self._angle - step) % 360.0
        self._sync_timer()
        self.update()

    def _ensure_geom(self, w, h):
        if self._geom_cache is not None and self._geom_size == (w, h):
            return self._geom_cache
        lh = 40.0
        ww, gw, od = 52.0, 36.0, 36.0
        gap1, gap2 = 6.5, 7.5
        tot = ww + gap1 + gw + gap2 + od
        sx = (w - tot) / 2.0
        sy = (h - lh) / 2.0

        sw = 8.6
        w_path = QPainterPath()
        w_path.moveTo(0.0, 0.0)
        w_path.lineTo(sw * 1.08, 0.0)
        w_path.lineTo(ww * 0.27, lh - sw * 1.15)
        w_path.lineTo(ww * 0.43, lh * 0.24)
        w_path.lineTo(ww * 0.57, lh * 0.24)
        w_path.lineTo(ww * 0.73, lh - sw * 1.15)
        w_path.lineTo(ww - sw * 1.08, 0.0)
        w_path.lineTo(ww, 0.0)
        w_path.lineTo(ww * 0.80, lh)
        w_path.lineTo(ww * 0.66, lh)
        w_path.lineTo(ww * 0.50, lh * 0.48)
        w_path.lineTo(ww * 0.34, lh)
        w_path.lineTo(ww * 0.20, lh)
        w_path.closeSubpath()

        notch = QPainterPath()
        notch.moveTo(-2.0, lh * 0.40)
        notch.lineTo(ww * 0.36, lh * 0.14)
        notch.lineTo(ww * 0.36, lh * 0.23)
        notch.lineTo(-2.0, lh * 0.49)
        notch.closeSubpath()
        w_path = w_path.subtracted(notch)
        w_path.translate(sx, sy)

        sg = 8.0
        ch = lh * 0.20
        g_path = QPainterPath()
        g_path.moveTo(ch, 0.0)
        g_path.lineTo(gw - ch * 0.5, 0.0)
        g_path.lineTo(gw, ch * 0.5)
        g_path.lineTo(gw, sg * 1.05)
        g_path.lineTo(ch + sg * 0.45, sg * 1.05)
        g_path.lineTo(sg, ch + sg * 0.25)
        g_path.lineTo(sg, lh - ch - sg * 0.25)
        g_path.lineTo(ch + sg * 0.45, lh - sg * 1.05)
        g_path.lineTo(gw - sg, lh - sg * 1.05)
        g_path.lineTo(gw - sg, lh * 0.57)
        g_path.lineTo(gw * 0.48, lh * 0.57)
        g_path.lineTo(gw * 0.56, lh * 0.41)
        g_path.lineTo(gw, lh * 0.41)
        g_path.lineTo(gw, lh - ch * 0.65)
        g_path.lineTo(gw - ch * 0.65, lh)
        g_path.lineTo(ch, lh)
        g_path.lineTo(0.0, lh - ch)
        g_path.lineTo(0.0, ch)
        g_path.closeSubpath()
        g_path.translate(sx + ww + gap1, sy)

        ocx = sx + ww + gap1 + gw + gap2 + od / 2.0
        ocy = sy + lh - od / 2.0
        osw = 6.6
        r = (od - osw) / 2.0
        self._geom_cache = (w_path, g_path, ocx, ocy, r, osw)
        self._geom_size = (w, h)
        return self._geom_cache

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        is_dark = self._app.is_dark()
        w_path, g_path, ocx, ocy, r, osw = self._ensure_geom(w, h)

        fg_col = QColor(_th(self._app, "text", "#f6f6fa", "#141418"))
        acc = QColor(self._accent)
        if not acc.isValid():
            acc = QColor("#0ea5e9")
        if not is_dark:
            lum = 0.299 * acc.red() + 0.587 * acc.green() + 0.114 * acc.blue()
            if lum > 170:
                acc = acc.darker(135)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(fg_col)
        p.drawPath(w_path)

        p.setBrush(acc)
        p.drawPath(g_path)

        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(acc.red(), acc.green(), acc.blue(), 64), osw))
        p.drawEllipse(QPointF(ocx, ocy), r, r)

        arc_r = QRectF(ocx - r, ocy - r, r * 2.0, r * 2.0)
        p.setPen(QPen(acc, osw, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        ang = self._angle
        p.drawArc(arc_r, int(ang * 16), int(115 * 16))
        p.drawArc(arc_r, int((ang + 145.0) * 16), int(75 * 16))
        p.drawArc(arc_r, int((ang + 245.0) * 16), int(85 * 16))

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(fg_col)
        p.drawEllipse(QPointF(ocx, ocy), osw * 0.34, osw * 0.34)

        if getattr(self._app, "is_seasonal_active", lambda: False)():
            br_w = w_path.boundingRect()
            hx = br_w.left() + 3.0
            hy = br_w.top() + 1.5
            p.save()
            p.translate(hx, hy)
            p.rotate(-22.0)
            hat = QPainterPath()
            hat.moveTo(-7.0, 2.0)
            hat.quadTo(-1.0, -13.5, 9.5, -9.0)
            hat.quadTo(5.0, -4.5, 7.5, 2.0)
            hat.closeSubpath()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#e63946"))
            p.drawPath(hat)
            p.setBrush(QColor("#ffffff"))
            p.drawRoundedRect(QRectF(-8.5, 0.2, 17.0, 4.2), 2.1, 2.1)
            p.drawEllipse(QPointF(10.0, -8.5), 2.9, 2.9)
            p.restore()
        p.end()

class LivePulseDot(QWidget):
    def __init__(self, app, color="#23c91d", active=False, size=14, parent=None):
        super().__init__(parent)
        self._app = app
        self._color = color
        self._active = bool(active)
        self._phase = 0.0
        self._kick = 0.0
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setStyleSheet("background: transparent;")
        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._step)
        if self._active:
            self._timer.start()

    def set_state(self, active, color=None):
        if color is not None:
            self._color = color
        self._active = bool(active)
        no_anim = bool(getattr(self._app, "no_animation_var", None) and self._app.no_animation_var.get())
        if self._active and not no_anim:
            if not self._timer.isActive():
                self._timer.start()
        else:
            if self._timer.isActive():
                self._timer.stop()
        self.update()

    def kick(self):
        self._kick = 1.0
        if self._active and not self._timer.isActive():
            no_anim = bool(getattr(self._app, "no_animation_var", None) and self._app.no_animation_var.get())
            if not no_anim:
                self._timer.start()
        self.update()

    def refresh_theme(self):
        self.update()

    def _step(self):
        if not self.isVisible() or not self._active:
            if not self._active:
                self._timer.stop()
            return
        self._phase = (self._phase + 0.14) % math.tau
        if self._kick > 0.0:
            self._kick = max(0.0, self._kick - 0.12)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        cx = self.width() * 0.5
        cy = self.height() * 0.5
        c = QColor(self._color)
        if self._active:
            pulse = 0.5 + 0.5 * math.sin(self._phase)
            ring_r = 4.2 + 2.2 * pulse + 1.4 * self._kick
            ring_a = int(38 + 52 * (1.0 - pulse) + 60 * self._kick)
            p.setBrush(QColor(c.red(), c.green(), c.blue(), min(190, ring_a)))
            p.drawEllipse(QPointF(cx, cy), ring_r, ring_r)
            p.setBrush(c)
            p.drawEllipse(QPointF(cx, cy), 3.3, 3.3)
        else:
            p.setBrush(QColor(c.red(), c.green(), c.blue(), 110))
            p.drawEllipse(QPointF(cx, cy), 2.8, 2.8)

class SnowOverlayWidget(QWidget):
    def __init__(self, app, parent=None):
        super().__init__(parent)
        self._app = app
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self._rng = random.Random()
        self._time = 0.0
        self._flakes = []
        self._inited_size = None
        self._bulbs = [
            "#ffd166", "#7dd3fc", "#fb7185", "#fff7ed",
            "#a7f3d0", "#ffd166", "#7dd3fc", "#fb7185",
        ]
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(30)
        self._timer.timeout.connect(self._tick)
        self.sync_state()

    def _spawn_flake(self, w, h, random_y=False):
        r = self._rng
        layer = r.choices([0, 1, 2], weights=[50, 35, 15])[0]
        if layer == 0:
            rad = r.uniform(1.0, 1.45)
            vy = r.uniform(16.0, 26.0)
            al = r.randint(55, 90)
            star = False
        elif layer == 1:
            rad = r.uniform(1.6, 2.3)
            vy = r.uniform(26.0, 40.0)
            al = r.randint(95, 140)
            star = False
        else:
            rad = r.uniform(2.7, 3.6)
            vy = r.uniform(34.0, 50.0)
            al = r.randint(120, 165)
            star = True
        return [
            r.uniform(0.0, max(100.0, float(w))),
            r.uniform(0.0, max(100.0, float(h))) if random_y else r.uniform(-16.0, -2.0),
            rad, vy, r.uniform(0.0, math.tau), r.uniform(0.6, 1.5), al, star, r.uniform(0.0, math.pi)
        ]

    def _ensure_flakes(self):
        w, h = self.width(), self.height()
        if w < 20 or h < 20:
            return
        if not self._flakes or self._inited_size != (w, h):
            self._flakes = [self._spawn_flake(w, h, random_y=True) for _ in range(38)]
            self._inited_size = (w, h)

    def sync_state(self):
        active = bool(getattr(self._app, "is_seasonal_active", lambda: False)())
        if active:
            if not self.isVisible():
                self.show()
            self.raise_()
            self._ensure_flakes()
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()
            if self.isVisible():
                self.hide()

    def refresh_theme(self):
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        if getattr(self._app, "is_seasonal_active", lambda: False)():
            self._ensure_flakes()
            if not self._timer.isActive():
                self._timer.start()

    def hideEvent(self, event):
        self._timer.stop()
        super().hideEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._ensure_flakes()

    def _tick(self):
        if not self.isVisible() or not getattr(self._app, "is_seasonal_active", lambda: False)():
            self._timer.stop()
            return
        dt = 0.030
        self._time += dt
        w = max(100.0, float(self.width()))
        h = max(100.0, float(self.height()))
        for f in self._flakes:
            f[1] += f[3] * dt
            f[0] += math.sin(self._time * f[5] + f[4]) * 12.0 * dt
            if f[7]:
                f[8] += dt * 0.8
            if f[1] > h + 8.0:
                nf = self._spawn_flake(w, h, random_y=False)
                f[:] = nf
            elif f[0] < -10.0:
                f[0] = w + 6.0
            elif f[0] > w + 10.0:
                f[0] = -6.0
        self.update()

    def paintEvent(self, event):
        if not getattr(self._app, "is_seasonal_active", lambda: False)():
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w = float(self.width())
        is_dark = self._app.is_dark()

        span = 68.0
        wire = QPainterPath()
        x = 0.0
        wire.moveTo(0.0, 2.0)
        bulb_pts = []
        idx = 0
        while x < w:
            nx = min(w, x + span)
            mx = (x + nx) * 0.5
            wire.quadTo(mx, 11.0, nx, 2.0)
            bulb_pts.append((mx, 6.8, idx))
            idx += 1
            x = nx

        wire_col = QColor(255, 255, 255, 26) if is_dark else QColor(40, 48, 64, 34)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(wire_col, 1.0))
        p.drawPath(wire)

        p.setPen(Qt.PenStyle.NoPen)
        for bx, by, bi in bulb_pts:
            pulse = 0.55 + 0.45 * math.sin(self._time * 2.1 + bi * 1.15)
            bc = QColor(self._bulbs[bi % len(self._bulbs)])
            if not is_dark and bc.name().lower() == "#fff7ed":
                bc = QColor("#f59e0b")
            glow_a = int((58 if is_dark else 42) * pulse)
            p.setBrush(QColor(bc.red(), bc.green(), bc.blue(), glow_a))
            p.drawEllipse(QPointF(bx, by + 2.2), 5.6, 5.6)
            core_a = int((185 + 65 * pulse) if is_dark else (175 + 65 * pulse))
            p.setBrush(QColor(bc.red(), bc.green(), bc.blue(), min(255, core_a)))
            p.drawEllipse(QPointF(bx, by + 2.2), 2.1, 2.6)

        snow_rgb = (238, 246, 255) if is_dark else (118, 162, 212)
        for fx, fy, rad, _, _, _, al, is_star, rot in self._flakes:
            col = QColor(snow_rgb[0], snow_rgb[1], snow_rgb[2], al)
            if is_star:
                p.setPen(QPen(col, 1.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                for k in range(3):
                    a = rot + k * (math.pi / 3.0)
                    dx = math.cos(a) * rad
                    dy = math.sin(a) * rad
                    p.drawLine(QPointF(fx - dx, fy - dy), QPointF(fx + dx, fy + dy))
            else:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(col)
                p.drawEllipse(QPointF(fx, fy), rad, rad)
        p.end()

class WallpaperRootFrame(RoundedFrame):
    def paintEvent(self, event):
        paint_wp = getattr(self._app, "paint_wallpaper_slice", None)
        if paint_wp is not None and getattr(self._app, "has_wallpaper", lambda: False)():
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            paint_wp(p, self, self.width(), self.height())
            p.end()

            return
        super().paintEvent(event)

class ThemePresetCard(QWidget):
    clicked = pyqtSignal()
    delete_clicked = pyqtSignal()

    def __init__(self, app, preset_id, title, colors, active=False, deletable=False, parent=None):
        super().__init__(parent)
        self._app = app
        self.preset_id = preset_id
        self._title = title
        self._colors = dict(colors)
        self._active = bool(active)
        self._deletable = bool(deletable)
        self._hovered = False
        self._hov_del = False
        self._font = make_font("Segoe UI", 11, "bold")
        self.setFixedSize(84, 62)
        self.setMouseTracking(True)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

    def set_active(self, active):
        a = bool(active)
        if self._active != a:
            self._active = a
            self.update()

    def refresh_theme(self):
        self.update()

    def _del_rect(self):
        return QRectF(self.width() - 18, 4, 14, 14)

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self._hov_del = False
        self.update()
        super().leaveEvent(event)

    def mouseMoveEvent(self, event):
        hd = self._deletable and self._del_rect().contains(event.position())
        if hd != self._hov_del:
            self._hov_del = hd
            self.update()
        super().mouseMoveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if self._deletable and self._del_rect().contains(event.position()):
                self.delete_clicked.emit()
            else:
                self.clicked.emit()
        super().mousePressEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        acc_now = QColor(self._app.tc(self._app.temp_accent_color))
        br_col = acc_now if self._active else QColor(_th(self._app, "border_strong" if self._hovered else "border", "#363646" if self._hovered else "#22222b", "#a8a8b6" if self._hovered else "#d0d0da"))
        bg_outer = QColor(_th(self._app, "surface_hover" if self._hovered else "surface", "#1a1a22" if self._hovered else "#131318", "#f0f0f6" if self._hovered else "#ffffff"))

        p.setPen(QPen(br_col, 1.8 if self._active else 1.0))
        p.setBrush(bg_outer)
        p.drawRoundedRect(QRectF(1.0, 1.0, w - 2.0, h - 2.0), 10, 10)

        pv = QRectF(6.0, 6.0, w - 12.0, 34.0)
        clip = QPainterPath()
        clip.addRoundedRect(pv, 6.0, 6.0)
        p.save()
        p.setClipPath(clip)

        c_bg = QColor(self._colors.get("bg", "#080808"))
        c_sb = QColor(self._colors.get("sidebar", "#0c0c0e"))
        c_cd = QColor(self._colors.get("card", "#121216"))
        c_br = QColor(self._colors.get("border", "#24242c"))
        c_ac = QColor(self._colors.get("accent", self._app.tc(self._app.temp_accent_color)))

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(c_bg)
        p.drawRect(pv)

        sb_w = pv.width() * 0.28
        p.setBrush(c_sb)
        p.drawRect(QRectF(pv.left(), pv.top(), sb_w, pv.height()))
        p.setBrush(c_br)
        p.drawRect(QRectF(pv.left() + sb_w, pv.top(), 1.0, pv.height()))

        p.setBrush(c_ac)
        p.drawRoundedRect(QRectF(pv.left() + 4.0, pv.top() + 8.0, sb_w - 8.0, 3.2), 1.6, 1.6)
        p.setBrush(QColor(c_br.red(), c_br.green(), c_br.blue(), 190))
        p.drawRoundedRect(QRectF(pv.left() + 4.0, pv.top() + 15.0, sb_w - 10.0, 2.5), 1.2, 1.2)
        p.drawRoundedRect(QRectF(pv.left() + 4.0, pv.top() + 21.0, sb_w - 9.0, 2.5), 1.2, 1.2)

        card_x = pv.left() + sb_w + 5.0
        card_w = pv.right() - card_x - 5.0
        p.setPen(QPen(c_br, 0.8))
        p.setBrush(c_cd)
        p.drawRoundedRect(QRectF(card_x, pv.top() + 5.0, card_w, 12.0), 3.0, 3.0)
        p.drawRoundedRect(QRectF(card_x, pv.top() + 20.0, card_w, 9.0), 3.0, 3.0)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(c_ac)
        p.drawRoundedRect(QRectF(card_x + 4.0, pv.top() + 9.5, card_w * 0.48, 3.0), 1.5, 1.5)
        p.restore()

        p.setPen(QPen(QColor(c_br.red(), c_br.green(), c_br.blue(), 140), 0.8))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(pv, 6.0, 6.0)

        p.setFont(self._font)
        p.setPen(QColor(_th(self._app, "text" if self._active else "text_muted", "#ffffff" if self._active else "#b8b8c6", "#111111" if self._active else "#44444e")))
        el = p.fontMetrics().elidedText(self._title, Qt.TextElideMode.ElideRight, int(w - 10))
        p.drawText(QRectF(5, 42, w - 10, 20), Qt.AlignmentFlag.AlignCenter, el)

        if self._deletable and self._hovered:
            dr = self._del_rect()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#e63946" if self._hov_del else "#1c1c24"))
            p.drawEllipse(dr)
            p.setPen(QPen(QColor("#ffffff"), 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            cx, cy = dr.center().x(), dr.center().y()
            p.drawLine(QPointF(cx - 2.6, cy - 2.6), QPointF(cx + 2.6, cy + 2.6))
            p.drawLine(QPointF(cx + 2.6, cy - 2.6), QPointF(cx - 2.6, cy + 2.6))

        p.end()

class ColorSwatchCard(QWidget):
    clicked = pyqtSignal()

    def __init__(self, app, label, color_hex="#0ea5e9", parent=None):
        super().__init__(parent)
        self._app = app
        self._label = label
        self._color = color_hex
        self._hovered = False
        self._title_font = make_font("Segoe UI", 12, "bold")
        self._hex_font = make_font("Consolas", 11)
        self.setFixedHeight(44)
        self.setMouseTracking(True)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

    def set_color(self, color_hex):
        if color_hex and self._color != color_hex:
            self._color = color_hex
            self.update()

    def refresh_theme(self):
        self.update()

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        bg = QColor(_th(self._app, "surface_hover" if self._hovered else "surface", "#1a1a22" if self._hovered else "#141419", "#f0f0f6" if self._hovered else "#ffffff"))
        br = QColor(self._app.tc(self._app.temp_accent_color)) if self._hovered else QColor(_th(self._app, "border", "#22222b", "#d4d4dc"))

        p.setPen(QPen(br, 1.2 if self._hovered else 1.0))
        p.setBrush(bg)
        p.drawRoundedRect(QRectF(0.8, 0.8, w - 1.6, h - 1.6), 10, 10)

        sw_col = QColor(self._color)
        if not sw_col.isValid():
            sw_col = QColor("#0ea5e9")
        p.setPen(QPen(QColor(255, 255, 255, 45) if self._app.is_dark() else QColor(0, 0, 0, 40), 1.0))
        p.setBrush(sw_col)
        p.drawRoundedRect(QRectF(10, (h - 24) / 2.0, 24, 24), 7, 7)

        p.setFont(self._title_font)
        p.setPen(QColor(_th(self._app, "text", "#f4f4f6", "#18181b")))
        p.drawText(QRectF(42, 4, w - 50, 19), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self._label)

        p.setFont(self._hex_font)
        p.setPen(QColor(_th(self._app, "text_muted", "#828290", "#666674")))
        p.drawText(QRectF(42, 22, w - 50, 16), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, sw_col.name().upper())
        p.end()

CreditsCard = TeamTile
