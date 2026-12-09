"""Read UI metadata under the pointer. No MEL/Python command is executed."""
from .qt import QtCore, QtGui, QtWidgets, shiboken, valid


# Only query flags documented as queryable for each Maya UI command. In
# particular, checkboxes have no command flag and toolButton has no label flag.
# image/image1 are aliases on iconTextButton/shelfButton; query only one of them.
_MAYA_FLAGS = {
    "menuItem": ("annotation", "label", "command", "image", "sourceType"),
    # Maya 2023 main-menu items built with -runTimeCommand report this type;
    # they are queried with cmds.menuItem (verified in Maya 2023.3).
    "commandMenuItem": ("annotation", "label", "command", "image", "sourceType"),
    "iconTextButton": ("annotation", "label", "command", "image", "sourceType"),
    "iconTextCheckBox": ("annotation", "label", "image"),
    "iconTextRadioButton": ("annotation", "label", "image"),
    "button": ("annotation", "label", "command"),
    "symbolButton": ("annotation", "command", "image"),
    "symbolCheckBox": ("annotation", "image"),
    "checkBox": ("annotation", "label"),
    "radioButton": ("annotation", "label"),
    "toolButton": ("annotation", "image1"),
    "shelfButton": ("annotation", "label", "command", "image", "sourceType"),
    "floatSliderGrp": ("annotation", "label"),
    "intSliderGrp": ("annotation", "label"),
    "floatFieldGrp": ("annotation", "label"),
    "intFieldGrp": ("annotation", "label"),
    "optionMenu": ("annotation", "label"),
    "textField": ("annotation",),
    "text": ("annotation", "label"),
}
# UI types without a command of their own name.
_QUERY_COMMANDS = {"commandMenuItem": "menuItem"}
_FIELDS = {"annotation": "annotations", "label": "labels",
           "image": "identities", "image1": "identities"}
_CONTROLS = (QtWidgets.QAbstractButton, QtWidgets.QAbstractSpinBox,
             QtWidgets.QSlider, QtWidgets.QComboBox)


def _plain(value):
    if not isinstance(value, str):
        return ""
    text = QtGui.QTextDocument()
    text.setHtml(value)
    return text.toPlainText().strip()


def _append(target, field, value):
    value = _plain(value)
    if value and value not in target[field]:
        target[field].append(value[:2500])


def _action_at(widget, position):
    if isinstance(widget, (QtWidgets.QMenu, QtWidgets.QMenuBar)):
        return widget.actionAt(widget.mapFromGlobal(position))
    if isinstance(widget, QtWidgets.QToolButton):
        return widget.defaultAction()
    return None


def _maya_metadata(widget, target, action=None):
    try:
        from maya import cmds, OpenMayaUI
    except ImportError:
        return
    # Text-only Maya controls can expose an unnamed QLabel under the pointer,
    # with their supported native UI identity on a plain QWidget parent. Probe
    # only in capture (not the 100 ms Qt identity check), nearest first, and
    # never cross a dialog/main-window boundary or query arbitrary panel flags.
    # A custom QAction may likewise have no Maya name while its button does.
    objects = [action] if action is not None else []
    current = widget
    for _ in range(6):
        if not valid(current):
            break
        objects.append(current)
        parent = current.parentWidget()
        if current.isWindow() or not valid(parent) or isinstance(parent, (QtWidgets.QMainWindow, QtWidgets.QDialog)):
            break
        current = parent
    for obj in objects:
        try:
            pointer = shiboken.getCppPointer(obj)[0]
            path = OpenMayaUI.MQtUtil.fullName(int(pointer))
            if not path:
                continue
            kind = cmds.objectTypeUI(path)
            flags = _MAYA_FLAGS.get(kind)
            if not flags:
                continue
            target["path"] = path
            _append(target, "identities", path.rsplit("|", 1)[-1])
            query = getattr(cmds, _QUERY_COMMANDS.get(kind, kind))
        except (RuntimeError, TypeError, ValueError, AttributeError):
            continue
        for flag in flags:
            try:
                value = query(path, query=True, **{flag: True})
                if isinstance(value, str) and value:
                    if flag == "command":
                        target["command"] = value[:8000]
                        # A menu item's option box runs "<Tool>Options"; the
                        # tool name itself identifies what it configures.
                        name = value.strip()
                        if kind in _QUERY_COMMANDS and name.endswith("Options") and name.isidentifier():
                            _append(target, "identities", name[:-len("Options")])
                    elif flag == "sourceType":
                        target["command_language"] = value
                    else:
                        if flag.startswith("image"):
                            value = value.replace("\\", "/").rsplit("/", 1)[-1].rsplit(".", 1)[0]
                        _append(target, _FIELDS[flag], value)
            except (RuntimeError, TypeError, ValueError):
                pass
        return


def _control_ancestor(widget):
    """Prefer a label's owning button, without inheriting a panel's caption."""
    current = widget
    candidate = widget
    # Check ownership for the whole ancestry before reading any child label.
    while valid(current):
        if current.property("mayaGuideOwned"):
            return None
        current = current.parentWidget()
    current = widget
    for _ in range(6):
        if not valid(current):
            break
        if isinstance(current, _CONTROLS + (QtWidgets.QMenu, QtWidgets.QMenuBar)):
            return current
        parent = current.parentWidget()
        if not valid(parent) or isinstance(parent, (QtWidgets.QMainWindow, QtWidgets.QDialog)):
            break
        current = parent
    return candidate


def capture_at(position=None, widget=None, use_maya=True):
    position = QtGui.QCursor.pos() if position is None else position
    widget = QtWidgets.QApplication.widgetAt(position) if widget is None else widget
    if not valid(widget):
        return None
    target = {"labels": [], "identities": [], "annotations": [], "command": "",
              "command_language": "", "path": ""}
    # Child labels inside buttons are common. Avoid inheriting unrelated panel titles.
    current = _control_ancestor(widget)
    has_control = False
    for _ in range(4):
        if not valid(current):
            break
        if current.property("mayaGuideOwned"):
            return None
        action = _action_at(current, position)
        if isinstance(current, (QtWidgets.QMenu, QtWidgets.QMenuBar)) and action is None:
            return None
        if action is not None and action.isSeparator():
            return None
        has_control = action is not None or isinstance(current, _CONTROLS)
        obj = action if action is not None else current
        _append(target, "identities", obj.objectName())
        if hasattr(obj, "text") and not isinstance(obj, (QtWidgets.QLineEdit, QtWidgets.QTextEdit, QtWidgets.QPlainTextEdit)):
            try:
                _append(target, "labels", obj.text())
            except TypeError:
                pass
        for name in ("toolTip", "statusTip", "whatsThis", "accessibleName"):
            if hasattr(obj, name):
                _append(target, "annotations" if name != "accessibleName" else "labels", getattr(obj, name)())
        if use_maya:
            _maya_metadata(current, target, action)
        if action is not None or isinstance(current, _CONTROLS):
            break
        if target["labels"] or target["annotations"] or target["command"]:
            break
        parent = current.parentWidget()
        if not valid(parent) or isinstance(parent, (QtWidgets.QMainWindow, QtWidgets.QDialog)):
            break
        current = parent
    if not any(target[key] for key in ("labels", "annotations", "command")) and not (
            has_control and target["identities"]):
        # Blank viewport/layout names alone are not useful teaching targets.
        return None
    return target
