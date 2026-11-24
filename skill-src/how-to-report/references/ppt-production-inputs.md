# 作者来源与注册生产输入

这些接口核对实际采用的版本、字节和排版资产。它们不选择业务结论，不证明论证正确，也不自动接纳Run产物。

## 来源进入作者工程

作者 `sources` 中无 `binding` 的旧声明保持可用，构建清单明确标为 `unverified_declaration`。显式绑定必须带正整数 `revision`；事实的 `source_ref` 使用该作者Source的精确 `{id,revision}`，它与Run内所采用的节点ID分别维护。

独立本地材料无需BD或Run：

```json
{"id":"survey","revision":1,"binding":{"kind":"local","ref":"inputs/survey.txt","sha256":"实际文件字节的64位小写SHA256"}}
```

Run来源采用以下声明：

```json
{"id":"discovery","revision":1,"binding":{"kind":"run","ref":"discovery/run.json","run_id":"actual-run-id","refs":[{"id":"finding","revision":2}],"selection":"current","sha256":"source-identity实际输出的sha256"}}
```

```text
python <Skill>/scripts/report_engine.py source-identity --run RUN --ref finding@2 --selection current
```

`local.sha256`摘要实际材料字节。`run.sha256`摘要所采用的exact refs及uses依赖闭包：Run身份、对象声明、真实source/text_ref字节、相关检查及详情、所需选择和decision_context；不摘要无关Artifact的追加。输出另含 `run_record_sha256`，两者不是同一种hash。

`current`要求Run启用了明确选版且整个采用闭包当前，stale/invalidated和未完成Task不能当当前依据。`frozen`明确采用历史快照，不评估当前选版，不把历史节点升级成有效认识。没有version_state的合法Run可用frozen。远程地址仅为locator，采用闭包中尚未获取的材料会拒绝字节证明。冻结BD导出目录存在handoff-manifest时，额外核manifest身份和每个清单文件的实际hash；自述self_contained不替代文件核验。

路径相对作者JSON所在目录，绝对路径也可明确指定；不接受URL、父级跳转、UNC/ADS或链接/reparse。Python字典调用需为相对绑定提供 `source_root`，图片的 `asset_root/--assets` 不能代替它。移动作者文件时应保持相对材料结构或明确修订定位，不能只移动JSON后假装来源仍可达。

编译保存 `inputs/sources/manifest.json` 和真实材料快照，engine receipt的 `source_bindings`绑定清单字节；布局报告也带该清单身份。Run持久载荷只复制采用闭包中对象的实际ref/text_ref、相关Check及反证/处置详情、decision_context依赖材料，并保留run.json、semantic元数据；采用Task时另保留tasks元数据。未采用的历史PPTX、技术证据ZIP及普通进度notes/events不再次装进新稿；若它们确实成为采用对象的实际依赖，则仍按精确引用保留。

该投影是“采用闭包证据与元数据”，**不是完整Run恢复包**：元数据中未采用的历史定位仍可能存在，不能把这些二进制快照直接当可独立运行的原Run。清单明确标注 `run_restore_supported=false`、实际观察和省略文件数量，同时分别记录采用闭包和本次Run字节hash；原有闭包hash语义不变。Validator仍读取、保留内存观察并在编译末尾复核全部所读文件，省略持久复制不豁免变化检查。导出指纹包含实际保存的输入，替换快照使旧check/export失效；原作者或所读材料变化时不发布新项目。

## 明确锁定注册输入

```text
python <Skill>/scripts/report_engine.py grid-compose --input REQUEST --output AUTHOR --report GRID_REPORT
python <Skill>/scripts/report_engine.py production-lock --input AUTHOR --output LOCKED_AUTHOR
python <Skill>/scripts/report_engine.py layout-preflight --input LOCKED_AUTHOR
python <Skill>/scripts/report_engine.py build --input LOCKED_AUTHOR --output PROJECT --geometry-policy computed
```

本轮支持grid、recipe、整页template三类。每页 `registration`保存kind/id/version/sha256/request；hash覆盖实际实现、设计系统JSON和模板树。当前依赖范围较保守，相关运行实现升级需重新审阅并显式锁定。实现字节签名不认证作者身份，也不保证资产质量。

grid-compose保留完整 `grid_source`（页请求、已选pattern及variant）。锁定后构建与预检都重新按注册规则生成树并比较；随意修改layout不能保留注册资格。事实变化仍在固定树与候选上重新测量；不会自动改选另一pattern。需要改注册结构时重新grid-compose及production-lock；需要自由布局时显式移除registration，仍走computed。

recipe每次从保存的recipe_source重新计算，缓存frame不参与当前计算；slots、字段、嵌套和容量继续由原recipe/组件校验器负责。template重用原模板的content/config/variant校验。更改注册request时必须显式重新锁定，不会静默刷新资格。锁定声明不能与legacy-replay一起使用。

没有registration的普通layout继续是custom computed。旧template_design_source、grid_usage等保留历史派生说明，不能充当当前注册资格。design-compose/design-block派生布局当前仍为custom；native catalog另有自己的资产合同，本接口尚未统一认证。单个component的合法性由原组件验证器检查，不提供独立component页面注册路径。

构建收据 `production_inputs`逐页记录custom/registered、实际资产身份及request摘要。PPT产物来源与目标宿主证据由Controller进一步核对，不能仅凭registered标签宣布可交付。
