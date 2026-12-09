# -*- coding: utf-8 -*-
"""Maya Learning Guide: start hover help when Maya's interface is ready.

Maya runs every userSetup.py found on its script path, so this module-owned
file starts the guide without editing the user's own userSetup.py. It never
raises: Maya stops running later userSetup.py files after an exception.
Turn it off with the panel checkbox or maya_guide.set_autostart(False).
"""


def _maya_learning_guide_autostart():
    try:
        from maya import cmds, utils
        if cmds.about(batch=True):
            return
        key = "MayaLearningGuide_autostart"
        if cmds.optionVar(exists=key) and not cmds.optionVar(query=key):
            return

        def start():
            try:
                import maya_guide
                maya_guide.start(show_panel=False)
                print("Maya 学习指南已自动启动：鼠标停在按钮上看中文说明（Shift+Q 手动查看）。")
            except Exception as error:
                print("Maya 学习指南自动启动失败：{}".format(error))

        utils.executeDeferred(start)
    except Exception as error:
        print("Maya 学习指南自动启动失败：{}".format(error))


_maya_learning_guide_autostart()
del _maya_learning_guide_autostart
