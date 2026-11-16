# 全球 GAR15 × Overture AWS 启动方案

**状态：执行包已准备，尚未启动付费计算；等待用户确认预算金额。** Singapore 结果保持原样。代码和小型报告只写入 jianzbit 私人仓库，全球逐栋大文件放入个人 AWS 账号的专用私有 S3，不写 BIT shared。

## 范围与计算口径

- Overture `2026-10-21.0`、`theme=buildings/type=building`：512 个原始对象，合计 **2,533,842,612 个源建筑要素**、276,943,764,116 字节（约257.924 GiB）。`building_part` 不参与。
- 已逐一 HEAD 核验512个公开对象的大小、ETag及修改时间；AWS实际读取时记录完整原始文件 SHA-256，并把冻结输入保存在本项目私有 S3。
- GAR15五个原始 Surfer 栅格、原始 WGS84 声明、km/h/3秒阵风/10m、80km/h逐重现期筛选沿用已核验版本；无风场重采样、无国家分类转赋值。
- 每栋计算原始格点风速、状态、原始行列号、完整建筑轮廓面积及各重现期的有效/未知/阈值暴露面积。全球使用完整源轮廓，不套用Singapore的2016年国界裁切。
- GAR15原网格外的位置保持unknown，包括北界约59.9046°N之外；有效数值零保留并单独计数。无效、空、越界坐标或跨日期变更线的几何保留该源行，风速写null并标记unknown。跨超过64个原始单元的轮廓保留点位结果，面积标为未解析。
- 检查每分片ID唯一性；跨分片全局GERS唯一性按上游数据合同，尚未独立认证。完整性要求每个对象的实际行数匹配冻结清单，全球总行数完全匹配；异常不会被静默丢弃。
- 原始格点计数和1°覆盖率网格是汇总表；1°只汇总有效/未知数量，不提高或改变风速分辨率。无法定位的坏几何在全球unknown计数中单列。

## 已做的验证

23项测试通过，覆盖有效零、NoData、栅格外、坏几何、日期变更线、跨格部分暴露与部分缺失、重复ID、输出限制和未批准预算时禁止付费API。

新内核的232,804栋Singapore风速、状态、分档、代表点坐标及原始行列号与已保存试点完全一致；国界裁切后的面积统计也一致。高风速原始控制像元在五个重现期均超过80km/h，65°N控制位置均保持outside_raster。详见[验证记录](GLOBAL_LOCAL_VERIFICATION.json)。

保留的284,995行本地bbox提取用于完整流式读写基准，耗时约3秒、逐栋Parquet约28MB，线性外推约232GiB。此为单一区域和本机性能的情景估算，全球形态、云端硬件与输出分布可不同；不是全球已完成或全球性能承诺。

## 具体 AWS 资源

使用当前默认个人账号（尾号6556），区域 `us-west-2`，与Overture源桶同区域。Forge托管计算当前未启用；本方案使用独立配置的个人AWS账号，不修改Forge托管政策。

| 项目 | 准备配置 |
| --- | --- |
| EC2 | 1台 `c7i.4xlarge`，16vCPU/32GiB，8个进程 |
| 系统 | 已核验Canonical Ubuntu24.04镜像，Python3.12固定依赖 |
| 本地盘 | 64GiB加密gp3，实例终止时自动删除 |
| 时间护栏 | 启动即设12小时OS关机定时器；正常/失败退出均终止本任务实例 |
| 输出护栏 | 总输出400GiB；单分片Parquet2GiB，超过则保留部分结果并停止推进 |
| 凭据 | EC2专用角色；只读公开Overture输入、读写本项目私有桶；不复制本机凭据 |
| 网络 | 专用无入站端口安全组；出站80/443；无SSH密钥，IMDSv2必需 |
| 存储 | `jianzbit-cyclone-884776996556-usw2`，阻止公开访问、SSE-S3加密 |
| 恢复 | 每分片最后写完成标记及SHA；已完成对象校验后复用，不把部分上传当成完成 |
| 全局完成 | 全512片和2,533,842,612行通过后才写`global_complete.json` |

```mermaid
flowchart LR
 A[公开Overture512分片] --> B[个人私有S3冻结输入]
 B --> C[单台EC2分片流式处理]
 G[GAR15原始栅格5个RP] --> C
 C --> D[私有逐栋Parquet与分片校验]
 D --> E[全球统计与覆盖率汇总]
 E --> F[完整性核验后的完成标记]
```

## 费用与启动授权

当前AWS Price List API查询价（2026-11-16，USD）：EC2 **0.714/小时**；S3 Standard首档 **0.023/GB-month**；gp3 **0.08/GB-month**；公网IPv4 **0.005/小时**。

- 预计运行时间情景：2–6小时，12小时计算预留 **US$8.568**。
- 保留全部原始输入和最大400GiB输出，一个月存储保守预留约 **US$16.25**。
- 64GiB磁盘12小时约US$0.085、公网IPv4约US$0.06，另留少量请求等费用余量。
- 请求确认 **本项目首轮US$30预算**（计算及首月存储；税费、用户额外下载及其他账号任务另计）。持续保留输入和结果的S3存储最多约 **US$17/月**，实际取决于输出大小与保留时间。
- 运行时长和输出限制是软件护栏，不是整个AWS账号的账单硬封顶。若提前触及护栏会报告partial并保留进度；不会自动增加实例或额度。

本机默认命令仅生成预览文件，不创建云资源。实际启动要求显式预算参数、账号核验、已提交且字节一致的代码快照，再创建本项目所需资源。

```bash
.venv/bin/python scripts/verify_global_local.py
.venv/bin/python -m pytest -q
.venv/bin/python scripts/launch_global_aws.py
# 仅在用户明确确认预算后执行：
.venv/bin/python scripts/launch_global_aws.py --apply --accepted-budget-usd 30
.venv/bin/python scripts/check_global_aws.py
```

启动回执、执行包及实时状态缓存在忽略的`data/global/`目录。启动后全球逐栋结果与冻结输入保留在个人私有S3；只把小型摘要、地图和来源记录带回私人GitHub。当前没有全球计算结果，不将Singapore的0超阈值结论推广到全球。

参考：[冻结全球对象清单](../config/global_overture_manifest.json)、[启动参数](GLOBAL_AWS_PLAN.json)、[Overture发布说明](https://docs.overturemaps.org/blog/2026/10/21/release-notes/)、[AWS同区域S3传输说明](https://aws.amazon.com/s3/faqs/)、[EC2定价](https://aws.amazon.com/ec2/pricing/on-demand/)、[S3定价](https://aws.amazon.com/s3/pricing/)、[VPC IPv4定价](https://aws.amazon.com/vpc/pricing/)。
