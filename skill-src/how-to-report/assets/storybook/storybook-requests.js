"use strict";
// Request binding only; all geometry and colour application execute in the engine.
((root) => {
  function applyPalette(request, mode, paletteId, originalPaletteId = null, restoreOriginal = false) {
    const value = JSON.parse(JSON.stringify(request));
    if (mode === "native" || !["chart", "author", "recipe", "grid", "design", "wireframe"].includes(mode)) return value;
    if (!paletteId && !restoreOriginal) return value;
    const selected = paletteId || originalPaletteId;
    if (mode === "chart") {
      if (selected) value.palette_id = selected;
      else delete value.palette_id;
    } else {
      if (selected) value.brief = {...(value.brief || {}), palette_id: selected};
      else if (value.brief) delete value.brief.palette_id;
    }
    return value;
  }
  function chartGridBlock(detail, request = detail.example) {
    if (!detail.grid_block || request.asset !== detail.id) throw new Error("图表ID须与当前资产一致；切换资产请先打开对应详情。");
    const block = JSON.parse(JSON.stringify(detail.grid_block));
    block.element.data = JSON.parse(JSON.stringify(request.data));
    block.element.options = JSON.parse(JSON.stringify(request.options || {}));
    return block;
  }
  function designBlockRequest(detail, request = detail.example) {
    if (!detail.block_capability?.executable || !detail.block_request) throw new Error("该设计尚未开放模块入口，请查看实际能力说明。");
    if (request.pages?.length !== 1 || request.pages[0].design !== detail.id) throw new Error("模块下载需当前设计的单页参数；多个模块分别调用后交给父栅格组合。");
    const block = JSON.parse(JSON.stringify(detail.block_request));
    block.content = JSON.parse(JSON.stringify(request.pages[0].content));
    block.config = JSON.parse(JSON.stringify(request.pages[0].config || {}));
    block.brief = JSON.parse(JSON.stringify(request.brief || {}));
    block.facts = JSON.parse(JSON.stringify(request.facts || {}));
    return block;
  }
  const api = {applyPalette, chartGridBlock, designBlockRequest};
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.STORYBOOK_REQUESTS = api;
})(typeof window !== "undefined" ? window : globalThis);
