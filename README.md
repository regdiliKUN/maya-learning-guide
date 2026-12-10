**简体中文** | [English](README.en.md) | [日本語](README.ja.md)

# Maya 学习指南 · Maya Learning Guide 0.2.4

鼠标停在 Maya 的按钮或菜单项上，查看看得懂的中文功能说明：它做什么、怎么用、要注意什么。延续 [ZBrush 学习指南](https://github.com/regdiliKUN/zbrush-learning-guide) 的使用思路，使用 Maya 自带的 Python 和 Qt，不需要额外安装 Python、AI 模型或联网服务。

## 功能

- **自动悬浮说明**：启动后，鼠标停在可识别的按钮或菜单项上即可查看说明。
- **说明字号可调**：面板里的“说明字号”有小、中、大、特大四档，默认“中”，以 Maya 当前界面字号为基准放大，高分辨率屏幕也看得清。
- **随 Maya 自动开启**：安装后每次打开 Maya，悬浮说明自动生效，不用再手动执行启动代码；不想要时在面板取消“随 Maya 启动”。
- **手动查看**：鼠标指向按钮后按 **Shift+Q**。插件在文本输入时避让，不改写 Maya 的热键表。
- **240 条中文功能说明**：覆盖 9 类常用功能（新增“视图与显示”），工具架按钮和主菜单里的常用建模命令都能识别，按关键词搜索，说明包括用途、操作步骤、注意事项、常用快捷键与官方文档链接。
- **中英文识别**：结合按钮标签、提示和内部标识匹配知识库。无法匹配的控件不会被编造为已收录功能。
- **可扩展知识库**：UTF-8 JSON；个人条目可单独保存，更新时保留。

目标环境为 **Windows 的 Maya 2023 / 2025 / 2026（Python 3）**，分别适配 PySide2 / PySide6。最终验证记录见 [验证说明](docs/validation.md)。Maya 2018 的 Python 2 环境不在本版支持范围内。

## 安装并启动

先完整解压安装包，选择一种方式。

### 推荐：拖入 Maya

把解压目录中的 **`drag_install.py` 拖入 Maya 的三维视图**。插件会复制到当前 Maya 的用户模块目录，并立即启动。不要只复制这一个文件，也不要从 ZIP 内直接拖放。

### 双击安装器

1. 关闭 Maya，双击 **`install.bat`**。
2. 重新打开 Maya，在“脚本编辑器”的 **Python** 页执行：

```python
import maya_guide
maya_guide.start()
```

之后每次打开 Maya，悬浮说明会自动开启（不弹出面板）。需要搜索或改设置时，点学习面板右下角的 **添加到工具架**，当前工具架会多一个「学习」按钮，以后点它打开面板。拖放安装会自动添加这个按钮。

安装器优先使用显式的 `-MayaAppDir`，其次使用环境变量 `MAYA_APP_DIR`，均未设置时使用 Windows“文档”中的 `maya/modules`。拖放安装直接读取当前 Maya 的实际用户目录。也可在 PowerShell 指定：

```powershell
& .\install.ps1 -MayaAppDir 'D:\My Maya Settings'
```

自动开启靠插件目录自带的 `scripts/userSetup.py`：Maya 启动时会执行脚本路径上所有的 `userSetup.py`，所以安装器**不会修改你自己的 `userSetup.py`**，卸载插件后这个文件随之移除。它只在图形界面启动时生效（批处理、渲染和 `mayapy` 中不启动），出错也不会影响 Maya 和其他启动脚本。

部分 Maya 版本开启了 userSetup 安全检查，首次启动时可能询问是否允许运行这个新的 `userSetup.py`，选择允许即可；拒绝则需要像以前一样点工具架按钮或执行启动代码。关闭自动开启：

```python
import maya_guide
maya_guide.set_autostart(False)   # 改回 True 重新开启
```

## 使用

首次启动会显示中文学习面板并开启自动悬浮提示。将鼠标停在工具箱、工具架按钮或菜单项上；也可以按 **Shift+Q** 手动查看。搜索框可直接输入“挤出”“UV”“Move”等关键词。自动提示开关、停留时间和查看键保存在 Maya 的本地设置中，下次启动沿用。

字号也可以用代码设置（100 小、125 中、150 大、180 特大）：

```python
import maya_guide
maya_guide.set_font_scale(150)
```

Shift+Q 若与你的自定义快捷键冲突，可以在 Maya 的 Python 页改为其他组合：

```python
import maya_guide
maya_guide.set_manual_shortcut('Ctrl+Alt+Q')
```

该快捷键只在本插件运行期间处理，未写入 Maya 热键配置。输入法与个别控件可能截获按键，此时可使用自动悬浮或搜索。

停止插件：

```python
import maya_guide
maya_guide.stop()
```

## 更新与卸载

**更新**：从新版解压目录重新运行安装器或拖放安装。已有安装会完整移到用户 Maya 目录中的 `MayaLearningGuide-backups/时间戳/`，自定义 `user_knowledge.json` 会原样复制到新版。直接改过默认 `knowledge.json` 的内容在旧版备份中保留；建议将个人修改放进 `user_knowledge.json`。内置知识库缺失或 JSON 损坏的安装包会在替换旧版前被拒绝。

备份和安装临时文件放在 `modules` 之外，避免 Maya 递归扫描模块目录时误加载旧版。0.1.0 已有的 `modules/MayaLearningGuide.backups` 仍保留，旧模块文件以 `.mod.bak` 结尾，不会作为 `.mod` 加载。

**卸载**：先停止插件并关闭 Maya，再运行 `uninstall.bat`。它只处理带有本项目安装记录的目录与模块文件，其他模块不受影响。已安装目录会移入 `MayaLearningGuide-backups`，其中的个人知识库仍可取回；确认不需要时可自行删除备份。自定义用户目录需与安装时一致；卸载器同样支持 `MAYA_APP_DIR` 和 `-MayaAppDir`。

文件移动或模块发布失败时，安装器会尝试恢复旧安装；若磁盘持续拒绝访问，请保留控制台错误与备份目录，不要重复删除文件。

## 补充知识库

默认知识库：`scripts/maya_guide/data/knowledge.json`。个人扩展：在同目录新建 `user_knowledge.json`，顶层结构相同；同 `id` 覆盖原条目，新 `id` 增加条目。说明格式与维护范围见 [知识库说明](docs/knowledge.md)。编辑已安装目录中的文件后，点击面板上的 **重载说明** 即可加载，无需重启 Maya。

```json
{
  "schema_version": 1,
  "entries": [
    {
      "id": "my_tool",
      "title": "我的工具",
      "category": "自定义",
      "aliases": ["MyToolButton"],
      "summary": "这项工具的用途。",
      "steps": ["选中适合的对象。", "调用工具并检查结果。"],
      "tips": ["写明会改变哪些内容。"],
      "shortcut": "",
      "docs": ""
    }
  ]
}
```

## 范围与限制

本版优先覆盖常用建模、变换、选择、UV、动画、绑定、材质渲染和界面功能，并非 Maya 所有界面元素的完整手册。第三方插件、自定义图标、延迟生成的菜单，以及不暴露标签或提示的控件可能无法匹配；可直接搜索或补充个人条目。说明由项目整理，不代表 Autodesk 官方文档；不同版本与工作区的名称、位置、快捷键可能不同。

插件只读取界面信息并展示说明，不会替你执行鼠标所指的建模命令。点击官方文档链接时由浏览器打开 Autodesk 帮助。

同一控件的文字、提示或默认 action 改变后会重新等待停留时间；仅原生命令改变时，检测最多约需 1 秒，再等待设置的停留时间。自定义 Python/MEL 只做保守的直接调用识别，不展开自定义过程、执行条件或运行脚本；无法确定时仍可使用原生提示和面板搜索。

## 许可

[AGPL-3.0](LICENSE)。Maya 是 Autodesk 的商标；本项目与 Autodesk 无隶属关系。

版本变更见 [CHANGELOG](docs/CHANGELOG.md)。
