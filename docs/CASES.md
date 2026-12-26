# 皮层建模测试案例

[返回首页](../README.md) · [猫脑版本对比](#猫脑版本对比) · [回归测试](#回归测试) · [图谱来源与署名](#图谱来源与署名)

[人脑](#人脑) · [猕猴](#猕猴) · [猫](#猫) · [犬脑重建](#犬脑重建) · [犬脑分区](#犬脑分区) · [猪](#猪) · [兔](#兔) · [小鼠](#小鼠) · [大鼠](#大鼠)

**9 组案例覆盖 8 个物种。** 我们重新打开了 9 个 Blender 工程，核对了顶点、三角面连接和绕序。39 份 STL 共含 47 个闭合实体，每个实体的最低点都在 Z=0，未检出三角面自交。两轮 PrusaSlicer 2.9.8 切片的有效轮廓层数逐件一致。尚未实物试印。

每组上排为**斜视和顶视**，下排为**侧视和特写**。点击图片可放大。各图单独取景，血管为艺术示意，不写入 STL。图下注明对应 STL 的外接框 X × Y × Z、三角面数、实体数和有效轮廓层数。只含支撑的层不计。完整数据见[逐件检查表](print_checks.csv)和[切片参数](../AUDIT.md#数据路径与验证边界)。

复现时先[安装依赖](../README.md#安装与第一个模型)并准备 Blender。猫、猕猴、猪和犬脑 T1 案例还需[配置 Docker、模板及 FreeSurfer 许可证](../README.md#从-t1-重建)。在仓库根目录运行对应命令生成打印网格，再按[渲染与复测](#渲染与复测)生成四个视角。`--target-mm` 设置整组所有模型中的最长边。不同重建运行可能有细小差异。

## 人脑

从 Nilearn 自带的 fsaverage5 左右 GIFTI 曲面开始，保留窄脑沟，再生成融合单件。安装好依赖及 Blender 后，可以离线跑这个例子。

<table>
<tr>
<td width="50%"><a href="cases/human-oblique.jpg"><img src="cases/human-oblique.jpg" alt="人脑皮层斜视"></a></td>
<td width="50%"><a href="cases/human-dorsal.jpg"><img src="cases/human-dorsal.jpg" alt="人脑皮层顶视"></a></td>
</tr>
<tr>
<td width="50%"><a href="cases/human-side.jpg"><img src="cases/human-side.jpg" alt="人脑皮层侧视"></a></td>
<td width="50%"><a href="cases/human-macro.jpg"><img src="cases/human-macro.jpg" alt="人脑皮层特写"></a></td>
</tr>
</table>

本组 **4 份 STL**。图示 `human_cortex_pial_both.stl`

99.27 × 125.00 × 89.39 mm · 1,188,816 个三角面 · 2 个实体 · 557 层有效轮廓

```bash
./run_workflow.sh demo --species human --target-mm 125 --blender --join
```

## 猕猴

用 precon_all 的 NMT 1.2 去颅骨 T1 重建左右皮层。融合时重新估计两侧内侧壁的接触区域，避免多个接触点之间留下贯通孔。100 mm 的目标尺寸由全脑外形决定。

<table>
<tr>
<td width="50%"><a href="cases/macaque-oblique.jpg"><img src="cases/macaque-oblique.jpg" alt="猕猴皮层斜视"></a></td>
<td width="50%"><a href="cases/macaque-dorsal.jpg"><img src="cases/macaque-dorsal.jpg" alt="猕猴皮层顶视"></a></td>
</tr>
<tr>
<td width="50%"><a href="cases/macaque-side.jpg"><img src="cases/macaque-side.jpg" alt="猕猴皮层侧视"></a></td>
<td width="50%"><a href="cases/macaque-macro.jpg"><img src="cases/macaque-macro.jpg" alt="猕猴皮层特写"></a></td>
</tr>
</table>

本组 **5 份 STL**。图示 `macaque_cortex_pial_both.stl`

79.77 × 97.90 × 60.43 mm · 1,180,632 个三角面 · 2 个实体 · 377 层有效轮廓

```bash
./run_workflow.sh demo --species macaque --target-mm 100 --blender --join
```

## 猫

使用 CATLAS 的平均 T1、组织先验和分区图。原尺寸与两倍版各有左、右、双半球、融合单件和全脑外形。图中为原尺寸双半球，两倍版的每个 STL 顶点坐标均已核对。

<table>
<tr>
<td width="50%"><a href="../exports/catlas_demo/cat_cortex_pial_both_oblique.png"><img src="../exports/catlas_demo/cat_cortex_pial_both_oblique.png" alt="猫皮层斜视"></a></td>
<td width="50%"><a href="../exports/catlas_demo/cat_cortex_pial_both_dorsal.png"><img src="../exports/catlas_demo/cat_cortex_pial_both_dorsal.png" alt="猫皮层顶视"></a></td>
</tr>
<tr>
<td width="50%"><a href="../exports/catlas_demo/cat_cortex_pial_both_side.png"><img src="../exports/catlas_demo/cat_cortex_pial_both_side.png" alt="猫皮层侧视"></a></td>
<td width="50%"><a href="../exports/catlas_demo/cat_cortex_pial_both_macro.png"><img src="../exports/catlas_demo/cat_cortex_pial_both_macro.png" alt="猫皮层特写"></a></td>
</tr>
</table>

本组 **10 份 STL**。图示 `cat_cortex_pial_both.stl`

39.17 × 48.94 × 31.36 mm · 419,640 个三角面 · 2 个实体 · 195 层有效轮廓

[原尺寸双半球](../exports/catlas_demo/cat_cortex_pial_both.stl) · [两倍融合单件](../exports/catlas_demo_x2/cat_cortex_pial_joined.stl) · [Blender 工程](../exports/catlas_demo/cat_cortex_pial_both.blend) · [新旧版对照](#猫脑版本对比)

```bash
./run_workflow.sh demo --species cat --blender
./run_workflow.sh demo --species cat --blender --scale 2 --out-dir work/printable/demo-cat-x2
```

## 犬脑重建

用 Cornell 犬脑图谱 v2 的 T1、组织图和分区生成五张同网格掩膜，再通过 precon_all 重建皮层。全脑外形决定了整组 110 mm 的最长边。脑干边界含几何估计。

<table>
<tr>
<td width="50%"><a href="cases/dog-t1-oblique.jpg"><img src="cases/dog-t1-oblique.jpg" alt="犬脑重建皮层斜视"></a></td>
<td width="50%"><a href="cases/dog-t1-dorsal.jpg"><img src="cases/dog-t1-dorsal.jpg" alt="犬脑重建皮层顶视"></a></td>
</tr>
<tr>
<td width="50%"><a href="cases/dog-t1-side.jpg"><img src="cases/dog-t1-side.jpg" alt="犬脑重建皮层侧视"></a></td>
<td width="50%"><a href="cases/dog-t1-macro.jpg"><img src="cases/dog-t1-macro.jpg" alt="犬脑重建皮层特写"></a></td>
</tr>
</table>

本组 **5 份 STL**。图示 `dog_cortex_pial_both.stl`

72.58 × 87.57 × 60.03 mm · 1,052,760 个三角面 · 2 个实体 · 375 层有效轮廓

```bash
./run_workflow.sh demo --species dog --from-t1 --download --target-mm 110 --blender --join
```

## 犬脑分区

从同一犬脑图谱的两张皮层分区图直接生成网格。左右图的裁剪原点不同，先按物理坐标对齐，再提取表面。这组不含全脑，110 mm 由融合皮层决定。与[犬脑重建](#犬脑重建)比较时，请留意两组的缩放差异。

<table>
<tr>
<td width="50%"><a href="cases/dog-oblique.jpg"><img src="cases/dog-oblique.jpg" alt="犬脑分区皮层斜视"></a></td>
<td width="50%"><a href="cases/dog-dorsal.jpg"><img src="cases/dog-dorsal.jpg" alt="犬脑分区皮层顶视"></a></td>
</tr>
<tr>
<td width="50%"><a href="cases/dog-side.jpg"><img src="cases/dog-side.jpg" alt="犬脑分区皮层侧视"></a></td>
<td width="50%"><a href="cases/dog-macro.jpg"><img src="cases/dog-macro.jpg" alt="犬脑分区皮层特写"></a></td>
</tr>
</table>

本组 **4 份 STL**。图示 `dog_cortex_mask_both.stl`

88.85 × 108.77 × 67.54 mm · 420,504 个三角面 · 2 个实体 · 422 层有效轮廓

```bash
./run_workflow.sh demo --species dog --download --target-mm 110 --blender --join
```

## 猪

用 precon_all 的 PNI50 去颅骨 T1 重建。模板的长轴沿扫描坐标 Z 轴，示例在落床前绕 X 轴旋转 −90°。整组最长边由全脑外形决定。

<table>
<tr>
<td width="50%"><a href="cases/pig-oblique.jpg"><img src="cases/pig-oblique.jpg" alt="猪皮层斜视"></a></td>
<td width="50%"><a href="cases/pig-dorsal.jpg"><img src="cases/pig-dorsal.jpg" alt="猪皮层顶视"></a></td>
</tr>
<tr>
<td width="50%"><a href="cases/pig-side.jpg"><img src="cases/pig-side.jpg" alt="猪皮层侧视"></a></td>
<td width="50%"><a href="cases/pig-macro.jpg"><img src="cases/pig-macro.jpg" alt="猪皮层特写"></a></td>
</tr>
</table>

本组 **5 份 STL**。图示 `pig_cortex_pial_both.stl`

80.96 × 99.23 × 59.15 mm · 825,768 个三角面 · 2 个实体 · 369 层有效轮廓

```bash
./run_workflow.sh demo --species pig --target-mm 110 --blender --join
```

## 兔

使用 [RBT 1.0 数据集](https://doi.org/10.57760/sciencedb.35665)的 LRAtlas 标签图。将下方文件放入 `data/rabbit/` 后执行。按这份图谱的标签表，在 1–20 中取偶数为左侧、奇数为右侧。

<table>
<tr>
<td width="50%"><a href="cases/rabbit-oblique.jpg"><img src="cases/rabbit-oblique.jpg" alt="兔皮层斜视"></a></td>
<td width="50%"><a href="cases/rabbit-dorsal.jpg"><img src="cases/rabbit-dorsal.jpg" alt="兔皮层顶视"></a></td>
</tr>
<tr>
<td width="50%"><a href="cases/rabbit-side.jpg"><img src="cases/rabbit-side.jpg" alt="兔皮层侧视"></a></td>
<td width="50%"><a href="cases/rabbit-macro.jpg"><img src="cases/rabbit-macro.jpg" alt="兔皮层特写"></a></td>
</tr>
</table>

本组 **4 份 STL**。图示 `rabbit_cortex_mask_both.stl`

96.32 × 100.00 × 65.70 mm · 509,448 个三角面 · 2 个实体 · 410 层有效轮廓

```bash
./run_workflow.sh demo --species rabbit --target-mm 100 --blender --join \
  --atlas data/rabbit/tpl-RBTV1_res-015_desc-LRAtlas_dseg.nii.gz
```

## 小鼠

从 MouseIn 的 CCFv3 seg-v1 标签图中选择 19 个大脑皮层标签，排除小脑皮层。模型按最长边 90 mm 放大，用于观察分区图能分辨的轮廓。

<table>
<tr>
<td width="50%"><a href="cases/mouse-oblique.jpg"><img src="cases/mouse-oblique.jpg" alt="小鼠皮层斜视"></a></td>
<td width="50%"><a href="cases/mouse-dorsal.jpg"><img src="cases/mouse-dorsal.jpg" alt="小鼠皮层顶视"></a></td>
</tr>
<tr>
<td width="50%"><a href="cases/mouse-side.jpg"><img src="cases/mouse-side.jpg" alt="小鼠皮层侧视"></a></td>
<td width="50%"><a href="cases/mouse-macro.jpg"><img src="cases/mouse-macro.jpg" alt="小鼠皮层特写"></a></td>
</tr>
</table>

本组 **1 份 STL**。图示 `mouse_cortex.stl`

78.42 × 90.00 × 48.48 mm · 384,240 个三角面 · 1 个实体 · 303 层有效轮廓

```bash
./run_workflow.sh demo --species mouse --download --target-mm 90 --blender
```

## 大鼠

使用 WHS 的 Osen2019 详细分区，提取 11 个大脑皮层标签，排除名称中也含有 cortex 的其他结构。该例和小鼠分别使用[独立的标签表](../scripts/atlases.py)。

<table>
<tr>
<td width="50%"><a href="cases/rat-oblique.jpg"><img src="cases/rat-oblique.jpg" alt="大鼠皮层斜视"></a></td>
<td width="50%"><a href="cases/rat-dorsal.jpg"><img src="cases/rat-dorsal.jpg" alt="大鼠皮层顶视"></a></td>
</tr>
<tr>
<td width="50%"><a href="cases/rat-side.jpg"><img src="cases/rat-side.jpg" alt="大鼠皮层侧视"></a></td>
<td width="50%"><a href="cases/rat-macro.jpg"><img src="cases/rat-macro.jpg" alt="大鼠皮层特写"></a></td>
</tr>
</table>

本组 **1 份 STL**。图示 `rat_cortex.stl`

100.00 × 95.32 × 67.17 mm · 398,496 个三角面 · 1 个实体 · 420 层有效轮廓

```bash
./run_workflow.sh demo --species rat --download --target-mm 100 --blender
```

## 猫脑版本对比

| [旧版 a426fe1](https://github.com/Koalalive/Catsurfer/tree/a426fe11aefbecf774b5f0475080007b38c3c1fb) | [新版 b7661d9](https://github.com/Koalalive/Catsurfer/tree/b7661d9be0f97ec64fdee3ab5b863b3cca9ab02e) |
|:---:|:---:|
| ![旧版猫脑双半球，脑沟附近可见表面挤压](cases/cat-a426fe1.jpg) | ![新版猫脑双半球，脑沟边缘过渡更平滑](cases/cat-b7661d9.jpg) |
| 79,640 个三角面 | 419,640 个三角面 |
| 38,057 对三角面相交 | 0 对三角面相交 |
| 相邻面法向夹角 P95 为 82.591° | 相邻面法向夹角 P95 为 5.050° |

两个原尺寸双半球 STL 都通过了水密检查。旧版的相交问题要靠三角面检测才能发现。两图采用相同的 Blender 相机方向、灯光和材质，关闭独立血管曲线，按各自范围取景。旧版按配套 `orig.mgz` 从曲面坐标转到扫描坐标方向，仅旋转和平移。检测数值来自各版原始 STL。

新版重新做了皮层重建、采样、平滑和细分。夹角受网格密度影响。平滑也改变了体积和表面积，详见[变化量和适用范围](../AUDIT.md#猫脑实测对比)。

## 渲染与复测

以下示例接续[人脑](#人脑)案例。把渲染和工程写入同一目录后，离线图集会自动列出四个视角和 STL 下载链接。

```bash
out=work/printable/demo-human
./run_workflow.sh studio "$out/human_cortex_pial_both.stl" \
  --out-dir "$out" --view oblique dorsal side macro --vessels
./run_workflow.sh verify "$out"
./run_workflow.sh catalog "$out" --interactive --out work/catalog.html
```

用浏览器打开 `work/catalog.html`。可将更多输出目录加到 `catalog` 命令中。安装 PrusaSlicer 后，在 `verify` 命令末尾加 `--slicer /path/to/PrusaSlicer`，即可检查逐层挤出路径，无需连接打印机。

## 回归测试

| 测试输入 | 预期行为 | 对应测试 |
|---|---|---|
| 两个闭合半球，其中一侧悬空 | 即使整件最低点为零，也拦截未接触打印床的实体 | [网格与落床](../tests/test_mesh.py) |
| 同一文件名下更换 T1 或掩膜内容 | 重建缓存键改变，不复用旧曲面 | [重建与缓存](../tests/test_workflow.py) |
| 更换犬脑图谱，或使用不同方向的猪脑输入 | 校验犬脑数据版本，猪脑默认旋转只适用于对应示例 | [物种预设](../tests/test_presets.py) |
| 同名 DICOM 序列和匿名导出 | 分开命名，清除标识字段，保持像素缩放与空间坐标 | [影像转换](../tests/test_dicom.py) |
| 猫脑原尺寸与两倍版 | 校验文件摘要、实体数，并逐坐标检查两倍关系 | [发布模型](../tests/test_examples.py) |
| 首页案例和四视图 | 检查每个入口指向对应的四张图，并用切片记录核对尺寸和层数 | [案例数据](../tests/test_examples.py) |
| 支撑层中断模型轮廓，或层序反转 | 报告切片不完整 | [切片检查](../tests/test_slicing.py) |
| 离线图集生成简化预览 | 原始 STL 内容不变，下载链接仍指向完整文件 | [图集](../tests/test_catalog.py) |

```bash
.venv/bin/python -m unittest discover -s tests -t . -v
```

### 五掩膜重建

另用 CATLAS 模板模拟一组与 T1 同网格的个体掩膜，单独测试 `subject --masks-dir`。这 4 份回归件不计入 39 份图集成品。重新导出后，双半球的两个最低点均为 0 mm，双半球切片有 195 层有效轮廓。先运行[猫脑示例](#猫)，再在 Bash 中执行以下命令。

```bash
mkdir -p work/case-masks
cp work/standards/cat/extraction/brain_mask.nii.gz work/case-masks/
cp work/standards/cat/fill/{left_hem,right_hem,non_cort,sub_cort}.nii.gz work/case-masks/
./run_workflow.sh subject work/standards/catlas_template_T1w.nii.gz \
  --species cat --masks-dir work/case-masks --preserve-folds --blender \
  --out-dir work/case-masked-cat
./run_workflow.sh verify work/case-masked-cat
```

## 图谱来源与署名

案例图片由 Catsurfer 从公开模板、曲面或分区重建并用 Blender 渲染。处理包括区域选择、重采样、平滑、细分、打印布局和材质着色。图像展示建模结果，不用于解剖测量。原始影像、非猫脑网格与个体数据均未收录在案例目录中。

| 案例 | 输入与引用 |
|---|---|
| 人脑 | Fischl 等，FreeSurfer fsaverage5，由 [Nilearn](https://nilearn.github.io/0.14.0/modules/description/fsaverage5.html) 提供。仅展示加工后网格的渲染结果。[FreeSurfer 条款](https://surfer.nmr.mgh.harvard.edu/fswiki/FreeSurferSoftwareLicense) |
| 猕猴 | Seidlitz 等，[NMT](https://doi.org/10.1016/j.neuroimage.2017.04.063)，使用 [precon_all](https://github.com/neurabenn/precon_all/tree/d8ca2099c09325ee23f4f6e8d37250f9da6248f5) 随附的 1.2 版 |
| 猫 | Stolzberg 等，[CATLAS](https://github.com/CerebralSystemsLab/CATLAS/tree/c1e43a42986f439cb3af309caaa276a24f906f47) 和[原始论文](https://doi.org/10.1002/cne.24271) |
| 犬脑两组 | Johnson PJ 与 Barry EF，2019，[Cortical Atlas of the Canine Brain v2](https://doi.org/10.7298/4t8z-aw34.2)，原始数据 [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| 猪 | R. Austin Benn 等，[precon_all 提供的 PNI50](https://github.com/neurabenn/precon_all/tree/d8ca2099c09325ee23f4f6e8d37250f9da6248f5/standards/pig) |
| 兔 | Zhanbo Zhang、Tianhao Zhou、Pengcheng Li、Junjie Zhuo，2026，[RBT 1.0 数据集](https://www.scidb.cn/en/detail?dataSetId=3339eb8bbb284338ac2f3d9ee3198339) 与[配套论文](https://doi.org/10.24272/j.issn.2095-8137.2026.045) |
| 小鼠 | E. Kim、E. MacNicol、D. Cash，[TemplateFlow MouseIn](https://github.com/templateflow/tpl-MouseIn/blob/master/template_description.json)，使用 CCFv3 seg-v1 |
| 大鼠 | E. A. Papp、T. B. Leergaard、E. Calabrese、G. A. Johnson、J. G. Bjaalie，[TemplateFlow WHS](https://github.com/templateflow/tpl-WHS/blob/master/template_description.json)，使用 [Osen2019](https://doi.org/10.1016/j.neuroimage.2019.05.016) |

本页及首页的兔、小鼠、大鼠渲染图（`cases/rabbit-*.jpg`、`cases/mouse-*.jpg`、`cases/rat-*.jpg`）按 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) 分享。使用这些图片请保留上述对应来源与 Catsurfer 署名、标明修改、限非商业使用，并以相同许可分享改编作品。其他数据的条款见各自来源。
