# 0.2.4 验证补充

验证日期：2026-12-09～10。

**真实 Maya 2023.3（Windows，中文界面 zh_CN，用户本机）**，用随项目开发的只读自检脚本（不执行任何菜单或按钮命令）：

| 项目 | 结果 |
|---|---|
| 0.2.3 随 Maya 自动开启 | 生效：自检前控制器已在运行；Maya 未弹出 userSetup 安全询问 |
| 0.2.4 说明字号 | 用户确认正常观看距离下已看清（默认“中”档） |
| 可见按钮识别 | 171 个中 41 → 125 个（0.2.3 → 0.2.4，实机） |
| 主菜单 | 0.2.3 读不到任何菜单项命令（类型为 `commandMenuItem`）；修复后实机 1199 项中 1181 项读到命令，识别 98 → 138（实机）；补充知识库后，用同一份实机采集数据回放为 269 项 |

菜单诊断（实机）：`commandMenuItem` 可用 `cmds.menuItem` 查询 label/command/annotation；`-runTimeCommand` 不可查询（“找不到可以查询的标志”），因此未使用。

**mayapy（VMware 虚拟机，不初始化 Maya）**：Maya 2023 / PySide2 与 Maya 2026 / PySide6 运行全部单元测试，见下方提交记录对应结果；install.ps1 / uninstall.ps1 安装卸载正常。

未覆盖：知识库最后一轮补充（240 条）的菜单识别数是用实机采集数据回放得到的，未再次实机自检；Maya 2025/2026 图形界面未测；显示、变形、生成、Arnold、缓存等菜单基本未收录。

---

# 0.2.3 验证补充

验证日期：2026-12-09。环境：VMware 虚拟机 Windows 10；Maya 2023 与 2026 自带 `mayapy`（不初始化 Maya，不需要授权）。

| 项目 | 结果 |
|---|---|
| Maya 2023 / Python 3.9 / PySide2 | 89 项：88 通过、1 项跳过（match 语法需 Python 3.10+） |
| Maya 2026 / PySide6 | 89 项通过 |
| install.ps1 / uninstall.ps1（0.2.3 安装包，Windows PowerShell 5.1，`-MayaAppDir` 隔离目录） | 安装后 `modules/MayaLearningGuide/scripts/userSetup.py` 存在、模块文件 `scripts: scripts` 指向它；更新保留个人知识库；卸载后模块目录移除（userSetup.py 随之移除） |
| Maya 启动流程（源码核对） | 2023/2026 的 `maya/app/startup/basic.py` 中 `executeUserSetup()` 遍历 `sys.path` 上**每一个** `userSetup.py` 并执行；任一文件抛异常会中止后续文件，所以插件的 userSetup.py 捕获全部异常。`maya.utils.executeDeferred` 由 Maya 初始化时注入（未初始化的 mayapy 中不存在，此时 Maya 也不会执行 userSetup） |

新增回归：自动启动默认延迟执行且不弹面板、批处理与关闭选项时不启动、出错只打印不抛出、`set_autostart` 保存设置、面板开关。

未覆盖：本版仍未在真实 Maya 图形界面运行（虚拟机内无 Autodesk 授权服务），自动启动和首次启动时 Maya 可能出现的 userSetup 安全询问未实际看到；Maya 2025 本版未复测。

---

# 0.2.2 验证补充

验证日期：2026-12-08。环境：VMware 虚拟机 Windows 10，200% 界面缩放；Maya 2023 与 2026 自带 `mayapy`（不初始化 Maya，不需要授权）。

| 项目 | 结果 |
|---|---|
| Maya 2023 / Python 3.9 / PySide2 | 84 项：83 通过、1 项跳过（match 语法需 Python 3.10+） |
| Maya 2026 / PySide6 | 84 项通过 |
| 真实桌面浮窗（mayapy 起的 Qt 窗口，VNC 鼠标键盘） | 悬停 Extrude/Bevel/Move Tool 出说明；Shift+Q 查看未收录控件；菜单项说明框位于菜单右侧，下方菜单项可见；先长后短的说明框无残留空白 |
| install.ps1 / uninstall.ps1（0.2.2 安装包，Windows PowerShell 5.1，`-MayaAppDir` 隔离目录） | 安装、更新（备份并保留个人知识库）、卸载正常 |

新增回归：浮窗高度不沿用上一次、菜单避让、工具架按钮只添加一次（Maya 命令为模拟）。

未覆盖：本版未在真实 Maya 图形界面运行，“添加到工具架”的实际按钮未在 Maya 中确认；Maya 2025 本版未复测。

---

# 验证记录

验证对象：Maya Learning Guide **0.2.1**，Windows，2026-12-08。内置知识库含 **122 条中文说明、8 类**。

## 最终自动测试

在插件根目录使用各版本 Maya 自带的 `mayapy`，设置 `QT_QPA_PLATFORM=offscreen`，并将对应 Maya 的 `bin` 目录置于 `PATH` 首部后运行：

```text
mayapy.exe -m unittest discover -s tests -v
```

| Maya | Python / Qt | 最终结果 | 工作区证据 |
|---|---|---|---|
| 2023 | Python 3.9 / PySide2 | 81 项运行：80 项通过、1 项显式跳过，退出码 0 | `work/tests-release-0.2.1-maya2023.log` |
| 2025 | Python 3.11 / PySide6 | 81 项通过，无跳过，退出码 0 | `work/tests-release-0.2.1-maya2025.log` |

测试覆盖知识库结构、个人条目及异常 JSON 容错、HTML 转义、Python 命令导入顺序与别名覆盖、MEL 未执行过程声明、菜单动作及原生父控件身份、动态目标失效与刷新、自动及手动说明、快捷键避让、停止清理，以及窄面板和浮窗布局。沿用 0.2.0 的 77 项，其中包含原生 `textOnly` 子标签向父控件查询身份的四项回归；0.2.1 新增四项回归，覆盖推导式全部迭代目标及 `match` 捕获名遮蔽命令别名、快速失活/激活后同一目标恢复说明，以及失活时拒绝手动查看。Maya 2023 的唯一跳过项是 `match` 语法回归，该语法要求 Python 3.10+。

这些测试在未初始化 Maya 的 `mayapy` 中运行；Qt 行为使用 Qt-only 控件，原生 Maya UI 查询使用替身。它们证明离线逻辑和 Qt 行为，原生界面行为由下面的 Maya 2025 实测补充。历史 standalone 初始化尝试不作为功能通过或失败的证据。

## 安装器隔离验证

| 环境 | 结果 | 工作区证据 |
|---|---|---|
| Maya 2023 自带 Python | 8 项通过，退出码 0 | `work/installers-0.2.1-maya2023.log` |
| Maya 2025 自带 Python | 8 项通过，退出码 0 | `work/installers-0.2.1-maya2025.log` |
| Windows PowerShell 5.1 | 安装、更新、回滚及卸载检查通过，退出码 0 | `work/installers-0.2.1-winps51.log` |

隔离验证覆盖中文和空格路径、环境变量与显式目录优先级、全新安装、更新、个人 JSON 原样保留、直接修改的默认知识库完整备份、重复拖放已安装脚本、损坏内置 JSON 拒绝、模块发布失败回滚、卸载失败回滚、无关模块保留，以及 `modules` 内无额外备份模块的约束。两份 PowerShell 脚本的语法解析与 UTF-8 BOM 也已检查通过。

安装验证仅操作工作区随机隔离目录，未安装到用户真实 Maya 配置目录。

## Maya 2025 真实图形界面验证

在实际运行的 Maya 2025 / PySide6 中重新加载最终 0.2.1 源码，执行 `work/verify_live_0_2_1.py`。该脚本使用 `QCursor` 自动定位光标、`QtTest` 发送快捷键，经过真实 Qt 事件循环、`widgetAt`、Maya 原生 UI 元数据和插件定时器；未替换捕获结果、未手动调用轮询方法，也未点击或执行被捕获的建模命令。

| 检查 | 结果 |
|---|---|
| 已有原生多边形立方体工具架按钮自动悬浮 | 显示 `poly_cube` 说明 |
| 通过真实 QApplication 发送合成 `ApplicationDeactivate` 事件 | 浮窗立即隐藏，悬停状态清除 |
| 同一光标位置随后发送合成 `ApplicationActivate` 事件 | 真实定时器重新等待停留时间，恢复立方体说明 |
| 原生 `iconTextButton(style='textOnly')` 的文字区域命中 QLabel | 从父控件读取 `cmds.polyCube()` 并显示立方体说明 |
| 控件、文字和光标不变，仅原生命令改为 `cmds.polySphere()` | 自动刷新为球体说明 |
| 原生命令改为未收录的 `print("polyCube")` | 隐藏旧自动说明 |
| 未收录目标按 `Shift+Q` | 显示“暂未收录”回退说明 |

七项全部通过，`completed=true`、`scene_nodes_unchanged=true`。验证前后场景节点集合一致；临时验证窗口已删除。插件加载 122 条，无知识库告警，面板可见，“挤出”搜索返回 3 条。结构化结果保存在 `work/live-0.2.1-maya2025.json`。

新增失活/激活检查使用发送给真实 QApplication 的合成 Qt 事件；检查期间操作系统仍将 Maya 视为活动应用。这验证了事件分支与真实定时器恢复，不是实际 Alt+Tab 或操作系统失活流程的实测。

0.2.0 修复前已留存失败结果：`textOnly` 文字区域命中 QLabel 时，旧捕获只得到标签，缺少父控件的 command/path；0.2.0 修复后的 `work/live-followup-maya2025.json` 及本次 0.2.1 诊断均已读到两者。历史文档将许可弹窗判断为当前测试阻断的结论已纠正：本次真实 Maya 2025 界面正常完成上述验证，没有许可阻断。

另外，对历史真实界面探测保存的 **166 个控件元数据样本**进行当前解析器的离线回放，同一 122 条知识库仍匹配 **38 个**，前后结果无变化，证据为 `work/command-parser-replay.json`。这组数字来自历史样本回放，不是本次重新采集的 GUI 覆盖率。

## 覆盖边界

- Maya 2023 的真实 GUI、人工物理鼠标流程、操作系统实际失活/激活及真实多屏切换尚未验证；负坐标屏幕和小工作区由自动布局测试覆盖。
- 原生命令变化最多约 1 秒后被只读复核发现，随后重新等待用户设置的停留时间。文字、提示和 QAction 等 Qt 元数据变化由常规定时器检查。
- 命令识别属于保守静态分析，不执行 Python/MEL，也不展开自定义过程、间接包装器、动态 `eval` 或外部运行时绑定；复杂脚本可能不匹配，不能据此保证实际执行路径。
- 第三方插件、自定义界面、动态菜单和缺少可读元数据的控件仍可能无法识别，可使用面板搜索或添加个人条目。

本文件中的 `work/` 路径为开发工作区证据，不包含在发布 ZIP 中。
