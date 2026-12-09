import html
from .qt import QtCore, QtGui, QtWidgets
from .knowledge import render_entry


STYLE = """
QDialog, QFrame#MayaGuidePopup { background:#222831; color:#e7eaf0; }
QLabel, QCheckBox { color:#e7eaf0; }
QLineEdit, QComboBox, QListWidget, QTextBrowser, QKeySequenceEdit {
  background:#181e26; color:#e7eaf0; border:1px solid #414b5c; border-radius:4px; padding:5px;
}
QListWidget::item { padding:7px; }
QListWidget::item:selected { background:#285c68; }
QPushButton { background:#324453; color:#eef3f8; border:1px solid #536576; border-radius:4px; padding:6px 10px; }
QPushButton:hover { background:#3e6573; }
"""

# 说明字号：百分比 -> 显示名。以 Maya 当前界面字号为 100%。
FONT_SCALES = ((100, "小"), (125, "中"), (150, "大"), (180, "特大"))
DEFAULT_FONT_SCALE = 125


def font_scale(value):
    """Nearest supported percentage; unknown values fall back to the default."""
    try:
        value = int(value)
    except (TypeError, ValueError, OverflowError):
        return DEFAULT_FONT_SCALE
    return min((abs(value - percent), percent) for percent, _ in FONT_SCALES)[1]


def body_pixels(percent):
    """Body text size in logical pixels.

    Based on the application's own font so Maya's interface scaling and
    high-DPI screens enlarge it, never below 13 px at 100%.
    """
    app = QtWidgets.QApplication.instance()
    base = QtGui.QFontInfo(app.font()).pixelSize() if app is not None else 13
    return max(12, round(max(13, base) * font_scale(percent) / 100.0))


class GuidePopup(QtWidgets.QFrame):
    def __init__(self, parent=None):
        super().__init__(parent, QtCore.Qt.ToolTip | QtCore.Qt.FramelessWindowHint)
        self.setObjectName("MayaGuidePopup")
        self.setProperty("mayaGuideOwned", True)
        self.setAttribute(QtCore.Qt.WA_ShowWithoutActivating)
        self.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)
        self.setFocusPolicy(QtCore.Qt.NoFocus)
        self.setStyleSheet(STYLE + "QFrame#MayaGuidePopup { border:1px solid #6cbfc9; border-radius:7px; }")
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(18, 12, 18, 12)
        self.label = QtWidgets.QLabel()
        self.label.setWordWrap(True)
        self.label.setTextFormat(QtCore.Qt.RichText)
        layout.addWidget(self.label)
        self.set_font_scale(DEFAULT_FONT_SCALE)

    def set_font_scale(self, percent):
        self.scale = font_scale(percent)
        self.label.setStyleSheet("QLabel {{ border:0; font-size:{}px; }}".format(body_pixels(self.scale)))

    @staticmethod
    def _screen_area(point):
        screen = QtGui.QGuiApplication.screenAt(point) or QtGui.QGuiApplication.primaryScreen()
        return screen.availableGeometry() if screen else QtCore.QRect(point, QtCore.QSize(640, 480))

    def _text_height(self, width):
        height = self.label.heightForWidth(width)
        return max(1, height if height >= 0 else self.label.sizeHint().height())

    def present(self, content, point, avoid=None):
        """Show near ``point``; ``avoid`` is a global rect (an open menu) the
        popup must not cover, so the next menu items stay readable."""
        # Qt screen geometry and widget sizes are both in logical pixels. Do
        # not multiply by devicePixelRatio on high-DPI or mixed-DPI monitors.
        area = self._screen_area(point)
        margin = min(8, max(0, min(area.width(), area.height()) // 8))
        available_width = max(1, area.width() - margin * 2)
        available_height = max(1, area.height() - margin * 2)
        horizontal_padding = min(18, max(0, (available_width - 1) // 4))
        vertical_padding = min(12, max(0, (available_height - 1) // 4))
        self.layout().setContentsMargins(horizontal_padding, vertical_padding,
                                        horizontal_padding, vertical_padding)
        # Wider for larger text so lines do not become a narrow column.
        width = max(1, min(int(420 * self.scale / 100), available_width - horizontal_padding * 2))
        max_height = max(1, min(640, available_height) - vertical_padding * 2)
        # Release the previous popup's fixed height first: QLabel never
        # reports a height below its minimum, so a short note shown after a
        # long one would keep the old height as blank space.
        # Apply the font-size style before measuring, or the first popup
        # is sized with the default font and clips the larger text.
        self.label.ensurePolished()
        self.label.setMinimumHeight(0)
        self.label.setMaximumHeight(16777215)
        self.label.setFixedWidth(width)
        self.label.setText(content)
        hint = "详细步骤请在学习面板中搜索阅读。"
        if self._text_height(width) > max_height:
            self.label.setText(content.split("<b>怎么用</b>", 1)[0] + "<p>" + hint + "</p>")
        if self._text_height(width) > max_height:
            # Custom knowledge can contain arbitrarily long titles/summaries.
            # Fit a plain excerpt by measurement rather than clipping the hint.
            document = QtGui.QTextDocument()
            document.setHtml(content)
            plain = document.toPlainText()
            low, high, fitted = 0, len(plain), ""
            while low <= high:
                length = (low + high) // 2
                text = html.escape(plain[:length]) + ("…" if length < len(plain) else "")
                candidate = "<p>" + text + "</p><p>" + hint + "</p>"
                self.label.setText(candidate)
                if self._text_height(width) <= max_height:
                    fitted, low = candidate, length + 1
                else:
                    high = length - 1
            self.label.setText(fitted or html.escape(hint))
        height = min(max_height, self._text_height(width))
        self.label.setFixedHeight(height)
        self.setFixedSize(min(available_width, width + horizontal_padding * 2),
                          min(available_height, height + vertical_padding * 2))
        size = self.size()
        x, y = point.x() + 24, point.y() + 24
        if avoid is not None and avoid.isValid():
            gap, side_x = 6, None
            if avoid.right() + 1 + gap + size.width() <= area.right() + 1 - margin:
                side_x = avoid.right() + 1 + gap
            elif avoid.left() - gap - size.width() >= area.left() + margin:
                side_x = avoid.left() - gap - size.width()
            if side_x is not None:
                # Beside the menu, level with the hovered item; clamp only vertically.
                y = max(area.top() + margin, min(point.y() - 12, area.bottom() + 1 - size.height() - margin))
                self.move(side_x, y)
                self.show()
                return
        if x + size.width() > area.right() + 1 - margin:
            x = point.x() - size.width() - 18
        if y + size.height() > area.bottom() + 1 - margin:
            y = area.bottom() + 1 - size.height() - margin
        x = max(area.left() + margin, min(x, area.right() + 1 - size.width() - margin))
        y = max(area.top() + margin, min(y, area.bottom() + 1 - size.height() - margin))
        self.move(x, y)
        self.show()


class GuidePanel(QtWidgets.QDialog):
    def __init__(self, controller, parent=None):
        super().__init__(parent, QtCore.Qt.Tool)
        self.controller = controller
        self.setObjectName("MayaLearningGuidePanel")
        self.setProperty("mayaGuideOwned", True)
        self.setAttribute(QtCore.Qt.WA_DeleteOnClose, False)
        self.setWindowTitle("Maya 学习指南")
        self.resize(890, 620)
        self.setStyleSheet(STYLE)
        root = QtWidgets.QVBoxLayout(self)
        title = QtWidgets.QLabel("Maya 学习指南  ·  鼠标停一下，看看这个功能怎么用")
        title.setWordWrap(True)
        title.setStyleSheet("font-size:17px; font-weight:600; padding:7px 0;")
        root.addWidget(title)
        row = QtWidgets.QGridLayout()
        self.auto = QtWidgets.QCheckBox("自动悬浮说明")
        self.auto.setChecked(controller.automatic)
        self.auto.toggled.connect(controller.set_automatic)
        row.addWidget(self.auto, 0, 0)
        row.addWidget(QtWidgets.QLabel("停留"), 0, 1)
        self.delay = QtWidgets.QSpinBox()
        self.delay.setRange(300, 3000)
        self.delay.setSingleStep(100)
        self.delay.setSuffix(" ms")
        self.delay.setValue(controller.delay_ms)
        self.delay.valueChanged.connect(controller.set_delay)
        row.addWidget(self.delay, 0, 2)
        self.autostart = QtWidgets.QCheckBox("随 Maya 启动")
        self.autostart.setToolTip("下次打开 Maya 时自动开启悬浮说明（不弹出本面板）")
        self.autostart.setChecked(controller.autostart)
        self.autostart.toggled.connect(controller.set_autostart)
        # Third row keeps the panel narrow enough for small high-DPI work areas.
        row.addWidget(self.autostart, 2, 0)
        row.addWidget(QtWidgets.QLabel("说明字号"), 2, 1)
        self.font_scale = QtWidgets.QComboBox()
        for percent, name in FONT_SCALES:
            self.font_scale.addItem(name, percent)
        self.font_scale.currentIndexChanged.connect(
            lambda index: controller.set_font_scale(self.font_scale.itemData(index)))
        row.addWidget(self.font_scale, 2, 2)
        row.setColumnStretch(4, 1)
        row.addWidget(QtWidgets.QLabel("手动查看键"), 1, 0)
        self.shortcut_edit = QtWidgets.QKeySequenceEdit(QtGui.QKeySequence(controller.manual_shortcut))
        self.shortcut_edit.setMaximumWidth(130)
        row.addWidget(self.shortcut_edit, 1, 1, 1, 2)
        apply_key = QtWidgets.QPushButton("设置查看键")
        apply_key.clicked.connect(self._apply_shortcut)
        row.addWidget(apply_key, 1, 3)
        root.addLayout(row)
        row = QtWidgets.QGridLayout()
        self.search = QtWidgets.QLineEdit()
        self.search.setPlaceholderText("搜索中文、英文或 Maya 命令，例如：挤出 / Extrude / polyExtrudeFacet")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.refresh)
        row.addWidget(self.search, 0, 0, 1, 2)
        self.category = QtWidgets.QComboBox()
        self.category.currentTextChanged.connect(self.refresh)
        row.addWidget(self.category, 1, 0)
        reload_button = QtWidgets.QPushButton("重载说明")
        reload_button.clicked.connect(self.reload)
        row.addWidget(reload_button, 1, 1)
        row.setColumnStretch(0, 1)
        root.addLayout(row)
        self.splitter = splitter = QtWidgets.QSplitter()
        self.list = QtWidgets.QListWidget()
        self.list.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Ignored)
        self.list.currentItemChanged.connect(self._selected)
        splitter.addWidget(self.list)
        self.detail = QtWidgets.QTextBrowser()
        self.detail.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Ignored)
        self.detail.setOpenExternalLinks(True)
        self.detail.setLineWrapMode(QtWidgets.QTextEdit.WidgetWidth)
        splitter.addWidget(self.detail)
        splitter.setSizes([255, 600])
        root.addWidget(splitter, 1)
        self.status = QtWidgets.QLabel()
        self.status.setWordWrap(True)
        self.status.setStyleSheet("color:#b4bfce; padding:3px;")
        root.addWidget(self.status)
        footer = QtWidgets.QHBoxLayout()
        hint = QtWidgets.QLabel("窗口可关闭，悬浮提示继续工作；停止插件可完整退出。")
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#b4bfce;")
        footer.addWidget(hint, 1)
        shelf = QtWidgets.QPushButton("添加到工具架")
        shelf.setToolTip("在当前工具架放一个「学习」按钮，重启 Maya 后点它即可打开指南")
        shelf.clicked.connect(self._add_shelf_button)
        footer.addWidget(shelf)
        stop = QtWidgets.QPushButton("停止插件")
        stop.clicked.connect(controller.stop)
        footer.addWidget(stop)
        root.addLayout(footer)
        self.reload(False)

    def _add_shelf_button(self):
        try:
            from . import add_shelf_button
            _, created = add_shelf_button()
            self.status.setText("已在当前工具架添加「学习」按钮。" if created else "当前工具架上已经有「学习」按钮。")
        except Exception as error:  # outside Maya, or no shelf visible
            self.status.setText("添加工具架按钮失败：" + str(error))

    def _apply_shortcut(self):
        try:
            sequence = self.shortcut_edit.keySequence().toString(QtGui.QKeySequence.PortableText)
            self.controller.set_manual_shortcut(sequence)
            self.sync_settings()
            self.status.setText("手动查看键：" + self.controller.manual_shortcut + "；输入文字时不拦截。")
        except ValueError as error:
            self.sync_settings()
            self.status.setText(str(error))

    def sync_settings(self):
        """Reflect settings changed through either the panel or Python API."""
        for widget, value, setter in (
                (self.auto, self.controller.automatic, self.auto.setChecked),
                (self.delay, self.controller.delay_ms, self.delay.setValue),
                (self.autostart, self.controller.autostart, self.autostart.setChecked),
                (self.font_scale, self.font_scale.findData(font_scale(self.controller.font_scale)),
                 self.font_scale.setCurrentIndex),
                (self.shortcut_edit, QtGui.QKeySequence(self.controller.manual_shortcut),
                 self.shortcut_edit.setKeySequence)):
            blocked = widget.blockSignals(True)
            try:
                setter(value)
            finally:
                widget.blockSignals(blocked)
        pixels = body_pixels(self.controller.font_scale)
        self.detail.setStyleSheet("QTextBrowser {{ font-size:{}px; }}".format(pixels + 1))
        self.list.setStyleSheet("QListWidget {{ font-size:{}px; }}".format(pixels))
        if hasattr(self, "status"):
            self._update_status()

    def _update_status(self):
        self.status.setText("显示 {} / {} 条说明 · {} · 输入框内不触发查看键".format(
            self.list.count(), len(self.controller.kb.entries), self.controller.manual_shortcut))
        if self.controller.kb.warnings:
            self.status.setText(self.status.text() + "；" + "；".join(self.controller.kb.warnings))

    def showEvent(self, event):
        self.sync_settings()
        super().showEvent(event)
        screen = self.screen() if hasattr(self, "screen") else QtGui.QGuiApplication.primaryScreen()
        if screen:
            area = screen.availableGeometry().adjusted(8, 8, -8, -8)
            self.resize(min(self.width(), area.width()), min(self.height(), area.height()))
            self.move(max(area.left(), min(self.x(), area.right() + 1 - self.width())),
                      max(area.top(), min(self.y(), area.bottom() + 1 - self.height())))

    def resizeEvent(self, event):
        if hasattr(self, "splitter"):
            orientation = QtCore.Qt.Vertical if self.width() < 650 else QtCore.Qt.Horizontal
            if self.splitter.orientation() != orientation:
                self.splitter.setOrientation(orientation)
                self.splitter.setSizes([180, 420] if orientation == QtCore.Qt.Vertical else [255, 600])
        super().resizeEvent(event)

    def reload(self, read=True):
        if read:
            try:
                self.controller.kb.reload()
            except (OSError, ValueError, TypeError) as error:
                self.status.setText("重载失败：" + str(error))
                return
        previous = self.category.currentText()
        self.category.blockSignals(True)
        self.category.clear()
        self.category.addItems(["全部"] + sorted({e["category"] for e in self.controller.kb.entries}))
        index = self.category.findText(previous)
        self.category.setCurrentIndex(max(index, 0))
        self.category.blockSignals(False)
        self.refresh()

    def refresh(self, *_):
        selected = self.list.currentItem()
        selected_id = selected.data(QtCore.Qt.UserRole) if selected else None
        scroll = self.detail.verticalScrollBar().value()
        entries = self.controller.kb.search(self.search.text(), self.category.currentText())
        blocked = self.list.blockSignals(True)
        self.list.clear()
        selected_row = 0
        for entry in entries:
            item = QtWidgets.QListWidgetItem(entry["title"])
            item.setData(QtCore.Qt.UserRole, entry["id"])
            item.setToolTip(entry["category"])
            self.list.addItem(item)
            if entry["id"] == selected_id:
                selected_row = self.list.count() - 1
        self.list.blockSignals(blocked)
        self._update_status()
        if entries:
            self.list.setCurrentRow(selected_row)
            if entries[selected_row]["id"] == selected_id:
                self.detail.verticalScrollBar().setValue(scroll)
        else:
            self.detail.setPlainText("没有找到匹配说明。试试更短的中文、英文名称或 Maya 命令。")

    def _selected(self, current, previous):
        if current:
            entry = self.controller.kb.by_id.get(current.data(QtCore.Qt.UserRole))
            if entry:
                self.detail.setHtml(render_entry(entry))
