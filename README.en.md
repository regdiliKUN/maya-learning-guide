[简体中文](README.md) | **English** | [日本語](README.ja.md)

# Maya Learning Guide 0.2.4

Hover over a Maya button or menu item to see an easy-to-understand explanation: what it does, how to use it and what to watch out for. It follows the approach of the [ZBrush Learning Guide](https://github.com/regdiliKUN/zbrush-learning-guide) and uses Maya's own Python and Qt — no extra Python, AI model or online service needed.

> **Note:** the explanations and panel are written in **Chinese** — this tool is aimed at Chinese-speaking learners. It recognises controls in both English and Chinese Maya UIs, and the knowledge base is plain JSON that can be extended.

## Features

- **Automatic hover explanations**: once started, hover over a recognisable button or menu item to see its explanation.
- **Adjustable text size**: the "说明字号" (text size) option in the panel has four levels — small, medium, large, extra large — default medium, scaled from Maya's current UI font size so it stays readable on high-DPI screens.
- **Starts with Maya**: after installation, hover explanations turn on automatically every time Maya opens — no need to run start-up code by hand; untick "随 Maya 启动" (start with Maya) in the panel if you don't want this.
- **Manual lookup**: point at a button and press **Shift+Q**. The tool steps aside while you're typing text and doesn't modify Maya's hotkey table.
- **240 explanations**: 9 categories of common features (including the new "View and display"); tool shelf buttons and common modelling commands in the main menus are recognised; search by keyword; each explanation includes purpose, steps, caveats, common shortcuts and a link to the official docs.
- **English and Chinese recognition**: matches the knowledge base using button labels, tooltips and internal identifiers. Controls that can't be matched are never presented as covered features.
- **Extensible knowledge base**: UTF-8 JSON; personal entries can be saved separately and are kept across updates.

Target environment: **Maya 2023 / 2025 / 2026 on Windows (Python 3)**, using PySide2 / PySide6 respectively. See the [validation notes](docs/validation.md) for the final verification record. Maya 2018's Python 2 environment is not supported in this version.

## Install and start

Fully unzip the package first, then pick one method.

### Recommended: drag into Maya

Drag **`drag_install.py`** from the unzipped folder **into Maya's 3D viewport**. The tool is copied into the current Maya's user modules folder and starts immediately. Don't copy just this one file, and don't drag it directly from inside the ZIP.

### Double-click installer

1. Close Maya and double-click **`install.bat`**.
2. Reopen Maya and run this in the **Python** tab of the Script Editor:

```python
import maya_guide
maya_guide.start()
```

From then on hover explanations turn on automatically whenever Maya opens (without opening the panel). To search or change settings, click **添加到工具架** (Add to shelf) at the bottom right of the learning panel; the current shelf gets a "学习" (Learn) button that opens the panel. Drag-and-drop installation adds this button automatically.

The installer uses an explicit `-MayaAppDir` first, then the `MAYA_APP_DIR` environment variable, and if neither is set, `maya/modules` under Windows "Documents". Drag-and-drop installation reads the current Maya's actual user folder directly. You can also specify it in PowerShell:

```powershell
& .\install.ps1 -MayaAppDir 'D:\My Maya Settings'
```

Auto-start relies on the `scripts/userSetup.py` bundled in the tool's folder: at start-up Maya runs every `userSetup.py` on the script path, so the installer **does not modify your own `userSetup.py`**, and the file goes away when you uninstall the tool. It only takes effect in GUI sessions (not in batch, rendering or `mayapy`), and errors won't affect Maya or other start-up scripts.

Some Maya versions have a userSetup security check and may ask on first start whether to allow this new `userSetup.py`; choose allow. If you refuse, you'll need to click the shelf button or run the start-up code as before. To turn auto-start off:

```python
import maya_guide
maya_guide.set_autostart(False)   # set back to True to turn it on again
```

## Usage

On first start the learning panel appears and automatic hover tips are turned on. Hover over the toolbox, shelf buttons or menu items, or press **Shift+Q** to look one up manually. The search box accepts keywords such as "挤出" (extrude), "UV" or "Move". The auto-tip switch, hover delay and lookup key are saved in Maya's local settings and reused next time.

Text size can also be set in code (100 small, 125 medium, 150 large, 180 extra large):

```python
import maya_guide
maya_guide.set_font_scale(150)
```

If Shift+Q conflicts with your own shortcut, change it in Maya's Python tab:

```python
import maya_guide
maya_guide.set_manual_shortcut('Ctrl+Alt+Q')
```

This shortcut is only handled while the tool is running and is not written to Maya's hotkey configuration. Input methods and some controls may intercept keys; in that case use automatic hover or search.

Stop the tool:

```python
import maya_guide
maya_guide.stop()
```

## Update and uninstall

**Update**: run the installer or drag-and-drop install again from the new version's unzipped folder. The existing installation is moved in full to `MayaLearningGuide-backups/<timestamp>/` in the user Maya folder, and a custom `user_knowledge.json` is copied unchanged into the new version. Edits made directly to the default `knowledge.json` are kept in the old version's backup; it's best to put personal changes in `user_knowledge.json`. Packages whose built-in knowledge base is missing or whose JSON is broken are rejected before the old version is replaced.

Backups and temporary install files live outside `modules`, so Maya's recursive scan of the modules folder doesn't load an old version by mistake. The `modules/MayaLearningGuide.backups` left by 0.1.0 is kept; old module files end in `.mod.bak` and are not loaded as `.mod`.

**Uninstall**: stop the tool and close Maya, then run `uninstall.bat`. It only touches folders and module files that carry this project's install record; other modules are unaffected. The installed folder is moved into `MayaLearningGuide-backups`, where your personal knowledge base can still be retrieved; delete the backup yourself once you're sure you don't need it. A custom user folder must match the one used for installation; the uninstaller also supports `MAYA_APP_DIR` and `-MayaAppDir`.

If moving files or publishing the module fails, the installer tries to restore the old installation; if the disk keeps refusing access, keep the console error and the backup folder, and don't keep deleting files.

## Extending the knowledge base

Default knowledge base: `scripts/maya_guide/data/knowledge.json`. Personal extensions: create `user_knowledge.json` in the same folder with the same top-level structure; the same `id` overrides an entry, a new `id` adds one. See the [knowledge base notes](docs/knowledge.md) (Chinese) for the format and maintenance scope. After editing the files in the installed folder, click **重载说明** (Reload explanations) in the panel to load them — no need to restart Maya.

```json
{
  "schema_version": 1,
  "entries": [
    {
      "id": "my_tool",
      "title": "My tool",
      "category": "Custom",
      "aliases": ["MyToolButton"],
      "summary": "What this tool is for.",
      "steps": ["Select a suitable object.", "Run the tool and check the result."],
      "tips": ["State what it changes."],
      "shortcut": "",
      "docs": ""
    }
  ]
}
```

## Scope and limitations

This version focuses on common modelling, transform, selection, UV, animation, rigging, material/rendering and UI features; it is not a complete manual for every Maya UI element. Third-party plug-ins, custom icons, lazily generated menus, and controls that expose no label or tooltip may not be matched; search directly or add a personal entry. The explanations were compiled by this project and are not official Autodesk documentation; names, locations and shortcuts may differ between versions and workspaces.

The tool only reads UI information and shows explanations; it never runs the modelling command you point at. Official documentation links open Autodesk Help in your browser.

When a control's text, tooltip or default action changes, the hover delay starts again; when only the native command changes, detection may take up to about 1 second before the set delay. Custom Python/MEL is only recognised conservatively for direct calls — custom procedures, conditions and scripts are not expanded or run; when unsure you can still use the native tooltip and panel search.

## License

[AGPL-3.0](LICENSE). Maya is a trademark of Autodesk; this project is not affiliated with Autodesk.

See the [CHANGELOG](docs/CHANGELOG.md) for version changes.
