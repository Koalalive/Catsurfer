# 皮层建模测试案例

[返回首页](../README.md) · [精细版猫脑与人脑](#精细版猫脑与人脑) · [脑回饱满度对照](#脑回饱满度对照) · [猫脑历史版本](#猫脑版本对比) · [回归测试](#回归测试) · [图谱来源与署名](#图谱来源与署名)

[人脑](#人脑) · [猕猴](#猕猴) · [猫](#猫) · [犬脑重建](#犬脑重建) · [犬脑分区](#犬脑分区) · [猪](#猪) · [兔](#兔) · [小鼠](#小鼠) · [大鼠](#大鼠)

**9 组案例覆盖 8 个物种。** 标准版 39 份、精细版 8 份，共 47 份 STL、57 个闭合实体。每个实体的最低点都在 Z=0，未检出三角面自交。我们重新打开了 11 个 Blender 工程，核对了顶点、三角面连接和绕序。两轮 PrusaSlicer 2.9.8 切片的有效轮廓层数逐件一致。尚未实物试印。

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

99.99 × 124.98 × 91.04 mm · 1,188,816 个三角面 · 2 个实体 · 568 层有效轮廓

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

81.34 × 98.32 × 60.53 mm · 1,180,632 个三角面 · 2 个实体 · 378 层有效轮廓

```bash
./run_workflow.sh demo --species macaque --target-mm 100 --blender --join
```

## 猫

使用 CATLAS 的平均 T1、组织先验和分区图。原尺寸与两倍版各有左、右、双半球、融合单件和全脑外形。图中为原尺寸双半球，两倍版的每个 STL 顶点坐标均已核对。

<table>
<tr>
<td width="50%"><a href="cases/cat-oblique.jpg"><img src="cases/cat-oblique.jpg" alt="猫皮层斜视"></a></td>
<td width="50%"><a href="cases/cat-dorsal.jpg"><img src="cases/cat-dorsal.jpg" alt="猫皮层顶视"></a></td>
</tr>
<tr>
<td width="50%"><a href="cases/cat-side.jpg"><img src="cases/cat-side.jpg" alt="猫皮层侧视"></a></td>
<td width="50%"><a href="cases/cat-macro.jpg"><img src="cases/cat-macro.jpg" alt="猫皮层特写"></a></td>
</tr>
</table>

本组 **10 份 STL**。图示 `cat_cortex_pial_both.stl`

39.97 × 49.88 × 31.82 mm · 419,640 个三角面 · 2 个实体 · 198 层有效轮廓

[原始渲染图](../README.md#直接打印猫脑) · [原尺寸双半球](../exports/catlas_demo/cat_cortex_pial_both.stl) · [两倍融合单件](../exports/catlas_demo_x2/cat_cortex_pial_joined.stl) · [Blender 工程](../exports/catlas_demo/cat_cortex_pial_both.blend) · [同尺度对照](#脑回饱满度对照)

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

72.57 × 88.11 × 59.86 mm · 1,052,760 个三角面 · 2 个实体 · 374 层有效轮廓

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

81.93 × 100.58 × 60.81 mm · 825,768 个三角面 · 2 个实体 · 380 层有效轮廓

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

## 精细版猫脑与人脑

这两组使用与标准版相同的原始曲面，沿最长方向采样 320 点。脑回外缘更接近输入轮廓，细小的凹陷也更容易看到。采样加密不会给原始影像增加解剖信息。图中血管仍为示意。

### 猫脑精细版

<table>
<tr>
<td width="50%"><a href="cases/cat-fine-oblique.jpg"><img src="cases/cat-fine-oblique.jpg" alt="猫脑精细版斜视"></a></td>
<td width="50%"><a href="cases/cat-fine-dorsal.jpg"><img src="cases/cat-fine-dorsal.jpg" alt="猫脑精细版顶视"></a></td>
</tr>
<tr>
<td width="50%"><a href="cases/cat-fine-side.jpg"><img src="cases/cat-fine-side.jpg" alt="猫脑精细版侧视"></a></td>
<td width="50%"><a href="cases/cat-fine-macro.jpg"><img src="cases/cat-fine-macro.jpg" alt="猫脑精细版特写"></a></td>
</tr>
</table>

本组 **4 份 STL**。图示 `cat_cortex_pial_both.stl`

79.53 × 100.35 × 63.89 mm · 1,211,040 个三角面 · 2 个实体 · 399 层有效轮廓

在[精细版 Blender 工程](../exports/detail/cat/cat_cortex_pial_both.blend)中可以直接编辑图示双半球。展开皮层对象，隐藏名为 `Illustrative vessels` 开头的曲线即可单独观察表面。

整件打印可直接下载 [2 倍融合单件](../exports/detail/cat/cat_cortex_pial_joined.stl)和[对应报告](../exports/detail/cat/joined.json)。融合单件为 77.03 × 100.19 × 63.44 mm，含 950,928 个三角面和 396 层有效轮廓。

```bash
./run_workflow.sh demo --species cat --scale 2 --skip-whole-brain --blender --join \
  --resolution 320 --out-dir work/printable/detail-cat
```

### 人脑精细版

<table>
<tr>
<td width="50%"><a href="cases/human-fine-oblique.jpg"><img src="cases/human-fine-oblique.jpg" alt="人脑精细版斜视"></a></td>
<td width="50%"><a href="cases/human-fine-dorsal.jpg"><img src="cases/human-fine-dorsal.jpg" alt="人脑精细版顶视"></a></td>
</tr>
<tr>
<td width="50%"><a href="cases/human-fine-side.jpg"><img src="cases/human-fine-side.jpg" alt="人脑精细版侧视"></a></td>
<td width="50%"><a href="cases/human-fine-macro.jpg"><img src="cases/human-fine-macro.jpg" alt="人脑精细版特写"></a></td>
</tr>
</table>

本组 **4 份 STL**。图示 `human_cortex_pial_both.stl`

100.10 × 125.00 × 91.41 mm · 1,977,720 个三角面 · 2 个实体 · 571 层有效轮廓

```bash
./run_workflow.sh demo --species human --target-mm 125 --blender --join \
  --resolution 320 --out-dir work/printable/detail-human
./run_workflow.sh catalog work/printable/demo-human work/printable/detail-human \
  --interactive --out work/human-detail.html
```

最后一条命令需先运行[人脑标准版](#人脑)。打开图集，选择 **3D 旋转**，切换采样间距即可从同一方向比较。小间距对应精细版。精细版的四视角渲染使用 2560 像素宽度和 96 次采样，方位角与各自的标准版相同。

| 双半球 | 平均表面距离，mm | 体积偏差 | 输入表面积保留比例 | 相邻面夹角 P95 |
|---|---:|---:|---:|---:|
| 猫 · 标准版 | 0.301 | −0.47% | 67.79% | 5.738° |
| 猫 · 精细版 | 0.209 | −0.18% | 72.12% | 5.048° |
| 人脑 · 标准版 | 0.498 | −0.27% | 83.98% | 7.320° |
| 人脑 · 精细版 | 0.300 | −0.14% | 88.48% | 6.405° |

数值已扣除打印倍率。精细版使用更多三角面，相邻面夹角也会受网格密度影响。见[分半球数据](surface_fit.csv)、[复测方式](../AUDIT.md#复测表面距离)和[逐件切片记录](print_checks.csv)。

## 脑回饱满度对照

下载[可旋转的猫脑 3D 对照页](cat-3d.html)，用支持 WebGL 的浏览器打开。页面内含标准版的 0、50%、100% 三档恢复强度和精细版。拖动分界线时，两侧使用相同视角和毫米比例。体积偏差来自完整 STL，预览使用减面网格。

**左侧为平滑后的基线，右侧为按原始曲面恢复轮廓后的成品。** 每行使用同一组输入、相同的毫米比例、正交机位、灯光和哑光材质。两版都关闭了血管和表面纹理。可以观察猫脑上缘的弧度，以及人脑中央几条脑沟两侧的隆起。下载仓库后，用浏览器打开 [compare.html](compare.html) 可拖动分界线，也可以用方向键切换显示比例。

| 恢复前 · `--fullness 0` | 恢复后 · `--fullness 1` |
|:---:|:---:|
| [![猫脑恢复前](cases/cat-before.jpg)](cases/cat-before.jpg) | [![猫脑恢复后](cases/cat-after.jpg)](cases/cat-after.jpg) |
| 猫 · CATLAS | 平均表面距离减少 27.5% |
| [![人脑恢复前](cases/human-before.jpg)](cases/human-before.jpg) | [![人脑恢复后](cases/human-after.jpg)](cases/human-after.jpg) |
| 人 · fsaverage5 | 平均表面距离减少 48.3% |
| [![猕猴脑恢复前](cases/macaque-before.jpg)](cases/macaque-before.jpg) | [![猕猴脑恢复后](cases/macaque-after.jpg)](cases/macaque-after.jpg) |
| 猕猴 · NMT 1.2 | 平均表面距离减少 50.1% |
| [![犬脑 T1 恢复前](cases/dog-t1-before.jpg)](cases/dog-t1-before.jpg) | [![犬脑 T1 恢复后](cases/dog-t1-after.jpg)](cases/dog-t1-after.jpg) |
| 犬 · Cornell v2 T1 | 平均表面距离减少 33.3% |
| [![猪脑恢复前](cases/pig-before.jpg)](cases/pig-before.jpg) | [![猪脑恢复后](cases/pig-after.jpg)](cases/pig-after.jpg) |
| 猪 · PNI50 | 平均表面距离减少 26.1% |

与[上一版](https://github.com/Koalalive/Catsurfer/tree/e41bd9e8ad89fa4bf20ba7741392fecbb9f54c01)相比，五组表面的双向距离和体积偏差都减小了。恢复局部起伏后，相邻三角面间的夹角有所增加。成品的三角面数保持不变。

| 输入 | 双半球体积偏差 | 双向平均距离，mm | 相邻面夹角 P95 |
|---|---:|---:|---:|
| 猫 | -7.62% → -0.47% | 0.415 → 0.301 | 5.05° → 5.74° |
| 人脑 | -1.96% → -0.27% | 0.963 → 0.498 | 5.66° → 7.32° |
| 猕猴 | -6.18% → -0.41% | 0.428 → 0.213 | 5.71° → 7.06° |
| 犬脑 T1 | -2.75% → -0.24% | 0.381 → 0.255 | 5.39° → 6.44° |
| 猪 | -8.59% → -0.45% | 0.789 → 0.583 | 4.80° → 5.91° |

距离和体积以输入 pial 曲面为参照，均已扣除打印缩放。距离用左右单件测量，排除摆放间距的影响。双半球对照图保留了打印文件中两侧的实际间距。部分原始曲面有自交，体积为估算值。见[分半球数据](surface_fit.csv)和[测量方法](../AUDIT.md#恢复脑回轮廓)。只有分区图的犬脑、兔和两种鼠没有配套的 pial 曲面，这些案例的打印网格保持不变。

要自行比较，可在任一曲面案例命令末尾分别加上 `--fullness 0 --out-dir work/before` 和 `--fullness 1 --out-dir work/after`。保持输入曲面和其他参数相同，再用两个目录[制作可旋转的 3D 对照](../README.md#在浏览器里挑选本地模型)或分别[复测表面距离](../AUDIT.md#复测表面距离)。

## 猫脑版本对比

以下两张历史渲染图记录了早期自交修复。当前版本的轮廓变化另见[上方对照](#脑回饱满度对照)。

| [早期版本 a426fe1](https://github.com/Koalalive/Catsurfer/tree/a426fe11aefbecf774b5f0475080007b38c3c1fb) | [修复自交后 b7661d9](https://github.com/Koalalive/Catsurfer/tree/b7661d9be0f97ec64fdee3ab5b863b3cca9ab02e) |
|:---:|:---:|
| ![旧版猫脑双半球，脑沟附近可见表面挤压](cases/cat-a426fe1.jpg) | ![修复自交后的猫脑双半球](cases/cat-b7661d9.jpg) |
| 79,640 个三角面 | 419,640 个三角面 |
| 38,057 对三角面相交 | 0 对三角面相交 |
| 相邻面法向夹角 P95 为 82.591° | 相邻面法向夹角 P95 为 5.050° |

两个原尺寸双半球 STL 都通过了水密检查。旧版的相交问题要靠三角面检测才能发现。两图采用相同的 Blender 相机方向、灯光和材质，关闭独立血管曲线，按各自范围取景。旧版按配套 `orig.mgz` 从曲面坐标转到扫描坐标方向，仅旋转和平移。检测数值来自各版原始 STL。

b7661d9 重新做了皮层重建、采样、平滑和细分。夹角受网格密度影响。平滑也改变了体积和表面积，详见[变化量和适用范围](../AUDIT.md#猫脑实测对比)。

## 渲染与复测

以下示例接续[人脑](#人脑)案例。把渲染和工程写入同一目录后，离线图集会自动列出四个视角和 STL 下载链接。

```bash
out=work/printable/demo-human
./run_workflow.sh studio "$out/human_cortex_pial_both.stl" \
  --out-dir "$out" --width 2160 --samples 80 --azimuth -137 \
  --view oblique dorsal side macro --vessels
./run_workflow.sh verify "$out"
./run_workflow.sh catalog "$out" --interactive --out work/catalog.html
```

其他标准版案例使用默认方位角 144°。猫的宽度为 2400 像素、采样数为 96。猕猴、犬脑 T1 和猪使用 1920 像素、72 次采样。分区图案例使用 1800 像素、64 次采样。

用浏览器打开 `work/catalog.html`。可将更多输出目录加到 `catalog` 命令中。安装 PrusaSlicer 后，在 `verify` 命令末尾加 `--slicer /path/to/PrusaSlicer`，即可检查逐层挤出路径，无需连接打印机。

## 回归测试

| 测试输入 | 预期行为 | 对应测试 |
|---|---|---|
| 一个局部隆起以及可能相撞的两片曲面 | 有依据的区域恢复轮廓，远端基本不动。碰撞时减小位移，必要时放弃调整 | [脑回轮廓恢复](../tests/test_fullness.py) |
| 已旋转、放大并落床的 STL | 核对三角面后逆向还原位置。倍率不匹配时停止测量 | [表面距离复测](../tests/test_fullness.py) |
| 两个闭合半球，其中一侧悬空 | 即使整件最低点为零，也拦截未接触打印床的实体 | [网格与落床](../tests/test_mesh.py) |
| 同一文件名下更换 T1 或掩膜内容 | 重建缓存键改变，不复用旧曲面 | [重建与缓存](../tests/test_workflow.py) |
| 更换犬脑图谱，或使用不同方向的猪脑输入 | 校验犬脑数据版本，猪脑默认旋转只适用于对应示例 | [物种预设](../tests/test_presets.py) |
| 同名 DICOM 序列和匿名导出 | 分开命名，清除标识字段，保持像素缩放与空间坐标 | [影像转换](../tests/test_dicom.py) |
| 猫脑原尺寸与两倍版 | 校验文件摘要、实体数，并逐坐标检查两倍关系 | [发布模型](../tests/test_examples.py) |
| 首页案例和四视图 | 检查每个入口指向对应的四张图，并用切片记录核对尺寸和层数 | [案例数据](../tests/test_examples.py) |
| 3D 分屏对照 | 拒绝混用不同来源统计或方向的模型，旋转缩放后逐像素核对分界线两侧 | [离线图集](../tests/test_catalog.py) · [浏览器复测](../tests/check_viewer.cjs) |
| 支撑层中断模型轮廓，或层序反转 | 报告切片不完整 | [切片检查](../tests/test_slicing.py) |
| 离线图集生成简化预览 | 原始 STL 内容不变，下载链接仍指向完整文件 | [图集](../tests/test_catalog.py) |
| 同一来源、不同倍率和强度的 3D 模型 | 还原原始尺寸比例，相同几何复用光照，每份报告单独核验 | [3D 对照](../tests/test_catalog.py) |

```bash
.venv/bin/python -m unittest discover -s tests -t . -v
```

### 五掩膜重建

另用 CATLAS 模板模拟一组与 T1 同网格的个体掩膜，单独测试 `subject --masks-dir`。这 4 份回归件不计入 47 份图集成品。重新导出后，双半球的两个最低点均为 0 mm，双半球切片有 198 层有效轮廓。先运行[猫脑示例](#猫)，再在 Bash 中执行以下命令。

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
