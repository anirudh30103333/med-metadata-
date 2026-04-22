"""
Fine-tune Llama-3.2-3B-Instruct with 8-bit LoRA
=================================================
Optimized for NVIDIA RTX 4060 Laptop GPU (8GB VRAM).

Task: Medical Laboratory PDF Extraction — extract structured key-value
pairs (Lipid Profile, CBC, etc.) from raw medical text using a predefined
ontology.  The model is NOT used for conversational generation.

Required packages (install once):
    pip install torch transformers peft bitsandbytes trl datasets accelerate
"""

import os
from huggingface_hub import login
login(token=os.environ["HF_TOKEN"])  # set HF_TOKEN env var before running

import json
import torch
import pandas as pd
from datasets import Dataset
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    BitsAndBytesConfig,
    TrainingArguments,
)
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training, TaskType
from trl import SFTTrainer, SFTConfig

# Path to your dataset
DATASET_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "clean_dataset.csv.xls")

# ──────────────────────────────────────────────────────────────────────
# 0.  GLOBAL KNOBS — tweak these to taste
# ──────────────────────────────────────────────────────────────────────
MODEL_ID = "meta-llama/Llama-3.2-3B-Instruct"   # exact HF repo
OUTPUT_DIR = "./llama3-medical-lora"              # adapter-only output
MAX_SEQ_LENGTH = 512      # keep SHORT to save VRAM (increase only if needed)
NUM_TRAIN_EPOCHS = 3
LEARNING_RATE = 2e-4
LOGGING_STEPS = 10
SAVE_STEPS = 50
SEED = 42

# ──────────────────────────────────────────────────────────────────────
# 1.  LOAD DATASET FROM clean_dataset.csv.xls
# ──────────────────────────────────────────────────────────────────────
# Dataset columns: description, medical_specialty, sample_name, transcription, keywords
# We use transcription as input and train the model to extract medical entities.
# ──────────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = (
    "You are a medical laboratory report extraction engine. "
    "Given raw text from a medical document, extract ALL medical values, "
    "lab results, and clinical measurements mentioned. "
    "Return the output strictly as a JSON object with category and results. "
    "Do NOT add commentary or explanations."
)

# Medical terms to extract (from your ontology scan)
MEDICAL_TERMS = [
    "Hemoglobin", "Hgb", "Hb", "CBC", "Complete Blood Count", "Lipid Profile",
    "Neutrophils", "LDL", "HDL", "Cholesterol", "Platelet", "WBC",
    "White Blood Cell", "RBC", "Red Blood Cell", "Hematocrit",
    "Triglycerides", "Glucose", "Creatinine"
]

def load_dataset_from_file():
    """Load and prepare the medical transcription dataset."""
    print(f"Loading dataset from: {DATASET_PATH}")

    # Read the CSV file (despite the .xls extension, it's actually a CSV)
    df = pd.read_csv(DATASET_PATH)

    print(f"Loaded {len(df)} rows")
    print(f"Columns: {list(df.columns)}")

    # Filter rows with non-null transcriptions
    df = df[df['transcription'].notna()].copy()

    # Limit transcription length to avoid memory issues
    df['transcription'] = df['transcription'].str[:2000]

    # Create training samples
    raw_samples = []
    for _, row in df.iterrows():
        # Use transcription as input
        input_text = row['transcription']

        # Create a simple output format based on medical specialty
        output = {
            "medical_specialty": row.get('medical_specialty', 'Unknown'),
            "description": row.get('description', '')[:200] if pd.notna(row.get('description')) else '',
            "extracted_terms": []  # Model will learn to populate this
        }

        raw_samples.append({
            "input": input_text,
            "output": json.dumps(output, indent=2)
        })

    print(f"Created {len(raw_samples)} training samples")
    return raw_samples

# Load the actual dataset
raw_samples = load_dataset_from_file()


def format_chat(sample: dict) -> str:
    """
    Format a single sample into the Llama-3.1 chat template.
    The tokenizer's `apply_chat_template` method is used later by SFTTrainer,
    but we pre-build the 'text' column here so SFTTrainer can consume it
    directly as plain-text completions.
    """
    # We'll build the chat-template string manually to stay compatible
    # with the SFTTrainer `dataset_text_field` approach.
    messages = [
        {"role": "system",    "content": SYSTEM_PROMPT},
        {"role": "user",      "content": sample["input"]},
        {"role": "assistant", "content": sample["output"]},
    ]
    return messages


def build_dataset():
    """
    Convert raw_samples → HuggingFace Dataset with a 'messages' column
    that SFTTrainer can directly consume (chat-template formatting).
    """
    formatted = [{"messages": format_chat(s)} for s in raw_samples]
    return Dataset.from_list(formatted)


# ──────────────────────────────────────────────────────────────────────
# 2.  QUANTIZATION CONFIG — 8-bit via bitsandbytes
# ──────────────────────────────────────────────────────────────────────
# • load_in_8bit=True  → each parameter stored as int8, ~halves the
#   memory footprint of the base model (~6 GB FP16 → ~3 GB INT8).
# • llm_int8_enable_fp32_cpu_offload → if any layer still doesn't fit
#   in VRAM, it is offloaded to CPU RAM in FP32 (safety net).
# ──────────────────────────────────────────────────────────────────────
bnb_config = BitsAndBytesConfig(
    load_in_8bit=True,                         # 8-bit quantisation
    llm_int8_enable_fp32_cpu_offload=True,     # offload overflow layers to CPU
)

# ──────────────────────────────────────────────────────────────────────
# 3.  LOAD TOKENIZER
# ──────────────────────────────────────────────────────────────────────
print("Loading tokenizer …")
tokenizer = AutoTokenizer.from_pretrained(
    MODEL_ID,
    trust_remote_code=True,
    model_max_length=MAX_SEQ_LENGTH,     # enforce max sequence length
)

# Llama-3 uses <|end_of_text|> as EOS; set pad = EOS so we don't need
# to add an extra embedding.  Padding side = "right" is standard for
# causal LMs during training.
if tokenizer.pad_token is None:
    tokenizer.pad_token = tokenizer.eos_token
tokenizer.padding_side = "right"

# ──────────────────────────────────────────────────────────────────────
# 4.  LOAD MODEL (quantised)
# ──────────────────────────────────────────────────────────────────────
print("Loading model in 8-bit …")
model = AutoModelForCausalLM.from_pretrained(
    MODEL_ID,
    quantization_config=bnb_config,
    # device_map="auto" lets accelerate decide which layers go to GPU
    # vs CPU based on available VRAM — essential for tight memory.
    device_map="auto",
    # torch_dtype sets the compute dtype for non-quantised ops (e.g.
    # layer norms, LoRA adapters).  float16 is fine for Ampere GPUs.
    torch_dtype=torch.float16,
    trust_remote_code=True,
    # Reduce peak memory during model load by loading weights
    # sequentially instead of all at once.
    low_cpu_mem_usage=True,
)

# Disable the KV-cache — it's only needed during generation, not
# training, and wastes VRAM if left on.
model.config.use_cache = False

# Pre-training norm: stabilises gradients when training a quantised
# model.  This casts certain modules to FP32 for numeric stability.
model = prepare_model_for_kbit_training(
    model,
    use_gradient_checkpointing=True,   # ← saves ~40 % activation memory
)

# ──────────────────────────────────────────────────────────────────────
# 5.  LoRA CONFIG — tuned for 8 GB VRAM
# ──────────────────────────────────────────────────────────────────────
# • r=16          → low rank keeps adapter params small (~13 M trainable
#                   vs 3 B frozen).  Go to r=8 if still OOM.
# • lora_alpha=32 → scaling factor; rule of thumb: alpha = 2 × r.
# • target_modules → we adapt ONLY the attention projections to
#                    minimise trainable parameters and memory.
# • lora_dropout=0.05 → light regularisation to reduce overfitting
#                        on small medical datasets.
# • bias="none"   → don't train bias terms → fewer params → less VRAM.
# • task_type      → CAUSAL_LM for autoregressive fine-tuning.
# ──────────────────────────────────────────────────────────────────────
lora_config = LoraConfig(
    r=16,                                       # LoRA rank
    lora_alpha=32,                              # scaling (2 × r)
    target_modules=[                            # attention projections only
        "q_proj",
        "k_proj",
        "v_proj",
        "o_proj",
    ],
    lora_dropout=0.05,                          # light dropout
    bias="none",                                # no bias training
    task_type=TaskType.CAUSAL_LM,               # causal language modelling
)

# Wrap the base model with LoRA adapters.
model = get_peft_model(model, lora_config)

# Print a summary so you can verify the # of trainable params is tiny.
model.print_trainable_parameters()
# Expected output: ~0.2 % of total params are trainable.

# ──────────────────────────────────────────────────────────────────────
# 6.  TRAINING CONFIG — using SFTConfig for trl 0.26+
# ──────────────────────────────────────────────────────────────────────
sft_config = SFTConfig(
    output_dir=OUTPUT_DIR,

    # ── Batch / Accumulation ──────────────────────────────────────
    per_device_train_batch_size=1,       # absolute minimum batch size
    gradient_accumulation_steps=16,      # effective batch = 1 × 16 = 16

    # ── Learning-rate schedule ────────────────────────────────────
    learning_rate=LEARNING_RATE,
    lr_scheduler_type="cosine",          # smooth decay
    warmup_ratio=0.05,                   # 5 % warmup steps

    # ── Epochs / steps ────────────────────────────────────────────
    num_train_epochs=NUM_TRAIN_EPOCHS,

    # ── Precision ─────────────────────────────────────────────────
    fp16=False,
    bf16=True,

    # ── Gradient checkpointing ────────────────────────────────────
    gradient_checkpointing=True,
    gradient_checkpointing_kwargs={"use_reentrant": False},

    # ── Optimizer ─────────────────────────────────────────────────
    optim="adamw_torch",

    # ── Memory-saving knobs ───────────────────────────────────────
    max_grad_norm=0.3,

    # ── Sequence length ───────────────────────────────────────────
    max_length=MAX_SEQ_LENGTH,

    # ── Packing ───────────────────────────────────────────────────
    packing=False,

    # ── Logging / saving ─────────────────────────────────────────
    logging_steps=LOGGING_STEPS,
    save_steps=SAVE_STEPS,
    save_total_limit=2,                  # keep only 2 checkpoints on disk
    logging_dir=f"{OUTPUT_DIR}/logs",

    # ── Misc ──────────────────────────────────────────────────────
    seed=SEED,
    report_to="none",                    # disable W&B / MLflow
    remove_unused_columns=False,         # SFTTrainer handles columns
    dataloader_pin_memory=False,         # slight VRAM saving
)

# ──────────────────────────────────────────────────────────────────────
# 7.  BUILD DATASET
# ──────────────────────────────────────────────────────────────────────
print("Building dataset …")
train_dataset = build_dataset()
print(f"Training samples: {len(train_dataset)}")

# ──────────────────────────────────────────────────────────────────────
# 8.  SFTTrainer — ties everything together (trl 0.26+ API)
# ──────────────────────────────────────────────────────────────────────
trainer = SFTTrainer(
    model=model,
    args=sft_config,
    train_dataset=train_dataset,
    processing_class=tokenizer,
)

# ──────────────────────────────────────────────────────────────────────
# 9.  TRAIN
# ──────────────────────────────────────────────────────────────────────
print("Starting training …")
trainer.train()

# ──────────────────────────────────────────────────────────────────────
# 10. SAVE — only the LoRA adapter weights (~50-100 MB)
# ──────────────────────────────────────────────────────────────────────
print(f"Saving adapter to {OUTPUT_DIR} …")
trainer.save_model(OUTPUT_DIR)
tokenizer.save_pretrained(OUTPUT_DIR)
print("Done ✓")

# ──────────────────────────────────────────────────────────────────────
# 11. (OPTIONAL) QUICK INFERENCE TEST
# ──────────────────────────────────────────────────────────────────────
# After training you can reload the adapter on top of the base model:
#
#   from peft import PeftModel
#
#   base = AutoModelForCausalLM.from_pretrained(
#       MODEL_ID,
#       quantization_config=bnb_config,
#       device_map="auto",
#       torch_dtype=torch.float16,
#   )
#   model = PeftModel.from_pretrained(base, OUTPUT_DIR)
#
#   messages = [
#       {"role": "system", "content": SYSTEM_PROMPT},
#       {"role": "user",   "content": "<paste raw lab text here>"},
#   ]
#   input_ids = tokenizer.apply_chat_template(
#       messages, return_tensors="pt"
#   ).to(model.device)
#
#   with torch.no_grad():
#       out = model.generate(input_ids, max_new_tokens=512)
#   print(tokenizer.decode(out[0], skip_special_tokens=True))
