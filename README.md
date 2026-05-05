# AppCompiler — AI Application Generator

A multi-stage compiler pipeline that converts natural language into complete, validated, executable application configurations.

**Architecture:** Natural language → Intent → System Design → Schemas → Validation → Repair → Executable config

---

## Quick Start

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Set your Anthropic API key
```bash
export ANTHROPIC_API_KEY=sk-ant-...
```

### 3. Start the AppCompiler
```bash
python pipeline_api.py
# → http://localhost:5001
```

### 4. (Optional) Start the original admin portal
```bash
python app.py
# → http://localhost:8080
```

---

## Pipeline Stages

| Stage | Model | Purpose |
|-------|-------|---------|
| 1. Intent Extraction | claude-haiku-4-5 | Parse user intent into structured form |
| 2. System Design | claude-sonnet-4-6 | Architecture, entities, pages, flows |
| 3. Schema Generation | claude-sonnet-4-6 | UI + API + DB + Auth schemas |
| Validation | (local) | 10 cross-layer consistency checks |
| 4. Refinement | claude-haiku-4-5 | Targeted repair of inconsistencies |
| Runtime Sim | (local) | Generates DDL, Flask routes, HTML |

---

## Evaluation Framework

Run against 20 test prompts (10 real + 10 edge cases):

```bash
python evaluator.py                   # run all 20
python evaluator.py --category real   # real prompts only
python evaluator.py --category edge   # edge cases only
python evaluator.py --id real_01      # single prompt
python evaluator.py --report          # aggregate metrics only
```

## Runtime Simulator

Generate a working Flask app from any config:

```bash
python runtime_sim.py config.json [output_dir]
```

---

## Cost Modes

| Mode | Stage 1 & 4 | Stage 2 & 3 | Use when |
|------|------------|------------|----------|
| Fast | Haiku | Haiku | Quick iteration, lower accuracy |
| Balanced (default) | Haiku | Sonnet | Best cost/quality tradeoff |
| Quality | Sonnet | Sonnet | Maximum accuracy |

---

## Project Structure

```
pipeline/
  stage1_intent.py    Intent extraction (Haiku)
  stage2_design.py    System design (Sonnet)
  stage3_schema.py    Schema generation (Sonnet)
  stage4_refine.py    Repair layer (Haiku)
  validator.py        10 cross-layer validation checks
generator/            Frontend UI (HTML/CSS/JS)
runtime_sim.py        Executable code generator
evaluator.py          Evaluation framework
eval_dataset.py       20-prompt test dataset
metrics_store.py      SQLite metrics tracking
pipeline_api.py       Flask API server (port 5001)
app.py                Original admin portal (port 8080)
```
