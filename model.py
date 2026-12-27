
import torch
import torch.nn.functional as F
from torch import nn


class CausalAttention(nn.Module):
    def __init__(self, config):
        super().__init__()

        dim = config["embedding_size"]
        heads = config["attention_heads"]

        if dim % heads != 0:
            raise ValueError("Embedding size must divide evenly by heads.")

        self.heads = heads
        self.head_dim = dim // heads

        self.qkv = nn.Linear(dim, dim * 3)
        self.output = nn.Linear(dim, dim)

        self.dropout = nn.Dropout(config["dropout"])

    def forward(self, x):
        batch, length, dim = x.shape

        q, k, v = self.qkv(x).chunk(3, dim=-1)

        q = q.view(
            batch, length, self.heads, self.head_dim
        ).transpose(1, 2)

        k = k.view(
            batch, length, self.heads, self.head_dim
        ).transpose(1, 2)

        v = v.view(
            batch, length, self.heads, self.head_dim
        ).transpose(1, 2)

        output = F.scaled_dot_product_attention(
            q, k, v,
            is_causal=True,
            dropout_p=self.dropout.p if self.training else 0.0
        )

        output = output.transpose(1, 2).contiguous()
        output = output.view(batch, length, dim)

        return self.dropout(self.output(output))


class FeedForward(nn.Module):
    def __init__(self, config):
        super().__init__()

        dim = config["embedding_size"]

        self.network = nn.Sequential(
            nn.Linear(dim, dim * 4),
            nn.GELU(),
            nn.Linear(dim * 4, dim),
            nn.Dropout(config["dropout"])
        )

    def forward(self, x):
        return self.network(x)


class TransformerBlock(nn.Module):
    def __init__(self, config):
        super().__init__()

        dim = config["embedding_size"]

        self.norm1 = nn.LayerNorm(dim)
        self.attention = CausalAttention(config)

        self.norm2 = nn.LayerNorm(dim)
        self.feedforward = FeedForward(config)

    def forward(self, x):
        x = x + self.attention(self.norm1(x))
        x = x + self.feedforward(self.norm2(x))
        return x


class WIPMModel(nn.Module):
    def __init__(self, config):
        super().__init__()

        self.config = config

        vocab = config["vocab_size"]
        dim = config["embedding_size"]
        block_size = config["block_size"]

        self.token_embedding = nn.Embedding(vocab, dim)
        self.position_embedding = nn.Embedding(block_size, dim)

        self.blocks = nn.Sequential(*[
            TransformerBlock(config)
            for _ in range(config["transformer_layers"])
        ])

        self.final_norm = nn.LayerNorm(dim)
        self.output = nn.Linear(dim, vocab, bias=False)

        self.output.weight = self.token_embedding.weight

    def forward(self, tokens, targets=None):
        _batch, length = tokens.shape
        if length > self.config["block_size"]:
            raise ValueError("Input exceeds block size.")
        positions = torch.arange(
            length,
            device=tokens.device
        )
        x = (
            self.token_embedding(tokens)
            + self.position_embedding(positions)
        )
        x = self.blocks(x)
        x = self.final_norm(x)
        logits = self.output(x)
        loss = None
        if targets is not None:
            loss = F.cross_entropy(
                logits.reshape(-1, logits.size(-1)),
                targets.reshape(-1)
            )
        return logits, loss
    @torch.no_grad()
    def generate(
        self,
        tokens,
        max_new_tokens=100,
        temperature=0.5,
        top_k=20,
        repetition_penalty=1.1,
        stop_ids=()
    ):
        self.eval()

        block = self.config["block_size"]
        start = tokens.size(1)

        for _ in range(max_new_tokens):
            context = tokens[:, -block:]

            logits, _ = self(context)
            logits = logits[:, -1, :].float()

            # Penalize only words the model has already generated.
            generated = tokens[0, start:][-32:]

            if repetition_penalty != 1.0 and generated.numel() > 0:
                scores = logits[0, generated]
                scores = torch.where(
                    scores > 0,
                    scores / repetition_penalty,
                    scores * repetition_penalty
                )
                logits[0, generated] = scores

            if temperature <= 0:
                next_token = logits.argmax(dim=-1, keepdim=True)
            else:
                logits = logits / temperature

                if top_k > 0:
                    values, _ = torch.topk(
                        logits,
                        min(top_k, logits.size(-1))
                    )
                    logits = logits.masked_fill(
                        logits < values[:, [-1]],
                        float("-inf")
                    )

                probabilities = F.softmax(logits, dim=-1)

                next_token = torch.multinomial(
                    probabilities,
                    num_samples=1
                )

            tokens = torch.cat((tokens, next_token), dim=1)

            if int(next_token.item()) in stop_ids:
                break

        return tokens