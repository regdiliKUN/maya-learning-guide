"""Run with Maya mayapy: python -m unittest discover -s tests -v."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import maya_guide
from maya_guide import capture, knowledge
from maya_guide.qt import QtCore, QtGui, QtWidgets
try:
    from PySide6 import QtTest
except ImportError:
    from PySide2 import QtTest

APP = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


class LookupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kb = knowledge.KnowledgeBase()

    def test_schema_and_stable_ids(self):
        self.assertGreaterEqual(len(self.kb.entries), 100)
        self.assertEqual(self.kb.warnings, [])
        self.assertEqual(len(self.kb.entries), len(self.kb.by_id))
        for entry in self.kb.entries:
            self.assertTrue(entry["steps"], entry["id"])
            self.assertTrue(entry["tips"], entry["id"])

    def test_command_identity_wins_over_misleading_label(self):
        expected = self.kb.resolve({"command": "polyExtrudeFacet;"})
        self.assertIsNotNone(expected)
        actual = self.kb.resolve({"command": "polyExtrudeFacet;", "labels": ["Bevel"]})
        self.assertEqual(actual["id"], expected["id"])

    def test_unknown_source_and_quoted_text_do_not_fabricate_match(self):
        self.assertIsNone(self.kb.resolve({"command": 'print("polyExtrudeFacet"); // Bevel'}))
        self.assertIsNone(self.kb.resolve({"labels": ["RandomPanelExtrudeOptions"]}))

    def test_accelerator_ellipsis_and_chinese_search(self):
        self.assertIsNotNone(self.kb.resolve({"labels": ["&Extrude...\tCtrl+E"]}))
        self.assertTrue(self.kb.search("挤出"))
        self.assertTrue(self.kb.search("polyExtrudeFacet"))

    def test_user_extension_and_malformed_file(self):
        with tempfile.TemporaryDirectory() as folder:
            base = dict(self.kb.entries[0])
            data = {"schema_version": 1, "entries": [base]}
            Path(folder, "knowledge.json").write_text(json.dumps(data), encoding="utf-8")
            base = dict(base, title="我的自定义说明")
            Path(folder, "user_knowledge.json").write_text(json.dumps({"schema_version": 1, "entries": [base]}), encoding="utf-8")
            kb = knowledge.KnowledgeBase(folder)
            self.assertEqual(kb.by_id[base["id"]]["title"], "我的自定义说明")
            Path(folder, "user_knowledge.json").write_text("{broken", encoding="utf-8")
            kb.reload()
            self.assertEqual(len(kb.entries), 1)
            self.assertEqual(len(kb.warnings), 1)

    def test_malformed_user_shapes_are_rejected_without_losing_builtin(self):
        """A bad personal file must not crash or replace the built-in entries."""
        with tempfile.TemporaryDirectory() as folder:
            builtin = dict(self.kb.entries[0])
            Path(folder, "knowledge.json").write_text(
                json.dumps({"schema_version": 1, "entries": [builtin]}, ensure_ascii=False),
                encoding="utf-8",
            )
            malformed = [
                [],
                {"schema_version": 1, "entries": ["not an entry"]},
                {"schema_version": 1, "entries": [dict(builtin, shortcut=[]) ]},
                {"schema_version": 1, "entries": [dict(builtin, docs={"url": "https://example.invalid"})]},
            ]
            for data in malformed:
                Path(folder, "user_knowledge.json").write_text(
                    json.dumps(data, ensure_ascii=False), encoding="utf-8"
                )
                kb = knowledge.KnowledgeBase(folder)
                self.assertEqual([entry["id"] for entry in kb.entries], [builtin["id"]])
                self.assertTrue(kb.warnings)

    def test_html_is_escaped(self):
        entry = dict(self.kb.entries[0], title="<script>bad</script>")
        self.assertNotIn("<script>", knowledge.render_entry(entry))
        self.assertNotIn("<img", knowledge.render_fallback({"labels": ["<img src=x>"], "annotations": []}))


class QtBehaviorTests(unittest.TestCase):
    def setUp(self):
        self.option_patch = patch.object(maya_guide, "_option", lambda name, default: default)
        self.save_patch = patch.object(maya_guide, "_save_option")
        self.option_patch.start()
        self.save_patch.start()
        self.controller = maya_guide.GuideController()
        self.controller.timer.stop()
        self.window = QtWidgets.QWidget()
        self.window.setWindowTitle("Guide integration fixture")
        self.layout = QtWidgets.QVBoxLayout(self.window)
        self.button = QtWidgets.QPushButton("Extrude")
        self.button.setToolTip("Native tool hint")
        self.layout.addWidget(self.button)
        self.edit = QtWidgets.QLineEdit()
        self.layout.addWidget(self.edit)
        self.window.show()
        APP.processEvents()

    def tearDown(self):
        self.controller.stop()
        self.window.close()
        self.window.deleteLater()
        APP.processEvents()
        self.option_patch.stop()
        self.save_patch.stop()

    def test_button_metadata_query_does_not_click(self):
        triggered = []
        self.button.clicked.connect(lambda: triggered.append(True))
        target = capture.capture_at(self.button.mapToGlobal(self.button.rect().center()), self.button, use_maya=False)
        self.assertEqual(target["labels"], ["Extrude"])
        self.assertIsNotNone(self.controller.kb.resolve(target))
        self.assertEqual(triggered, [])

    def test_menu_uses_action_under_pointer_not_menu_title(self):
        menu = QtWidgets.QMenu("Mesh")
        bevel = menu.addAction("Bevel")
        menu.addAction("Extrude")
        menu.show()
        APP.processEvents()
        point = menu.mapToGlobal(menu.actionGeometry(bevel).center())
        target = capture.capture_at(point, menu, use_maya=False)
        self.assertEqual(target["labels"], ["Bevel"])
        self.assertIsNotNone(self.controller.kb.resolve(target))
        menu.close()
        menu.deleteLater()

    def test_text_input_preserves_typing_and_shortcut_works_elsewhere(self):
        self.window.activateWindow()
        self.edit.setFocus()
        APP.processEvents()
        with patch.object(self.controller, "show_under_cursor") as show:
            QtTest.QTest.keyClick(self.edit, QtCore.Qt.Key_Q, QtCore.Qt.ShiftModifier)
            APP.processEvents()
            # QTest uses the supplied key's text verbatim; the modifier is still Shift.
            self.assertEqual(self.edit.text().lower(), "q")
            show.assert_not_called()
            self.button.setFocus()
            APP.processEvents()
            QtTest.QTest.keyClick(self.button, QtCore.Qt.Key_Q, QtCore.Qt.ShiftModifier)
            APP.processEvents()
            show.assert_called_once()

    def test_regular_click_passes_through(self):
        clicked = []
        self.button.clicked.connect(lambda: clicked.append(True))
        QtTest.QTest.mouseClick(self.button, QtCore.Qt.LeftButton)
        self.assertEqual(clicked, [True])

    def test_stop_removes_filter_and_timer(self):
        self.controller.stop()
        self.assertFalse(self.controller.timer.isActive())
        self.assertFalse(self.controller.popup.isVisible())
        self.assertFalse(self.controller.panel.isVisible())
        self.controller.stop()  # idempotent

    def test_custom_shortcut_validation(self):
        with self.assertRaises(ValueError):
            self.controller.set_manual_shortcut("Q")
        self.controller.set_manual_shortcut("Ctrl+Alt+Q")
        self.assertEqual(self.controller.manual_shortcut, "Ctrl+Alt+Q")

    def test_hover_popup_and_unknown_fallback(self):
        point = self.button.mapToGlobal(self.button.rect().center())
        # Standalone mayapy has Qt but no initialized Maya UI. Keep the actual
        # popup path under test while explicitly selecting the Qt-only capture
        # branch; Maya metadata is covered by the in-Maya probe.
        qt_capture = lambda position, widget: capture.capture_at(position, widget, use_maya=False)
        with patch.object(QtWidgets.QApplication, "widgetAt", return_value=self.button), \
             patch.object(QtGui.QCursor, "pos", return_value=point), \
             patch.object(maya_guide, "capture_at", side_effect=qt_capture):
            self.assertTrue(self.controller.show_under_cursor(manual=False))
            self.assertTrue(self.controller.popup.isVisible())
            self.assertIn("挤出", self.controller.popup.label.text())
            self.button.setText("UnknownButton")
            self.controller.popup.hide()
            self.assertFalse(self.controller.show_under_cursor(manual=False))
            self.assertTrue(self.controller.show_under_cursor(manual=True))
            self.assertIn("暂未收录", self.controller.popup.label.text())
            self.assertIn("Native tool hint", self.controller.popup.label.text())


if __name__ == "__main__":
    unittest.main()
