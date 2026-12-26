# Catsurfer

把哺乳动物的皮层曲面、脑区分割图或已去颅骨的 T1 转成可编辑的 Blender 场景与毫米制 STL。有原始皮层曲面时，可在平滑后沿着原始轮廓恢复脑回的饱满度。每次导出都会重新读取 STL，检查闭合性、自交、法线方向和实际尺寸。

## 测试案例

**8 个物种，9 组建模案例，47 份 STL。** 39 份标准版和 8 份精细版均通过了网格检查和 PrusaSlicer 软件切片。点击图片查看四个 Blender 视角、实测尺寸和复现命令。

<table>
<tr>
<td width="33%" align="center"><a href="docs/CASES.md#人脑"><img src="docs/cases/human-oblique.jpg" alt="由 fsaverage5 左右 GIFTI 曲面生成的人脑皮层"><br><strong>人脑</strong> · 曲面</a></td>
<td width="33%" align="center"><a href="docs/CASES.md#猕猴"><img src="docs/cases/macaque-oblique.jpg" alt="由 NMT 模板重建的猕猴皮层"><br><strong>猕猴</strong> · T1</a></td>
<td width="33%" align="center"><a href="docs/CASES.md#猫"><img src="docs/cases/cat-oblique.jpg" alt="由 CATLAS 模板重建的猫脑皮层"><br><strong>猫</strong> · T1</a></td>
</tr>
<tr>
<td align="center"><a href="docs/CASES.md#犬脑重建"><img src="docs/cases/dog-t1-oblique.jpg" alt="犬脑 T1 与五张掩膜重建的皮层"><br><strong>狗</strong> · T1</a></td>
<td align="center"><a href="docs/CASES.md#犬脑分区"><img src="docs/cases/dog-oblique.jpg" alt="从同一犬脑图谱的左右分区图提取的皮层"><br><strong>狗</strong> · 分区</a></td>
<td align="center"><a href="docs/CASES.md#猪"><img src="docs/cases/pig-oblique.jpg" alt="由 PNI50 模板重建的猪脑皮层"><br><strong>猪</strong> · T1</a></td>
</tr>
<tr>
<td align="center"><a href="docs/CASES.md#兔"><img src="docs/cases/rabbit-oblique.jpg" alt="从 RBT 1.0 左右标签提取的兔脑皮层"><br><strong>兔</strong> · 分区</a></td>
<td align="center"><a href="docs/CASES.md#小鼠"><img src="docs/cases/mouse-oblique.jpg" alt="从 MouseIn 的 CCFv3 标签提取的小鼠皮层"><br><strong>小鼠</strong> · 分区</a></td>
<td align="center"><a href="docs/CASES.md#大鼠"><img src="docs/cases/rat-oblique.jpg" alt="从 WHS 的 Osen2019 标签提取的大鼠皮层"><br><strong>大鼠</strong> · 分区</a></td>
</tr>
</table>

各图单独取景，图中大小不能用来比较真实脑体积。血管为渲染示意，打印网格不含血管。兔、小鼠和大鼠的预览图采用 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)，详见[图谱来源与署名](docs/CASES.md#图谱来源与署名)。

**想看更饱满的脑回，可以先打开[精细版猫脑与人脑](docs/CASES.md#精细版猫脑与人脑)。** 对照原始曲面，猫脑的平均表面距离从旧版的 0.415 mm 降到标准版的 0.301 mm、精细版的 0.209 mm。人脑分别为 0.963、0.498 和 0.300 mm。

下载[猫脑 3D 对照页](docs/cat-3d.html)，在本地浏览器打开。拖动模型旋转，拖动圆钮比较两侧。默认左侧是恢复前的标准版，右侧是恢复后的精细版。要单看轮廓恢复的作用，将右侧切换为 **强度 100% · 0.266 mm**。

也可直接下载[精细版猫脑 Blender 工程](exports/detail/cat/cat_cortex_pial_both.blend)，在 Blender 中调整材质、灯光和四个机位。工程内含双半球模型，打开时无需另外下载 STL。

[五组同尺度对照图](docs/CASES.md#脑回饱满度对照)固定了采样分辨率和机位，便于单独看轮廓恢复的作用。下载仓库后，用浏览器打开 [docs/compare.html](docs/compare.html) 可拖动分界线比较两版。

[完整案例](docs/CASES.md) · [猫脑历史版本对比](docs/CASES.md#猫脑版本对比) · [逐件切片结果](docs/print_checks.csv) · [回归测试](docs/CASES.md#回归测试) · [审计报告](AUDIT.md)

## 直接打印猫脑

**整件打印推荐[精细版 2 倍融合皮层](exports/detail/cat/cat_cortex_pial_joined.stl)**。尺寸为 77.03 × 100.19 × 63.44 mm，含 950,928 个三角面。可下载[单件报告](exports/detail/cat/joined.json)复查。

下表提供两套标准版。左右半球需要分色、单独摆放或展示中缝时，选独立半球或双半球文件。全脑外形来自全脑掩膜，细节与皮层表面不同。仓库附带 CATLAS 的 STL 和 Blender 工程，其他物种可按案例在本地生成。

[下载标准版 Blender 场景](exports/catlas_demo/cat_cortex_pial_both.blend) · [斜视](exports/catlas_demo/cat_cortex_pial_both_oblique.png) · [特写](exports/catlas_demo/cat_cortex_pial_both_macro.png) · [顶视](exports/catlas_demo/cat_cortex_pial_both_dorsal.png) · [侧视](exports/catlas_demo/cat_cortex_pial_both_side.png) · [三视图和尺寸](exports/catlas_demo/printable_preview.png)

| 模型 | 原尺寸 STL | 2 倍 STL | 原尺寸外接框，毫米 |
|---|---|---|---|
| 融合皮层，1 件 | [下载](exports/catlas_demo/cat_cortex_pial_joined.stl) | [下载](exports/catlas_demo_x2/cat_cortex_pial_joined.stl) | 38.45 × 49.87 × 31.61 |
| 双半球，2 件 | [下载](exports/catlas_demo/cat_cortex_pial_both.stl) | [下载](exports/catlas_demo_x2/cat_cortex_pial_both.stl) | 39.97 × 49.88 × 31.82 |
| 左半球 | [下载](exports/catlas_demo/cat_cortex_pial_lh.stl) | [下载](exports/catlas_demo_x2/cat_cortex_pial_lh.stl) | 19.98 × 47.64 × 31.82 |
| 右半球 | [下载](exports/catlas_demo/cat_cortex_pial_rh.stl) | [下载](exports/catlas_demo_x2/cat_cortex_pial_rh.stl) | 19.88 × 49.88 × 31.67 |
| 全脑外形 | [下载](exports/catlas_demo/cat_brain_whole.stl) | [下载](exports/catlas_demo_x2/cat_brain_whole.stl) | 38.76 × 53.70 × 32.68 |

STL 本身不记录单位，导入切片软件时按毫米读取。标准版 2 倍融合件的最长边约为 99.73 mm。检查首层接触面积、脑沟悬垂和支撑拆除空间。模型已在 PrusaSlicer 中完成软件切片验证，尚未实物试印。打印文件经过重采样、平滑、填孔和摆放处理，只供展示和制作模型。做形态学测量时请回到原始影像与原始曲面。

## 安装与第一个模型

使用 Bash 和 Python 3.11 或更新版本。验证环境为 macOS、Python 3.13、Blender 4.3.2。几何验证依赖带 CGAL 和 Embree 的 `libigl` 轮子。人脑示例使用 [Nilearn 随包提供的 fsaverage5](https://nilearn.github.io/0.14.0/modules/description/fsaverage5.html)，装好依赖即可离线生成。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
./run_workflow.sh demo --species human --target-mm 125
```

默认输出至 `work/printable/demo-human/`，包括左右半球、双半球、三视图和 `mesh_stats.json`。需要单件人脑时加 `--join`。使用其他环境时设置 `CATSURFER_PYTHON` 指向 Python 可执行文件。常规导出使用 Loop 细分。安装 Blender 并在导出命令加上 `--blender`，即可用 Smooth 和 Catmull–Clark 处理实际打印网格。

### 选择物种和输入

| 物种 | 样例输入 | 启动方式 |
|---|---|---|
| 人 `human` | fsaverage5 左右 pial 曲面 | 仅需 Python 依赖 |
| 猫 `cat` | [CATLAS](https://github.com/CerebralSystemsLab/CATLAS) 群体平均 T1、组织先验、分区 | Docker 模板流程 |
| 猕猴 `macaque` | [NMT](https://doi.org/10.1016/j.neuroimage.2017.04.063) 预提取 T1 | Docker 模板流程 |
| 猪 `pig` | [PNI50](https://github.com/neurabenn/precon_all/tree/d8ca2099c09325ee23f4f6e8d37250f9da6248f5/standards/pig) 预提取 T1 | Docker 模板流程 |
| 狗 `dog` | [Cornell 犬脑皮层图谱 v2](https://doi.org/10.7298/4t8z-aw34.2) | 分区图支持 `--download` 或 `Hemispheres` 目录，T1 重建另需 Docker |
| 兔 `rabbit` | [RBT 1.0 LRAtlas](https://doi.org/10.57760/sciencedb.35665) 左右分区 | 下载后传入对应 NIfTI |
| 小鼠 `mouse` | [TemplateFlow MouseIn CCFv3 seg-v1](https://github.com/templateflow/tpl-MouseIn) | `--download` 或传入分区图 |
| 大鼠 `rat` | [TemplateFlow WHS Osen2019](https://github.com/templateflow/tpl-WHS) 详细分区 | `--download` 或传入分区图 |

`demo` 会选择相应的模板、分区和参数。自己的数据请根据输入使用 `surfaces`、`mask` 或 `subject`。**其他哺乳动物也能使用现成皮层曲面或分割图。只有原始 T1 时，需要适配该物种的标准模板或个体掩膜。** 不会给陌生物种自动套用猫脑模板。

## 公开分区图示例

`--download` 在缺少相应文件时从图谱发布方下载，核对 SHA-256 后存入 `data/<物种>/`。犬脑会同时保留原始 ZIP，方便后续重建。此路径使用 `curl`。已有数据可用 `--atlas` 替代 `--download`，文件版本应与表中一致。内置分区选择和尺寸见 [atlases.py](scripts/atlases.py)。

```bash
./run_workflow.sh demo --species dog   --download --target-mm 110 --blender --join
./run_workflow.sh demo --species mouse --download --target-mm 90  --blender
./run_workflow.sh demo --species rat   --download --target-mm 100 --blender
```

兔脑请从 [RBT 1.0 数据集](https://doi.org/10.57760/sciencedb.35665) 的 `BIDS_dataset/derivatives/tpl-RBTV1/atlas/` 取下列文件。依据该图谱的标签表，1 到 20 中的偶数对应左侧皮层，奇数对应右侧。使用时请同时引用 [Zhang 等的 RBT 1.0 论文](https://doi.org/10.24272/j.issn.2095-8137.2026.045) 和数据集，并遵循其许可。

```bash
./run_workflow.sh demo --species rabbit --target-mm 100 --blender --join \
  --atlas data/rabbit/tpl-RBTV1_res-015_desc-LRAtlas_dseg.nii.gz
```

上面的犬脑和兔脑命令输出左右半球、双半球和融合单件。鼠类样例按图谱标签提取所选皮层区域，生成一个分割模型。标签图能呈现的细节受原始图谱限制。需要精细脑沟时，优先提供左右 pial 曲面。不同版本图谱的标签编号可能不同，请勿直接套用预设。

## 用自己的数据

### 已有曲面

```bash
# FreeSurfer 或 precon_all 目录，内含 surf/lh.pial 与 surf/rh.pial
./run_workflow.sh surfaces --species human --subject-dir data/subject01 \
  --preserve-folds --blender --target-mm 140 --out-dir work/human

# 一对已配准的 GIFTI、FreeSurfer、STL、PLY 或 OBJ 曲面
./run_workflow.sh surfaces --species marmoset \
  --left-surface data/lh.pial.surf.gii --right-surface data/rh.pial.surf.gii \
  --preserve-folds --target-mm 95 --out-dir work/marmoset
```

每侧应为完整的闭合表面，两侧使用同一坐标系。提供 `--subject-dir` 且存在 `mri/orig.mgz` 时，会从 FreeSurfer surface RAS 转换到 scanner RAS。GIFTI 使用原生 POINTSET，支持 `.gii.gz`。普通网格和曲面坐标按毫米读取。可选 `--brain-mask` 额外导出全脑外形。

### 已有分割或脑区标签

```bash
# 单个二值掩膜，示例为其他哺乳动物
./run_workflow.sh mask --species ferret --mask data/cortex.nii.gz \
  --target-mm 95 --name ferret_cortex --out-dir work/ferret

# 左右掩膜可有不同裁剪范围，但必须处于同一物理坐标系
./run_workflow.sh surfaces --species dog --left-mask data/left.nii.gz \
  --right-mask data/right.nii.gz --out-dir work/dog

# 同一张标签图作为两侧输入。示例编号仅适用于自己的标签表定义为 1、3 左侧，2、4 右侧时
./run_workflow.sh surfaces --species rabbit \
  --left-mask data/regions.nii.gz --left-labels 1,3 \
  --right-mask data/regions.nii.gz --right-labels 2,4 --out-dir work/regions
```

单图用 `--labels 1,3,5` 选择整数标签。如果任何一个指定标签缺失，程序会报错并列出缺失编号。未指定标签时，前景为数值大于 0.5 的体素。请传入三维分割结果，不能将普通灰度 T1 当作掩膜。NIfTI 的空间变换和单位用于构建公共毫米网格，未知空间单位按毫米处理。单图保留最多两个主要连通体，每个实体独立落到打印床上。出现其他较大碎片时会报错。

### 从 T1 重建

[precon_all](https://github.com/neurabenn/precon_all) 路径需要 Docker、可用的 FreeSurfer 许可证和 `linux/amd64` 运行环境。在 Apple Silicon 上会使用模拟执行。模板示例用已经去颅骨的影像。许可证由使用者自己提供，只读挂载到容器。

```bash
./scripts/download_data.sh
./scripts/pull_precon_all.sh
export FS_LICENSE_FILE="/path/to/license.txt"

./run_workflow.sh demo --species cat --blender
./run_workflow.sh demo --species macaque --target-mm 100 --blender --join
./run_workflow.sh demo --species pig --target-mm 110 --blender --join
./run_workflow.sh demo --species dog --from-t1 --download --target-mm 110 --blender --join

# 个体示例
./run_workflow.sh subject data/cat_brain.nii.gz --species cat \
  --preserve-folds --blender --out-dir work/individual
./run_workflow.sh subject data/dog_T1w.nii.gz --species dog \
  --masks-dir data/dog_masks --out-dir work/dog-individual
```

- 犬脑的 `--from-t1` 使用 Cornell v2 的群体 T1、组织图和分区图生成五张同网格掩膜，再经 precon_all 重建 pial。已有原始 ZIP 时可用 `--atlas FILE.zip` 替换 `--download`。结果写入 `work/printable/demo-dog-t1/`，可与快速版 `demo-dog/` 对照。该预设中的标签和脑干边界只适用于对应图谱。
- `download_data.sh` 首次获取 CATLAS 和 precon_all 时会检出[复测使用的版本](AUDIT.md#图谱与软件来源)。若本地已有其他版本，脚本会提示版本差异并保留本地仓库。
- 个体 `subject` 默认物种为猫。其他物种请显式指定。猫、猕猴和猪可以使用对应标准模板。自定义标准通过 `--standard NAME` 选择 `repos/precon_all/standards/NAME/`。
- `--masks-dir` 需要与 T1 同网格的五张二值图，即 `brain_mask.nii.gz`、`left_hem.nii.gz`、`right_hem.nii.gz`、`sub_cort.nii.gz` 和 `non_cort.nii.gz`。先查看 [上游掩膜定义](https://github.com/neurabenn/precon_all#running-precon_all-on-a-single-subject-from-a-new-species) 并核对方向、脑干和小脑边界。
- `PRECON_IMAGE` 指定本地镜像，默认 `precon_all:local`。拉取脚本默认来源为 `neurabenn/precon_all:latest`，可显式设置 `PRECON_SOURCE`。运行容器时不联网、不自动拉取。运行日志和中间结果保存在 `work/recon/`。
- 输入内容、模板、管线或镜像名称改变会生成新的缓存键。若用同一标签替换镜像，请用 `--force` 新建一次重建。该参数会保留旧结果。只改打印尺寸、平滑或渲染选项可以复用已验证的重建。

## 调整表面与尺寸

有左右 pial 曲面时，`--preserve-folds` 默认会在平滑后对照原始表面，补回收窄的脑回，也会收回部分越过原边界的区域。想保留更多平滑效果可用 `--fullness 0.5`。使用 `--fullness 0` 可以单独关闭这一步。分区图和全脑掩膜沿用原有处理。

| 选项 | 效果 |
|---|---|
| `--preserve-folds` | 根据局部 pial 面积保留窄沟，仅用于曲面。猫、人、猕猴、猪及犬脑 T1 示例默认启用。可用 `--no-preserve-folds` 关闭 |
| `--fullness 0..1` | 控制恢复原始轮廓的比例。`--preserve-folds` 且 `--puff-mm 0` 时默认 1，其他情况为 0。正值只适用于前一种组合。1 表示尝试全部局部修正，不保证体积完全一致 |
| `--resolution N` | 最长方向采样 64–320 点。默认 192。人、猕猴、猪保留脑沟时以及犬脑 T1 示例默认 256。过大的网格会提前报错 |
| `--cortex-sigma` / `--cortex-level` | 控制平滑宽度与等值面阈值。单图命令用 `--sigma` / `--level`。阈值变低通常会扩大实体 |
| `--puff-mm` | 缩放前按体素中心距离外扩，默认 0。小于一个采样间距可能没有效果 |
| `--join` | 对相接或足够接近的两侧再导出单件 `_joined.stl`。若两个无贯通孔的半球融合后产生孔道，会尝试局部修正。不能安全融合时可用 `--no-join` 保留分体版。猫脑示例默认开启 |
| `--scale 2` 或 `--target-mm 110` | 全组使用同一缩放。后者指定整组所有模型中的最长边。含全脑时可能由全脑决定，用 `--skip-whole-brain` 可只计算皮层 |
| `--rotate-x -90` | 绕 X 轴旋转整组网格后落床，可选 −90、0、90 或 180 度。PNI50 示例默认 −90 度，其他输入默认 0 度 |
| `--no-preview` | 跳过预览，保留几何检查和 JSON 报告 |

程序发现面朝向翻转、过度折叠或自交时，会依次把调整量降到一半和四分之一。仍未通过则保留调整前的网格。只要降低了强度，终端就会提示受影响的部件和实际用值。`mesh_stats.json` 里的 `cortex.fullness` 记录请求值。启用时，`cortex.lh.fullness`、`cortex.rh.fullness` 和可选的 `cortex.joined.fullness` 记录实际采用的强度、最大位移及细分前的体积。最终打印尺寸和体积见 `meshes`。

CATLAS 示例提高采样分辨率时会相应调整平滑宽度。如果原本无贯通孔的半球出现新孔道，精细网格的自动预设会按标准版的物理平滑宽度重试。手动设置 `--cortex-sigma` 会保留指定值。若仍有新增孔道，程序会发出警告，在对应半球报告中写入 `extra_tunnels`。打印前请检查该处，必要时增加平滑宽度或降低分辨率。

## Blender 场景和渲染

`--blender` 用于生成 STL，`studio` 用于将已导出的 STL 布置成独立场景。默认在 PATH 或 macOS 应用目录中查找 Blender，也可将 `BLENDER_BIN` 指向 Blender 可执行文件。

```bash
./run_workflow.sh studio exports/catlas_demo/cat_cortex_pial_both.stl \
  --out-dir work/studio --width 2400 --samples 96 --vessels
./run_workflow.sh studio exports/catlas_demo/cat_cortex_pial_both.stl \
  --out-dir work/studio --width 2400 --samples 96 --view dorsal side macro --render-only --vessels
```

场景包含斜视、顶视、侧视和特写四台相机。命令行视角依次为 `oblique`、`dorsal`、`side`、`macro`。`--azimuth` 可改变斜视和特写的水平方位角，从 +X 向 +Y 计量，默认 144°。人脑案例使用 `--azimuth -137`。`--view` 可一次传入多个角度，保存的场景使用第一个角度。

Cycles 材质模拟次表面散射、湿润反光和细微色差。`--vessels` 的血管为独立可隐藏的程序化示意曲线，没有血管影像测量依据。材质和曲线都不会写入打印 STL。`--render-only` 根据 STL 重新布光并渲染，保留现有工程。若要沿用手动修改的材质或灯光，请直接在 Blender 中打开已有工程。

## 在浏览器里挑选本地模型

将已经生成的目录或统计文件传给 `catalog`，用浏览器直接打开生成的 HTML。页面能切换物种、打印倍率和视角，列出尺寸并链接到各个 STL。如果把 Blender 场景和渲染图保存在 STL 所在目录，也会一起列出。用相同文件名重新导出 STL 后，请同步更新场景和渲染图。

```bash
./run_workflow.sh catalog exports/catlas_demo exports/catlas_demo_x2 \
  work/printable/demo-human --interactive --out work/catalog.html
```

在浏览器里打开 `work/catalog.html`，点 **3D 旋转**，用部件菜单切换完整皮层、半球或全脑。拖动旋转，滚轮或双指缩放，双击复位。键盘支持方向键、加减键和 Home。3D 模式需要 WebGL，关闭 WebGL 仍可查看图片和下载文件。

想转到同一条脑沟比较恢复效果，可以把[同一输入的两次导出](docs/CASES.md#脑回饱满度对照)做成带分界线的 3D 单页，也可以放进保留全部下载链接的图集。

```bash
./run_workflow.sh catalog work/before work/after --compare --out work/split.html
./run_workflow.sh catalog work/before work/after --interactive --out work/compare-3d.html
```

`--compare` 只嵌入简化的双半球网格和对照数据，生成的 HTML 可单独移动。每个物种至少提供两组使用 `--preserve-folds`、零外扩和不同恢复强度或采样间距的导出。程序核对来源名称、原始曲面统计和旋转设置，仍请确认输入为同一对曲面。菜单显示实际采用的强度，左右半球不同则依次列出。开启 WebGL 后，用分界线或“只看左侧”“只看右侧”按钮对比。

`--interactive` 图集里选择 **3D 旋转** 后，从下拉菜单切换恢复强度或采样间距。图集按物种和来源名称分组，对同一部件扣除打印倍率，保持观察方向和缩放比例。每份网格按自身外接框居中。菜单标的是设定强度，遇到几何回退时请查看报告中的实际值。自定义曲面可能共用一个来源名称，比较时请确认两次使用了同一份输入。

两种 3D 模式都以每份模型约 6.5 万个三角面为简化目标，生成时间和文件体积相应增加。不加这两个选项可以生成仅含链接和模型信息的轻量图集。图集在本地生成，不会上传数据。分享 HTML 时请注意其中可能包含模型几何。移动目录或更新模型后重新生成带链接的图集。若还没生成人脑示例，可以省略 `work/printable/demo-human`。

## 复查模型与隐私

```bash
.venv/bin/python -m unittest discover -s tests -t . -v
./run_workflow.sh verify exports/catlas_demo exports/catlas_demo_x2
./run_workflow.sh verify exports/detail/cat/joined.json
./run_workflow.sh verify exports/catlas_demo --slicer /path/to/PrusaSlicer
.venv/bin/python scripts/dicom_to_nii.py data/dicom work/converted --anonymize
```

`verify` 重读网格并与统计文件对照。可选切片检查使用独立临时配置，不连接打印机。重复使用输出目录时，以最新报告列出的文件为准，旧的可选文件不会自动删除。请结合预览和分区表检查结构是否符合预期，网格检查无法判断标签是否选对。

DICOM 转换要求新的或空的目标目录。`--anonymize` 使用中性文件名，去除清单中的序列标识与描述，清理 NIfTI 文本和扩展字段。像素内文字、脸部和独特解剖结构仍可能识别个人。将扫描、分区、工程、日志和许可证保存在本地并在分享前复核。图谱引用和版本见 [审计记录](AUDIT.md)。
