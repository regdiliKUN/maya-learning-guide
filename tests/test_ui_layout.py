"""Qt-only layout/lifecycle regressions; never initialize or query Maya."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from maya_guide.knowledge import KnowledgeBase, render_entry
from maya_guide.qt import QtCore, QtGui, QtWidgets, valid
from maya_guide.ui import GuidePanel, GuidePopup

APP = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


class ControllerFixture:
    def __init__(self):
        self.kb = KnowledgeBase()
        self.automatic = True
        self.delay_ms = 700
        self.autostart = True
        self.font_scale = 125
        self.manual_shortcut = "Shift+Q"
        self.calls = []

    def set_font_scale(self, value):
        self.calls.append(("font_scale", value))
        self.font_scale = value

    def set_autostart(self, value):
        self.calls.append(("autostart", value))
        self.autostart = bool(value)

    def set_automatic(self, value):
        self.calls.append(("automatic", value))
        self.automatic = bool(value)

    def set_delay(self, value):
        self.calls.append(("delay", value))
        self.delay_ms = value

    def set_manual_shortcut(self, text):
        if text == "Q":
            raise ValueError("需要组合键")
        self.manual_shortcut = QtGui.QKeySequence(text).toString(QtGui.QKeySequence.PortableText)

    def stop(self):
        pass


class PopupLayoutTests(unittest.TestCase):
    def setUp(self):
        self.popup = GuidePopup()
        self.entry = KnowledgeBase().entries[0]

    def tearDown(self):
        self.popup.close()
        self.popup.deleteLater()
        APP.sendPostedEvents(None, QtCore.QEvent.DeferredDelete)

    def assert_inside(self, area):
        geometry = self.popup.geometry()
        self.assertGreater(geometry.width(), 0)
        self.assertGreater(geometry.height(), 0)
        self.assertTrue(area.contains(geometry), (area, geometry))

    def test_small_screen_all_corners_and_negative_monitor_origin(self):
        area = QtCore.QRect(-600, -180, 260, 180)
        with patch.object(self.popup, "_screen_area", return_value=area):
            for point in (area.topLeft(), area.topRight(), area.bottomLeft(), area.bottomRight()):
                self.popup.present(render_entry(self.entry, compact=True), point)
                self.assert_inside(area)

    def test_long_custom_summary_is_bounded_and_reading_hint_remains(self):
        area = QtCore.QRect(0, 0, 320, 240)
        entry = dict(self.entry, title="非常长的自定义标题" * 100,
                     summary="很长且不能完全显示的自定义功能说明" * 200)
        with patch.object(self.popup, "_screen_area", return_value=area):
            self.popup.present(render_entry(entry, compact=True), area.center())
            self.assert_inside(area)
            self.assertIn("学习面板", self.popup.label.text())
            self.assertLess(len(self.popup.label.text()), len(render_entry(entry)))

    def test_logical_screen_geometry_is_not_scaled_twice(self):
        # A logical 640x360 work area can represent a 1280x720 display at 200%.
        area = QtCore.QRect(1920, 0, 640, 360)
        with patch.object(self.popup, "_screen_area", return_value=area):
            self.popup.present(render_entry(self.entry, compact=True), area.bottomRight())
            self.assert_inside(area)
            # Logical width limit for the current text size (420 at 100%) plus padding.
            self.assertLessEqual(self.popup.width(), int(420 * self.popup.scale / 100) + 36)

    def test_popup_grows_again_after_previous_compact_presentation(self):
        content = render_entry(self.entry, compact=True)
        with patch.object(self.popup, "_screen_area", return_value=QtCore.QRect(0, 0, 240, 160)):
            self.popup.present(content, QtCore.QPoint(100, 80))
            small = self.popup.width()
        with patch.object(self.popup, "_screen_area", return_value=QtCore.QRect(0, 0, 1920, 1080)):
            self.popup.present(content, QtCore.QPoint(100, 80))
            self.assertGreater(self.popup.width(), small)
            self.assertEqual(self.popup.label.text(), content)


    def test_short_note_after_long_note_has_no_leftover_height(self):
        # 0.2.1 kept the previous fixed label height, leaving blank space.
        from maya_guide.knowledge import render_fallback
        short = render_fallback({"labels": ["NoSuchThing"], "annotations": ["Unknown widget"]})
        with patch.object(self.popup, "_screen_area", return_value=QtCore.QRect(0, 0, 1920, 1080)):
            self.popup.present(short, QtCore.QPoint(100, 80))
            alone = self.popup.height()
            self.popup.present(render_entry(self.entry, compact=True), QtCore.QPoint(100, 80))
            self.assertGreater(self.popup.height(), alone)
            self.popup.present(short, QtCore.QPoint(100, 80))
            self.assertEqual(self.popup.height(), alone)

    def test_larger_text_size_enlarges_font_and_width(self):
        from maya_guide.ui import body_pixels
        content = render_entry(self.entry, compact=True)
        sizes = []
        with patch.object(self.popup, "_screen_area", return_value=QtCore.QRect(0, 0, 3840, 2160)):
            for percent in (100, 150):
                self.popup.set_font_scale(percent)
                self.popup.present(content, QtCore.QPoint(100, 80))
                sizes.append((body_pixels(percent), self.popup.width(), self.popup.height()))
        self.assertGreater(sizes[1][0], sizes[0][0])
        self.assertGreater(sizes[1][1], sizes[0][1])
        self.assertIn("font-size:{}px".format(sizes[1][0]), self.popup.label.styleSheet())

    def test_font_scale_values_are_clamped(self):
        from maya_guide.ui import font_scale
        self.assertEqual([font_scale(v) for v in (100, 125, 160, 999, "x", None)], [100, 125, 150, 180, 125, 125])

    def test_menu_popup_sits_beside_the_open_menu(self):
        area = QtCore.QRect(0, 0, 1920, 1080)
        content = render_entry(self.entry, compact=True)
        with patch.object(self.popup, "_screen_area", return_value=area):
            menu = QtCore.QRect(100, 50, 160, 300)
            self.popup.present(content, QtCore.QPoint(150, 80), menu)
            self.assertFalse(self.popup.geometry().intersects(menu))
            self.assertGreater(self.popup.x(), menu.right())
            # No room on the right: go to the left of the menu instead.
            menu = QtCore.QRect(1700, 50, 200, 300)
            self.popup.present(content, QtCore.QPoint(1750, 80), menu)
            self.assertFalse(self.popup.geometry().intersects(menu))
            self.assert_inside(area)


class PanelBehaviorTests(unittest.TestCase):
    def setUp(self):
        self.controller = ControllerFixture()
        self.panel = GuidePanel(self.controller)
        self.panel.show()
        APP.processEvents()

    def tearDown(self):
        self.panel.close()
        self.panel.deleteLater()
        APP.sendPostedEvents(None, QtCore.QEvent.DeferredDelete)

    def selected_id(self):
        return self.panel.list.currentItem().data(QtCore.Qt.UserRole)

    def test_reload_and_category_keep_existing_selection(self):
        self.panel.list.setCurrentRow(14)
        selected = self.selected_id()
        self.panel.reload()
        self.assertEqual(self.selected_id(), selected)
        self.panel.category.setCurrentText(self.controller.kb.by_id[selected]["category"])
        self.assertEqual(self.selected_id(), selected)

    def test_filter_preserves_matching_selection_and_handles_no_results(self):
        self.panel.list.setCurrentRow(14)
        selected = self.selected_id()
        self.panel.search.setText(self.controller.kb.by_id[selected]["title"])
        self.assertEqual(self.selected_id(), selected)
        self.panel.search.setText("__this_function_does_not_exist_938749__")
        self.assertEqual(self.panel.list.count(), 0)
        self.assertIn("没有找到", self.panel.detail.toPlainText())
        self.panel.search.clear()
        self.assertGreater(self.panel.list.count(), 100)

    def test_close_reopen_keeps_qt_object_and_syncs_settings_without_writing(self):
        self.panel.close()
        self.assertFalse(self.panel.isVisible())
        self.assertTrue(valid(self.panel))
        self.controller.automatic = False
        self.controller.delay_ms = 1200
        self.controller.autostart = False
        self.controller.manual_shortcut = "Ctrl+Alt+Q"
        self.controller.calls.clear()
        self.panel.show()
        APP.processEvents()
        self.assertTrue(self.panel.isVisible())
        self.assertFalse(self.panel.auto.isChecked())
        self.assertEqual(self.panel.delay.value(), 1200)
        self.assertFalse(self.panel.autostart.isChecked())
        self.assertEqual(self.panel.shortcut_edit.keySequence().toString(), "Ctrl+Alt+Q")
        self.assertIn("Ctrl+Alt+Q", self.panel.status.text())
        self.assertEqual(self.controller.calls, [])

    def test_font_size_combo_writes_setting_and_resizes_detail(self):
        self.panel.font_scale.setCurrentIndex(self.panel.font_scale.findData(180))
        self.assertEqual(self.controller.calls[-1], ("font_scale", 180))
        self.panel.sync_settings()
        self.assertIn("font-size", self.panel.detail.styleSheet())

    def test_autostart_checkbox_writes_setting(self):
        self.panel.autostart.setChecked(False)
        self.assertEqual(self.controller.calls[-1], ("autostart", False))
        self.panel.autostart.setChecked(True)
        self.assertEqual(self.controller.calls[-1], ("autostart", True))

    def test_invalid_shortcut_restores_effective_value(self):
        self.panel.shortcut_edit.setKeySequence(QtGui.QKeySequence("Q"))
        self.panel._apply_shortcut()
        self.assertEqual(self.controller.manual_shortcut, "Shift+Q")
        self.assertEqual(self.panel.shortcut_edit.keySequence().toString(), "Shift+Q")
        self.assertIn("需要组合键", self.panel.status.text())

    def test_applied_shortcut_shows_canonical_effective_value(self):
        self.panel.shortcut_edit.setKeySequence(QtGui.QKeySequence("ctrl+alt+q"))
        self.panel._apply_shortcut()
        self.assertEqual(self.controller.manual_shortcut, "Ctrl+Alt+Q")
        self.assertIn("Ctrl+Alt+Q", self.panel.status.text())

    def test_narrow_panel_stacks_list_and_complete_detail_scrolls(self):
        self.panel.resize(480, 420)
        APP.processEvents()
        self.assertEqual(self.panel.splitter.orientation(), QtCore.Qt.Vertical)
        selected = self.selected_id()
        self.controller.kb.by_id[selected]["summary"] = "长说明可通过滚动完整阅读。" * 500
        self.panel._selected(self.panel.list.currentItem(), None)
        APP.processEvents()
        self.assertIn("长说明可通过滚动完整阅读。" * 500, self.panel.detail.toPlainText())
        self.assertGreater(self.panel.detail.verticalScrollBar().maximum(), 0)
        self.panel.resize(900, 620)
        APP.processEvents()
        self.assertEqual(self.panel.splitter.orientation(), QtCore.Qt.Horizontal)

    def test_panel_fits_common_high_dpi_logical_work_area(self):
        self.panel.resize(620, 340)
        APP.processEvents()
        self.assertLessEqual(self.panel.width(), 620)
        self.assertLessEqual(self.panel.height(), 340)
        self.assertEqual(self.panel.splitter.orientation(), QtCore.Qt.Vertical)

    def test_reload_failure_preserves_current_content(self):
        selected = self.selected_id()
        with patch.object(self.controller.kb, "reload", side_effect=OSError("读入失败")):
            self.panel.reload()
        self.assertEqual(self.selected_id(), selected)
        self.assertIn("重载失败", self.panel.status.text())


if __name__ == "__main__":
    unittest.main()
