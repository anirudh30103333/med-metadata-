# Metadata

Medical metadata extraction pipeline using Llama-3.2-3B-Instruct with 8-bit LoRA fine-tuning.

## Requirements

- NVIDIA GPU with >= 8 GB VRAM (tested on RTX 4060 Laptop 8GB; RTX 3060 12GB works well)
- Python 3.10+
- CUDA-compatible PyTorch

## Setup

```bash
pip install torch transformers peft bitsandbytes trl datasets accelerate huggingface_hub pandas
```

Set your Hugging Face token (needed to download Llama-3.2-3B-Instruct — accept the license on the model page first):

```bash
# Linux / macOS
export HF_TOKEN=hf_your_token_here

# Windows (PowerShell)
$env:HF_TOKEN="hf_your_token_here"
```

Get a token at https://huggingface.co/settings/tokens and request access at https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct.

## Fine-tune

```bash
python finetune_llama_8bit_lora.py
```

LoRA adapter weights are written to `./llama3-medical-lora/`.

## Inference

```bash
python inference_pipeline.py
```

## Files

- `finetune_llama_8bit_lora.py` — LoRA training script
- `inference_pipeline.py` — run the fine-tuned model on new text
- `clean_dataset.csv.xls` — training dataset
- `llama3-medical-lora/` — trained LoRA adapters (pre-included so you can skip training)
- `medical_ontology.py` — ontology used for extraction
- `openmdr_server.py` / `openmdr_client.py` — OpenMDR terminology server + client
- `dom_generator.py`, `generate_btech_report.py`, `to_docx.py` — report generation utilities
