# 演员适配的验证集

每次调参前建立私有清单。按原始片段分组，演员、随机种子、截取、转码及处理版本共享 origin。original 指未剪裁的原始来源，同源版本始终指向同一份文件。用摘要检查重复来源，但摘要不能发现重新编码后的同源关系，仍需整理人核对来源。已反复查看的片段归 regression。用 tuning 选参数，用 holdout 做独立验收。评审后标记 seen；若据此调整参数，更新清单版本并更换留出组。

## 清单模板

```json
{"samples":[
  {"id":"pose-01","origin":"fixture-01","kind":"synthetic","split":"regression",
   "seen":true,"repeated":true,"covers":["unilateral"],
   "original":{"path":"poses.json","sha256":"填写原始清单摘要"},
   "motion":{"path":"pose.json","sha256":"填写姿势摘要"},"audio":null}
]}
```

实际表演填 performance，运动指向核验后的 NPZ。音频为同样的 path 和 sha256 对象，静默输入填 null。所有路径相对清单。covers 只写有证据的项目。open、surprise、smile、frown、unilateral、saccade、speech、closure 分别表示自然睁眼、惊讶、笑、皱眉、单侧动作、扫视、持续说话、闭唇。按组列出缺项。合成姿势仅验证方向和极值，不能补真实时序与观感缺口。

```powershell
python -m unittest discover -s tests -p test_validation.py
python -m aidirector validation audit --manifest .local/validation.json
python -m aidirector validation freeze --manifest .local/validation.json --protocol .local/protocol.json --lock .local/v1.lock
python -m aidirector validation verify --manifest .local/validation.json --protocol .local/protocol.json --lock .local/v1.lock
```

测试用临时合成文件模拟完整分组与篡改。audit 缺项返回 incomplete 和非零。freeze 只为输入完整的对照写入新锁，verify 重算素材、清单和方案摘要。这里的锁用于验证方案，不能代替 perform 的冻结实验计划。

## 单因素比较

复制[合成方案](protocol.example.json)到本地，替换示例值。写明演员与资产摘要、处理版本与顺序、参数、预期改善和回退条件。#27 先比较眉毛整体升降与眉形映射，核对非目标曲线不变。此后每次只关闭一项增益、眯眼混合或视线跟随，各留一份独立方案。先看调参组，用回归组检查退化。改善不足或触发回退条件时保留基准。查看留出结果前确定唯一待验方案。

按区域记录单位、阈值与标定依据。瞳孔报告记分辨率、遮罩版本、采样、有效帧分母和多阈值敏感性，单列主动闭眼、刘海遮挡及未测原因。换机位、调整阈值均另存版本。快速动作峰值只用于定位。合成几何与真实动态分表。

按[匿名评审](review.md)先由人正常速度独立记录，允许无明显差异。封存后再慢放、逐帧核对和揭盲。分别记录原始运动对导演指令的响应、映射及修正版本、观众对成片的解读。实际清单、私有映射、素材和评分均留本机。
