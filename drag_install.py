# -*- coding: utf-8 -*-
"""Drag this file from a fully extracted package into a Maya viewport."""
from __future__ import print_function

import datetime
import importlib
import io
import json
import os
import shutil
import sys
import tempfile
import uuid
import warnings

PROJECT_ID = "regdilikun.maya-learning-guide"
MARKER = ".maya-learning-guide-install.json"
HEADER = "# Managed by regdilikun.maya-learning-guide"
VERSION = "0.2.4"
PACKAGE_ITEMS = (
    "scripts", "docs", "README.md", "LICENSE", "install.ps1", "install.bat",
    "uninstall.ps1", "uninstall.bat", "drag_install.py",
)


def _write_text(path, value):
    with io.open(path, "w", encoding="utf-8", newline="\n") as stream:
        stream.write(value)


def _is_link(path):
    # Reject symlinks and Windows junctions (the latter are not islink on older Python).
    if os.path.islink(path):
        return True
    try:
        return bool(getattr(os.lstat(path), "st_file_attributes", 0) & 0x400)
    except OSError:
        return False


def _check_package(source_root):
    if not os.path.isfile(os.path.join(source_root, "scripts", "maya_guide", "__init__.py")):
        raise RuntimeError("安装包不完整，请完整解压 ZIP 后再拖入 drag_install.py。")
    knowledge = os.path.join(source_root, "scripts", "maya_guide", "data", "knowledge.json")
    try:
        with io.open(knowledge, encoding="utf-8-sig") as stream:
            data = json.load(stream)
        if not isinstance(data, dict) or data.get("schema_version") != 1 or not isinstance(data.get("entries"), list) or not data["entries"]:
            raise ValueError("需要非空 entries 数组和 schema_version: 1")
    except (IOError, ValueError, TypeError) as exc:
        raise RuntimeError("安装包内置知识库缺失或损坏：" + str(exc))


def install(maya_app_dir=None, source_root=None):
    """Install without launching; optional paths allow isolated verification."""
    if maya_app_dir is None:
        from maya import cmds
        maya_app_dir = cmds.internalVar(userAppDir=True)
    source_root = os.path.abspath(source_root or os.path.dirname(__file__))
    modules_root = os.path.abspath(os.path.join(maya_app_dir, "modules"))
    target = os.path.abspath(os.path.join(modules_root, "MayaLearningGuide"))
    module_file = os.path.join(modules_root, "MayaLearningGuide.mod")
    if os.path.normcase(os.path.dirname(target)) != os.path.normcase(modules_root):
        raise RuntimeError("目标目录不在用户 Maya modules 内。")
    _check_package(source_root)
    if os.path.lexists(target):
        if _is_link(target):
            raise RuntimeError("安装目标是链接，已停止。")
        marker_path = os.path.join(target, MARKER)
        try:
            with io.open(marker_path, encoding="utf-8-sig") as stream:
                owned = json.load(stream).get("project") == PROJECT_ID
        except (IOError, ValueError, AttributeError):
            owned = False
        if not owned:
            raise RuntimeError("已有同名目录不是本安装器创建的，已保留：" + target)
    same_source = os.path.normcase(source_root) == os.path.normcase(target)
    if os.path.normcase(source_root).startswith(os.path.normcase(target) + os.sep):
        raise RuntimeError("不能从已安装目录的子目录执行更新。")
    if os.path.lexists(module_file):
        if _is_link(module_file):
            raise RuntimeError("模块文件是链接，已停止。")
        with io.open(module_file, encoding="utf-8-sig") as stream:
            if HEADER not in stream.read():
                raise RuntimeError("已有其他来源的模块文件，已保留：" + module_file)
    if same_source:
        # Re-dropping an installed copy starts it without backing it up over itself.
        return target
    if not os.path.isdir(modules_root):
        os.makedirs(modules_root)
    # Maya scans modules recursively. Staging and backups must stay outside it.
    stage = tempfile.mkdtemp(prefix=".mlg-", dir=os.path.abspath(maya_app_dir))
    temp_module = os.path.join(modules_root, ".MayaLearningGuide-" + uuid.uuid4().hex + ".tmp")
    old_target = None
    old_module = None
    installed_new = False
    try:
        for name in PACKAGE_ITEMS:
            source = os.path.join(source_root, name)
            destination = os.path.join(stage, name)
            if os.path.isdir(source):
                shutil.copytree(source, destination, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"))
            elif os.path.isfile(source):
                shutil.copy2(source, destination)
        personal = os.path.join(target, "scripts", "maya_guide", "data", "user_knowledge.json")
        if os.path.isfile(personal):
            personal_target = os.path.join(stage, "scripts", "maya_guide", "data", "user_knowledge.json")
            if not os.path.isdir(os.path.dirname(personal_target)):
                os.makedirs(os.path.dirname(personal_target))
            shutil.copy2(personal, personal_target)
            try:
                with io.open(personal, encoding="utf-8-sig") as stream:
                    json.load(stream)
            except (IOError, ValueError) as exc:
                warnings.warn("个人知识库原样保留，但 JSON 需要修复：" + str(exc))
        _write_text(os.path.join(stage, MARKER), json.dumps({
            "project": PROJECT_ID, "version": VERSION,
            "installedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(), "source": source_root,
        }, ensure_ascii=False, indent=2))
        _write_text(temp_module, HEADER + "\n+ MayaLearningGuide " + VERSION + " " + target.replace("\\", "/") + "\nscripts: scripts\n")
        if os.path.exists(target) or os.path.exists(module_file):
            backups = os.path.join(os.path.abspath(maya_app_dir), "MayaLearningGuide-backups")
            if os.path.lexists(backups) and _is_link(backups):
                raise RuntimeError("备份目录是链接，已停止。")
            stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]
            backup = os.path.join(backups, stamp)
            os.makedirs(backup)
            if os.path.exists(target):
                saved = os.path.join(backup, "MayaLearningGuide")
                os.rename(target, saved)
                old_target = saved
            if os.path.exists(module_file):
                saved = os.path.join(backup, "MayaLearningGuide.mod.bak")
                os.rename(module_file, saved)
                old_module = saved
            print("旧版及知识库已备份：" + backup)
        os.rename(stage, target)
        installed_new = True
        os.rename(temp_module, module_file)
    except Exception:
        # Return to the previous package if any final replacement failed.
        if installed_new and os.path.exists(target) and not os.path.exists(stage):
            os.rename(target, stage)
        if old_target and os.path.exists(old_target) and not os.path.exists(target):
            os.rename(old_target, target)
        if old_module and os.path.exists(old_module) and not os.path.exists(module_file):
            os.rename(old_module, module_file)
        raise
    finally:
        if os.path.dirname(os.path.abspath(stage)) == os.path.abspath(maya_app_dir) and os.path.isdir(stage):
            shutil.rmtree(stage)
        if os.path.isfile(temp_module):
            os.remove(temp_module)
    return target


def onMayaDroppedPythonFile(*args):
    """Maya's standard viewport drag/drop callback."""
    from maya import cmds
    try:
        target = install()
    except Exception as exc:
        cmds.warning("Maya 学习指南安装失败；请保留错误信息和旧版备份：" + str(exc))
        raise
    try:
        old_module = sys.modules.get("maya_guide")
        if old_module and hasattr(old_module, "stop"):
            old_module.stop()
        scripts = os.path.join(target, "scripts")
        sys.path[:] = [path for path in sys.path if os.path.normcase(os.path.abspath(path)) != os.path.normcase(scripts)]
        sys.path.insert(0, scripts)
        for name in list(sys.modules):
            if name == "maya_guide" or name.startswith("maya_guide."):
                del sys.modules[name]
        importlib.invalidate_caches()
        guide = importlib.import_module("maya_guide")
        guide.start()
        try:
            guide.add_shelf_button()
            message = "Maya 学习指南已安装并启动；以后打开 Maya 会自动开启悬浮说明，工具架「学习」按钮可打开面板"
        except Exception as exc:  # the guide itself is running; a shelf problem is not fatal
            message = "Maya 学习指南已安装并启动（工具架按钮未添加：{}）".format(exc)
        cmds.inViewMessage(amg=message, pos="topCenter", fade=True)
        print("Maya 学习指南安装位置：" + target)
    except Exception as exc:
        cmds.warning("文件已安装到 " + target + "，但启动失败。修复后可重新启动：" + str(exc))
        raise
