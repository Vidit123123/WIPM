import os

from tokenizers import Tokenizer, decoders, models, pre_tokenizers, trainers

SPECIAL_TOKENS = ["<|pad|>", "<|end|>", "<|user|>", "<|assistant|>"]


def chat_prompt(question):
    return f"<|user|>{question.strip()}<|end|><|assistant|>"


def chat_example(question, answer):
    return chat_prompt(question) + f"{answer.strip()}<|end|>"


class BPETokenizer:

    def __init__(self):
        self.tk = None

    def train(self, texts, vocab_size=2048):
        tk = Tokenizer(models.BPE())
        tk.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
        tk.decoder = decoders.ByteLevel()

        trainer = trainers.BpeTrainer(
            vocab_size=vocab_size,
            special_tokens=SPECIAL_TOKENS,
            initial_alphabet=pre_tokenizers.ByteLevel.alphabet(),
            show_progress=True
        )

        tk.train_from_iterator(texts, trainer)
        self.tk = tk

    def encode(self, text):
        return self.tk.encode(text).ids

    def encode_batch(self, texts):
        return [e.ids for e in self.tk.encode_batch(texts)]

    def decode(self, ids):
        return self.tk.decode(
            [int(i) for i in ids],
            skip_special_tokens=True
        )

    def token_id(self, token):
        return self.tk.token_to_id(token)

    def save(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.tk.save(path)

    def load(self, path):
        if not os.path.exists(path):
            raise FileNotFoundError(
                "Tokenizer not found. Run prepare_data.py first."
            )

        try:
            self.tk = Tokenizer.from_file(path)
        except Exception:
            raise ValueError(
                "tokenizer.json is in an old format. "
                "Run prepare_data.py again."
            )

        return self

    @property
    def vocab_size(self):
        return self.tk.get_vocab_size()


def chat_context_prompt(messages, memories=None, max_history_chars=6000):
    """Build a role-marked prompt with recent conversation and saved memories."""
    parts = []
    memories = memories or []
    memory_lines = [f"- {str(item).strip()}" for item in memories if str(item).strip()]
    if memory_lines:
        parts.append("Relevant saved memories (use when helpful):\n")
        parts.append("\n".join(memory_lines))
        parts.append("\n\n")

    history = []
    for role, content in messages or []:
        if role not in ("user", "assistant"):
            continue
        content = str(content).strip()
        if content:
            marker = "<|user|>" if role == "user" else "<|assistant|>"
            history.append(marker + content + "<|end|>")

    joined = "".join(history)
    if len(joined) > max_history_chars:
        joined = joined[-max_history_chars:]
        starts = [i for i in (joined.find("<|user|>"), joined.find("<|assistant|>")) if i >= 0]
        if starts:
            joined = joined[min(starts):]

    parts.append(joined)
    parts.append("<|assistant|>")
    return "".join(parts)
