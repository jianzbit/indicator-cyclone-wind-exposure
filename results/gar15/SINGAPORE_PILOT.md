# Singapore GAR15 × Overture 试点结果

运行日期：2026-11-16；状态：**私人研究试点已计算，待科学审核**。结果只存放于 `jianzbit/indicator-cyclone-wind-exposure`，未修改 BIT shared。

在冻结的 2016 年研究边界内，**232,804 栋 Overture 建筑**均获得五个重现期的有效原始风速，建筑点位 NoData / unknown 均为 **0**。边界内裁切建筑轮廓面积为 **104.832 km²**，面积覆盖率四舍五入为 **100.00%**。

风速是 **10 m 高度的 3 秒阵风，单位 km/h**。每栋建筑按其自身轮廓内代表点定位到原始网格，另算建筑轮廓与网格的正面积交叠。未读取国家级灾害分类，也未用 WSF 国家统计给建筑赋值。

| 重现期（年） | 建筑点位阵风范围（km/h） | 建筑计数加权均值（km/h） | 有效建筑 | ≥80 km/h 建筑 |
| --- | ---: | ---: | ---: | ---: |
| 50 | 1.87–2.60 | 2.46 | 232,804 | 0 |
| 100 | 6.02–7.61 | 7.31 | 232,804 | 0 |
| 250 | 16.90–19.44 | 18.94 | 232,804 | 0 |
| 500 | 28.36–31.77 | 31.07 | 232,804 | 0 |
| 1000 | 43.47–47.52 | 46.63 | 232,804 | 0 |

**结果含义：** 在 GAR15 模型、所选边界及这五个重现期下，逐栋取值均低于 80 km/h 筛选阈值。80 km/h 来自 GFDRR 气旋方法的强度筛选依据；这里使用每个重现期的二元分档，不套用 WSF 的 Very Low 等级。阈值以下不等于没有气旋风险，也不能据此推断建筑损坏概率。

## 原始网格与逐栋可追溯性

GAR15 原始 Surfer 网格间距为 0.2713213349°，在这里约 30 km。232,804 栋建筑的代表点分布在 **5 个原始网格**中。详细建筑几何没有提高风场分辨率；同格建筑共享同一模型风速。1000 年重现期如下：

| 原始行列号 | 代表点建筑数 | 原始阵风（km/h） |
| --- | ---: | ---: |
| r215c1045 | 8,037 | 46.57111 |
| r215c1046 | 168,579 | 47.09002 |
| r215c1047 | 20,962 | 47.51618 |
| r216c1045 | 5,704 | 43.46551 |
| r216c1046 | 29,522 | 43.96423 |

逐栋 Parquet 保留 Overture ID、代表点经纬度、裁切轮廓面积，以及每个重现期的 km/h 和 m/s 阵风、有效/缺失状态、筛选分档和原始行列号。跨格建筑在面积交叠表中可重复出现；代表点建筑计数每栋只计一次。

## NoData 与核验

- 原始 GRD 与带坐标元数据的 GeoTIFF 的全部像元值、掩膜和网格变换一致，无重采样。五个原始文件本身均无被 GDAL 掩膜标记为 NoData 的像元；各文件的 180,160 个未掩膜数值零保持原样。新加坡选定建筑点位的值均为正值。
- 缺失规则保持有效：源 NoData、非有限数、负值和栅格外位置均为 unknown，逐栋风速写为 null；人工网格测试涵盖缺失与有效零的区别。
- 232,804 × 5 项保存的逐栋风速、掩膜、分档和原始行列号均通过独立原始 GRD 核验；ID 和经纬度也与冻结 Overture 几何对应。
- 改用几何中心使每个重现期的 17 栋建筑切换风速值，80 km/h 分档变化为 0。经纬度单独平移 ±0.001°使 875–1,230 栋切换风速值，各重现期分档变化仍为 0；这些是敏感性情景，不是置信区间。
- 返回水平随重现期递增，931,216 对有效相邻重现期检查无逆序。原始高风速控制像元也超过筛选阈值，控制仅用于工程核验。
- 投影多边形分片面积相加与未分片面积相差约 0.00190 m²，远低于核验容差；机器结果保留未舍入的投影面积，因此原始百分比可能略高于 100%。

这些核验支持数据映射和计算一致性；未进行独立气象参考验证，也未估计建筑结构脆弱性、损坏概率、经济损失、风暴潮或降雨影响。研究边界代表 2016 年，后续填海和数据完整性限制其当前全国解释。

![原始气旋网格与 Overture 建筑点位](singapore_gar15_exposure.png)

## 输出与复现

- [逐栋结果](singapore_building_exposure.parquet)（Parquet，约 10.5 MB）、[每个原始格点的首末 ID 示例](building_review_sample.csv)（便于人工查看，非统计验证样本）
- [简明结果](summary.json)、[完整统计](singapore_results.json)、[原始格点汇总](native_cell_accounting.csv)
- [运行内核核验](validation.json)、[独立保存结果核验](independent_audit.json)、[运行来源](run_provenance.json)、[产物校验清单](artifact_manifest.json)

实际执行内核提交：`c7b0bddbc867bee30241eac5287d0ef0e8b75bdf`。逐栋文件 SHA-256：`e190d7114068b0082c512eef05f05d93302b866c8a3a9c5a905b72e5ac3a9cd4`。

```bash
.venv/bin/python scripts/acquire_gar15.py
.venv/bin/python scripts/run_gar15_singapore.py
.venv/bin/python scripts/audit_gar15_singapore.py
.venv/bin/python scripts/plot_gar15_singapore.py
.venv/bin/python -m pytest -q
```

原始输入保存在忽略的 `data/` 目录，按配置中的 URL 和 SHA-256 冻结；没有把原始风场压缩包或 Overture 输入全量推入 Git。HDX/UNDRR 的非商业科研使用与署名条款、Overture 和边界的 ODbL 署名均保留。

来源：[HDX GAR15](https://data.humdata.org/dataset/cyclone-wind-100-years-return-period)、[UNDRR 原始坐标声明](https://risk.preventionweb.net/)、[GFDRR 气旋阈值](https://gfdrr.github.io/thinkhazardmethods/#tropical-cyclone-hazard-levels)、[冻结配置](../../config/singapore_gar15.json)、[方法](../../review/GAR15_METHOD_VERIFICATION.md)。
