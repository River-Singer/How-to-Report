"use strict";
(() => {
  const data = window.STORYBOOK_INDEX;
  window.STORYBOOK_CHUNKS = {};
  const $ = id => document.getElementById(id);
  const labels = {wireframe:"结构原型","template-design":"可用设计", "native-page":"源页面", "native-group":"原生组合", "native-atom":"原子对象", "grid-pattern":"计算栅格", icon:"独立图标", chart:"数据图表",template:"原结构档案",component:"语义组件",recipe:"组合方案",palette:"全局色卡",primitive:"底层图元",profile:"文字规范"};
  const modes = {"source-native":"原生源样式与几何","source-anchor":"保留源几何","source-parameter":"源结构固定锚点",computed:"引擎计算",registered:"已注册",planned:"待实现"};
  const categories = {deviation:"偏差",correlation:"相关性",ranking:"排名",distribution:"分布","change-over-time":"时间变化",magnitude:"量级","part-to-whole":"整体与部分",spatial:"空间",flow:"流向"};
  let kind = "", page = 0, current = null, currentMode = "", currentPaletteDefault = null, activePalette = "", detailEpoch = 0;
  const selection = new Set(), loaded = new Map(), requests = new Map();
  const lookup = new Map(data.items.map(x=>[x.id,x]));
  const presentationRoles = new Set(data.items.map(x=>x.presentation_role?.toLocaleLowerCase()).filter(Boolean));
  const displayOrder = new Map(["template-design", "recipe", "component", "chart", "wireframe", "grid-pattern", "palette", "profile", "template", "icon", "native-page", "native-group", "native-atom", "primitive"].map((kind, index)=>[kind,index]));
  const browseItems = [...data.items].sort((a,b)=>a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
  const native = r=>r.kind.startsWith("native-");
  const append = (parent, tag, text, className) => {const e=document.createElement(tag); if(text!=null)e.textContent=text;if(className)e.className=className;parent.append(e);return e;};
  const badge = (parent,text,warn=false)=>append(parent,"span",text,"badge"+(warn?" warning":""));
  const layerLabel=append($("source").parentNode,"label","资产层级");layerLabel.htmlFor="asset-layer";$("source").before(layerLabel);
  const layerSelect=append($("source").parentNode,"select");layerSelect.id="asset-layer";layerLabel.after(layerSelect);
  for(const [value,label] of [["","全部层级"],["wireframe","结构原型"],["component","组件"],["visual-reference","视觉参考"],["design-token","设计规范"]]){const option=append(layerSelect,"option",label);option.value=value;}
  layerSelect.onchange=()=>{page=0;render();};
  const scenarioLabel = append($("source").parentNode,"label","使用场景");
  scenarioLabel.htmlFor="scenario";$("source").before(scenarioLabel);
  const scenarioSelect = append($("source").parentNode,"select");scenarioSelect.id="scenario";scenarioLabel.after(scenarioSelect);
  for(const [value,label] of [["daily-report","日常汇报"],["architecture","架构说明"],["marketing","营销展示"]]){const option=append(scenarioSelect,"option",label);option.value=value;}
  const scenarioNote = append($("source").parentNode,"p","按公开场景偏好排列；复杂大拓扑在日常汇报中低优先，不是自动审美评分。","aside-note");scenarioSelect.after(scenarioNote);
  const palettePanel = append($("preview-scope").parentNode,"section",null,"palette-details");
  $("preview-scope").after(palettePanel);
  const profilePanel = append($("preview-scope").parentNode,"section",null,"profile-details");palettePanel.after(profilePanel);
  const previewPages = append($("detail-preview").parentNode,"div",null,"preview-pages");$("detail-preview").after(previewPages);
  const chartBlockActions = append($("request-note").parentNode,"div",null,"card-actions");
  $("request-note").after(chartBlockActions);
  const copyChartBlock = append(chartBlockActions,"button","复制栅格块");
  const downloadChartBlock = append(chartBlockActions,"button","下载栅格块");
  chartBlockActions.hidden = true;
  const designBlockActions = append($("request-note").parentNode,"div",null,"card-actions");
  chartBlockActions.after(designBlockActions);
  const downloadDesignBlock = append(designBlockActions,"button","下载模块请求");
  const copyDesignBlock = append(designBlockActions,"button","复制模块请求");
  designBlockActions.hidden = true;
  const roleLabels = {primary:"主色",secondary:"辅色",tertiary:"第三色",accent:"强调",body:"正文",muted:"注释",surface:"背景",surfaceMuted:"浅背景",border:"边框",success:"成功",warning:"警示",danger:"风险",positive:"正向",negative:"负向",neutral:"中性"};
  function swatch(parent,color,label){
    const item=append(parent,"span",null,"swatch");const chip=append(item,"span",null,"swatch-chip");
    if(/^#[0-9a-f]{6}$/i.test(color))chip.style.backgroundColor=color;
    chip.setAttribute("aria-hidden","true");item.title=(label?label+" ":"")+color;if(label)append(item,"span",label);return item;
  }
  function renderPaletteDetails(record){
    palettePanel.replaceChildren();palettePanel.hidden=record.kind!=="palette";if(palettePanel.hidden)return;
    append(palettePanel,"h3","预览配色："+record.label);
    const choice=append(palettePanel,"p",null,"palette-choice");choice.id="palette-choice-status";
    const use=append(palettePanel,"button","应用此配色");use.onclick=()=>{$("palette").value=record.palette_id;changePalette();};
    append(palettePanel,"h3","色彩角色与对比度");
    append(palettePanel,"p","颜色名称是本项目的语义分工。对比度用于判断文字与底色是否可读；浅色注释不能承担关键结论。","muted");
    const table=append(palettePanel,"table",null,"palette-table"),head=append(table,"thead"),hr=append(head,"tr");
    for(const label of ["角色 / 色值","白底文字","色底正文"] )append(hr,"th",label);
    const body=append(table,"tbody");for(const [role,color] of Object.entries(record.roles||{})){
      const row=append(body,"tr"),cell=append(row,"td");swatch(cell,color,roleLabels[role]||role);append(cell,"code",color);
      const ratio=record.contrast?.[role];append(row,"td",ratio?ratio.on_white+":1":"—");append(row,"td",ratio?ratio.body_text+":1":"—");
    }
    for(const [key,label] of [["categorical","分类色"],["sequential","顺序色节点"],["diverging","发散色节点"]]){
      append(palettePanel,"h3",label);const row=append(palettePanel,"div",null,"swatches");for(const color of record[key]||[])swatch(row,color,color);
    }
    append(palettePanel,"h3","配色来源");
    append(palettePanel,"p",record.provenance?.sources?.length?"参考来源颜色后由项目分配PPT语义角色，不是来源网站的官方PPT主题。":"沿用项目现有报告配色。","muted");
    for(const url of record.provenance?.sources||[]){if(typeof url!=="string"||!/^https?:\/\//i.test(url))continue;const link=append(palettePanel,"a",url);link.href=url;link.target="_blank";link.rel="noopener noreferrer";}
  }
  function describeValue(value){return typeof value==="string"?value:JSON.stringify(value);}
  const informationLabels={declared_families:"已声明字体",effective_script_mapping:"实际中西文字体映射",fallback:"字体回退边界",embedding:"字体嵌入",weight_mapping:"字重映射",field:"工程绑定字段",value:"注册规范身份",scope:"适用范围",palette_field:"配色绑定字段",run_fields:"局部文字字段",supported:"已支持",unsupported:"尚未支持",paragraph_semantics:"段落与换行规则",validation:"校验方式"};
  function information(parent,value){
    if(Array.isArray(value)){const list=append(parent,"ul");for(const item of value)append(list,"li",describeValue(item));}
    else if(value&&typeof value==="object"){const list=append(parent,"dl");for(const [key,item] of Object.entries(value)){append(list,"dt",informationLabels[key]||key);const entry=append(list,"dd");if(Array.isArray(item))information(entry,item);else entry.textContent=describeValue(item);}}
    else if(value!=null)append(parent,"p",String(value));
  }
  function renderProfileDetails(record){
    profilePanel.replaceChildren();profilePanel.hidden=record.kind!=="profile";if(profilePanel.hidden)return;
    append(profilePanel,"h3","中西文字体与全局绑定");information(profilePanel,record.font_policy);information(profilePanel,record.global_binding);
    append(profilePanel,"h3","角色字号、颜色与字重");const wrap=append(profilePanel,"div",null,"table-scroll"),table=append(wrap,"table",null,"palette-table"),head=append(table,"thead"),hr=append(head,"tr");
    for(const label of ["角色","字号","字体 / 字重","默认颜色"])append(hr,"th",label);
    const body=append(table,"tbody");const number=v=>typeof v==="number"?Number(v.toFixed(2)):v;
    for(const [role,style] of Object.entries(record.roles||{})){const row=append(body,"tr");append(row,"td",role);append(row,"td",number(style.font_size_pt)+" pt / "+number(style.font_size_px)+" px");append(row,"td",style.font_family+" / "+style.weight);const color=append(row,"td");swatch(color,style.color_hex,style.color_role);append(color,"code",style.color_hex);}
    append(profilePanel,"h3","行距、段距与对齐");const spacingWrap=append(profilePanel,"div",null,"table-scroll"),spacing=append(spacingWrap,"table",null,"palette-table"),spacingHead=append(append(spacing,"thead"),"tr");
    for(const label of ["角色","行高 / 段间距","内边距pt（左上右下）","对齐"])append(spacingHead,"th",label);
    const rows=append(spacing,"tbody");for(const [role,style] of Object.entries(record.roles||{})){const row=append(rows,"tr");append(row,"td",role);append(row,"td",number(style.line_height_multiplier)+"倍 · "+number(style.line_height_pt)+"pt / "+number(style.paragraph_gap_pt)+"pt");append(row,"td",(style.insets_pt||[]).map(number).join(" / "));append(row,"td",style.align+" / "+style.vertical_anchor);}
    append(profilePanel,"h3","富文本实际支持");information(profilePanel,record.rich_text);
    append(profilePanel,"h3","可声明字段");information(profilePanel,record.supported_fields);
  }
  function selectedRequest(value,restore=false){return window.STORYBOOK_REQUESTS.applyPalette(value,currentMode,$("palette").value,currentPaletteDefault,restore);}
  function cacheRequest(){requests.set(current.id,{text:$("request").value,base:currentPaletteDefault,palette:$("palette").value});}
  function updatePaletteStatus(){
    const selected=(data.palettes||[]).find(p=>p.palette_id===$("palette").value);$("palette-swatches").replaceChildren();
    if(selected)for(const role of ["primary","secondary","tertiary","accent"])swatch($("palette-swatches"),selected.roles[role],roleLabels[role]);
    $("palette-status").textContent=(selected?"生成请求将使用「"+selected.label+"」。":"保留各请求原有配色。")+"原生保真资产保持源颜色；当前预览不会自动重算。";
    const choice=$("palette-choice-status");if(choice)choice.textContent="当前请求采用："+(selected?.label||current?.label||"原有配色")+"。应用本色卡将同步全局选项及生成请求。";
  }
  function changePalette(){
    const previous=activePalette;activePalette=$("palette").value;updatePaletteStatus();if(!currentMode)return;
    try{const request=JSON.parse($("request").value);if(!previous&&activePalette)currentPaletteDefault=currentMode==="chart"?request.palette_id:request.brief?.palette_id;$("request").value=JSON.stringify(selectedRequest(request,!activePalette&&!!previous),null,2);cacheRequest();$("request-status").textContent=currentMode==="native"?"原生保真请求保持源颜色，不添加配色参数。":"配色ID已同步到请求。运行引擎命令后才会生成新配色的结果。";}
    catch(error){$("request-status").textContent="配色已选择，当前JSON需修正后才能同步："+error.message;}
  }
  function preview(record){
    const div=document.createElement("div");div.className="preview";
    const p=record.preview;
    if(!p || !p.image){append(div,"span",record.executable?"查看输入规格与调用方式":"已收录 · 生成能力待实现","placeholder");return div;}
    if(p.crop_emu && p.slide_emu){
      const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");svg.setAttribute("viewBox",p.crop_emu.join(" "));svg.setAttribute("role","img");svg.setAttribute("aria-label",record.label||record.id);
      const img=document.createElementNS(svg.namespaceURI,"image");img.setAttribute("href",p.image);img.setAttribute("width",p.slide_emu[0]);img.setAttribute("height",p.slide_emu[1]);img.setAttribute("preserveAspectRatio","none");svg.append(img);div.append(svg);
    }else{const img=append(div,"img");img.src=p.image;img.alt=record.label||record.id;img.loading="lazy";}
    return div;
  }
  async function detail(record){
    if(!loaded.has(record.chunk))loaded.set(record.chunk,new Promise((resolve,reject)=>{const s=document.createElement("script");s.src="data/"+record.chunk+".js";s.onload=()=>resolve(window.STORYBOOK_CHUNKS[record.chunk]);s.onerror=()=>reject(new Error("详情文件无法读取，请保留完整Storybook目录"));document.head.append(s);}));
    return (await loaded.get(record.chunk)).find(x=>x.id===record.id);
  }
  function matches(r){
    const query=$("search").value.trim().toLocaleLowerCase(),q=query.split(/\s+/).filter(Boolean);
    const text=[r.id,r.label,r.purpose,r.source_name,r.presentation_role,r.selection_guidance,...(r.categories||[]),...(r.relations||[])].join(" ").toLocaleLowerCase();
    const queryMatch=presentationRoles.has(query)?r.presentation_role?.toLocaleLowerCase()===query:q.every(t=>text.includes(t));
    return (!layerSelect.value||r.asset_layer===layerSelect.value) && (!kind||r.kind===kind) && (kind||query||r.kind!=="template") && (!$("source").value||r.source_id===$("source").value) && (!$("category").value||(r.categories||r.relations||[]).includes($("category").value)) && (!$("executable").checked||r.executable===true) && ($("hidden").checked||(!r.hidden&&!r.conditional&&r.visible_default!==false)) && queryMatch;
  }
  function updateSelection(){ $("selection-count").textContent=`已选 ${selection.size} 个原生资产`;$("download-selection").disabled=!selection.size;$("clear-selection").disabled=!selection.size; }
  function browseResults(){
    const turns = new Map();
    const results = browseItems.filter(matches).map(record=>{
      const executable = record.executable === true ? 0 : 1;
      const rank = record.selection_priority?.[scenarioSelect.value]?.rank ?? 0;
      const key = `${executable}/${rank}/${record.kind}`;
      const turn = turns.get(key) ?? 0;
      turns.set(key,turn+1);
      return {record,executable,rank,turn};
    });
    results.sort((a,b)=>a.executable-b.executable || a.rank-b.rank || a.turn-b.turn
      || (displayOrder.get(a.record.kind)??100)-(displayOrder.get(b.record.kind)??100));
    return results.map(item=>item.record);
  }
  function render(){
    const filtered=browseResults(),pages=Math.max(1,Math.ceil(filtered.length/data.page_size));page=Math.min(page,pages-1);
    $("heading").textContent=kind?(labels[kind]||kind):"所有组件";$("results").textContent=`找到 ${filtered.length.toLocaleString()} 项 · 每页 ${data.page_size} 项 · 预览与实际可变范围分别说明`;
    $("cards").replaceChildren();
    for(const r of filtered.slice(page*data.page_size,(page+1)*data.page_size)){
      const card=append($("cards"),"article",null,"card");card.append(preview(r));const body=append(card,"div",null,"card-content");
      const badges=append(body,"div",null,"badges");badge(badges,labels[r.kind]||r.kind);badge(badges,modes[r.mode]||r.mode||"查看合同",!r.executable);
      append(body,"h2",r.label||r.id);append(body,"p",r.purpose||r.id);if(native(r))append(body,"p",`${r.source_id} · 第 ${r.slide_number} 页 · 源区域预览`);
      if(r.kind==="template-design")append(body,"p",`来源 ${r.source_id} · ${r.derivation_method==="source-anchor"?"固定源锚点，内容变化须重派生":"持久布局，按内容测量"}`);
      if(r.selection_priority?.[scenarioSelect.value]?.rank===2)append(body,"p","当前场景低优先：复杂大拓扑");
      const actions=append(body,"div",null,"card-actions");const button=append(actions,"button","查看详情");button.onclick=()=>show(r);
      if(native(r)&&r.executable){const label=append(actions,"label");const c=append(label,"input");c.type="checkbox";c.checked=selection.has(r.id);label.append(" 选取");c.onchange=()=>{c.checked?selection.add(r.id):selection.delete(r.id);updateSelection();};}
    }
    if(!filtered.length)append($("cards"),"div","没有符合条件的组件。可调整类型、来源或查看待实现条目。","empty");
    $("page-info").textContent=`${page+1} / ${pages}`;$("previous").disabled=page===0;$("next").disabled=page+1===pages;updateSelection();
  }
  function quote(text){return '"'+String(text).replace(/"/g,'\\"')+'"';}
  function command(mode,useSelectionCatalog=false){
    const cli=`python ${quote(data.cli)}`;
    if(mode==="native"){const catalog=useSelectionCatalog?data.catalog:(current?.invocation&&Object.hasOwn(current.invocation,"catalog")?current.invocation.catalog:data.catalog);return `${cli} catalog-build${catalog?` --catalog ${quote(catalog)}`:""} --request request.json --pptx result.pptx`;}
    if(mode==="chart")return `${cli} chart-build --request request.json --output chart-project --pptx chart.pptx`;
    if(mode==="author")return `${cli} build --input request.json --output ppt-project --geometry-policy computed --pptx report.pptx`+(current?.invocation?.asset_root?` --assets ${quote(current.invocation.asset_root)}`:"");
    if(mode==="recipe")return `${cli} compose --input request.json --output author.json\n${cli} build --input author.json --output ppt-project --geometry-policy computed --pptx report.pptx`;
    if(mode==="wireframe")return `${cli} wireframe-compose --input request.json --output author.json --report wireframe-report.json\n${cli} production-lock --input author.json --output locked.json\n${cli} build --input locked.json --output ppt-project --geometry-policy computed --pptx report.pptx`;
    if(mode==="grid")return `${cli} grid-compose --input request.json --output author.json --report grid-report.json\n${cli} build --input author.json --output ppt-project --geometry-policy computed --pptx report.pptx`;
    if(mode==="design"){const copy=current?.invocation?.requires_template_copy;return `${cli} design-compose --input request.json --output author.json --report design-report.json --assets assets${copy?" --output-template derived-template":""}\n${cli}${copy?" --template derived-template":""} build --input author.json --output ppt-project --assets assets --geometry-policy computed --pptx report.pptx`+(current?.block_capability?.executable?`\n\n# 同页组合：下载模块请求，生成的block放入父grid-compose的groups[].blocks\n${cli} design-block --input design-block-request.json --output block.json --report block-report.json --assets assets`:"");}
    return `${cli} library ${quote(current.id)}`;
  }
  function setRequest(value,mode,note){currentMode=mode;currentPaletteDefault=mode==="chart"?value?.palette_id:value?.brief?.palette_id;$("request").value=JSON.stringify(selectedRequest(value),null,2);$("request-note").textContent=note+(mode==="native"?" 全局配色不修改原生资产。":" 全局配色仅进入生成请求，静态预览保持当前已生成的颜色。");$("command").textContent=command(mode);$("download-request").disabled=!mode;$("copy-request").disabled=!mode;}
  async function show(summary){
    const epoch=++detailEpoch;$("request-status").textContent="";
    try{const r=await detail(summary);if(epoch!==detailEpoch)return;current=r;
      $("detail-title").textContent=r.label||r.name||r.id;$("detail-kind").textContent=labels[r.kind]||r.kind;$("detail-id").textContent=r.id;
      $("detail-preview").replaceChildren(preview(r));$("preview-scope").textContent=(r.preview_scope||"无预览记录")+(r.style_scope?"。样式："+r.style_scope:"");$("detail-purpose").textContent=r.purpose||(r.use_cases||[]).join("；")||r.text_excerpt||"查看参数规格与使用边界";
      renderPaletteDetails(r);
      renderProfileDetails(r);previewPages.replaceChildren();for(const [i,p] of (r.preview_pages||[]).entries()){const button=append(previewPages,"button",p.title||"图样 "+(i+1),"quiet");button.onclick=()=>{$("detail-preview").replaceChildren(preview({...r,preview:p}));};}
      $("detail-badges").replaceChildren();badge($("detail-badges"),r.executable?"有调用入口":"待实现",!r.executable);badge($("detail-badges"),modes[r.mode]||r.mode||"注册合同");
      $("limitations").replaceChildren();let limits=r.limitations||[];if(typeof limits==="string")limits=[limits];if(r.avoid)limits=limits.concat(r.avoid);if(native(r))limits=limits.concat(["原稿样式与几何保留，不自动重排；文字仅作原槽字符数检查，字形适配未测。长文本、新增节点和日期重排须另走受支持计算设计；用户偏好不代表computed能力。"]);for(const l of limits)append($("limitations"),"li",typeof l==="string"?l:JSON.stringify(l));
      $("relations").replaceChildren();for(const id of [r.parent_id,r.kind==="template-design"?r.source_id:null,...(r.children||[])].filter(Boolean).slice(0,80)){if(lookup.has(id)){const b=append($("relations"),"button",id===r.parent_id?"查看父级":id===r.source_id?"查看保留的原结构原型":lookup.get(id).label||id,"quiet");b.onclick=()=>show(lookup.get(id));}}
      $("contract").textContent=JSON.stringify(r,null,2);
      if(native(r)&&r.executable){const texts={};for(const slot of r.capabilities?.text_slots||[])texts[slot.id]=slot.text;const request={asset_ids:[r.id],texts:{}};if(Object.keys(texts).length)request.texts[r.id]=texts;setRequest(request,"native",r.kind==="native-page"?"提取原生整页；编辑仅限声明的文本槽，日期与任务几何不自动重排。整页不能加入多资产Grid。":"编辑已声明的文本槽位后下载请求。多对象通过选取框加入受限组合，放置由engine计算。");}
      else if(r.kind==="chart"&&r.executable)setRequest(r.example,"chart","可修改数据与允许选项。整页示例使用下方chart-build；加入混合页面请复制/下载栅格块，放入grid-compose请求的pages[].groups[].blocks，再正常computed构建。块保留显式aspect_ratio，无frame/height；色卡继承外层brief.palette_id。输出为可编辑形状，不是Excel原生Chart。");
      else if(r.invocation)setRequest(r.invocation.request,r.invocation.mode,r.kind==="template-design"?"编辑来源内容后重新执行design-compose，保存正常作者工程；再按下方computed命令构建。原型身份保留，派生版本不增加独立设计数量。源锚点派生必须使用生成的template副本；实际支持范围见详情。":"可编辑示例内容、事实与受支持的约束；布局和几何由engine计算。按下方命令生成，当前图片为已生成的示例。");
      else setRequest(r.usage||r.example||r.contract||{},"",r.kind==="primitive"?"底层图元仅供引擎实现与受约束容器使用，不作为AI手填坐标的新稿入口。":"查看合同并通过支持该组件的计算布局或组合样式调用。");
      chartBlockActions.hidden = !(r.kind==="chart"&&r.executable&&r.grid_block);
      designBlockActions.hidden = !(r.kind==="template-design"&&r.block_capability?.executable);
      if(requests.has(r.id)&&currentMode){const cached=requests.get(r.id);currentPaletteDefault=cached.base;$("request").value=JSON.stringify(selectedRequest(JSON.parse(cached.text),!$("palette").value&&!!cached.palette),null,2);}
      updatePaletteStatus();
      if(!$("detail").open)$("detail").showModal();
    }catch(error){$("results").textContent=error.message;}
  }
  function download(value,name){const url=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)+"\n"],{type:"application/json;charset=utf-8"}));const a=document.createElement("a");a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);}
  downloadDesignBlock.onclick=()=>{try{download(window.STORYBOOK_REQUESTS.designBlockRequest(current,selectedRequest(JSON.parse($("request").value))),"design-block-request.json");$("request-status").textContent="模块请求已下载；运行design-block后，把输出块与其他图文块交给父栅格测量。";}catch(e){$("request-status").textContent=e.message;}};
  copyDesignBlock.onclick=async()=>{try{const value=JSON.stringify(window.STORYBOOK_REQUESTS.designBlockRequest(current,selectedRequest(JSON.parse($("request").value))),null,2);if(!navigator.clipboard)throw new Error("浏览器不支持剪贴板，请下载模块请求。");await navigator.clipboard.writeText(value);$("request-status").textContent="已复制模块请求；可修改include_heading，源内容变化后重新生成模块。";}catch(e){$("request-status").textContent=e.message;}};
  downloadChartBlock.onclick=()=>{try{download(window.STORYBOOK_REQUESTS.chartGridBlock(current,JSON.parse($("request").value)),"chart-grid-block.json");$("request-status").textContent="栅格块已下载；插入groups[].blocks后运行grid-compose。色卡设置在外层brief.palette_id。";}catch(e){$("request-status").textContent=e.message;}};
  copyChartBlock.onclick=async()=>{try{const value=JSON.stringify(window.STORYBOOK_REQUESTS.chartGridBlock(current,JSON.parse($("request").value)),null,2);if(!navigator.clipboard)throw new Error("浏览器不支持剪贴板，请使用下载栅格块。");await navigator.clipboard.writeText(value);$("request-status").textContent="已复制栅格块；插入groups[].blocks后运行grid-compose。";}catch(e){$("request-status").textContent=e.message;}};
  $("download-request").onclick=()=>{try{const value=selectedRequest(JSON.parse($("request").value));$("request").value=JSON.stringify(value,null,2);download(value,"request.json");cacheRequest();$("request-status").textContent="请求已下载。请用下方命令交给engine生成。";}catch(e){$("request-status").textContent="参数JSON无效："+e.message;}};
  $("copy-request").onclick=async()=>{try{$("request").value=JSON.stringify(selectedRequest(JSON.parse($("request").value)),null,2);if(navigator.clipboard){await navigator.clipboard.writeText($("request").value);}else{$("request").select();if(!document.execCommand("copy"))throw new Error("请手动复制已选中的文本");}$("request-status").textContent="已复制参数请求";}catch(e){$("request-status").textContent=e.message;$("request").select();}};
  $("download-selection").onclick=()=>{const value={asset_ids:[...selection]};if($("columns").value)value.columns=Number($("columns").value);download(value,"native-selection.json");$("results").textContent=command("native",true).replace("request.json","native-selection.json");};
  $("clear-selection").onclick=()=>{selection.clear();render();};$("close-detail").onclick=()=>$("detail").close();
  $("previous").onclick=()=>{page--;render();};$("next").onclick=()=>{page++;render();};
  let timer;$("search").oninput=()=>{clearTimeout(timer);timer=setTimeout(()=>{page=0;render();},120);};for(const id of ["source","category","executable","hidden","scenario"])$(id).onchange=()=>{page=0;render();};
  const navEntries=[["","全部组件"],...Object.entries(labels).filter(([k])=>data.items.some(r=>r.kind===k))];
  for(const [k,label] of navEntries){const b=append($("kinds"),"button",null,k===""?"active":"");append(b,"span",label);append(b,"span",(k?data.items.filter(r=>r.kind===k).length:data.items.length).toLocaleString(),"count");b.onclick=()=>{kind=k;page=0;for(const sibling of $("kinds").children)sibling.classList.toggle("active",sibling===b);render();};}
  const sources=[...new Set(data.items.map(r=>r.source_id).filter(Boolean))];for(const s of sources){const opt=append($("source"),"option",s);opt.value=s;}
  for(const [key,label] of Object.entries(categories)){const opt=append($("category"),"option",label);opt.value=key;}
  for(const palette of data.palettes||[]){const opt=append($("palette"),"option",palette.label);opt.value=palette.palette_id;}
  $("palette").disabled=!(data.palettes||[]).length;$("palette").onchange=changePalette;updatePaletteStatus();
  if(data.text_profile&&lookup.has(data.text_profile.id)){$("text-profile-summary").textContent=`report-14pt · 正文 ${data.text_profile.body_pt}pt · computed生成文字最低 ${data.text_profile.minimum_pt}pt`;
    $("show-text-profile").disabled=false;$("show-text-profile").onclick=()=>show(lookup.get(data.text_profile.id));}
  document.title=data.title;const designs=data.template_designs;$("inventory-note").textContent=`${data.items.length.toLocaleString()} 个目录条目 · 离线可浏览`+(designs?.derived_versions?` · ${designs.unique_derivation_sources} 个来源的 ${designs.derived_versions} 个派生版本（原型另存，不重复算独立设计）`:"");render();
})();
