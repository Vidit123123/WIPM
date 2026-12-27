import os
import time

import numpy as np
import torch

from config_manager import load_config
from model import WIPMModel
from tokenizer import BPETokenizer

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DATA_DIR = os.path.join(BASE_DIR, "data")
CHECKPOINT_DIR = os.path.join(BASE_DIR, "checkpoints")

CONFIG_FILE = os.path.join(BASE_DIR, "config.json")
TRAIN_BIN = os.path.join(DATA_DIR, "train.bin")
VAL_BIN = os.path.join(DATA_DIR, "val.bin")

TOKENIZER_FILE = os.path.join(
    CHECKPOINT_DIR, "tokenizer.json"
)

CHECKPOINT_FILE = os.path.join(
    CHECKPOINT_DIR, "wipm_v91.pt"
)

DEVICE = torch.device("cpu")

ARCHITECTURE_KEYS = [
    "block_size",
    "embedding_size",
    "attention_heads",
    "transformer_layers",
    "vocab_size"
]

WARMUP_STEPS = 30


def tokenizer_fingerprint(path=TOKENIZER_FILE):
    digest = hashlib.sha256()
    with open(path, 'rb') as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


class Trainer:
    def __init__(self, callback=None):
        self.callback = callback
        self.stop_training = False
        self.model = None
        self.optimizer = None
        self.tokenizer = None
        self.config = None
        self.temperature = 0.4

    def notify(self, event, *values):
        if self.callback:
            self.callback(event, *values)

    # ------------------------------------------------------------
    # SETUP
    # ------------------------------------------------------------

    def reset(self):
        """Forget the loaded model (use after re-running prepare_data)."""
        self.model = None
        self.optimizer = None
        self.tokenizer = None

    def read_config(self):
        self.config = load_config()

        self.tokenizer = BPETokenizer().load(TOKENIZER_FILE)
        self.config["vocab_size"] = self.tokenizer.vocab_size
        self.tokenizer_sha256 = tokenizer_fingerprint()

        return self.config

    def prepare_files(self):
        os.makedirs(DATA_DIR, exist_ok=True)
        os.makedirs(CHECKPOINT_DIR, exist_ok=True)

        if not os.path.exists(CONFIG_FILE):
            raise FileNotFoundError("config.json is missing.")

        if not os.path.exists(TRAIN_BIN) or not os.path.exists(VAL_BIN):
            raise FileNotFoundError(
                "Training data is missing. Run /prepare first."
            )

        self.read_config()

    def initialize(self):
        if self.config is None:
            self.read_config()

        threads = int(self.config.get("threads", 0)) or (
            os.cpu_count() or 2
        )
        torch.set_num_threads(threads)

        self.model = WIPMModel(self.config).to(DEVICE)

        self.optimizer = torch.optim.AdamW(
            self.model.parameters(),
            lr=self.config["learning_rate"],
            weight_decay=0.01
        )

    def load_data(self):
        self.train_data = np.memmap(
            TRAIN_BIN,
            dtype=np.uint16,
            mode="r"
        )

        self.val_data = np.memmap(
            VAL_BIN,
            dtype=np.uint16,
            mode="r"
        )

        block = self.config["block_size"]

        if len(self.train_data) <= block + 1:
            raise ValueError("Training dataset is too small.")

        if len(self.val_data) <= block + 1:
            raise ValueError("Validation dataset is too small.")

    def get_batch(self, split):
        data = (
            self.train_data
            if split == "train"
            else self.val_data
        )

        block = self.config["block_size"]
        batch_size = self.config["batch_size"]

        indexes = np.random.randint(
            0,
            len(data) - block - 1,
            size=batch_size
        )

        x = np.stack([
            data[i:i + block]
            for i in indexes
        ]).astype(np.int64)

        y = np.stack([
            data[i + 1:i + block + 1]
            for i in indexes
        ]).astype(np.int64)

        return (
            torch.tensor(x, dtype=torch.long),
            torch.tensor(y, dtype=torch.long)
        )

    @torch.no_grad()
    def evaluate(self):
        self.model.eval()

        results = {}

        for split in ("train", "val"):
            losses = []

            for _ in range(max(1, int(self.config.get("evaluation_batches", 20)))):
                x, y = self.get_batch(split)
                _, loss = self.model(x, y)
                losses.append(loss.item())

            results[split] = sum(losses) / len(losses)

        self.model.train()
        return results

    # ------------------------------------------------------------
    # CHECKPOINTS
    # ------------------------------------------------------------

    def save_checkpoint(self, step):
        temporary = CHECKPOINT_FILE + ".tmp"

        torch.save({
            "step": step,
            "model": self.model.state_dict(),
            "optimizer": self.optimizer.state_dict(),
            "config": self.config
        }, temporary)

        os.replace(temporary, CHECKPOINT_FILE)

    def load_checkpoint(self):
        if not os.path.exists(CHECKPOINT_FILE):
            return 0

        checkpoint = torch.load(
            CHECKPOINT_FILE,
            map_location=DEVICE,
            weights_only=True
        )

        saved_fingerprint = checkpoint.get("tokenizer_sha256")
        if not saved_fingerprint:
            raise ValueError("Checkpoint has no tokenizer fingerprint. Run /prepare, then /train.")
        if saved_fingerprint != tokenizer_fingerprint():
            raise ValueError("Tokenizer differs from checkpoint. Run /prepare, then /train.")

        saved = checkpoint["config"]

        for key in ARCHITECTURE_KEYS:
            if saved.get(key) != self.config.get(key):
                raise ValueError(
                    f"Model setting '{key}' changed "
                    f"({saved.get(key)} -> {self.config.get(key)}). "
                    "Restore the old value, or delete "
                    "checkpoints/wipm_v91.pt to train a new model."
                )

        self.model.load_state_dict(checkpoint["model"])
        self.optimizer.load_state_dict(checkpoint["optimizer"])

        return checkpoint["step"]

    # ------------------------------------------------------------
    # TRAINING
    # ------------------------------------------------------------

    def train(self, steps=None):
        self.stop_training = False
        current = 0

        try:
            self.prepare_files()
            self.initialize()
            self.load_data()

            start_step = self.load_checkpoint()
            current = start_step

            if steps is None:
                steps = self.config["training_steps"]

            interval = self.config["evaluation_interval"]
            base_lr = self.config["learning_rate"]
            tokens_per_step = (
                self.config["batch_size"] * self.config["block_size"]
            )

            parameters = sum(p.numel() for p in self.model.parameters())

            self.notify(
                "message",
                f"Model: {parameters / 1e6:.2f}M parameters, "
                f"{self.config['vocab_size']} token vocabulary. "
                f"Resuming at step {start_step}. "
                "Press Ctrl+C to stop and save."
            )

            self.model.train()

            began = time.time()

            try:
                for step in range(start_step, start_step + steps):
                    if self.stop_training:
                        break

                    lr = base_lr * min(1.0, (step + 1) / WARMUP_STEPS)

                    for group in self.optimizer.param_groups:
                        group["lr"] = lr

                    x, y = self.get_batch("train")

                    _, loss = self.model(x, y)

                    self.optimizer.zero_grad(set_to_none=True)
                    loss.backward()

                    torch.nn.utils.clip_grad_norm_(
                        self.model.parameters(),
                        1.0
                    )

                    self.optimizer.step()

                    current = step + 1
                    done = current - start_step

                    if done == 1:
                        elapsed = max(time.time() - began, 1e-6)

                        self.notify(
                            "message",
                            f"Speed: about {tokens_per_step / elapsed:,.0f} "
                            f"tokens/second. This run needs roughly "
                            f"{elapsed * steps / 60:.0f} minutes."
                        )

                    if current % interval == 0:
                        values = self.evaluate()

                        self.notify(
                            "progress",
                            current,
                            start_step + steps,
                            values["train"],
                            values["val"]
                        )

                        self.save_checkpoint(current)

            except KeyboardInterrupt:
                self.notify("message", "Stopped by user. Saving...")

            if current > start_step:
                self.save_checkpoint(current)

            self.notify("finished", current)

        except Exception as error:
            self.notify("error", str(error))
            raise

    def stop(self):
        self.stop_training = True

    # ------------------------------------------------------------
    # GENERATION
    # ------------------------------------------------------------

    def ensure_model(self):
        if self.model is not None:
            return

        self.read_config()

        if not os.path.exists(CHECKPOINT_FILE):
            raise FileNotFoundError(
                "No trained model yet. Type /train first."
            )

        self.initialize()
        self.load_checkpoint()
        self.model.eval()

    def generate(self, prompt, max_new_tokens=120):
        self.ensure_model()

        self.model.eval()

        ids = self.tokenizer.encode(prompt)

        if not ids:
            return ""

        block = self.config["block_size"]
        ids = ids[-(block - 8):]

        tokens = torch.tensor(
            [ids],
            dtype=torch.long,
            device=DEVICE
        )

        stop_ids = {
            self.tokenizer.token_id("<|end|>"),
            self.tokenizer.token_id("<|user|>")
        }

        output = self.model.generate(
            tokens,
            max_new_tokens=max_new_tokens,
            temperature=self.temperature,
            top_k=20,
            stop_ids=stop_ids
        )

        generated = output[0].tolist()[len(ids):]

        return self.tokenizer.decode(generated).strip()