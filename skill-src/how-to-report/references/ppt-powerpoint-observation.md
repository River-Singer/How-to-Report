# PowerPoint宿主观察与隔离文字编辑

包内 `scripts/presentation_powerpoint.py` 显式调用Windows本机PowerPoint。输出在Skill之外的新目录；不覆盖源PPTX，不执行模型。需要PowerPoint COM和可解码PNG的Pillow。

```text
python scripts/presentation_powerpoint.py probe-host
python scripts/presentation_powerpoint.py render --input deck.pptx --document author.json --output host-render
python scripts/presentation_powerpoint.py edit-text --input deck.pptx --document author.json --output host-edit --page 1 --native-id 12 --before "原文字" --after "编辑验证"
```

`probe-host`只读注册表/可执行文件存在性，不启动Office，运行能力保持unknown。采集要求当前没有运行中的PowerPoint；程序拒绝接入或关闭用户实例。它在独立副本上工作，确认新实例身份后打开无窗口演示文稿，结束关闭自己的文稿/实例；若期间有其他文稿进入该实例，保留它并报告清理未完成，不发布成功证据。采集期间不要在同一实例人工打开其他文稿。

`render`观察所有实际公开页，记录PowerPoint版本/build/platform、字体环境unknown、页PNG实际解码尺寸与SHA、对象属性及采集脚本身份。请求页与实际页必须完整一致。Repair dialog检测未实现，raw observation明确unknown；已禁止宏和提示弹窗。图片存在不证明文字/视觉质量，`visual_quality=not_assessed`，应继续实际查看并独立记录视觉审阅。

`edit-text`只验证指定slide-local原生对象的一次文字替换。先核before，另存、关闭、从磁盘重开，核after并对修改页成图。页号由真实presentation关系映射到part，不假设slide1.xml是第一页。原生ID或part发生变化时不猜测映射；此能力不包含任意图表编辑、布局自动重排或全文样式保持。

成功输出 `evidence.json` 沿 `htr-host-evidence/0.1` 记录原PPTX身份和作者身份；Controller仍要独立核来源链、对象与证据。作者身份由调用方明确提供，采集器不据此认证原稿来源。`edited-copy.pptx`只是一份隔离探针，不能直接作为作者当前成品，不继承旧final-binding。保存后的新文件若要交付，需要按自己的来源和当前性重新接纳。

`observation.json`保留宿主实际观察，失败另写`failure.json`且不发布evidence。输出目录已经存在时拒绝；失败目录留存用于诊断，重试使用新目录。该同步COM薄适配不提供后台调度、自动重试或通用Office进程管理。
