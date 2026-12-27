import os
import time

import torch

from config_manager import load_config
from model import WIPMModel

config = load_config()
config["vocab_size"] = 259

threads = int(config.get("threads", 0)) or (os.cpu_count() or 2)
torch.set_num_threads(threads)

model = WIPMModel(config)
parameters = sum(p.numel() for p in model.parameters())
optimizer = torch.optim.AdamW(model.parameters(), lr=config["learning_rate"])

batch = config["batch_size"]
block = config["block_size"]

x = torch.randint(0, 256, (batch, block))
y = torch.randint(0, 256, (batch, block))


def step():
    _, loss = model(x, y)
    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()


step()  # warm-up

runs = 3
start = time.perf_counter()

for _ in range(runs):
    step()

seconds = (time.perf_counter() - start) / runs

print(f"Parameters: {parameters / 1e6:.2f}M | threads: {threads}")
print(f"Seconds per step: {seconds:.2f}")
print(f"Tokens per second: {batch * block / seconds:,.0f}")

for steps in (300, 500, 1000, 2000):
    print(f"{steps} steps = about {seconds * steps / 60:.0f} minutes")