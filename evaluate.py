
# ============================================================
# WIPM V-8.8
# NEURAL MODEL EVALUATION ENGINE
# ============================================================

import inspect
import json
import os
import time
import traceback

import torch

from model import WIPMModel
from tokenizer import ByteTokenizer

# ------------------------------------------------------------
# PATHS
# ------------------------------------------------------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

CONFIG_FILE = os.path.join(BASE_DIR, "config.json")
CHECKPOINT_FILE = os.path.join(
    BASE_DIR, "checkpoints", "wipm_v87.pt"
)

REPORT_FILE = os.path.join(
    BASE_DIR, "evaluation_report.txt"
)

TOKENIZER_FILE = os.path.join(
    BASE_DIR, "checkpoints", "tokenizer.json"
)

DEVICE = torch.device("cpu")


# ------------------------------------------------------------
# TEST QUESTIONS
# ------------------------------------------------------------

TESTS = [
    {
        "category": "Conversation",
        "prompt": "Hello!",
        "expected": "A natural greeting."
    },
    {
        "category": "Conversation",
        "prompt": "How are you?",
        "expected": "A relevant conversational response."
    },
    {
        "category": "Science",
        "prompt": "What is photosynthesis?",
        "expected": "An explanation of how plants make food."
    },
    {
        "category": "Science",
        "prompt": "Explain gravity in simple words.",
        "expected": "An explanation of gravitational attraction."
    },
    {
        "category": "Science",
        "prompt": "What is a black hole?",
        "expected": "An explanation of a black hole."
    },
    {
        "category": "Mathematics",
        "prompt": "What is 12 + 8?",
        "expected": "20"
    },
    {
        "category": "Mathematics",
        "prompt": "What is 9 multiplied by 7?",
        "expected": "63"
    },
    {
        "category": "Translation",
        "prompt": "Translate hello to French.",
        "expected": "Bonjour."
    },
    {
        "category": "Programming",
        "prompt": "What is Python programming?",
        "expected": "An explanation of Python."
    },
    {
        "category": "Literature",
        "prompt": "Who wrote The Hobbit?",
        "expected": "J. R. R. Tolkien."
    },
    {
        "category": "Creativity",
        "prompt": "Write a short story about a robot.",
        "expected": "A short, relevant story."
    },
    {
        "category": "General Knowledge",
        "prompt": "Tell me three facts about water.",
        "expected": "Three relevant facts about water."
    }
]


# ------------------------------------------------------------
# LOAD CONFIGURATION
# ------------------------------------------------------------

def load_config():
    with open(CONFIG_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


# ------------------------------------------------------------
# COMPATIBLE MODEL INITIALIZATION
# ------------------------------------------------------------

def create_model(config):
    arguments = {
        "vocab_size": 259,
        "block_size": int(config["block_size"]),
        "embedding_size": int(config["embedding_size"]),
        "attention_heads": int(config["attention_heads"]),
        "transformer_layers": int(config["transformer_layers"]),
        "dropout": float(config["dropout"])
    }

    signature = inspect.signature(WIPMModel.__init__)

    {
        key: value
        for key, value in arguments.items()
        if key in signature.parameters
    }

    return WIPMModel(config)


# ------------------------------------------------------------
# LOAD TRAINED MODEL
# ------------------------------------------------------------

def load_model():
    print("[WIPM] Loading configuration...")

    config = load_config()

    print("[WIPM] Creating neural model...")

    model = create_model(config)

    if not os.path.exists(CHECKPOINT_FILE):
        raise FileNotFoundError(
            "Trained checkpoint not found: " + CHECKPOINT_FILE
        )

    print("[WIPM] Loading saved neural weights...")

    try:
        checkpoint = torch.load(
            CHECKPOINT_FILE,
            map_location=DEVICE,
            weights_only=True
        )
    except TypeError:
        checkpoint = torch.load(
            CHECKPOINT_FILE,
            map_location=DEVICE
        )

    if "model" not in checkpoint:
        raise KeyError(
            "Checkpoint does not contain the expected 'model' weights."
        )

    model.load_state_dict(checkpoint["model"])
    model.to(DEVICE)
    model.eval()

    print("[WIPM] Neural model loaded successfully.")

    tokenizer = ByteTokenizer()

    if not os.path.exists(TOKENIZER_FILE):
        raise FileNotFoundError(
            "Tokenizer metadata not found: " + TOKENIZER_FILE
        )

    return model, tokenizer, config


# ------------------------------------------------------------
# GENERATE RESPONSE
# ------------------------------------------------------------

def generate_response(model, tokenizer, prompt, config):
    encoded = tokenizer.encode(prompt)

    if not encoded:
        return ""

    block_size = int(config["block_size"])

    # Keep the prompt inside the model's context limit.
    encoded = encoded[-block_size:]

    input_ids = torch.tensor(
        [encoded],
        dtype=torch.long,
        device=DEVICE
    )

    generation_parameters = {
        "max_new_tokens": 100,
        "temperature": 0.8,
        "top_k": 40
    }

    signature = inspect.signature(model.generate)

    accepted = {
        key: value
        for key, value in generation_parameters.items()
        if key in signature.parameters
    }

    with torch.inference_mode():
        output = model.generate(
            input_ids,
            **accepted
        )

    if isinstance(output, torch.Tensor):
        output_ids = output[0].detach().cpu().tolist()
    else:
        output_ids = list(output)

    # Handle a possible nested list.
    if output_ids and isinstance(output_ids[0], list):
        output_ids = output_ids[0]

    # Remove the original prompt if generate() returned it.
    if output_ids[:len(encoded)] == encoded:
        output_ids = output_ids[len(encoded):]

    return tokenizer.decode(output_ids).strip()


# ------------------------------------------------------------
# OUTPUT QUALITY CHECKS
# ------------------------------------------------------------

def inspect_output(response):
    problems = []

    if not response.strip():
        problems.append("EMPTY RESPONSE")
        return problems

    if len(response.strip()) < 3:
        problems.append("VERY SHORT RESPONSE")

    words = response.lower().split()

    if len(words) >= 8:
        unique_ratio = len(set(words)) / len(words)

        if unique_ratio < 0.30:
            problems.append("HIGH WORD REPETITION")

    if len(response) > 5000:
        problems.append("UNUSUALLY LONG RESPONSE")

    return problems


# ------------------------------------------------------------
# EVALUATION
# ------------------------------------------------------------

def evaluate():
    print("=" * 60)
    print("WIPM V-8.8")
    print("NEURAL MODEL EVALUATION")
    print("=" * 60)

    model, tokenizer, config = load_model()

    results = []
    total_time = 0
    warning_count = 0

    print("\nStarting evaluation...\n")

    for index, test in enumerate(TESTS, start=1):

        prompt = test["prompt"]

        print("-" * 60)
        print(f"TEST {index}/{len(TESTS)}")
        print("Category:", test["category"])
        print("Prompt:", prompt)

        start_time = time.perf_counter()

        try:
            response = generate_response(
                model,
                tokenizer,
                prompt,
                config
            )

            elapsed = time.perf_counter() - start_time
            total_time += elapsed

            problems = inspect_output(response)

            if problems:
                warning_count += 1

            result = {
                "number": index,
                "category": test["category"],
                "prompt": prompt,
                "expected": test["expected"],
                "response": response,
                "time": round(elapsed, 3),
                "warnings": problems
            }

        except Exception as error:
            elapsed = time.perf_counter() - start_time
            total_time += elapsed

            result = {
                "number": index,
                "category": test["category"],
                "prompt": prompt,
                "expected": test["expected"],
                "response": "",
                "time": round(elapsed, 3),
                "warnings": ["GENERATION ERROR: " + str(error)]
            }

            warning_count += 1

        results.append(result)

        print("\nWIPM RESPONSE:")
        print(result["response"] or "[No response]")

        print("\nExpected:")
        print(result["expected"])

        print("Generation time:", result["time"], "seconds")

        if result["warnings"]:
            print("Warnings:", ", ".join(result["warnings"]))
        else:
            print("Basic checks: PASSED")

    # --------------------------------------------------------
    # SAVE REPORT
    # --------------------------------------------------------

    average_time = total_time / len(TESTS)

    lines = [
        "=" * 60,
        "WIPM V-8.8 EVALUATION REPORT",
        "=" * 60,
        "",
        f"Total tests: {len(TESTS)}",
        f"Tests with basic warnings: {warning_count}",
        f"Total generation time: {total_time:.3f} seconds",
        f"Average generation time: {average_time:.3f} seconds",
        "",
        "IMPORTANT:",
        "Basic checks do not establish factual correctness.",
        "Review each answer manually.",
        ""
    ]

    for result in results:
        lines.extend([
            "-" * 60,
            f"TEST {result['number']}: {result['category']}",
            f"PROMPT: {result['prompt']}",
            f"EXPECTED: {result['expected']}",
            f"RESPONSE: {result['response'] or '[No response]'}",
            f"TIME: {result['time']} seconds",
            f"WARNINGS: {', '.join(result['warnings']) or 'None'}",
            ""
        ])

    with open(REPORT_FILE, "w", encoding="utf-8") as file:
        file.write("\n".join(lines))

    print("\n" + "=" * 60)
    print("EVALUATION COMPLETE")
    print("=" * 60)

    print("Total tests:", len(TESTS))
    print("Tests with warnings:", warning_count)
    print("Average generation time:", round(average_time, 3), "seconds")
    print("\nReport saved to:")
    print(REPORT_FILE)


# ------------------------------------------------------------
# MAIN
# ------------------------------------------------------------

if __name__ == "__main__":
    try:
        evaluate()

    except Exception:
        print("\n[FATAL] Evaluation could not complete.")
        traceback.print_exc()

    input("\nPress Enter to exit...")
