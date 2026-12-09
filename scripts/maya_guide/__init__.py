"""Maya Learning Guide: offline, read-only hover explanations."""
import time
from .qt import QtCore, QtGui, QtWidgets, main_window, valid, shiboken
from .capture import capture_at, _action_at, _control_ancestor
from .knowledge import KnowledgeBase, render_entry, render_fallback
from .ui import GuidePanel, GuidePopup, font_scale

__version__ = "0.2.4"
_controller = None


def _option(name, default):
    try:
        from maya import cmds
        key = "MayaLearningGuide_" + name
        return cmds.optionVar(query=key) if cmds.optionVar(exists=key) else default
    except (ImportError, RuntimeError, AttributeError):
        return default


def _save_option(name, value):
    try:
        from maya import cmds
        key = "MayaLearningGuide_" + name
        if isinstance(value, str):
            cmds.optionVar(stringValue=(key, value))
        else:
            cmds.optionVar(intValue=(key, int(value)))
    except (ImportError, RuntimeError, AttributeError):
        pass


def _delay(value):
    try:
        return max(300, min(3000, int(value)))
    except (ValueError, TypeError, OverflowError):
        return 700


def _text_input(widget):
    for _ in range(6):
        if not valid(widget):
            break
        if isinstance(widget, (QtWidgets.QLineEdit, QtWidgets.QTextEdit,
                               QtWidgets.QPlainTextEdit, QtWidgets.QAbstractSpinBox,
                               QtWidgets.QKeySequenceEdit)):
            return True
        if isinstance(widget, QtWidgets.QComboBox) and widget.isEditable():
            return True
        widget = widget.parentWidget()
    return False


class GuideController(QtCore.QObject):
    def __init__(self, parent=None, knowledge_directory=None):
        super().__init__(parent)
        self.kb = KnowledgeBase(knowledge_directory)
        self.automatic = bool(_option("automatic", 1))
        self.delay_ms = _delay(_option("delay", 700))
        self.autostart = bool(_option("autostart", 1))
        self.font_scale = font_scale(_option("font_scale", 125))
        self.manual_shortcut = "Shift+Q"
        self.sequence = None
        try:
            self.set_manual_shortcut(str(_option("shortcut", "Shift+Q")), persist=False)
        except ValueError:
            self.set_manual_shortcut("Shift+Q", persist=False)
        self.popup = GuidePopup(parent)
        self.popup.set_font_scale(self.font_scale)
        self.panel = GuidePanel(self, parent)
        self.timer = QtCore.QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self._tick)
        self._point = None
        self._hover_token = None
        self._popup_token = None
        self._sample_token = None
        self._sample = None
        self._sample_time = 0.0
        self._still_since = time.monotonic()
        self._shown = False
        self._running = True
        self.last_target = None
        self.last_entry = None
        QtWidgets.QApplication.instance().installEventFilter(self)
        self._update_timer()

    def _update_timer(self):
        if self._running and (self.automatic or self.popup.isVisible()):
            self.timer.start()
        else:
            self.timer.stop()

    def _hide_popup(self):
        self.popup.hide()
        self._popup_token = None
        self._update_timer()

    @staticmethod
    def _target_token(widget, point):
        if not valid(widget):
            return None
        try:
            # Match capture's owning control, including labels inside buttons and
            # tool buttons whose default action can change without mouse motion.
            control = _control_ancestor(widget)
            if not valid(control):
                return None
            action = _action_at(control, point)
            obj = action if valid(action) else control
            fields = []
            for name in ("objectName", "text", "toolTip", "statusTip", "whatsThis", "accessibleName"):
                getter = getattr(obj, name, None)
                if getter is not None:
                    value = getter()
                    if isinstance(value, str):
                        fields.append((name, value[:2500]))
            return (shiboken.getCppPointer(control)[0],
                    shiboken.getCppPointer(action)[0] if valid(action) else 0,
                    tuple(fields))
        except (RuntimeError, TypeError):
            return None

    @staticmethod
    def _target_sample(target):
        if target is None:
            return None
        return tuple(tuple(target.get(key, ())) if key in ("labels", "identities", "annotations")
                     else target.get(key, "") for key in
                     ("labels", "identities", "annotations", "command", "command_language", "path"))

    def _interaction_blocked(self):
        # File dialogs, confirmations and authentication windows keep their own input.
        return QtWidgets.QApplication.activeModalWidget() is not None

    def set_automatic(self, enabled):
        self.automatic = bool(enabled)
        _save_option("automatic", enabled)
        self._hide_popup()
        self._shown = False
        self._still_since = time.monotonic()
        self._update_timer()
        if valid(getattr(self, "panel", None)):
            self.panel.sync_settings()

    def set_autostart(self, enabled):
        """Whether the module's userSetup.py starts the guide with Maya."""
        self.autostart = bool(enabled)
        _save_option("autostart", self.autostart)
        if valid(getattr(self, "panel", None)):
            self.panel.sync_settings()

    def set_font_scale(self, percent):
        """说明字号百分比：100 小、125 中、150 大、180 特大。"""
        self.font_scale = font_scale(percent)
        _save_option("font_scale", self.font_scale)
        self.popup.set_font_scale(self.font_scale)
        self._hide_popup()
        if valid(getattr(self, "panel", None)):
            self.panel.sync_settings()

    def set_delay(self, delay):
        self.delay_ms = _delay(delay)
        _save_option("delay", self.delay_ms)
        self._still_since = time.monotonic()
        if valid(getattr(self, "panel", None)):
            self.panel.sync_settings()

    def set_manual_shortcut(self, text, persist=True):
        sequence = QtGui.QKeySequence(text)
        if sequence.isEmpty() or sequence.count() != 1:
            raise ValueError("请设置一个组合键，例如 Shift+Q 或 Ctrl+Alt+Q。")
        portable = sequence.toString(QtGui.QKeySequence.PortableText)
        first = sequence[0]
        key = first.key() if hasattr(first, "key") else int(first) & 0x01ffffff
        if key in (0, QtCore.Qt.Key_unknown, QtCore.Qt.Key_Control, QtCore.Qt.Key_Shift,
                   QtCore.Qt.Key_Alt, QtCore.Qt.Key_Meta):
            raise ValueError("请在修饰键之后再设置一个按键，例如 Shift+Q。")
        # Modifier required to avoid taking normal typing/navigation keys.
        if not any(prefix in portable for prefix in ("Ctrl+", "Alt+", "Shift+", "Meta+")):
            raise ValueError("查看键需要包含 Ctrl、Alt 或 Shift，避免占用普通按键。")
        self.sequence = sequence
        self.manual_shortcut = portable
        if hasattr(self, "panel") and valid(self.panel):
            self.panel.sync_settings()
        if persist:
            _save_option("shortcut", portable)

    def _own_widget(self, widget):
        while valid(widget) and isinstance(widget, QtWidgets.QWidget):
            if widget.property("mayaGuideOwned"):
                return True
            widget = widget.parentWidget()
        return False

    def _tick(self):
        if not self._running:
            return
        if not self.automatic and not self.popup.isVisible():
            self._update_timer()
            return
        point = QtGui.QCursor.pos()
        if QtGui.QGuiApplication.applicationState() != QtCore.Qt.ApplicationActive or self._interaction_blocked():
            self._hide_popup()
            self._point = None
            self._hover_token = None
            self._shown = False
            return
        if QtWidgets.QApplication.mouseButtons() != QtCore.Qt.NoButton:
            self._hide_popup()
            self._shown = False
            self._still_since = time.monotonic()
            return
        widget = QtWidgets.QApplication.widgetAt(point)
        token = self._target_token(widget, point)
        if self._point is None or token != self._hover_token or (point - self._point).manhattanLength() > 6:
            self._point = QtCore.QPoint(point)
            self._hover_token = token
            self._hide_popup()
            self._still_since = time.monotonic()
            self._shown = False
            return
        now = time.monotonic()
        if (self._shown and self._sample is not None and token == self._sample_token
                and now - self._sample_time >= 1.0):
            # Native command/sourceType changes need not emit Qt notifications.
            # Recheck only an already captured, still-hovered target, at most
            # once per second; unchanged metadata never rebuilds the popup.
            self._sample_time = now
            try:
                sample = self._target_sample(capture_at(point, widget))
            except (RuntimeError, TypeError):
                sample = None
            if sample != self._sample:
                self._hide_popup()
                self._sample = None
                self._sample_token = None
                self._still_since = now
                self._shown = False
                return
        if self.automatic and not self._shown and (now - self._still_since) * 1000 >= self.delay_ms:
            self._shown = True
            self.show_under_cursor(manual=False)

    def show_under_cursor(self, manual=True):
        if (not self._running
                or QtGui.QGuiApplication.applicationState() != QtCore.Qt.ApplicationActive
                or self._interaction_blocked()):
            self._hide_popup()
            return False
        point = QtGui.QCursor.pos()
        widget = QtWidgets.QApplication.widgetAt(point)
        if not valid(widget) or self._own_widget(widget):
            self._hide_popup()
            return False
        try:
            target = capture_at(point, widget)
        except (RuntimeError, TypeError):
            # A transient menu can disappear between widgetAt and the query.
            self._hide_popup()
            return False
        self._sample = self._target_sample(target)
        self._sample_token = self._target_token(widget, point)
        self._sample_time = time.monotonic()
        if target is None:
            if manual:
                self.panel.status.setText("这里没有可识别的按钮或菜单项；请悬停在功能控件上。")
            self._hide_popup()
            return False
        entry = self.kb.resolve(target)
        self.last_target, self.last_entry = target, entry
        if entry is None and not manual:
            # Unknown controls keep Maya's native tooltip during automatic hovering.
            self._hide_popup()
            return False
        content = render_entry(entry, compact=True) if entry else render_fallback(target)
        QtWidgets.QToolTip.hideText()
        self.popup.present(content, point, self._menu_rect(widget))
        self._point = QtCore.QPoint(point)
        self._hover_token = self._target_token(widget, point)
        self._popup_token = self._hover_token
        self._shown = True
        self._update_timer()
        return True

    @staticmethod
    def _menu_rect(widget):
        """Global frame of the open menu under the pointer, if any."""
        for _ in range(4):
            if not valid(widget):
                return None
            if isinstance(widget, QtWidgets.QMenu):
                return widget.frameGeometry()
            widget = widget.parentWidget()
        return None

    def eventFilter(self, obj, event):
        if not self._running:
            return False
        kind = event.type()
        if kind == QtCore.QEvent.ToolTip and self.popup.isVisible():
            point = QtGui.QCursor.pos()
            if self._target_token(QtWidgets.QApplication.widgetAt(point), point) == self._popup_token:
                return True
        if kind in (QtCore.QEvent.ShortcutOverride, QtCore.QEvent.KeyPress):
            matches = False
            if (not self._interaction_blocked() and not self._own_widget(obj)
                    and not _text_input(QtWidgets.QApplication.focusWidget())):
                try:
                    sequence = QtGui.QKeySequence(int(event.modifiers()) | event.key())
                except TypeError:
                    sequence = QtGui.QKeySequence(event.keyCombination())
                matches = sequence.matches(self.sequence) == QtGui.QKeySequence.ExactMatch
            if matches:
                event.accept()
                if kind == QtCore.QEvent.KeyPress and not event.isAutoRepeat():
                    self.show_under_cursor()
                return True
            if kind == QtCore.QEvent.KeyPress:
                self._hide_popup()
                self._shown = True
        elif kind == QtCore.QEvent.ApplicationDeactivate:
            self._hide_popup()
            # Reactivation can happen before the next timer timeout. Reset now,
            # rather than relying on _tick to observe the inactive application.
            self._point = None
            self._hover_token = None
            self._shown = False
        elif kind in (QtCore.QEvent.MouseButtonPress, QtCore.QEvent.Wheel):
            self._hide_popup()
            self._shown = True
        return False

    def show_panel(self):
        self.panel.show()
        self.panel.raise_()
        self.panel.activateWindow()

    def stop(self):
        if not self._running:
            return
        self._running = False
        self.timer.stop()
        QtWidgets.QApplication.instance().removeEventFilter(self)
        self.popup.hide()
        self.popup.deleteLater()
        self.panel.close()
        self.panel.deleteLater()
        self.deleteLater()


def start(show_panel=True):
    """Start once per Maya process. Repeated calls reuse the running controller."""
    global _controller
    app = QtWidgets.QApplication.instance()
    if app is None:
        raise RuntimeError("请在 Maya 的图形界面中运行学习指南。")
    if _controller is None or not valid(_controller) or not _controller._running:
        _controller = GuideController(main_window())
    if show_panel:
        _controller.show_panel()
    return _controller


def stop():
    """Remove timers/event filters and close guide windows."""
    global _controller
    if _controller is not None and valid(_controller):
        _controller.stop()
    _controller = None


SHELF_TAG = "MayaLearningGuide"
SHELF_COMMAND = "import maya_guide\nmaya_guide.start()"


def add_shelf_button():
    """Put a 学习指南 button on the current shelf (once) and save shelves.

    Returns (button, created). Nothing else in Maya's settings is changed,
    and userSetup.py stays untouched.
    """
    from maya import cmds, mel
    top = mel.eval("$mayaGuideShelfTop = $gShelfTopLevel")
    shelf = cmds.tabLayout(top, query=True, selectTab=True)
    if not shelf:
        raise RuntimeError("没有找到当前工具架，请先显示工具架。")
    for child in cmds.shelfLayout(shelf, query=True, childArray=True) or []:
        if (cmds.objectTypeUI(child) == "shelfButton"
                and cmds.shelfButton(child, query=True, docTag=True) == SHELF_TAG):
            return child, False
    button = cmds.shelfButton(
        parent=shelf, label="学习指南", imageOverlayLabel="学习", image1="pythonFamily.png",
        annotation="打开 Maya 学习指南：悬停按钮看中文说明", sourceType="python",
        command=SHELF_COMMAND, docTag=SHELF_TAG)
    try:
        mel.eval("saveAllShelves $gShelfTopLevel")
    except RuntimeError:
        pass  # Maya still saves shelves on exit
    return button, True


def set_autostart(enabled):
    """Turn automatic start with Maya on or off (saved in Maya preferences)."""
    if _controller is not None and valid(_controller) and _controller._running:
        _controller.set_autostart(enabled)
    else:
        _save_option("autostart", bool(enabled))


def set_font_scale(percent):
    """Change explanation text size: 100, 125, 150 or 180 (%)."""
    start(show_panel=False).set_font_scale(percent)


def set_manual_shortcut(sequence):
    start(show_panel=False).set_manual_shortcut(sequence)


def show_under_cursor():
    return start(show_panel=False).show_under_cursor()
