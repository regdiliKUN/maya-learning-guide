# 中文功能知识库

当前包含 **122 条**人工整理的中文学习说明，可离线搜索。说明围绕功能用途、入门操作和常见注意事项编写；不是 Autodesk 官方中文译文。

| 分类 | 条目数 |
|---|---:|
| 基础与选择 | 10 |
| 变换与组织 | 14 |
| 多边形建模 | 36 |
| UV与法线 | 16 |
| 动画 | 12 |
| 绑定与变形 | 12 |
| 材质与渲染 | 10 |
| 界面与文件 | 12 |

## 覆盖范围与限制

- 覆盖常用的选择、变换、网格建模、UV、法线、动画、绑定、材质、渲染与界面操作。
- 不代表 Maya 全部按钮均有专门中文说明；自定义工具、第三方插件、版本差异和缺少界面信息的控件可能无法匹配。
- 别名用于匹配英文菜单名、内部运行时命令和常见中文名称。界面标题相同的工具可能有歧义，查阅时请结合分类与当前操作环境。
- 快捷键按 Maya 默认方案记录，用户改键或特定工作区可能不同。说明不建议覆盖现有按键。
- 文档链接指向 Autodesk Maya 2025 官方命令参考，用于补充相应操作的基础接口说明；有些交互工具由多条命令共同实现，链接不是该工具所有选项的完整手册。
- 变换、删除历史、布尔、拓扑修改和绑定等操作都需要结合场景检查；重要阶段先保存版本，学习说明不能替代实际验证。

## 编辑条目

文件位置：`scripts/maya_guide/data/knowledge.json`，使用 UTF-8 编码。顶层包含 `schema_version` 与 `entries`。

| 字段 | 含义 |
|---|---|
| `id` | 稳定且唯一的小写英文标识 |
| `title` | 中文功能名 |
| `category` | 搜索分类 |
| `aliases` | 尽可能具体的英文标题、内部命令名和中文别名列表 |
| `summary` | 功能用途，避免只重复名称 |
| `steps` | 入门操作步骤列表 |
| `tips` | 常见问题与注意事项列表 |
| `shortcut` | 确定的默认快捷键；未知时为空字符串 |
| `docs` | 对应 Autodesk 官方命令参考链接 |

新增别名前先检查是否与其他条目重复；避免把单字、通用参数名或整个面板名作为某个局部功能的别名。编辑已安装的知识库后，点击学习面板上的“重载说明”重新读取，无需重启 Maya。

## 条目索引

### 基础与选择

- 选择工具（`select_tool`）
- 套索选择（`lasso_select`）
- 绘制选择（`paint_select`）
- 对象选择模式（`object_mode`）
- 顶点选择（`vertex_mode`）
- 边选择（`edge_mode`）
- 面选择（`face_mode`）
- 软选择（`soft_selection`）
- 选择层级（`select_hierarchy`）
- 全选（`select_all`）

### 变换与组织

- 移动工具（`move_tool`）
- 旋转工具（`rotate_tool`）
- 缩放工具（`scale_tool`）
- 冻结变换（`freeze_transforms`）
- 重置变换（`reset_transforms`）
- 居中轴心（`center_pivot`）
- 编辑轴心（`edit_pivot`）
- 复制对象（`duplicate`）
- 特殊复制（`duplicate_special`）
- 编组（`group`）
- 取消编组（`ungroup`）
- 建立父子关系（`parent`）
- 解除父子关系（`unparent`）
- 删除构造历史（`delete_history`）

### 多边形建模

- 多边形立方体（`poly_cube`）
- 多边形球体（`poly_sphere`）
- 多边形圆柱（`poly_cylinder`）
- 多边形平面（`poly_plane`）
- 挤出（`extrude`）
- 倒角（`bevel`）
- 多切割工具（`multi_cut`）
- 四边形绘制（`quad_draw`）
- 目标焊接（`target_weld`）
- 合并顶点（`merge_vertices`）
- 合并到中心（`merge_center`）
- 桥接（`bridge`）
- 合并网格对象（`combine`）
- 分离网格壳（`separate`）
- 提取面（`extract_faces`）
- 复制面（`duplicate_faces`）
- 镜像网格（`mirror_mesh`）
- 平滑细分网格（`smooth_mesh`）
- 平滑网格预览（`smooth_preview`）
- 插入边循环（`insert_edge_loop`）
- 偏移边循环（`offset_edge_loop`）
- 滑动边（`slide_edge`）
- 附加多边形（`append_polygon`）
- 填充洞口（`fill_hole`）
- 删除边与关联顶点（`delete_edge_vertex`）
- 塌陷组件（`collapse`）
- 中心插点（`poke`）
- 三角化（`triangulate`）
- 四边化（`quadrangulate`）
- 减少多边形（`reduce`）
- 网格清理（`cleanup`）
- 布尔并集（`boolean_union`）
- 布尔差集（`boolean_difference`）
- 重新网格化（`remesh`）
- 自动重拓扑（`retopologize`）
- 雕刻工具（`sculpt_tool`）

### UV与法线

- UV 编辑器（`uv_editor`）
- 平面映射 UV（`uv_planar`）
- 圆柱映射 UV（`uv_cylindrical`）
- 自动映射 UV（`uv_automatic`）
- 切开 UV（`uv_cut`）
- 缝合 UV（`uv_sew`）
- 移动并缝合 UV（`uv_move_sew`）
- 展开 UV（`uv_unfold`）
- 优化 UV（`uv_optimize`）
- 排布 UV（`uv_layout`）
- 翻转 UV（`uv_flip`）
- 软化边法线（`soften_edge`）
- 硬化边法线（`harden_edge`）
- 反转法线（`reverse_normals`）
- 统一法线方向（`conform_normals`）
- 解锁法线（`unlock_normals`）

### 动画

- 设置关键帧（`set_key`）
- 自动关键帧（`auto_key`）
- 曲线编辑器（`graph_editor`）
- 摄影表（`dope_sheet`）
- 时间滑块（`time_slider`）
- 播放动画（`playback`）
- 预览拍屏（`playblast`）
- 烘焙动画（`bake_animation`）
- 线性切线（`linear_tangent`）
- 阶梯切线（`stepped_tangent`）
- 运动轨迹（`motion_trail`）
- 动画层（`animation_layers`）

### 绑定与变形

- 创建关节（`joint_tool`）
- 定向关节（`orient_joint`）
- IK 手柄（`ik_handle`）
- 绑定蒙皮（`bind_skin`）
- 绘制蒙皮权重（`paint_skin_weights`）
- 镜像蒙皮权重（`mirror_skin_weights`）
- 复制蒙皮权重（`copy_skin_weights`）
- 父约束（`parent_constraint`）
- 点约束（`point_constraint`）
- 方向约束（`orient_constraint`）
- 混合变形（`blend_shape`）
- 晶格变形（`lattice`）

### 材质与渲染

- 材质编辑器（`hypershade`）
- 指定新材质（`assign_material`）
- 渲染设置（`render_settings`）
- 渲染视图（`render_view`）
- 区域光（`area_light`）
- 平行光（`directional_light`）
- 点光源（`point_light`）
- 创建摄像机（`camera_create`）
- 文件纹理（`file_texture`）
- 渲染序列（`render_sequence`）

### 界面与文件

- 大纲视图（`outliner`）
- 属性编辑器（`attribute_editor`）
- 通道栏与层编辑器（`channel_box`）
- 工具设置（`tool_settings`）
- 脚本编辑器（`script_editor`）
- 节点编辑器（`node_editor`）
- 聚焦所选对象（`frame_selected`）
- 隔离选择（`isolate_select`）
- 显示层（`display_layers`）
- 保存场景（`save_scene`）
- 设置工程（`set_project`）
- 导出所选对象（`export_selection`）
