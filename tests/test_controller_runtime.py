"""Regression tests for idle polling, modal input and changing hover targets."""
import os
import sys
import time
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import maya_guide
from maya_guide import capture
from maya_guide.qt import QtCore, QtGui, QtWidgets

APP = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


class ControllerRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.stack.enter_context(patch.object(maya_guide, "_option", lambda name, default: default))
        self.stack.enter_context(patch.object(maya_guide, "_save_option"))
        self.controller = maya_guide.GuideController()
        self.controller.timer.stop()
        self.button = QtWidgets.QPushButton("Extrude")
        self.other = QtWidgets.QPushButton("Bevel")
        self.button.show()
        self.other.show()
        APP.processEvents()
        self.point = self.button.mapToGlobal(self.button.rect().center())
        self.stack.enter_context(patch.object(QtGui.QCursor, "pos", return_value=self.point))
        self.widget_at = self.stack.enter_context(patch.object(QtWidgets.QApplication, "widgetAt", return_value=self.button))
        self.stack.enter_context(patch.object(QtWidgets.QApplication, "activeModalWidget", return_value=None))
        self.stack.enter_context(patch.object(QtWidgets.QApplication, "mouseButtons", return_value=QtCore.Qt.NoButton))
        self.stack.enter_context(patch.object(QtGui.QGuiApplication, "applicationState", return_value=QtCore.Qt.ApplicationActive))
        self.stack.enter_context(patch.object(maya_guide, "capture_at", side_effect=lambda point, widget: capture.capture_at(point, widget, use_maya=False)))

    def tearDown(self):
        self.controller.stop()
        self.button.close()
        self.other.close()
        self.button.deleteLater()
        self.other.deleteLater()
        self.stack.close()
        APP.processEvents()

    def test_disabled_auto_has_no_idle_polling(self):
        self.controller.set_automatic(False)
        self.assertFalse(self.controller.timer.isActive())
        self.assertTrue(self.controller.show_under_cursor())
        self.assertTrue(self.controller.timer.isActive())
        self.controller._hide_popup()
        self.assertFalse(self.controller.timer.isActive())
        self.controller.set_automatic(True)
        self.assertTrue(self.controller.timer.isActive())

    def test_stationary_pointer_restarts_dwell_when_widget_changes(self):
        self.controller._tick()
        self.controller._still_since = time.monotonic() - 2
        self.controller._tick()
        self.assertTrue(self.controller.popup.isVisible())
        self.assertEqual(self.controller.last_entry["id"], "extrude")
        self.widget_at.return_value = self.other
        self.controller._tick()
        self.assertFalse(self.controller.popup.isVisible())
        self.assertFalse(self.controller._shown)
        self.controller._still_since = time.monotonic() - 2
        self.controller._tick()
        self.assertTrue(self.controller.popup.isVisible())
        self.assertNotEqual(self.controller.last_entry["id"], "extrude")

    def test_modal_dialog_preserves_shortcuts_and_hides_guide(self):
        self.assertTrue(self.controller.show_under_cursor())
        dialog = QtWidgets.QDialog()
        try:
            with patch.object(QtWidgets.QApplication, "activeModalWidget", return_value=dialog):
                self.assertFalse(self.controller.show_under_cursor())
                self.assertFalse(self.controller.popup.isVisible())
                event = QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_Q, QtCore.Qt.ShiftModifier)
                self.assertFalse(self.controller.eventFilter(self.button, event))
        finally:
            dialog.deleteLater()

    def test_deleted_transient_control_query_does_not_escape(self):
        with patch.object(maya_guide, "capture_at", side_effect=RuntimeError("deleted Qt object")):
            self.assertFalse(self.controller.show_under_cursor())
            self.assertFalse(self.controller.popup.isVisible())

    def test_unknown_target_removes_previous_manual_popup(self):
        self.assertTrue(self.controller.show_under_cursor())
        self.button.setText("UnknownButton")
        self.assertFalse(self.controller.show_under_cursor(manual=False))
        self.assertFalse(self.controller.popup.isVisible())

    def test_scripting_settings_sync_visible_controls(self):
        self.controller.set_manual_shortcut("Ctrl+Alt+Q")
        self.controller.set_delay(1200)
        self.controller.set_automatic(False)
        self.assertEqual(self.controller.panel.delay.value(), 1200)
        self.assertFalse(self.controller.panel.auto.isChecked())
        self.assertEqual(self.controller.panel.shortcut_edit.keySequence().toString(), "Ctrl+Alt+Q")

    def test_corrupt_delay_settings_fall_back(self):
        for bad in (None, [], "oops", float("inf")):
            self.assertEqual(maya_guide._delay(bad), 700)
        self.assertEqual(maya_guide._delay(99999), 3000)

    def test_modifier_only_shortcut_is_rejected(self):
        for sequence in ("Ctrl+", "Ctrl+Shift", "Shift+", "Ctrl+UnknownThing"):
            with self.assertRaises(ValueError):
                self.controller.set_manual_shortcut(sequence)
        self.assertEqual(self.controller.manual_shortcut, "Shift+Q")

    def test_still_target_queries_metadata_once(self):
        self.controller._tick()
        self.controller._still_since = time.monotonic() - 2
        with patch.object(maya_guide, "capture_at", wraps=maya_guide.capture_at) as read:
            for _ in range(20):
                self.controller._tick()
            self.assertEqual(read.call_count, 1)

    def test_menu_action_change_invalidates_stationary_popup(self):
        menu = QtWidgets.QMenu()
        first = menu.addAction("Extrude")
        second = menu.addAction("Bevel")
        self.widget_at.return_value = menu
        try:
            with patch.object(menu, "actionAt", return_value=first) as action:
                self.controller._tick()
                self.controller._still_since = time.monotonic() - 2
                self.controller._tick()
                self.assertTrue(self.controller.popup.isVisible())
                action.return_value = second
                self.controller._tick()
                self.assertFalse(self.controller.popup.isVisible())
                self.assertFalse(self.controller._shown)
        finally:
            menu.deleteLater()

    def show_automatic_target(self):
        self.controller._tick()
        self.controller._still_since = time.monotonic() - 2
        self.controller._tick()
        self.assertTrue(self.controller.popup.isVisible())

    def assert_restarts_with_bevel(self):
        self.controller._tick()
        self.assertFalse(self.controller.popup.isVisible())
        self.assertFalse(self.controller._shown)
        self.controller._still_since = time.monotonic() - 2
        self.controller._tick()
        self.assertEqual(self.controller.last_entry["id"], "bevel")

    def test_stationary_button_text_change_restarts_description(self):
        self.show_automatic_target()
        self.button.setText("Bevel")
        self.assert_restarts_with_bevel()

    def test_stationary_button_tooltip_change_restarts_description(self):
        self.button.setText("")
        self.button.setToolTip("Extrude")
        self.show_automatic_target()
        self.button.setToolTip("Bevel")
        self.assert_restarts_with_bevel()

    def test_stationary_nested_label_tracks_owning_button_changes(self):
        label = QtWidgets.QLabel("decoration", self.button)
        self.widget_at.return_value = label
        self.show_automatic_target()
        self.button.setText("Bevel")
        self.assert_restarts_with_bevel()

    def test_same_menu_action_content_change_restarts_description(self):
        menu = QtWidgets.QMenu()
        action = menu.addAction("Extrude")
        self.widget_at.return_value = menu
        try:
            with patch.object(menu, "actionAt", return_value=action):
                self.show_automatic_target()
                action.setText("Bevel")
                self.assert_restarts_with_bevel()
        finally:
            menu.deleteLater()

    def test_toolbutton_default_action_replacement_restarts_description(self):
        button = QtWidgets.QToolButton()
        first = QtGui.QAction("Extrude", button) if hasattr(QtGui, "QAction") else QtWidgets.QAction("Extrude", button)
        second = QtGui.QAction("Bevel", button) if hasattr(QtGui, "QAction") else QtWidgets.QAction("Bevel", button)
        triggered = []
        second.triggered.connect(lambda: triggered.append(True))
        button.setDefaultAction(first)
        self.widget_at.return_value = button
        try:
            self.show_automatic_target()
            button.setDefaultAction(second)
            self.assert_restarts_with_bevel()
            self.assertEqual(triggered, [])
        finally:
            button.deleteLater()

    def test_command_only_change_rechecks_at_bounded_interval(self):
        target = {"labels": [], "identities": [], "annotations": [],
                  "command": "polyExtrudeFacet;", "command_language": "mel", "path": "testButton"}
        clock = [100.0]
        with patch.object(maya_guide.time, "monotonic", side_effect=lambda: clock[0]), \
                patch.object(maya_guide, "capture_at", side_effect=lambda *args: dict(target)) as read:
            self.controller._tick()
            clock[0] += 2
            self.controller._tick()
            self.assertEqual(self.controller.last_entry["id"], "extrude")
            for _ in range(20):
                self.controller._tick()
            self.assertEqual(read.call_count, 1)
            target["command"] = "polyBevel3;"
            clock[0] += 1.1
            self.controller._tick()
            self.assertFalse(self.controller.popup.isVisible())
            self.assertFalse(self.controller._shown)
            self.assertEqual(read.call_count, 2)
            clock[0] += 2
            self.controller._tick()
            self.assertEqual(self.controller.last_entry["id"], "bevel")

    def test_unchanged_metadata_rechecks_without_representing_popup(self):
        clock = [100.0]
        with patch.object(maya_guide.time, "monotonic", side_effect=lambda: clock[0]), \
                patch.object(maya_guide, "capture_at", wraps=maya_guide.capture_at) as read, \
                patch.object(self.controller.popup, "present", wraps=self.controller.popup.present) as present:
            self.controller._tick()
            clock[0] += 2
            self.controller._tick()
            for _ in range(20):
                self.controller._tick()
            self.assertEqual(read.call_count, 1)
            clock[0] += 1.1
            self.controller._tick()
            self.assertEqual(read.call_count, 2)
            self.assertEqual(present.call_count, 1)

    def test_command_refresh_hides_manual_popup_without_enabling_auto(self):
        self.controller.set_automatic(False)
        clock = [100.0]
        target = {"labels": [], "identities": [], "annotations": [],
                  "command": "polyExtrudeFacet;", "command_language": "mel", "path": "testButton"}
        with patch.object(maya_guide.time, "monotonic", side_effect=lambda: clock[0]), \
                patch.object(maya_guide, "capture_at", side_effect=lambda *args: dict(target)):
            self.assertTrue(self.controller.show_under_cursor())
            target["command"] = "polyBevel3;"
            clock[0] += 1.1
            self.controller._tick()
            self.assertFalse(self.controller.popup.isVisible())
            self.assertFalse(self.controller.timer.isActive())

    def test_unknown_control_command_can_become_known_without_mouse_motion(self):
        target = {"labels": [], "identities": [], "annotations": [],
                  "command": "customCommand;", "command_language": "mel", "path": "testButton"}
        clock = [100.0]
        with patch.object(maya_guide.time, "monotonic", side_effect=lambda: clock[0]), \
                patch.object(maya_guide, "capture_at", side_effect=lambda *args: dict(target)):
            self.controller._tick()
            clock[0] += 2
            self.controller._tick()
            self.assertFalse(self.controller.popup.isVisible())
            self.assertTrue(self.controller._shown)
            target["command"] = "polyBevel3;"
            clock[0] += 1.1
            self.controller._tick()
            self.assertFalse(self.controller._shown)
            clock[0] += 2
            self.controller._tick()
            self.assertEqual(self.controller.last_entry["id"], "bevel")
            self.assertTrue(self.controller.popup.isVisible())

    def test_disabled_auto_never_queries_metadata_without_manual_popup(self):
        self.controller.set_automatic(False)
        with patch.object(maya_guide, "capture_at") as read:
            for _ in range(20):
                self.controller._tick()
            read.assert_not_called()

    def test_manual_request_while_application_inactive_never_reads_target(self):
        self.assertTrue(self.controller.show_under_cursor())
        with patch.object(QtGui.QGuiApplication, "applicationState", return_value=QtCore.Qt.ApplicationInactive), \
                patch.object(maya_guide, "capture_at") as read:
            self.assertFalse(self.controller.show_under_cursor())
            self.assertFalse(self.controller.popup.isVisible())
            read.assert_not_called()

    def test_deactivation_restarts_dwell_without_an_inactive_timer_tick(self):
        clock = [100.0]
        with patch.object(maya_guide.time, "monotonic", side_effect=lambda: clock[0]):
            self.controller._tick()
            clock[0] += 2
            self.controller._tick()
            self.assertTrue(self.controller.popup.isVisible())
            event = QtCore.QEvent(QtCore.QEvent.ApplicationDeactivate)
            self.assertFalse(self.controller.eventFilter(APP, event))
            self.assertFalse(self.controller.popup.isVisible())
            # The app can activate again before the next 100 ms timer timeout.
            # The first active tick must start a fresh dwell even at one point.
            clock[0] += 2
            self.controller._tick()
            self.assertFalse(self.controller.popup.isVisible())
            self.assertFalse(self.controller._shown)
            clock[0] += 0.8
            self.controller._tick()
            self.assertTrue(self.controller.popup.isVisible())


if __name__ == "__main__":
    unittest.main()
