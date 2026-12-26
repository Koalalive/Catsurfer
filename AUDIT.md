# Catsurfer 审计与复测

初次审计以 [a426fe1](https://github.com/Koalalive/Catsurfer/tree/a426fe11aefbecf774b5f0475080007b38c3c1fb) 为基线。后续[脑回轮廓对照](#恢复脑回轮廓)以 [e41bd9e](https://github.com/Koalalive/Catsurfer/tree/e41bd9e8ad89fa4bf20ba7741392fecbb9f54c01) 为基线。检查范围是仓库内的重建入口、输入转换、网格生成、Blender 场景、发布文件和软件切片。使用公开模板、公开分区与合成测试数据。没有对个体影像做医学判断，也没有进行实体打印。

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

| a426fe1 双半球 | b7661d9 修复自交后 |
|:---:|:---:|
| ![旧版 CATLAS 猫脑双半球](docs/cases/cat-a426fe1.jpg) | ![修复自交后的 CATLAS 猫脑双半球](docs/cases/cat-b7661d9.jpg) |

两图统一观察方向，按模型范围分别取景。详见[对照方法](docs/CASES.md#猫脑版本对比)及[全部物种的测试案例](docs/CASES.md)。

下表比较 Git 历史中两个版本的 1 倍 STL。三角面相交统计使用 libigl 的 CGAL 检测。相邻面夹角为面法向量夹角的第 95 百分位。该量受细分密度影响，仅用来描述三角面之间的过渡，不代表解剖精度。

| CATLAS 模型 | 原相交面元对 | 修复后相交面元对 | 原夹角 P95 | 修复后夹角 P95 | 修复后三角面数 |
|---|---:|---:|---:|---:|---:|
| 左半球 | 15,064 | 0 | 82.489° | 5.098° | 209,856 |
| 右半球 | 14,063 | 0 | 82.703° | 5.004° | 209,784 |
| 双半球 | 38,057 | 0 | 82.591° | 5.050° | 419,640 |
| 融合皮层 | — | 0 | — | 5.021° | 333,168 |
| 全脑外形 | 0 | 0 | 6.411° | 2.773° | 192,576 |

旧双半球共有 79,640 个三角面，其中 27,145 个不同三角面参与相交。原文件边界闭合，单验水密无法识别这些问题。b7661d9 重新运行了 CATLAS 重建，因此这组数值包含重建差异、重采样和细分的共同影响。

## 恢复脑回轮廓

平滑和保留窄沟都会改变外缘。以 CATLAS 为例，同一次重建的两个原始半球合计约 22,621.31 mm³。上一版控制网格在进入 Blender 前已降到 20,967.92 mm³，细分后为 20,896.58 mm³。主要收缩发生在生成控制网格的阶段。

[轮廓恢复](scripts/fullness.py)在体素等值面提取、松弛和可选的中缝修正之后运行，参照预平滑前的原始 pial 曲面。

1. 将原始三角面重心投到控制网格，按三角面面积和朝向加权。忽略朝向相反的面，随距离降低远点的权重。单次局部修正上限为 5 个采样间距。
2. 沿控制网格的邻接关系平滑法向和位移。分别统计向内和向外的修正，用原始体积估值约束二者的相对权重。融合单件的目标体积还会扣除采样得到的两侧重叠量。控制网格的连接关系保持不变。
3. 如出现翻面、过度折叠或自交，依次尝试一半和四分之一的强度，仍失败则放弃该模型的轮廓调整。细分、摆放和写入 STL 后仍需独立回读检查。五个曲面案例的左右半球及融合单件均通过了完整强度检查。

本轮 CATLAS 双半球的估算体积为 **22,515.44 mm³**，比原始曲面小 0.47%。三角面总面积从原始值的 64.26% 提升到 67.79%，相邻面夹角 P95 从 5.050° 增至 5.738°。两版各有 419,640 个三角面，自交面元对均为 0。部分细小或深埋的褶皱仍会被平滑。原始面存在自交，体积值只能作为近似参照。

[五组同尺度对照](docs/CASES.md#脑回饱满度对照)使用同一批原始曲面。左图是 e41bd9e 的成品，右图开启轮廓恢复。按各自的打印倍率还原毫米比例后，每组使用相同机位、取景范围、布光和哑光材质。双半球展示图保留打印摆放间距。[测量表](docs/surface_fit.csv)包含这 20 个标准版单侧文件和另测的 4 个精细版单侧文件。

- 从原始曲面重新生成细分网格，记录落床前的位置。验证重新摆放并按倍率缩放后，每个三角面的三个顶点均与对应 STL 的 float32 记录逐值相等。随后从 STL 逆向撤销缩放、落床平移和绕 X 轴的旋转。
- 对原始曲面每个三角面重心，计算到成品表面最近点的欧氏距离，按原始三角面面积加权。交换两个曲面再测一次。两方向的算术平均为该侧的双向平均距离，两侧等权平均得到案例值。表中距离 P95 同样按出发面面积加权。该方法对曲面取样，未对全部连续点求最大误差。
- 体积偏差等于还原倍率后的双半球体积除以两个输入半球的体积之和，再减 1。猫、人、猕猴、犬脑 T1 和猪的体积偏差绝对值均在 0.5% 以内。与输入曲面的双向平均距离减少了 26.1% 至 50.1%。这些结果只描述对输入曲面的贴合程度，无法证明原始重建符合个体解剖。
- 犬脑分区、兔、小鼠、大鼠仅有分区输入。它们的 10 份 STL 与 e41bd9e 的 SHA-256 一致。图集为这些模型更新了布光、材质和取景。

[原尺寸报告](exports/catlas_demo/mesh_stats.json) 和 [2 倍报告](exports/catlas_demo_x2/mesh_stats.json) 分开记录原始输入和打印成品。`cortex.raw_stats` 可能显示未经处理的 pial 自交。判断最终 STL 请看 `meshes`。两套文件都已核对实体数和欧拉示性数，且每个 2 倍版三角面的三个坐标逐值等于原版乘二。

### 复测表面距离

先运行[人脑案例](docs/CASES.md#人脑)，再在仓库根目录运行[测量脚本](tests/measure_fit.py)。左右半球的 `mean_bidirectional_mm` 取平均，即可与案例表里的双向平均距离比较。

```bash
.venv/bin/python -m tests.measure_fit work/printable/demo-human --resolution 256 --fsaverage5
```

测量其他样本时，将 `--fsaverage5` 换成 `--subject-dir 重建目录` 或 `--surfaces 左曲面 右曲面`，并填写导出时的 `--resolution`。标准版猫脑用 192，另外四组用 256，精细版用 320。脚本读取完整导出目录里的强度、平滑和细分参数，要求使用原始曲面、`--preserve-folds` 和零外扩。输入、采样或软件版本差异导致三角面不一致时，脚本会停止，防止在错误位置计算距离。

用同一批输入和 Blender 重新导出时，`--fullness 0` 生成的 29 份 STL 与上一版的 SHA-256 逐件相同，包含猫脑的两种打印倍率。另用 Loop 细分复测了五组曲面。下表给出猫和人脑在三档强度下的双半球体积偏差，均扣除了打印缩放。

| 曲面与细分方法 | 关闭 · 0 | 半强度 · 0.5 | 完整强度 · 1 |
|---|---:|---:|---:|
| 猫 · Blender | −7.62% | −4.12% | −0.47% |
| 人脑 · Blender | −1.96% | −1.17% | −0.27% |
| 猫 · Loop | −7.36% | −3.79% | −0.07% |
| 人脑 · Loop | −1.77% | −0.95% | −0.02% |

另外复查了半强度下的 9 份 Blender 导出件，均已通过软件切片。Loop 结果用于检验网格。下方图集统计只包含标准版和精细版成品。

### 精细采样与孔道检查

CATLAS 在 320 点网格上沿用 4 体素的高斯平滑宽度时，左、右和融合控制网格的欧拉示性数分别为 0、−2 和 −4。两张原始曲面均为 2。定位到这一步后，调整了 CATLAS 示例的自动平滑宽度，取 4 和 `4.5 × 采样点数 / 256` 中的较大值。320 点下三件均恢复为 2。

额外测试的 312 点网格在首次采样时仍给右半球引入一处孔道。自动预设改用与 192 点相同的物理平滑宽度重试，两个半球与融合件均得到 2，自交面元对为 0。报告中的 `tunnel_retry_from_sigma_vox` 和 `gaussian_sigma_vox` 分别记录首次和最终平滑宽度。自定义输入和手动指定的平滑宽度不受此模板重试影响。保留脑沟时，若原本无孔道的半球仍有新增孔道，导出程序会提示复核并记录 `extra_tunnels`。

[精细版](docs/CASES.md#精细版猫脑与人脑)在轮廓恢复以外还改变了采样。两者共同作用下，猫脑与原始曲面的平均距离为 0.209 mm，人脑为 0.300 mm。更密的网格无法恢复输入曲面本身缺失的解剖结构。

## 数据路径与验证边界

[逐件打印检查表](docs/print_checks.csv)收录 8 个物种、47 份图集成品，共 29,460,240 个三角面。每一份的自交面元对均为 0，所有闭合实体都分别落在 Z=0，且每个实体的欧拉示性数均为 2。表中列出版本、文件名、缩放、三轴尺寸、相邻面夹角、有效轮廓层数及本次导出文件的 SHA-256。额外的四份 CATLAS 个体掩膜测试件单独列在下表中。仓库提供 CATLAS 两套标准版和一份精细版融合件，另附标准版与精细版双半球的 Blender 工程。其他成品请按 README 在本地生成。

| 公开样本 | 实际输入和测试 | STL 件数 | 代表性成品的外轮廓层数 |
|---|---|---:|---:|
| 猫 CATLAS | T1、先验和分区生成标准，容器重建，原尺寸与 2 倍各一套 | 10 | 融合版 197 / 395 |
| 猫 CATLAS 精细版 | 320 点网格，2 倍皮层 | 4 | 双半球 399，融合版 396 |
| 猫 CATLAS 个体掩膜模式 | 用同一模板的五张掩膜单独跑 `subject --masks-dir` | 4 | 双半球 198 |
| 人 fsaverage5 | GIFTI 左右 pial，最长边 125 mm | 4 | 双半球 568，融合版 568 |
| 人 fsaverage5 精细版 | 320 点网格，最长边 125 mm | 4 | 双半球 571，融合版 571 |
| 猕猴 NMT | 经预提取的 T1 完整重建，整组最长边 100 mm | 5 | 双半球 378，融合版 380 |
| 猪 PNI50 | 预提取 T1 重建，绕 X 轴旋转 −90° 后落床，整组最长边 110 mm | 5 | 双半球 380，融合版 379 |
| 犬 Johnson v2 分区版 | 两张不同裁剪原点的左右皮层图，最长边 110 mm | 4 | 双半球 422，融合版 423 |
| 犬 Johnson v2 T1 版 | 群体 T1 配合五张掩膜，整组最长边 110 mm | 5 | 双半球 374，融合版 373 |
| 兔 RBT 1.0 | 同一左右分区图的两组标签，最长边 100 mm | 4 | 双半球 410，融合版 409 |
| 小鼠 MouseIn | CCFv3 seg-v1 的 19 个标签，最长边 90 mm | 1 | 303 |
| 大鼠 WHS | Osen2019 详细分区的 11 个标签，最长边 100 mm | 1 | 420 |

各样本均经 Blender 几何细分、STL 回读、三角面相交检查、顶点流形和方向检查，并在 [PrusaSlicer 2.9.8](https://github.com/prusa3d/PrusaSlicer/releases/tag/version_2.9.8) 导出临时 G-code。核对外轮廓挤出路径、层序、轮廓连续性和顶层高度，表中不单算只有支撑的层。测试采用 0.4 mm 喷嘴、0.16 mm 层高、0.20 mm 首层、15% 填充、支撑与 3 mm 裙边。具体机器的层间强度、局部最小壁厚、支撑可拆性与材料收缩需要实物确认。程序不会连接打印机。

人脑从现成曲面起步，兔和鼠类从标注图起步。犬脑提供分区图快速版和 T1 重建版。图谱分割的边界与真实 pial 表面存在差异。未验证任意原始全头扫描的自动提取效果。CATLAS 和犬脑 T1 示例中的脑干边界都含几何估计，使用自己的影像前需核对。自定义标签必须与选定图谱及版本匹配。

## 复测

```bash
.venv/bin/python -m unittest discover -s tests -t . -v
./run_workflow.sh verify exports/catlas_demo exports/catlas_demo_x2
./run_workflow.sh verify exports/detail/cat/joined.json
./run_workflow.sh verify exports/catlas_demo exports/catlas_demo_x2 --slicer /path/to/PrusaSlicer
blender --background --factory-startup --disable-autoexec \
  exports/catlas_demo/cat_cortex_pial_both.blend --python-exit-code 1 \
  --python tests/check_scene.py -- exports/catlas_demo/cat_cortex_pial_both.stl
```

- 自动测试使用合成 NIfTI、FreeSurfer、GIFTI、DICOM 和三角网格，覆盖单位与翻转仿射、标签选择、缓存错配、失败恢复、穿插拦截、落床与尺寸回归。两套 CATLAS 标准版和精细版融合单件也参加复测。
- Blender 验证在重新打开工程后比较唯一顶点坐标、三角面连接和绕序，检查单位、平滑着色、材质、相对输出路径及外部依赖。将全部顶点投影到四台相机，检查居中和裁切，只有特写刻意放大局部。启用示意血管时，另检查独立曲线的挂接和末端收细。
- 双半球融合会检查额外孔道。如果两个半球分别没有贯通孔，但融合后出现，程序会利用原始曲面面积重新估计中缝，再检查欧拉示性数。人和猕猴的融合版均经此步骤得到单个连通实体。犬脑 T1 版仍有孔道，额外在内侧壁附近做局部平滑，修正前后控制网格体积变化为 +2.22%。程序拒绝超过 5% 的中缝修正体积变化。分割图没有 pial 面积信息，无法做这一回退。
- 离线图集的 WebGL 预览使用 [PyVista 网格简化](https://docs.pyvista.org/api/core/_autosummary/pyvista.polydatafilters.decimate) 和顶点遮蔽着色。预览网格仅用于观察形状，原始文件链接保留完整的 STL。使用 `--interactive` 或 `--compare` 时，分享 HTML 也会分享预览几何。
- [分屏对照](docs/cat-3d.html)使用同一相机和视口，扣除打印倍率后按共同的包围球直径显示两版。浏览器测试在 320、390、830 和 1440 像素宽度下旋转、缩放、切换强度并拖动分界线。左右区域的像素分别与对应版本单独显示时一致。比较时保留了打印摆放造成的半球相对位置差异。装有 Node.js、Chrome 和 `playwright` 时，可在仓库根目录运行 `node tests/check_viewer.cjs` [复查分屏像素](tests/check_viewer.cjs)。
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
