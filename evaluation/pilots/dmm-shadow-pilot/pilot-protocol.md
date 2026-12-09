# DMM Shadow Mode 4-Arm Live-LLM Pilot Protocol (`v0.37 · P1-1`)

- **Maturity**: `EXPERIMENTAL` (Shadow Mode only; zero modification to production HTR routing).
- **Scale**: `12` blind tasks (`blind-inputs.jsonl`) × `4` arms × `3` independent replicates = **`144` runs**.
- **Execution Division**: Generated inputs, prompts, rubrics, and receipt validators are prepared locally; **live-LLM runs and blind human evaluation are executed by the user** (no autonomous model sweeps).

## Four Arms
1. **Arm A (`A_fixed_policy`)**: Current fixed HTR/BD policy baseline without LLM dynamic modeling.
2. **Arm B (`B_llm_native`)**: Pure LLM natural-language judgment + shared factual/audit hard gates.
3. **Arm C (`C_llm_fixed_tools`)**: LLM + existing deterministic HTR/BD fixed tools (`report_calculate`, VSC gates, PLE).
4. **Arm D (`D_llm_dmm_shadow`)**: LLM authors minimal `Model IR v0.1` + runs `dmm_shadow.py` solver & independent BD obligation audit (**C vs D** isolates dynamic model-structure authorship).

## Commands
```powershell
# 1. Generate deterministic 144-run plan outside the public repo:
python project/evaluation/tools/dmm_pilot_runner.py build-plan `
  --output-dir "d:\Vscode Documents\How-to-report\private-benchmarks\pilot-runs\dmm-pilot-144"

# 2. After user runs live-LLM trials and saves results, verify receipts & summarize:
python project/evaluation/tools/dmm_pilot_runner.py evaluate-runs `
  --runs-dir "d:\Vscode Documents\How-to-report\private-benchmarks\pilot-runs\dmm-pilot-144"
```
