import glob
import json
import os
import random
import re

import numpy as np

from tokenizer import BPETokenizer, chat_example

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DATA_DIR = os.path.join(BASE_DIR, "data")
RAW_DIR = os.path.join(DATA_DIR, "raw")
CHECKPOINT_DIR = os.path.join(BASE_DIR, "checkpoints")

CONFIG_FILE = os.path.join(BASE_DIR, "config.json")
LEGACY_TRAIN = os.path.join(DATA_DIR, "train.txt")

TRAIN_BIN = os.path.join(DATA_DIR, "train.bin")
VAL_BIN = os.path.join(DATA_DIR, "val.bin")

TOKENIZER_FILE = os.path.join(CHECKPOINT_DIR, "tokenizer.json")

CHAT_REPEAT = 3            # repeat chat examples this many times
VALIDATION_FRACTION = 0.03
TEXT_CHUNK = 1000          # characters per plain-text chunk
DEFAULT_VOCAB = 2048

# Set to True to also download Dolly (human-written Q&A) and
# TinyStories. Needs: pip install datasets
DOWNLOAD_EXTRA = True
EXTRA_DOLLY = 5000
EXTRA_STORIES = 3000

CHAT_RE = re.compile(
    r"<\|user\|>(.*?)<\|end\|>\s*<\|assistant\|>(.*?)<\|end\|>",
    re.DOTALL
)

LEGACY_RE = re.compile(
    r"^\s*User:\s*(.*?)\s*WIPM:\s*(.*?)\s*$",
    re.DOTALL
)


def clean(text):
    return " ".join(text.split())


def read_file(path):
    with open(path, "r", encoding="utf-8", errors="ignore") as file:
        return file.read()


def read_settings():
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as file:
            config = json.load(file)
    except (OSError, json.JSONDecodeError):
        config = {}

    return (
        int(config.get("vocab_size", DEFAULT_VOCAB)),
        int(config.get("block_size", 128))
    )


def chunk_text(text, size=TEXT_CHUNK):
    chunks, current = [], ""

    for paragraph in re.split(r"\n\s*\n", text):
        paragraph = clean(paragraph)

        if not paragraph:
            continue

        if current and len(current) + len(paragraph) > size:
            chunks.append(current)
            current = ""

        current += (" " if current else "") + paragraph

    if current:
        chunks.append(current)

    return chunks


def download_extra():
    pairs, texts = [], []

    try:
        from datasets import load_dataset
    except ImportError:
        print("Run 'pip install datasets' to enable downloads.")
        return pairs, texts

    try:
        print("Downloading Dolly...")
        dataset = load_dataset(
            "databricks/databricks-dolly-15k", split="train"
        )

        for row in dataset:
            if len(pairs) >= EXTRA_DOLLY:
                break

            if row["context"]:
                continue

            if len(row["instruction"]) + len(row["response"]) < 800:
                pairs.append((row["instruction"], row["response"]))

    except Exception as error:
        print("Dolly skipped:", error)

    try:
        print("Downloading TinyStories...")
        dataset = load_dataset(
            "roneneldan/TinyStories",
            split="train",
            streaming=True
        )

        for index, row in enumerate(dataset):
            if index >= EXTRA_STORIES:
                break

            texts.append(clean(row["text"])[:1500])

    except Exception as error:
        print("TinyStories skipped:", error)

    return pairs, texts


def collect():
    pairs = {}
    texts = []

    def add_pair(question, answer):
        question = clean(question)
        answer = clean(answer)

        if question and answer:
            pairs.setdefault(question.casefold(), (question, answer))

    if os.path.exists(LEGACY_TRAIN):
        for block in re.split(r"\n\s*\n", read_file(LEGACY_TRAIN)):
            match = LEGACY_RE.match(block)

            if match:
                add_pair(match.group(1), match.group(2))

    for path in sorted(glob.glob(os.path.join(RAW_DIR, "*.txt"))):
        text = read_file(path)

        for question, answer in CHAT_RE.findall(text):
            add_pair(question, answer)

        remainder = CHAT_RE.sub("", text)

        if len(remainder.strip()) > 200:
            texts.extend(chunk_text(remainder))

    if DOWNLOAD_EXTRA:
        extra_pairs, extra_texts = download_extra()

        for question, answer in extra_pairs:
            add_pair(question, answer)

        texts.extend(extra_texts)

    return list(pairs.values()), texts


def prepare():
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(RAW_DIR, exist_ok=True)
    os.makedirs(CHECKPOINT_DIR, exist_ok=True)

    random.seed(42)

    vocab_size, block_size = read_settings()

    pairs, texts = collect()

    if not pairs and not texts:
        raise ValueError(
            "No training data found. Put files in data/raw/."
        )

    random.shuffle(pairs)
    random.shuffle(texts)

    def split(items):
        count = max(1, int(len(items) * VALIDATION_FRACTION))
        count = min(count, max(0, len(items) - 1))
        return items[count:], items[:count]

    train_pairs, val_pairs = split(pairs) if pairs else ([], [])
    train_texts, val_texts = split(texts) if texts else ([], [])

    def pair_text(pair):
        return chat_example(pair[0], pair[1])

    def plain_text(text):
        return text + "<|end|>"

    train_strings = (
        [pair_text(p) for p in train_pairs]
        + [plain_text(t) for t in train_texts]
    )

    val_strings = (
        [pair_text(p) for p in val_pairs]
        + [plain_text(t) for t in val_texts]
    )

    if not train_strings or not val_strings:
        raise ValueError("Not enough data to create a validation set.")

    print("Training the tokenizer...")

    tokenizer = BPETokenizer()
    tokenizer.train(train_strings, vocab_size)
    tokenizer.save(TOKENIZER_FILE)

    print("Encoding the data...")

    def encode(strings):
        sequences = []

        for start in range(0, len(strings), 1000):
            for ids in tokenizer.encode_batch(strings[start:start + 1000]):
                sequences.append(np.asarray(ids, dtype=np.uint16))

        return sequences

    pair_count = len(train_pairs)

    train_sequences = encode(train_strings)

    chat_sequences = train_sequences[:pair_count] * CHAT_REPEAT
    text_sequences = train_sequences[pair_count:]

    train_sequences = chat_sequences + text_sequences
    val_sequences = encode(val_strings)

    random.shuffle(train_sequences)
    random.shuffle(val_sequences)

    train_ids = np.concatenate(train_sequences)
    val_ids = np.concatenate(val_sequences)

    if len(train_ids) <= block_size + 1 or len(val_ids) <= block_size + 1:
        raise ValueError(
            "Not enough data for this block_size. "
            "Add more text or lower block_size in config.json."
        )

    train_ids.tofile(TRAIN_BIN)
    val_ids.tofile(VAL_BIN)

    average = (
        sum(len(s) for s in train_sequences[:200])
        / max(1, min(200, len(train_sequences)))
    )

    print()
    print("WIPM DATA PREPARATION COMPLETE")
    print("Unique Q&A pairs:", len(pairs))
    print("Plain-text chunks:", len(texts))
    print("Tokenizer vocabulary:", tokenizer.vocab_size)
    print("Training tokens:", len(train_ids))
    print("Validation tokens:", len(val_ids))
    print("Average tokens per example:", round(average, 1))

    sample = tokenizer.decode(train_sequences[0].tolist())
    print("Sample:", sample[:120])


if __name__ == "__main__":
    prepare()