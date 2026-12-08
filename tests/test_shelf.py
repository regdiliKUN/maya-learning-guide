"""Shelf button helper, with Maya's cmds/mel replaced by a small fake."""
import os
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import maya_guide


class FakeMaya:
    def __init__(self):
        self.buttons = {}
        self.saved = 0
        cmds = types.SimpleNamespace()
        cmds.tabLayout = lambda top, query, selectTab: "Custom"
        cmds.shelfLayout = lambda shelf, query, childArray: list(self.buttons)
        cmds.objectTypeUI = lambda name: "shelfButton"

        def shelf_button(name=None, query=False, **kwargs):
            if query:
                return self.buttons[name]["docTag"]
            new = "shelfButton%d" % (len(self.buttons) + 1)
            self.buttons[new] = kwargs
            return new
        cmds.shelfButton = shelf_button

        def mel_eval(text):
            if text.startswith("saveAllShelves"):
                self.saved += 1
            return "ShelfLayout"
        self.maya = types.ModuleType("maya")
        self.maya.cmds = cmds
        self.maya.mel = types.SimpleNamespace(eval=mel_eval)


class ShelfTests(unittest.TestCase):
    def test_adds_one_python_button_and_reuses_it(self):
        fake = FakeMaya()
        with patch.dict(sys.modules, {"maya": fake.maya}):
            button, created = maya_guide.add_shelf_button()
            again, created_again = maya_guide.add_shelf_button()
        self.assertTrue(created)
        self.assertFalse(created_again)
        self.assertEqual(button, again)
        self.assertEqual(len(fake.buttons), 1)
        spec = fake.buttons[button]
        self.assertEqual(spec["parent"], "Custom")
        self.assertEqual(spec["sourceType"], "python")
        self.assertEqual(spec["command"], "import maya_guide\nmaya_guide.start()")
        self.assertEqual(spec["docTag"], maya_guide.SHELF_TAG)
        self.assertEqual(fake.saved, 1)
        compile(spec["command"], "<shelf>", "exec")


if __name__ == "__main__":
    unittest.main()
