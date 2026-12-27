import ast
import hashlib
import json
import sys
from pathlib import Path

import torch

BASE = Path(__file__).resolve().parent

print("=" * 60)
print("             WIPM V-9.0 PROJECT AUDIT")
print("=" * 60)

print("\n[1] ENVIRONMENT")
print("Python:", sys.version)
print("PyTorch:", torch.__version__)
print("CPU threads:", torch.get_num_threads())
print("CPU device:", torch.device("cpu"))

print("\n[2] PROJECT FILES")

important_files = [
    "main.py",
    "model.py",
    "trainer.py",
    "tokenizer.py",
    "knowledge_base.py",
    "database.py",
    "research_engine.py",
    "web_search.py",
    "config.json",
    "evaluate.py",
]

for name in important_files:
    path = BASE / name

    if path.exists():
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()[:16]

        print(
            f"{name}: EXISTS | "
            f"{len(data)} bytes | SHA256: {digest}"
        )
    else:
        print(f"{name}: MISSING")

print("\n[3] PYTHON SOURCE STRUCTURE")

for name in [
    "model.py",
    "trainer.py",
    "tokenizer.py",
    "knowledge_base.py",
    "main.py",
]:
    path = BASE / name

    if not path.exists():
        continue

    try:
        tree = ast.parse(
            path.read_text(encoding="utf-8")
        )

        classes = []
        functions = []

        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                classes.append(node.name)

                methods = [
                    item.name
                    for item in node.body
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
                ]

                print(
                    f"{name} -> class {node.name}: "
                    + ", ".join(methods)
                )

            elif isinstance(node, ast.FunctionDef):
                functions.append(node.name)

        if classes:
            print("Classes:", ", ".join(classes))

        if functions:
            print("Functions:", ", ".join(functions))

    except Exception as error:
        print(f"{name}: SOURCE ERROR: {error}")

print("\n[4] CONFIGURATION")

config_path = BASE / "config.json"

if config_path.exists():
    try:
        config = json.loads(
            config_path.read_text(encoding="utf-8")
        )

        print(json.dumps(config, indent=2))

    except Exception as error:
        print("CONFIG ERROR:", error)

else:
    print("config.json missing")

print("\n[5] DATASET")

for name in [
    "data/train.txt",
    "data/validation.txt",
    "data/train.bin",
    "data/val.bin",
]:
    path = BASE / name

    if path.exists():
        print(
            name,
            "| Size:",
            path.stat().st_size,
            "bytes"
        )
    else:
        print(name, "| MISSING")

print("\n[6] CHECKPOINTS")

checkpoint_dir = BASE / "checkpoints"

if checkpoint_dir.exists():

    for path in checkpoint_dir.iterdir():

        if path.is_file():
            print(
                path.name,
                "|",
                path.stat().st_size,
                "bytes"
            )

else:
    print("No checkpoints directory")

print("\n[7] CHECKPOINT INSPECTION")

if checkpoint_dir.exists():

    checkpoints = list(
        checkpoint_dir.glob("*.pt")
    )

    for path in checkpoints:

        print("\nCheckpoint:", path.name)

        try:
            checkpoint = torch.load(
                path,
                map_location="cpu",
                weights_only=True
            )

            print("Keys:", list(checkpoint.keys()))

            print("Step:", checkpoint.get("step"))

            print(
                "Saved config:",
                checkpoint.get("config")
            )

            state = checkpoint.get("model_state")

            if isinstance(state, dict):

                print(
                    "Model tensors:",
                    len(state)
                )

                total_parameters = sum(
                    tensor.numel()
                    for tensor in state.values()
                    if isinstance(tensor, torch.Tensor)
                )

                print(
                    "Stored parameter elements:",
                    total_parameters
                )

        except Exception as error:
            print("CHECKPOINT ERROR:", error)

print("\n[8] NATIVE C++ ENGINE")

dll = BASE / "native" / "wipm_native.dll"

print("DLL exists:", dll.exists())

if dll.exists():
    print("DLL size:", dll.stat().st_size)

print("\n" + "=" * 60)
print("AUDIT FINISHED")
print("=" * 60)