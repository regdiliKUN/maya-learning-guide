"""Module userSetup.py autostart, with Maya's cmds/utils replaced by fakes."""
import io
import os
import sys
import types
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import maya_guide


class FakeMaya:
    def __init__(self, batch=False, option=None, fail=False):
        self.deferred = []
        self.options = {} if option is None else {"MayaLearningGuide_autostart": option}
        cmds = types.SimpleNamespace()

        def about(batch=False):
            if fail:
                raise RuntimeError("injected failure")
            return self.batch
        self.batch = batch
        cmds.about = about

        def option_var(exists=None, query=None, intValue=None, stringValue=None):
            if exists is not None:
                return exists in self.options
            if query is not None:
                return self.options[query]
            if intValue is not None:
                self.options[intValue[0]] = intValue[1]
        cmds.optionVar = option_var
        self.maya = types.ModuleType("maya")
        self.maya.cmds = cmds
        self.maya.utils = types.SimpleNamespace(executeDeferred=self.deferred.append)

    def run_user_setup(self):
        namespace = {"__name__": "__main__"}
        source = (SCRIPTS / "userSetup.py").read_text(encoding="utf-8")
        with patch.dict(sys.modules, {"maya": self.maya}), redirect_stdout(io.StringIO()):
            exec(compile(source, "userSetup.py", "exec"), namespace)
        return namespace


class AutostartTests(unittest.TestCase):
    def test_default_defers_start_without_panel(self):
        fake = FakeMaya()
        namespace = fake.run_user_setup()
        self.assertEqual([name for name in namespace if not name.startswith("__")], [])
        self.assertEqual(len(fake.deferred), 1)
        calls = []
        with patch.object(maya_guide, "start", lambda **kwargs: calls.append(kwargs)), \
                redirect_stdout(io.StringIO()):
            fake.deferred[0]()
        self.assertEqual(calls, [{"show_panel": False}])

    def test_batch_mode_and_disabled_option_do_nothing(self):
        for fake in (FakeMaya(batch=True), FakeMaya(option=0)):
            fake.run_user_setup()
            self.assertEqual(fake.deferred, [])
        fake = FakeMaya(option=1)
        fake.run_user_setup()
        self.assertEqual(len(fake.deferred), 1)

    def test_failures_never_raise_into_maya_startup(self):
        fake = FakeMaya(fail=True)
        fake.run_user_setup()
        self.assertEqual(fake.deferred, [])
        fake = FakeMaya()
        fake.run_user_setup()

        def broken(**kwargs):
            raise RuntimeError("no main window")
        output = io.StringIO()
        with patch.object(maya_guide, "start", broken), redirect_stdout(output):
            fake.deferred[0]()
        self.assertIn("自动启动失败", output.getvalue())

    def test_set_autostart_saves_option_without_running_guide(self):
        fake = FakeMaya()
        with patch.dict(sys.modules, {"maya": fake.maya}), patch.object(maya_guide, "_controller", None):
            maya_guide.set_autostart(False)
            self.assertEqual(fake.options["MayaLearningGuide_autostart"], 0)
            maya_guide.set_autostart(True)
            self.assertEqual(fake.options["MayaLearningGuide_autostart"], 1)


if __name__ == "__main__":
    unittest.main()
