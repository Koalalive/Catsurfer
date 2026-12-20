# Catsurfer：猫咪脑皮层重建与 3D 打印工作流

从猫 T1w MRI 到**可 3D 打印的 STL 模型**的可复现工作流。当前实现基于公开猫脑模板 **CATLAS** 和物种无关皮层表面重建管线 **precon_all**，在 Docker 中调用 FreeSurfer 6.0.0 / FSL 6.0.6 / ANTs 2.4.3 / Connectome Workbench，并用 Python 导出、修复、验证 STL。

> 示例数据已经下载并跑通：`exports/catlas_demo/` 中含 4 个 STL、网格统计 JSON 和预览图。

---

## 1. 快速开始

```bash
cd /path/to/Catsurfer

# 1) 下载公开数据与代码（已执行过则跳过）
./scripts/download_data.sh

# 2) 准备 Python 环境
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# 3) 准备 Docker 镜像（需要外网/镜像源；本机已拉取并 tag 为 precon_all:local）
./scripts/pull_precon_all.sh

# 4) 指定你自己的 FreeSurfer license（不会复制到本仓库）
export FS_LICENSE_FILE=/path/to/your/license.txt

# 5) 一键重建 CATLAS 示例并导出 STL
./run_workflow.sh demo --scale 1.0
```

首次运行约 19 分钟（Apple Silicon 上用 QEMU 模拟 linux/amd64；实测 18:34，其中左右表面各约 8 分钟）。再次导出可加 `--force` 重跑，或直接调用：

```bash
.venv/bin/python scripts/export_printable.py \
  --subject-dir work/run_catlas/catlas_template_T1w \
  --brain-mask repos/precon_all/standards/cat/extraction/brain_mask.nii.gz \
  --out-dir exports/catlas_demo --scale 1.0
```

### 用自己的猫 T1w

```bash
./run_workflow.sh subject /path/to/my_cat_T1w_brain.nii.gz --scale 1.5
```

要求输入是**已去颅骨（brain-extracted）**的 T1w NIfTI。CATLAS 模板 `CatT1avg.nii` 本身是 8 只猫的 7 T 平均脑（已去颅骨），因此本示例走的是 `precon_all -n` 模式。对于带颅骨的原始扫描，请先用 [CARSS](https://doi.org/10.1016/j.neuroimage.2024.120826) 或 `antsBrainExtraction.sh` 去颅骨，或把 `repos/precon_all/standards/cat/` 中的 `cat_temp.nii.gz` 替换为带颅骨的全头模板后再运行 `-a cat`（不带 `-n`）。

---

## 2. 检索到的相关项目与文献

| 方向 | 工作 | 用途 / 结论 | 链接 |
|---|---|---|---|
| 猫脑图谱 + 组织概率图 | Stolzberg, Wong, Butler, Lomber (2017), *J Comp Neurol* 525:3190–3206 | 7 T 平均 T1、71 个皮层区、GM/WM/CSF 概率图；本工作流的模板、先验和掩膜来源 | https://doi.org/10.1002/cne.24271 ; https://github.com/CerebralSystemsLab/CATLAS |
| 猫脑去颅骨 | Gordon, Sacco, Lomber (2024), *NeuroImage* 120826 | CARSS：ANTs 配准模板脑掩膜到个体，Dice 与人工相当；适合处理带颅骨的全头数据 | https://doi.org/10.1016/j.neuroimage.2024.120826 |
| 非人灵长类/食肉类皮层表面 | Benn et al. (2025), *bioRxiv* 2025.04.16.649072 | `precon_all`：物种无关、FreeSurfer 兼容的皮层表面重建；文中明确覆盖 domestic cat | https://doi.org/10.1101/2025.04.16.649072 ; https://github.com/neurabenn/precon_all |
| 兽医 MRI 去颅骨 | Nour Eddin et al. (2023), *Sci Rep* 13:6416 | VIBE：基于图谱的犬/猫多对比度脑提取 | https://doi.org/10.1038/s41598-023-33289-7 |
| 猫白质与 DTI 图谱 | Johnson et al. (2020), *Front Neuroanat* 14:1 | 猫白质图谱、DTI 模板与群体图（可作为扩展图谱） | https://doi.org/10.3389/fnana.2020.00001 |
| 脑模型 3D 打印 | Naftulin, Kimchi, Cash (2015), *PLoS One* | FreeSurfer pial surface → STL → 桌面 3D 打印的经典流程 | https://doi.org/10.1371/journal.pone.0136198 |
| 脑模型 3D 打印（网格简化/修复） | Madan (2016), *Research Ideas and Outcomes* 2:e10266 | pial 网格抽稀到 ~10 万面、修复、打印指南 | https://doi.org/10.3897/rio.2.e10266 |
| MRI→可打印网格工具 | Rorden et al. (2025), *brain2print* | 浏览器内 T1→分割→网格；讨论了水密性与空心打印注意点 | https://pmc.ncbi.nlm.nih.gov/articles/PMC12053561/ |

**选型结论**：猫脑不能直接照搬人类 `recon-all`；现有组合中 `CATLAS` 提供猫专用模板/先验/标签，`precon_all` 提供 FreeSurfer 皮层表面重建，`CARSS` 提供全头去颅骨方案，`pial surface + STL` 的打印路线有成熟先例。

---

## 3. 工作流

```mermaid
flowchart LR
    A[CATLAS CatT1avg + TPM + CATLAS labels] --> B[prepare_catlas_standard.py]
    B --> C[precon_all cat standard: brain mask, L/R hem, sub_cort, non_cort, GM/WM/CSF priors]
    C --> D[Docker: precon_all / surfing_safari.sh -n -a cat]
    D --> E[FreeSurfer: white + pial surfaces, lh/rh]
    D --> F[brain mask]
    E --> G[export_printable.py: repair, center, scale, STL]
    F --> G
    G --> H[exports: pial lh/rh/both + whole-brain STL + stats + preview]
```

### 3.1 生成 `cat` 标准

`scripts/prepare_catlas_standard.py`：

1. 以 `TPM` 的 GM+WM+CSF > 0.5 生成脑掩膜（填洞、最大连通域，体积 25.51 cm³）。
2. 将 `CATLAS.nii` 最近邻重采样到 `CatT1avg` 网格，得到皮层（标签 10–155）、皮层下核团（1–7）、小脑（8–9）。
3. 半球掩膜按模板空间世界坐标 `x > 0` 切分（CATLAS 的 `L` 标签落在 `x > 0` 一侧）。
4. `non_cort = 小脑标签 + 尾侧/腹侧中线脑干启发式区域`（约 4.27 cm³，需按个体 QC）。
5. `sub_cort = 脑内非皮层、非 non_cort 区域`（约 9.67 cm³，用于 WM 填充和内侧壁）。
6. 输出 `standards/cat/{extraction,fill,seg_priors}`，以及 `precon_all` 顶层需要的 `cat_brain.nii.gz` / `cat_temp.nii.gz`（脚本 `seg_animal.sh` 会读取顶层路径，这是踩过的坑）。

### 3.2 Docker 运行 `precon_all`

**为什么没有直接用本机 fMRIPrep 镜像**：`nipreps/fmriprep:25.1.3` 里确实有 FreeSurfer 7.3.2，但该镜像做了瘦身，缺少 `precon_all` 依赖的 `mris_make_surfaces`、`mri_vol2label`（7.3 改用了 `mris_place_surface`），且不含 license。因此本工作流单独拉取 `neurabenn/precon_all` 镜像（FreeSurfer 6.0.0 + FSL 6.0.6 + ANTs 2.4.3 + Connectome Workbench），同时复用本机已有的 FreeSurfer license。

- 镜像：`precon_all:local`（来自 `neurabenn/precon_all:latest`，约 19.9 GB；本机通过 `docker.1ms.run` 镜像源拉取后重新 tag）。
- 容器：`--platform linux/amd64`，挂载项目目录到 `/data`，挂载用户 FreeSurfer license 到 `/opt/freesurfer-6.0.0/license.txt:ro`。
- 命令：`surfing_safari.sh -i catlas_template_T1w.nii.gz -r precon_all -a cat -n`。
- 流程：FSL FAST（带 CATLAS GM/WM/CSF 先验）→ WM/半球掩膜填充 → 左右半球白质面 tessellation → 拓扑修复 → 白质面/软脑膜面（pial）→ 球面/膨胀/曲率。

### 3.3 导出 STL

`scripts/export_printable.py`：

- pial 面来自 FreeSurfer 的 `surf/lh.pial`、`surf/rh.pial`，合并为 `lh`、`rh`、`both` 三个 STL。
- **视觉/打印优化（默认开启，Sculpt 版）**：pial 面做 3 轮“向外 0.8 mm + Taubin 平滑”循环（平滑次数 10 / 10 / 20，合计外扩 `2.4 mm` + 40 次平滑）；半球体积 11.4 → 28.1 cm³（约 +146%），更圆润饱满，脑回仍清晰。可用 `--puff-mm 0 --cortex-presmooth 0 --cortex-smooth 0` 关闭以回到原始 pial。
- 全脑表面由脑掩膜 marching cubes（0.5 mm 网格，`level=0.44`）→ 高斯平滑 `σ=1.4` voxel → Taubin 14 次生成，包含小脑和脑干，是**最推荐的“整脑”打印文件**；可用 `--whole-sigma` / `--whole-level` / `--whole-smooth` 调整。
- 统一居中到 XY 原点、底部落在 `z=0`，可按 `--scale` 等比缩放（单位 mm）。
- 导出前修复：移除重复/退化面、统一法线、补洞；导出后重新读入检查水密性、欧拉数、连通分量、体积、尺寸。
- **预览渲染**：优先使用 PyVista 离屏三光源 + SSAA 渲染（暖陶土色皮层 / 暖沙色全脑），Pillow 排版为 2400 px 宽的双行三视角图；PyVista 不可用时自动回退到 Matplotlib。

### 3.4 通用工具：DICOM → NIfTI 与任意脑掩膜 → STL

对于原始 DICOM 或已有脑掩膜（人/猫/其他物种）：

```bash
# DICOM 按序列转 NIfTI（--anonymize 清理 NIfTI header；不含 DICOM 患者标签）
.venv/bin/python scripts/dicom_to_nii.py /path/to/dicom_series work/my_subject/nii --anonymize

# 任意二值脑掩膜 → 饱满平滑、水密可打印 STL + 预览
.venv/bin/python scripts/mask_to_printable.py \
  --mask work/my_subject/brain_mask.nii.gz \
  --out-dir work/my_subject/3dprint --name my_brain \
  --sigma 2.5 --taubin 25 --puff-mm 1.2 --puff-cycles 2
```

真实病例影像请保存在 `.gitignore` 已忽略的 `work/` 或 `data/` 下，不要提交含个体信息的 DICOM/NIfTI/STL 到公共仓库。

---

## 4. 示例数据与产物

> 入口：`exports/catlas_demo/`（真实尺寸）与 `exports/catlas_demo_x2/`（2× 放大）。

### 4.1 示例数据

- 来源：CATLAS 仓库（`repos/CATLAS/`）
  - `CatT1avg.nii`：150×192×96，0.5 mm 各向同性，T1 群体平均脑
  - `TPM.nii`：4D 组织概率图（GM, WM, CSF, non-brain）
  - `CATLAS.nii` / `CATLAS.txt`：155 个标签（皮层、部分皮层下核团、小脑）
- 示例输入副本：`work/run_catlas/catlas_template_T1w.nii.gz`

### 4.2 输出文件

`exports/catlas_demo/`：

| 文件 | 内容 | 面数 | 顶点数 | 水密 | 体积 (mm³) | 尺寸 (mm) | 大小 |
|---|---|---:|---:|---|---:|---|---:|
| `cat_brain_whole.stl` | 全脑（含小脑/脑干），饱满平滑等值面 | 57,768 | 28,886 | ✅ | 25,896 | 39.1 × 54.3 × 33.0 | 2.9 MB |
| `cat_cortex_pial_lh.stl` | 左半球 pial（Sculpt 饱满/平滑版） | 39,870 | 19,937 | ✅ | 28,055 | 26.5 × 34.3 × 52.6 | 2.0 MB |
| `cat_cortex_pial_rh.stl` | 右半球 pial（Sculpt 饱满/平滑版） | 39,770 | 19,887 | ✅ | 27,991 | 25.9 × 34.4 × 54.2 | 2.0 MB |
| `cat_cortex_pial_both.stl` | 左右半球合并（同一坐标系） | 79,640 | 39,824 | ✅（2 个闭合分量） | 56,047 | 43.5 × 34.5 × 54.3 | 4.0 MB |
| `mesh_stats.json` | 导出后重新读入的完整统计 + 优化参数 + 原始 pial 体积 | — | — | — | — | — | 3.8 KB |
| `printable_preview.png` | 2400 px 宽高质量预览（陶土色皮层 + 暖沙色全脑，三视角） | — | — | — | — | — | 0.9 MB |

- 全脑网格欧拉数 2（亏格 0，单一闭合体），pial 半球欧拉数各为 2；全部 STL 水密、法线一致。
- **视觉优化量**：原始 pial 半球体积 11,397 / 11,323 mm³ → Sculpt 版 28,055 / 27,991 mm³（约 +146%，3 轮外扩+平滑，明显更饱满圆润）；脑回仍可辨认。原始 pial 仍保留在 `work/run_catlas/catlas_template_T1w/surf/`。
- 全脑：σ=1.4 高斯 + `level=0.44` + Taubin 14 次，层纹消除且轮廓略更饱满；体积 25,896 mm³（比原始掩膜等值面 25,504 mm³ 大约 +1.5%）。
- 另已生成 2× 放大版 `exports/catlas_demo_x2/`（适配常见 FDM 打印床：全脑 78.2 × 108.5 × 66.0 mm；左右半球分开打印时各约 53 × 69 × 108 mm）。
- 皮层厚度（FreeSurfer 原始 `?h.thickness`，非 STL 测量）：左 1.28 ± 0.64 mm（median 1.33），右 1.27 ± 0.61 mm（median 1.32）。
- 全流程日志：`work/logs/precon_all_catlas.log`；precon_all 细日志在 `work/run_catlas/catlas_template_T1w/logs/`。
- QC 图：`work/qc/cat_standard_masks.png`（掩膜叠加）、`work/previews/*.png`（模板/图谱切片）。

> 说明：Sculpt 版为追求饱满圆润，`cat_cortex_pial_both.stl` 在纵裂处左右半球重叠较明显（各自仍是闭合流形），适合可视化或分别打印；直接打印整脑请优先用 `cat_brain_whole.stl`，或分别打印 `lh` / `rh`（不要直接打印合并版）。

---

## 5. 3D 打印建议

- **单位**：STL 以毫米为单位；CATLAS 全脑真实尺寸约 39.1 mm 宽 × 54.3 mm 长 × 33.0 mm 高，直接打印偏小。FDM 建议 `--scale 1.5`～`2.0` 重新导出（2× 已生成：全脑约 78.2 × 108.5 × 66.0 mm）。
- **推荐文件**：整脑用 `cat_brain_whole.stl`；想展示脑回/脑沟或分半球打印，用 `cat_cortex_pial_lh.stl` + `cat_cortex_pial_rh.stl`。
- **摆放**：已在 `z=0` 平放；整脑 STL 底面是腹侧，可直接加支撑打印；pial 半球建议按最平稳的侧面摆放。
- **打印参数起点**：0.4 mm 喷嘴、0.16–0.2 mm 层高、3–4 圈壁、15–20% 填充；PLA 即可。模型本身是实体网格，若要空心/减轻重量，请在切片软件中调节填充率或做布尔掏空并加排料孔。
- **切片前检查**：在 PrusaSlicer / Bambu Studio / Cura 中查看是否有悬浮小岛；`mesh_stats.json` 已确认文件为水密，但切片器修复功能仍建议开启。

---

## 6. 目录结构

```
Catsurfer/
├── README.md
├── requirements.txt
├── run_workflow.sh
├── scripts/
│   ├── download_data.sh
│   ├── pull_precon_all.sh
│   ├── prepare_catlas_standard.py
│   └── export_printable.py
├── repos/
│   ├── CATLAS/                 # 示例数据（CatT1avg, TPM, CATLAS, SlicerFiles）
│   └── precon_all/             # 表面重建管线 + standards/cat/（由脚本生成）
├── data/                       # 原始输入副本（可选）
├── work/
│   ├── run_catlas/             # precon_all 工作目录与 FreeSurfer subject 输出
│   ├── logs/                   # 运行日志
│   ├── previews/               # 模板/图谱 QC 切片
│   └── qc/                     # 掩膜 QC
├── exports/catlas_demo/        # 1× 真实尺寸：STL、mesh_stats.json、printable_preview.png
└── exports/catlas_demo_x2/     # 2× 放大版（FDM 友好，78 × 108 × 66 mm）
```

---

## 7. 已知限制与下一步

1. **示例是群体平均脑，不是单个全头扫描**：CATLAS `CatT1avg` 已去颅骨，因此本工作流示例只验证了 `-n` 模式；真实全头数据请先用 CARSS / ANTs 去颅骨，或用带颅骨的猫全头模板替换 `standards/cat/extraction/cat_temp.nii.gz`。
2. **`non_cort` 脑干区域是几何启发式**：由 CATLAS 小脑标签 + 尾腹侧中线区域近似；用于定量形态学之前应逐个体可视化并用 ITK-SNAP/MRIcron 修订。
3. **STL 的 pial 面是 Sculpt 视觉/打印版**：3 轮外扩合计 2.4 mm + 40 次 Taubin 平滑是为了更饱满圆润，**不可用于皮层厚度/体积等定量测量**；定量请使用 FreeSurfer 原始 `?h.pial` / `?h.thickness`（仍在 `work/run_catlas/.../surf/`）。如需原始形状的 STL，可用 `--puff-mm 0 --cortex-presmooth 0 --cortex-smooth 0 --whole-sigma 0.8 --whole-level 0.5 --whole-smooth 6` 重新导出；中等饱满版可用 `--puff-mm 0.9 --puff-cycles 1 --cortex-presmooth 4 --cortex-smooth 14`。
4. **需要 FreeSurfer license**：镜像不内置 license，脚本从 `FS_LICENSE_FILE` 挂载本地 license；请勿把 license 文件提交到公共仓库。
5. **Apple Silicon 性能**：`precon_all` 镜像为 amd64，QEMU 下全流程约 19 分钟（左右半球表面各约 8 分钟）；Linux x86_64 原生会快很多。
6. **`precon_all` 脚本路径兼容性**：`seg_animal.sh` 读取 `standards/cat/cat_brain` 顶层文件，而 README 只提到 `extraction/`；`prepare_catlas_standard.py` 已同时写出两处。
7. **仅做打印/展示时**：`cat_brain_whole.stl` 由脑掩膜等值面得到，适合打印，不适合当作 FreeSurfer 皮层形态指标使用。

---

## 8. 引用

- Stolzberg D, Wong C, Butler BE, Lomber SG. Catlas: An magnetic resonance imaging-based three-dimensional cortical atlas and tissue probability maps for the domestic cat (*Felis catus*). *J Comp Neurol.* 2017;525(15):3190–3206. doi:10.1002/cne.24271
- Gordon SG, Sacco A, Lomber SG. Automated registration-based skull stripping procedure for feline neuroimaging. *NeuroImage.* 2024;120826. doi:10.1016/j.neuroimage.2024.120826
- Benn RA, et al. Precon_all: A species-agnostic automated pipeline for non-human cortical surface reconstruction. *bioRxiv.* 2025. doi:10.1101/2025.04.16.649072
- Nour Eddin J, Dorez H, Curcio V, et al. Automatic brain extraction and brain tissues segmentation on multi-contrast animal MRI. *Sci Rep.* 2023;13:6416. doi:10.1038/s41598-023-33289-7
- Johnson PJ, Pascalau R, Luh WM, Raj A, Cerda-Gonzalez S. Stereotaxic diffusion tensor imaging white matter atlas for the in vivo domestic feline brain. *Front Neuroanat.* 2020;14:1. doi:10.3389/fnana.2020.00001
- Naftulin JS, Kimchi EY, Cash SS. Streamlined, inexpensive 3D printing of the brain and skull. *PLoS One.* 2015;10(8):e0136198. doi:10.1371/journal.pone.0136198
- Madan CR. Improved understanding of brain morphology through 3D printing: A brief guide. *Research Ideas and Outcomes.* 2016;2:e10266. doi:10.3897/rio.2.e10266
- Rorden C, McCormick M, Hanayik T, Masoud M, Plis SM. brain2print: AI powered web tool for creating 3D printable brain models. 2025. PMC12053561.
