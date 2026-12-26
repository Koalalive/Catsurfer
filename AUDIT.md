# Catsurfer 审计与复测

本次对比以 [a426fe1](https://github.com/Koalalive/Catsurfer/tree/a426fe11aefbecf774b5f0475080007b38c3c1fb) 为基线。检查范围是仓库内的重建入口、输入转换、网格生成、Blender 场景、发布文件和软件切片。使用公开模板、公开分区与合成测试数据。没有对个体影像做医学判断，也没有进行实体打印。

## 主要发现和修复

| 影响 | 基线位置 | 复现的问题 | 当前处理 |
|---|---|---|---|
| 高 | [曲面外扩](https://github.com/Koalalive/Catsurfer/blob/a426fe1/scripts/export_printable.py#L55-L78) 和 [掩膜外扩](https://github.com/Koalalive/Catsurfer/blob/a426fe1/scripts/mask_to_printable.py#L42-L58) | 沿法线反复外推使相邻脑沟的三角面穿插。旧版双半球仍报告水密 | 默认外扩设为 0。以物理坐标采样实体，可选体素距离外扩与脑沟保留。左右分开定位，写入后独立检测相交 |
| 高 | [个体缓存和重跑](https://github.com/Koalalive/Catsurfer/blob/a426fe1/run_workflow.sh#L79-L92) | 同名异内容可能复用旧曲面。强制重跑直接删除原目录。将灰度 brainmask 当作分割会改变全脑边界 | 输入、标准、掩膜、管线与镜像名参与缓存键，复用前核验核心产物摘要。新运行使用独立目录。个体全脑改用二值 `scan_brain_mask.nii.gz` |
| 高 | [容器调用](https://github.com/Koalalive/Catsurfer/blob/a426fe1/run_workflow.sh#L12-L37) | 路径直接拼入容器 shell，文件名含空格会出错。整个仓库可写挂载，自动选用第三方镜像站 | 使用固定容器内文件名和参数列表。运行目录单独可写，标准、脚本和许可证只读挂载，禁用容器网络和隐式拉取 |
| 高 | [DICOM 导出](https://github.com/Koalalive/Catsurfer/blob/a426fe1/scripts/dicom_to_nii.py#L38-L66) | 匿名模式仍保留 UID、序列描述和编号，重名序列可相互覆盖 | 中性编号、独立清单、清理 NIfTI 文本及扩展字段。合成样例验证像素、缩放和几何。无法排除影像内容本身泄露身份 |
| 中 | [缺失输入](https://github.com/Koalalive/Catsurfer/blob/a426fe1/scripts/export_printable.py#L322-L349) 和 [最大连通体](https://github.com/Koalalive/Catsurfer/blob/a426fe1/scripts/mask_to_printable.py#L51-L56) | 缺失半球可继续输出，分割只取最大块可能丢掉另一侧 | 强制输入配对、验证物理坐标和标签。保留允许的主要实体。临时目录内整组检验完成后才替换对应文件 |
| 中 | [打印布局与元数据](https://github.com/Koalalive/Catsurfer/blob/a426fe1/scripts/export_printable.py#L329-L352) | 双半球统一落床可令一侧悬空。统计文件含原始目录 | 每侧最低点独立归到 Z=0，根据真实三角面检测调整水平间距。导出报告只记录几何、图谱名和参数。Blender 工程与渲染图另查本机路径 |
| 中 | [工作流物种选择](https://github.com/Koalalive/Catsurfer/blob/a426fe1/run_workflow.sh#L26-L45) | 重建与文件名写死为猫，难以接入其他哺乳动物 | 模板名称、物种名称与输入格式分开。支持已配准的成对曲面、分割与整数标签，也可提供同网格个体掩膜 |

## 猫脑实测对比

| 旧版双半球 | 新版双半球 |
|:---:|:---:|
| ![旧版 CATLAS 猫脑双半球](docs/cases/cat-a426fe1.jpg) | ![新版 CATLAS 猫脑双半球](docs/cases/cat-b7661d9.jpg) |

两图统一观察方向，按模型范围分别取景。详见[对照方法](docs/CASES.md#猫脑版本对比)及[全部物种的测试案例](docs/CASES.md)。

直接读取 Git 历史中的 1 倍 STL，用相同方法重读新文件。三角面相交统计使用 libigl 的 CGAL 检测。相邻面夹角为面法向量夹角的第 95 百分位。该量受细分密度影响，仅用来描述三角面之间的过渡，不代表解剖精度。

| CATLAS 模型 | 原相交面元对 | 新相交面元对 | 原夹角 P95 | 新夹角 P95 | 新三角面数 |
|---|---:|---:|---:|---:|---:|
| 左半球 | 15,064 | 0 | 82.489° | 5.098° | 209,856 |
| 右半球 | 14,063 | 0 | 82.703° | 5.004° | 209,784 |
| 双半球 | 38,057 | 0 | 82.591° | 5.050° | 419,640 |
| 融合皮层 | — | 0 | — | 5.021° | 333,168 |
| 全脑外形 | 0 | 0 | 6.411° | 2.773° | 192,576 |

旧双半球共有 79,640 个三角面，其中 27,145 个不同三角面参与相交。原文件边界闭合，单验水密无法识别这些问题。新文件源于重新运行的 CATLAS 重建，因此这组数值是两个实际版本的比较，包含重建差异、重采样和细分的共同影响。

[原尺寸报告](exports/catlas_demo/mesh_stats.json) 和 [2 倍报告](exports/catlas_demo_x2/mesh_stats.json) 分开记录原始输入和打印成品。`cortex.raw_stats` 可能显示未经处理的 pial 自交。判断最终 STL 请看 `meshes`。两套文件都已核对实体数和欧拉示性数，且每个 2 倍版三角面的三个坐标逐值等于原版乘二。

对照同次重建的原始曲面，CATLAS 双半球的估算体积由 22,621.31 mm³ 变为 20,896.58 mm³，约减少 7.62%。三角面总面积约减少 35.7%。原始面有自交，闭合体积估算本身也有局限。这些变化说明平滑和可打印性处理会改变细小结构。

## 数据路径与验证边界

[逐件打印检查表](docs/print_checks.csv) 收录 8 个物种、39 份图集成品，共 20,169,240 个三角面。每一份的自交面元对均为 0，所有闭合实体都分别落在 Z=0，且每个实体的欧拉示性数均为 2。表中列出文件名、缩放、三轴尺寸、相邻面夹角、有效轮廓层数及本次导出文件的 SHA-256。额外的四份 CATLAS 个体掩膜测试件单独列在下表中。仓库只分发 CATLAS 成品，其他图谱请按 README 在本地生成。

| 公开样本 | 实际输入和测试 | STL 件数 | 代表性成品的外轮廓层数 |
|---|---|---:|---:|
| 猫 CATLAS | T1、先验和分区生成标准，容器重建，原尺寸与 2 倍各一套 | 10 | 融合版 198 / 396 |
| 猫 CATLAS 个体掩膜模式 | 用同一模板的五张掩膜单独跑 `subject --masks-dir` | 4 | 双半球 195 |
| 人 fsaverage5 | GIFTI 左右 pial，最长边 125 mm | 4 | 双半球 557，融合版 559 |
| 猕猴 NMT | 经预提取的 T1 完整重建，整组最长边 100 mm | 5 | 双半球 377，融合版 379 |
| 猪 PNI50 | 预提取 T1 重建，绕 X 轴旋转 −90° 后落床，整组最长边 110 mm | 5 | 双半球 369，融合版 369 |
| 犬 Johnson v2 分区版 | 两张不同裁剪原点的左右皮层图，最长边 110 mm | 4 | 双半球 422，融合版 423 |
| 犬 Johnson v2 T1 版 | 群体 T1 配合五张掩膜，整组最长边 110 mm | 5 | 双半球 375，融合版 375 |
| 兔 RBT 1.0 | 同一左右分区图的两组标签，最长边 100 mm | 4 | 双半球 410，融合版 409 |
| 小鼠 MouseIn | CCFv3 seg-v1 的 19 个标签，最长边 90 mm | 1 | 303 |
| 大鼠 WHS | Osen2019 详细分区的 11 个标签，最长边 100 mm | 1 | 420 |

各样本均经 Blender 几何细分、STL 回读、三角面相交检查、顶点流形和方向检查，并在 [PrusaSlicer 2.9.8](https://github.com/prusa3d/PrusaSlicer/releases/tag/version_2.9.8) 导出临时 G-code。核对外轮廓挤出路径、层序、轮廓连续性和顶层高度，表中不单算只有支撑的层。测试采用 0.4 mm 喷嘴、0.16 mm 层高、0.20 mm 首层、15% 填充、支撑与 3 mm 裙边。具体机器的层间强度、局部最小壁厚、支撑可拆性与材料收缩需要实物确认。程序不会连接打印机。

人脑从现成曲面起步，兔和鼠类从标注图起步。犬脑提供分区图快速版和 T1 重建版。图谱分割的边界与真实 pial 表面存在差异。未验证任意原始全头扫描的自动提取效果。CATLAS 和犬脑 T1 示例中的脑干边界都含几何估计，使用自己的影像前需核对。自定义标签必须与选定图谱及版本匹配。

## 复测

```bash
.venv/bin/python -m unittest discover -s tests -t . -v
./run_workflow.sh verify exports/catlas_demo exports/catlas_demo_x2
./run_workflow.sh verify exports/catlas_demo exports/catlas_demo_x2 --slicer /path/to/PrusaSlicer
blender --background --factory-startup --disable-autoexec \
  exports/catlas_demo/cat_cortex_pial_both.blend --python-exit-code 1 \
  --python tests/check_scene.py -- exports/catlas_demo/cat_cortex_pial_both.stl
```

- 自动测试使用合成 NIfTI、FreeSurfer、GIFTI、DICOM 和三角网格，覆盖单位与翻转仿射、标签选择、缓存错配、失败恢复、穿插拦截、落床与尺寸回归。仓库中的 CATLAS 两套成品也参加复测。
- Blender 验证在重新打开工程后比较唯一顶点坐标、三角面连接和绕序，检查单位、材质、四台相机、相对输出路径及外部依赖。装饰血管是独立曲线对象。
- 双半球融合会检查额外孔道。如果两个半球分别没有贯通孔，但融合后出现，程序会利用原始曲面面积重新估计中缝，再检查欧拉示性数。人和猕猴的融合版均经此步骤得到单个连通实体。犬脑 T1 版仍有孔道，额外在内侧壁附近做局部平滑，修正前后控制网格体积变化为 +2.22%。程序拒绝超过 5% 的中缝修正体积变化。分割图没有 pial 面积信息，无法做这一回退。
- 离线图集的 WebGL 预览使用 [PyVista 网格简化](https://docs.pyvista.org/api/core/_autosummary/pyvista.polydatafilters.decimate) 和顶点遮蔽着色。预览网格仅用于观察形状，原始文件链接保留完整的 STL。若使用 `--interactive` 选项，分享 HTML 也会分享预览几何。
- 几何处理会封闭内部空腔并移除体积小于最大连通体 1% 的小壳。空间平滑、脑沟保留阈值、中缝融合和打印缩放都会改变几何。实际变化可通过网格报告核对。
- 复测环境使用 Apple Silicon、Python 3.13.5、Blender 4.3.2、libigl 2.6.3、trimesh 5.2.5、PyVista 0.49.3、VTK 9.7.2、NiBabel 5.5.0 和 Nilearn 0.14.1。容器按 `linux/amd64` 运行。上游配准与分割多次运行时可能产生小幅差异。

## 图谱与软件来源

- [CATLAS 数据版本 c1e43a4](https://github.com/CerebralSystemsLab/CATLAS/tree/c1e43a42986f439cb3af309caaa276a24f906f47) 和 [Stolzberg 等，2017](https://doi.org/10.1002/cne.24271)。所附 STL、场景和预览由此公开模板加工生成。TPM 与 T1 的网格维度一致，原点略有差异。当前版本沿用原始体素对应关系，标签图按空间变换做最近邻重采样。
- [precon_all 版本 d8ca209](https://github.com/neurabenn/precon_all/tree/d8ca2099c09325ee23f4f6e8d37250f9da6248f5)、[Benn 等](https://doi.org/10.1101/2025.04.16.649072)、[上游 PNI50 模板说明](https://github.com/neurabenn/precon_all/blob/d8ca2099c09325ee23f4f6e8d37250f9da6248f5/README.MD#L153-L154) 和 [Seidlitz 等的 NMT](https://doi.org/10.1016/j.neuroimage.2017.04.063)。模板、重建软件和容器中各工具按其各自条款使用。
- [Nilearn fsaverage5](https://nilearn.github.io/0.14.0/modules/description/fsaverage5.html) 使用左右原生 pial 点和面。
- Johnson PJ 与 Barry EF，2019，[Cortical Atlas of the Canine Brain v2](https://doi.org/10.7298/4t8z-aw34.2)。分区版取 `Hemispheres` 目录中的两张皮层图。T1 版仅接受校验通过的原始 ZIP。使用模板配套组织图、皮层和皮层下分区，参见[掩膜生成代码](scripts/prepare_canine.py)。
- Zhang 等，2026，[RBT 1.0 论文](https://doi.org/10.24272/j.issn.2095-8137.2026.045) 和 [ScienceDB 数据集](https://doi.org/10.57760/sciencedb.35665)。按 LRAtlas 配套标签表选择前 20 个左右皮层分区。请勿将该预设套用到其他兔脑分区图。
- [TemplateFlow MouseIn](https://github.com/templateflow/tpl-MouseIn) 使用 CCFv3 seg-v1，排除小脑皮层。[TemplateFlow WHS](https://github.com/templateflow/tpl-WHS) 使用 Osen2019 区域标签，排除下丘等名称中同样带有 cortex 的非大脑皮层结构。逐项编号见 [图谱配置](scripts/atlases.py)。

## 从旧脚本迁移

- `demo` 默认写入 `work/printable/`，保留已发布的 `exports/catlas_demo/`。可传入 `--out-dir`。个体重建不再用影像文件名作为缓存键。旧的 `work/run_catlas` 和 `work/run_subject` 目录可直接通过 `surfaces --subject-dir` 读取。
- 不再使用 `DATA_MOUNT`、`--puff-cycles` 或 `--puff-smooth`。旧的单图 `--taubin` 改为 `--smooth`，算法与数值含义已变化。`--puff-mm 0` 只禁用外扩，仍有体素重采样和细分。
- 通过容器运行的标准和个体输入都需要独立许可证。只导出已有曲面和掩膜时无需启动 Docker。
