# 作者来源与注册生产输入

需要把 BD 判断及限定带到采购、业务或管理层的具体页任务时，见[受众交接与实跑示例](audience-handoff.md)。同一主张的受众文本、实际模板与阅读结果均可回查。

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

## 可选沟通合同与实际页面文字

`brief.message_architecture`与`page.design_brief`是作者工程0.1内可选的沟通交接，内部版本均为字符串`0.1`。普通短答、旧稿和未采用合同的页不新增必填项。当前只覆盖`kind=layout`持久树中的原生text leaf；template、recipe和component内部生成文字不支持此绑定，明确声明到这些对象会拒绝。页任务仍只在`page.job`，正文仍只在实际text/runs，来源仍只在sources/Run；不另存Claim Store。

整稿例子（引用ID须在实际页的messages中存在）：

```json
{"version":"0.1","communication_intent":["说明当前观察","交清尚未验证的范围"],"audience_outcome":"理解当前结果能支持的判断范围","top_level_messages":[{"page_id":"p1","node_id":"answer"}],"delivery_context":"现场讲述并留作阅读","artifact_afterlife":"后续核查","content_divergence":"balanced","relationship_ids":["scope-qualifies-answer"]}
```

受众沿`brief.audience`，不得按职位补造权限。`communication_intent`是有序非空文本数组，`audience_outcome`为非空文本；`top_level_messages`必须是数组，可空、可多条、可跨页，不强造一个总论点。delivery_context/artifact_afterlife为可选非空文本；content_divergence可选preserve/balanced/reframe，未给不授权重组，也不覆盖用户锁定内容和已有locks。顶层指针仅含page_id/node_id，不能复制另一份主张文本。

页合同例子：

```json
{"version":"0.1","audience_move":"理解结果仅适用于本轮样本","messages":[{"node_id":"answer","claim_kind":"synthesis","role":"primary","semantic_ref":{"source_ref":{"id":"discovery","revision":1},"target_ref":{"id":"finding","revision":2}},"wording":"adapted","evidence_refs":[{"source_ref":{"id":"survey","revision":1},"locator":"样本范围"}],"preserve_node_ids":["scope"]}],"relationship_ids":["scope-qualifies-answer"],"next_transition":{"purpose":"说明尚待核实的外推条件"}}
```

page.design_brief须含version、非空audience_move和非空messages。message须有本页唯一text leaf的node_id，以及fact/synthesis/inference/recommendation/hypothesis/unknown之一的claim_kind；可选role=primary/supporting，可有多个primary。主次不自动生成支持关系。preserve_node_ids为本页其它实际text leaf，表达必须随主张呈现的条件、范围与例外，不能指向自身。节点仍由正常算法测排；不接受另填frame或用隐藏节点保存限定。

semantic_ref可省略；给出时仅接受source_ref和target_ref两个精确`{id,revision}`。source_ref是作者sources的ID/正整数revision，target_ref是该Run已采用依赖闭包中的语义版本，两种revision不得混淆。不要求无Run的材料先建立Run。wording仅在有semantic_ref时必需：verbatim逐字核实际输出与源inline text；adapted保留原对象、状态、条件、record与实际输出供对读，不自动批准转述。源对象只有text_ref时本版仅支持adapted，不借机读取任意路径。原semantic.kind恰为上述六类时须与claim_kind相同，开放kind如claim不推断成fact；verified、R3或已排版均不升级认识身份。

evidence_refs可省略或为空。每项须有source_ref，可带locator；Run来源必须同时给target_ref，且目标精确存在于采用闭包，包括真实uses依赖；local/未绑定来源禁止target_ref。所有合同引用的author source均须正整数revision，未绑定者仍是unverified_declaration。locator只是定位说明，不证明已阅读该段。真实文本里的`{ref}`继续引用现有facts；程序追踪其派生链和source_ref，不另填一份fact数值或fact_refs。没有依据的假设/未知可呈现；不锚定与缺来源会进入待审投影，不能以假引用清除业务缺口。

previous_dependency可选，为distinct `{page_id,node_id}`数组，仅指向较早页已绑定消息；next_transition可选，须有非空purpose，可带target指向较后页消息，也可仅留下开放问题。它们核对声明的顺序，不替听众判断承接是否成立。

relationship_ids只选择已有author.relations的ID，不保存第二份边。首版类型为supports、qualifies、contradicts、contrasts_with、precedes、contains、belongs_to、originates_from、depends_on、applies_to、same_scope_as。supports为依据→判断，qualifies为限定→受限定者，contains为整体→部分，belongs_to反向，originates_from为结果→来源，depends_on为依赖者→前提。端点为实际被覆盖文字或已有fact/source；禁止自环、未知端点及与全部消息无关的分量，页选关系须接到本页覆盖文字。不强制树或DAG，不把先后推为因果。来源中确有同方向/同类型的精确link或已采用record.relation时标matching_source_relation，其余为author_declared_relation；两者均需语义审阅。复杂argument保留原前提组/warrant/条件，不拆成多个独立充分理由。

上述内部对象拒绝未知字段、null代替省略和未知版本；design_brief不接收重复的wireframe_ref/asset_ref或quality_score字段；实际结构来源沿下文wireframe_source，局部图片的image.asset_ref沿[SVG资产合同](svg-asset-pipeline.md)。被覆盖节点的旧content_ref须严格等于semantic_ref；source_ref须为实际采用的精确author source；relation_ref须为实际选中的关联边。layout节点与element的同名注解不能冲突。未覆盖旧节点不因此改变合同。

正常computed build在实际lower/render后核唯一text对象、非空文字、不可见/装饰排除、实际SVG字符和object-map身份；verbatim差异、限定缺失或源身份变化拒绝发布。内容诊断版本0.3保留旧观察，并增加逐页message_contract和整稿message_architecture/logic_graph，记录实际文本/hash/对象、来源闭包、事实链、限定及前后衔接。page receipt的message_objects与诊断文件hash一同进入既有编译/导出身份链；新helper在compiler identity中，改代码须按注册合同重锁，不继承旧产物检查。

Logic Graph是这些真实节点/关系的派生投影，按[汇报方法](reporting-method.md)实际呈给用户；JSON存在不代表已交图。程序始终标semantic_quality=not_assessed。白字白底、遮挡、误导图义、无据概括、听众理解、目标Office成图和编辑粒度仍须实际审阅，不能由对象存在性或字符相等替代。来源快照变化、正文/合同修订沿旧失效规则处理，没有自动写回BD或生成内容审查pass。

## 明确锁定注册输入

```text
python <Skill>/scripts/report_engine.py grid-compose --input REQUEST --output AUTHOR --report GRID_REPORT
python <Skill>/scripts/report_engine.py production-lock --input AUTHOR --output LOCKED_AUTHOR
python <Skill>/scripts/report_engine.py layout-preflight --input LOCKED_AUTHOR
python <Skill>/scripts/report_engine.py build --input LOCKED_AUTHOR --output PROJECT --geometry-policy computed
```

本轮支持grid、recipe、整页template和wireframe。每页 `registration`保存kind/id/version/sha256/request；hash覆盖实际实现、设计系统JSON和模板树。当前依赖范围较保守，相关运行实现升级需重新审阅并显式锁定。实现字节签名不认证作者身份，也不保证资产质量。

grid-compose保留完整 `grid_source`（页请求、已选pattern及variant）。锁定后构建与预检都重新按注册规则生成树并比较；随意修改layout不能保留注册资格。事实变化仍在固定树与候选上重新测量；不会自动改选另一pattern。需要改注册结构时重新grid-compose及production-lock；需要自由布局时显式移除registration，仍走computed。

recipe每次从保存的recipe_source重新计算，缓存frame不参与当前计算；slots、字段、嵌套和容量继续由原recipe/组件校验器负责。template重用原模板的content/config/variant校验。更改注册request时必须显式重新锁定，不会静默刷新资格。锁定声明不能与legacy-replay一起使用。

没有registration的普通layout继续是custom computed。旧template_design_source、grid_usage等保留历史派生说明，不能充当当前注册资格。design-compose/design-block派生布局当前仍为custom；native catalog另有自己的资产合同，本接口尚未统一认证。单个component的合法性由原组件验证器检查，不提供独立component页面注册路径。

构建收据 `production_inputs`逐页记录custom/registered、实际资产身份及request摘要。PPT产物来源与目标宿主证据由Controller进一步核对，不能仅凭registered标签宣布可交付。

## Wireframe结构来源与实际映射

结构定义、任务内候选和`wireframe-compose`请求见[Storybook结构原型合同](ppt-storybook.md#结构原型与任务内候选)。页的`wireframe_source`保存采用定义及canonical JSON hash、source mode和bindings；不在design_brief里另存wireframe_ref。真实消息、限定和事实仍引用生成layout中的稳定节点，原型槽位不是另一份主张。

显式wireframe_source接受与实际layout独立校验的有界源。它的事实引用经过原document全页引用检查；source_ref必须指向真实author source，已绑定来源必须使用准确`{id,revision}`；未绑定声明仍可使用ID或ID#locator，不产生字节核验结论。content_ref采用QM的`{source_ref,target_ref}`包装，指向Run语义对象；source/target均为精确版本。build复用本次SourceSnapshot核采用闭包，不重读另一份Run，也不默默扩大采用范围。relation_ref只指向现有author relation ID；node与element上的同名注解不得矛盾。这些检查也覆盖只留在冻结bindings里的引用，不能把未知材料藏入来源说明。

注册的wireframe必须与可信lowering逐项一致；hash覆盖本版helper和定义，builtin还核当前目录，task-local随作者原件冻结。实际build把slot→node、真实测量frame/path、槽位读序、结构关系和明确省略项写入layout报告与页receipt/object-map，hash沿既有编译/导出链绑定。该读序是结构slot根节点遍历，不是目标Office辅助阅读顺序或听众理解证明。

移除registration后，合法custom layout可以继续修改并保留历史wireframe_source。若当前树与旧source不同，receipt明确`source_match=false`、`mapping_status=not_applied_to_custom_layout`，不附旧slots/读序/frame作为当前映射。若相同，标`observed_layout`但registration_mode仍为custom，不升级注册或质量状态。历史builtin不再在当前目录时也不因此阻塞合法custom页；冻结源自身的语法和引用仍须有效。
