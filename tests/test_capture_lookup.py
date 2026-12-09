"""Regression cases for capture accuracy. Native Maya is always stubbed."""
import os
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from maya_guide import capture, knowledge
from maya_guide.qt import QtCore, QtWidgets

APP = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


class CaptureAccuracyTests(unittest.TestCase):
    def setUp(self):
        self.windows = []

    def tearDown(self):
        for window in self.windows:
            window.close()
            window.deleteLater()
        APP.processEvents()

    def keep(self, widget):
        self.windows.append(widget)
        return widget

    def capture(self, widget):
        return capture.capture_at(widget.mapToGlobal(widget.rect().center()), widget, use_maya=False)

    def test_nested_label_uses_owning_button_not_unrelated_child_text(self):
        button = self.keep(QtWidgets.QPushButton("Extrude"))
        child = QtWidgets.QWidget(button)
        label = QtWidgets.QLabel("Bevel", child)
        result = self.capture(label)
        self.assertEqual(result["labels"], ["Extrude"])
        self.assertEqual(knowledge.KnowledgeBase().resolve(result)["id"], "extrude")

    def test_own_window_is_rejected_even_through_deep_child_labels(self):
        window = self.keep(QtWidgets.QWidget())
        window.setProperty("mayaGuideOwned", True)
        child = window
        for _ in range(9):
            child = QtWidgets.QWidget(child)
        label = QtWidgets.QLabel("Extrude", child)
        self.assertIsNone(self.capture(label))

    def test_icon_only_button_keeps_stable_identity(self):
        button = self.keep(QtWidgets.QPushButton())
        button.setObjectName("polyCube")
        target = self.capture(button)
        self.assertEqual(knowledge.KnowledgeBase().resolve(target)["id"], "poly_cube")

    def test_blank_panel_name_alone_is_not_a_tool(self):
        panel = self.keep(QtWidgets.QWidget())
        panel.setObjectName("polyCube")
        self.assertIsNone(self.capture(panel))

    def test_menu_whitespace_does_not_inherit_menu_caption(self):
        menu = self.keep(QtWidgets.QMenu("Extrude"))
        menu.addAction("Bevel")
        self.assertIsNone(capture.capture_at(menu.mapToGlobal(QtCore.QPoint(-10, -10)), menu, use_maya=False))

    def test_menu_separator_is_not_a_command(self):
        menu = self.keep(QtWidgets.QMenu())
        menu.addAction("Extrude")
        separator = menu.addSeparator()
        menu.addAction("Bevel")
        menu.show()
        APP.processEvents()
        point = menu.mapToGlobal(menu.actionGeometry(separator).center())
        self.assertIsNone(capture.capture_at(point, menu, use_maya=False))

    def test_tool_button_action_wins_over_button_caption_without_triggering(self):
        button = self.keep(QtWidgets.QToolButton())
        menu = self.keep(QtWidgets.QMenu())
        action = menu.addAction("Extrude")
        triggered = []
        action.triggered.connect(lambda: triggered.append(True))
        button.setDefaultAction(action)
        button.setText("Bevel")
        target = self.capture(button)
        self.assertEqual(target["labels"], ["Extrude"])
        self.assertEqual(triggered, [])

    def native_stub(self, kind, values, paths=None):
        calls = []
        maya = types.ModuleType("maya")
        cmds = types.SimpleNamespace(objectTypeUI=lambda path: kind)

        def query(path, query=False, **flags):
            self.assertTrue(query)
            self.assertEqual(len(flags), 1)
            flag = next(iter(flags))
            calls.append((path, flag))
            if flag not in values:
                raise AssertionError("Unsupported flag queried: " + flag)
            return values[flag]

        setattr(cmds, kind, query)
        maya.cmds = cmds
        maya.OpenMayaUI = types.SimpleNamespace(MQtUtil=types.SimpleNamespace(
            fullName=lambda pointer: paths.get(pointer, "") if paths is not None else "window|tool"))
        return maya, calls

    def test_checkbox_queries_only_supported_flags(self):
        button = self.keep(QtWidgets.QCheckBox())
        maya, calls = self.native_stub("checkBox", {"annotation": "Native hint", "label": "Extrude"})
        with patch.dict(sys.modules, {"maya": maya}), patch.object(capture, "shiboken", types.SimpleNamespace(getCppPointer=lambda obj: (id(obj),))):
            target = capture.capture_at(QtCore.QPoint(), button)
        self.assertEqual([flag for _, flag in calls], ["annotation", "label"])
        self.assertIn("Native hint", target["annotations"])

    def test_shelf_queries_one_image_alias_and_retains_python_source_type(self):
        button = self.keep(QtWidgets.QPushButton())
        values = {"annotation": "", "label": "Custom", "command": "myTools.Bevel()",
                  "image": "C:/icons/custom.png", "sourceType": "python"}
        maya, calls = self.native_stub("shelfButton", values)
        with patch.dict(sys.modules, {"maya": maya}), patch.object(capture, "shiboken", types.SimpleNamespace(getCppPointer=lambda obj: (id(obj),))):
            target = capture.capture_at(QtCore.QPoint(), button)
        self.assertEqual(len(calls), 5)
        self.assertEqual(target["command_language"], "python")
        self.assertIn("custom", target["identities"])
        self.assertIsNone(knowledge.KnowledgeBase().resolve(target))

    def native_menu_item(self, values):
        # Maya 2023 main menus: objectTypeUI says commandMenuItem, and the
        # values are read with cmds.menuItem (verified in Maya 2023.3).
        menu = self.keep(QtWidgets.QMenu())
        action = menu.addAction(values.get("label", ""))
        maya, calls = self.native_stub("menuItem", values)
        maya.cmds.objectTypeUI = lambda path: "commandMenuItem"
        target = {"labels": [], "identities": [], "annotations": [], "command": "",
                  "command_language": "", "path": ""}
        with patch.dict(sys.modules, {"maya": maya}), patch.object(capture, "shiboken", types.SimpleNamespace(getCppPointer=lambda obj: (id(obj),))):
            capture._maya_metadata(menu, target, action)
        return target, calls

    def test_command_menu_item_is_queried_through_menu_item(self):
        target, calls = self.native_menu_item({"annotation": "将选定多边形对象组合成单个对象", "label": "结合",
                                               "command": "CombinePolygons", "image": "", "sourceType": "mel"})
        self.assertNotIn("runTimeCommand", [flag for _, flag in calls])
        self.assertEqual(target["command"], "CombinePolygons")
        self.assertEqual(knowledge.KnowledgeBase().resolve(target)["id"], "combine")

    def test_option_box_resolves_to_the_tool_it_configures(self):
        target, _ = self.native_menu_item({"annotation": "倒角选项", "label": "menuItem841",
                                           "command": "BevelPolygonOptions", "image": "", "sourceType": "mel"})
        self.assertIn("BevelPolygon", target["identities"])
        self.assertEqual(knowledge.KnowledgeBase().resolve(target)["id"], "bevel")

    def test_action_without_maya_name_falls_back_to_maya_button(self):
        button = self.keep(QtWidgets.QToolButton())
        menu = self.keep(QtWidgets.QMenu())
        action = menu.addAction("Custom")
        button.setDefaultAction(action)
        maya, calls = self.native_stub("button", {"annotation": "", "label": "", "command": "polyCube;"}, {id(button): "window|tool"})
        with patch.dict(sys.modules, {"maya": maya}), patch.object(capture, "shiboken", types.SimpleNamespace(getCppPointer=lambda obj: (id(obj),))):
            target = capture.capture_at(QtCore.QPoint(), button)
        self.assertEqual(target["path"], "window|tool")
        self.assertEqual(target["command"], "polyCube;")
        self.assertEqual(len(calls), 3)

    def test_native_text_only_control_uses_supported_parent_of_unnamed_label(self):
        control = self.keep(QtWidgets.QWidget())
        label = QtWidgets.QLabel("MLG dynamic fixture", control)
        values = {"annotation": "MLG dynamic fixture", "label": "MLG dynamic fixture",
                  "command": "cmds.polyCube()", "image": "", "sourceType": "python"}
        maya, calls = self.native_stub("iconTextButton", values, {id(control): "window|column|dynamicButton"})
        with patch.dict(sys.modules, {"maya": maya}), patch.object(capture, "shiboken", types.SimpleNamespace(getCppPointer=lambda obj: (id(obj),))):
            target = capture.capture_at(QtCore.QPoint(), label)
        self.assertEqual(target["path"], "window|column|dynamicButton")
        self.assertEqual(target["command"], "cmds.polyCube()")
        self.assertEqual(knowledge.KnowledgeBase().resolve(target)["id"], "poly_cube")
        self.assertEqual(len(calls), 5)

    def test_native_parent_fallback_stops_at_nearest_supported_control(self):
        outer = self.keep(QtWidgets.QWidget())
        inner = QtWidgets.QWidget(outer)
        label = QtWidgets.QLabel("MLG dynamic fixture", inner)
        values = {"annotation": "", "label": "", "command": "cmds.polySphere()", "image": "", "sourceType": "python"}
        maya, calls = self.native_stub("iconTextButton", values, {id(inner): "window|inner", id(outer): "window|outer"})
        with patch.dict(sys.modules, {"maya": maya}), patch.object(capture, "shiboken", types.SimpleNamespace(getCppPointer=lambda obj: (id(obj),))):
            target = capture.capture_at(QtCore.QPoint(), label)
        self.assertEqual(target["path"], "window|inner")
        self.assertEqual(knowledge.KnowledgeBase().resolve(target)["id"], "poly_sphere")
        self.assertEqual(len(calls), 5)

    def test_native_parent_fallback_does_not_cross_dialog_boundary(self):
        dialog = self.keep(QtWidgets.QDialog())
        panel = QtWidgets.QWidget(dialog)
        label = QtWidgets.QLabel("MLG dynamic fixture", panel)
        values = {"annotation": "", "label": "", "command": "cmds.polyCube()", "image": "", "sourceType": "python"}
        maya, calls = self.native_stub("iconTextButton", values, {id(dialog): "window|unrelated"})
        with patch.dict(sys.modules, {"maya": maya}), patch.object(capture, "shiboken", types.SimpleNamespace(getCppPointer=lambda obj: (id(obj),))):
            target = capture.capture_at(QtCore.QPoint(), label)
        self.assertEqual(target["path"], "")
        self.assertEqual(target["command"], "")
        self.assertEqual(calls, [])

    def test_native_parent_fallback_does_not_recognize_unsupported_panel(self):
        panel = self.keep(QtWidgets.QWidget())
        label = QtWidgets.QLabel("MLG dynamic fixture", panel)
        maya, calls = self.native_stub("columnLayout", {}, {id(panel): "window|panel"})
        with patch.dict(sys.modules, {"maya": maya}), patch.object(capture, "shiboken", types.SimpleNamespace(getCppPointer=lambda obj: (id(obj),))):
            target = capture.capture_at(QtCore.QPoint(), label)
        self.assertEqual(target["path"], "")
        self.assertEqual(target["command"], "")
        self.assertEqual(calls, [])


class CommandAccuracyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kb = knowledge.KnowledgeBase()

    def test_variables_function_definitions_and_custom_methods_do_not_match(self):
        for source in ("polyCube = 3", "custom(polyCube)", "def Bevel():\n    pass",
                       "myTools.Bevel()", "widget.Duplicate()", "Group = False"):
            with self.subTest(source=source):
                self.assertIsNone(self.kb.resolve({"command": source}))

    def test_maya_python_import_aliases_and_calls_resolve(self):
        sources = ("cmds.polyCube()", "maya.cmds.polyCube()",
                   "import maya.cmds as mc\nmc.polyCube()",
                   "from maya.cmds import polyCube as make_cube\nmake_cube()")
        for source in sources:
            with self.subTest(source=source):
                self.assertEqual(self.kb.resolve({"command": source, "command_language": "python"})["id"], "poly_cube")

    def test_python_source_does_not_treat_bare_names_as_mel(self):
        self.assertEqual(knowledge.command_names("polyCube", "python"), [])
        self.assertEqual(knowledge.command_names("polyCube;", "mel"), ["polyCube"])

    def test_uninvoked_python_declaration_does_not_match_body_calls(self):
        for source in ("def custom():\n    cmds.polyCube()", "callback = lambda: cmds.polyCube()"):
            with self.subTest(source=source):
                self.assertIsNone(self.kb.resolve({"command": source, "command_language": "python"}))

    def test_mel_multiline_argument_is_not_another_command(self):
        self.assertIsNone(self.kb.resolve({"command": "custom\n polyCube;", "command_language": "mel"}))

    def test_literals_comments_and_arguments_do_not_match(self):
        for source in ('print("polyCube"); // Bevel', 'custom "polyCube";',
                       'text = """\nBevel\npolyCube\n"""', 'custom $polyCube;',
                       '/* polyCube; */ custom;', '# polyCube\ncustom()'):
            with self.subTest(source=source):
                self.assertIsNone(self.kb.resolve({"command": source}))

    def test_multiple_actual_commands_are_ambiguous(self):
        self.assertEqual(knowledge.command_names("polyCube; polySphere;", "mel"), ["polyCube", "polySphere"])
        self.assertIsNone(self.kb.resolve({"command": "polyCube; polySphere;", "command_language": "mel"}))
        self.assertIsNone(self.kb.resolve({"command": "cmds.polyCube(); cmds.polySphere()", "command_language": "python"}))

    def test_overwritten_python_module_and_function_aliases_do_not_match(self):
        sources = (
            "import maya.cmds as mc\nmc = custom_tools\nmc.polyCube()",
            "from maya.cmds import polyCube as make_cube\nmake_cube = custom_tools\nmake_cube()",
            "cmds = custom_tools\ncmds.polyCube()",
            "maya = custom_tools\nmaya.cmds.polyCube()",
            "from maya.cmds import polyCube\npolyCube = custom_tools\npolyCube()",
            "from maya.cmds import polyCube\nfrom custom_tools import polyCube\npolyCube()",
        )
        for source in sources:
            for language in ("python", ""):
                with self.subTest(source=source, language=language):
                    self.assertIsNone(self.kb.resolve({"command": source, "command_language": language}))

    def test_aliases_follow_statement_order_and_can_be_imported_again(self):
        self.assertEqual(knowledge.command_names("mc.polyCube()\nimport maya.cmds as mc", "python"), [])
        self.assertEqual(knowledge.command_names(
            "import maya.cmds as mc\nmc.polyCube()\nmc = custom_tools\nmc.polySphere()", "python"), ["polyCube"])
        self.assertEqual(knowledge.command_names(
            "import maya.cmds as mc\nmc = custom_tools\nimport maya.cmds as mc\nmc.polySphere()", "python"), ["polySphere"])
        self.assertEqual(knowledge.command_names("from maya import cmds as mc\nmc.polyCube()", "python"), ["polyCube"])

    def test_assignment_rhs_is_read_before_the_alias_is_overwritten(self):
        self.assertEqual(knowledge.command_names("cmds = cmds.polyCube()\ncmds.polySphere()", "python"), ["polyCube"])

    def test_deleted_reimported_and_declared_aliases_do_not_match(self):
        for replacement in ("del mc", "import custom_tools as mc", "def mc():\n    pass", "class mc:\n    pass"):
            with self.subTest(replacement=replacement):
                source = "import maya.cmds as mc\n" + replacement + "\nmc.polyCube()"
                self.assertEqual(knowledge.command_names(source, "python"), [])

    def test_branch_and_loop_rebinding_does_not_leak_trusted_imports(self):
        for middle in ("if custom_condition:\n    mc = custom_tools",
                       "if custom_condition:\n    import custom_tools as mc",
                       "for mc in custom_tools:\n    pass",
                       "with custom_tools as mc:\n    pass"):
            with self.subTest(middle=middle):
                source = "import maya.cmds as mc\n" + middle + "\nmc.polyCube()"
                self.assertEqual(knowledge.command_names(source, "python"), [])
        source = "if custom_condition:\n    import maya.cmds as mc\nmc.polyCube()"
        self.assertEqual(knowledge.command_names(source, "python"), [])

    def test_comprehension_alias_shadowing_stays_in_its_own_scope(self):
        self.assertEqual(knowledge.command_names("[cmds.polyCube() for cmds in custom_tools]", "python"), [])
        self.assertEqual(knowledge.command_names(
            "[cmds.polyCube() for cmds in custom_tools]\ncmds.polySphere()", "python"), ["polySphere"])
        self.assertEqual(knowledge.command_names("callback = (cmds.polyCube() for item in values)", "python"), [])
        self.assertEqual(knowledge.command_names(
            "[(cmds := custom_tools) for item in values]\ncmds.polyCube()", "python"), [])

    def test_try_rebinding_and_exception_aliases_do_not_restore_command_identity(self):
        for source in (
            "try:\n    cmds = custom_tools\nexcept Exception:\n    pass\ncmds.polyCube()",
            "try:\n    custom()\nexcept Exception as cmds:\n    import maya.cmds as cmds\ncmds.polyCube()",
            "try:\n    cmds = custom_tools\n    import maya.cmds as cmds\nexcept Exception:\n    cmds.polyCube()",
        ):
            with self.subTest(source=source):
                self.assertEqual(knowledge.command_names(source, "python"), [])

    def test_later_comprehension_targets_shadow_earlier_inner_expressions(self):
        for source in (
            "[item for item in values for cmds in cmds.polyCube()]",
            "{item for item in values if cmds.polyCube() for cmds in tools}",
            "{item: item for item in values for cmds in cmds.polyCube()}",
        ):
            with self.subTest(source=source):
                self.assertEqual(knowledge.command_names(source, "python"), [])
        self.assertEqual(knowledge.command_names(
            "[cmds for cmds in cmds.polyCube()]", "python"), ["polyCube"])
        self.assertEqual(knowledge.command_names(
            "[item for item in values for cmds in tools]\ncmds.polySphere()", "python"), ["polySphere"])

    @unittest.skipUnless(sys.version_info >= (3, 10), "match requires Python 3.10+")
    def test_match_captures_do_not_keep_maya_alias_identity(self):
        for source in (
            "match custom_tools:\n    case cmds:\n        cmds.polyCube()",
            "match custom_tools:\n    case {'tool': cmds} if cmds.polyCube():\n        pass",
            "match custom_tools:\n    case [*cmds]:\n        cmds.polyCube()",
            "match custom_tools:\n    case {**cmds}:\n        pass\ncmds.polyCube()",
            "match custom_tools:\n    case cmds if custom_condition:\n        pass\n    case _:\n        cmds.polyCube()",
        ):
            with self.subTest(source=source):
                self.assertEqual(knowledge.command_names(source, "python"), [])
        self.assertEqual(knowledge.command_names(
            "match custom_tools:\n    case other:\n        cmds.polyCube()", "python"), ["polyCube"])

    def test_maya_module_member_mutation_does_not_claim_later_identity(self):
        self.assertEqual(knowledge.command_names("cmds.polyCube = custom_tools\ncmds.polyCube()", "python"), [])
        self.assertEqual(knowledge.command_names("maya.cmds = custom_tools\nmaya.cmds.polyCube()", "python"), [])

    def test_uninvoked_mel_procedures_do_not_match_body_calls(self):
        for source in (
            "global proc custom() { polyCube; }",
            "proc custom() { if ($condition) { polyCube; } }",
            'global proc string[] custom(string $name) { polyCube; return {"}"}; }',
            "global proc custom() { /* } */ polyCube; }\ncustom;",
            "global proc custom() { polyCube;",
        ):
            with self.subTest(source=source):
                self.assertIsNone(self.kb.resolve({"command": source, "command_language": "mel"}))

    def test_mel_procedure_mask_keeps_calls_outside_the_declarations(self):
        for source in (
            "global proc custom() { polyCube; }\npolySphere;",
            "polySphere;\nglobal proc custom() { polyCube; }",
            "proc custom() { polyCube; } proc another() { polyCylinder; } polySphere;",
        ):
            with self.subTest(source=source):
                self.assertEqual(self.kb.resolve({"command": source, "command_language": "mel"})["id"], "poly_sphere")


if __name__ == "__main__":
    unittest.main()
