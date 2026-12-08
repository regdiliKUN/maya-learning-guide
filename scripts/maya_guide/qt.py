"""Maya 2025+ uses Qt6; Maya 2023/2024 use Qt5."""
try:
    from PySide6 import QtCore, QtGui, QtWidgets
    import shiboken6 as shiboken
    BINDING = "PySide6"
except ImportError:
    from PySide2 import QtCore, QtGui, QtWidgets
    import shiboken2 as shiboken
    BINDING = "PySide2"


def valid(obj):
    return obj is not None and shiboken.isValid(obj)


def main_window():
    from maya import OpenMayaUI
    pointer = OpenMayaUI.MQtUtil.mainWindow()
    return shiboken.wrapInstance(int(pointer), QtWidgets.QWidget) if pointer else None
