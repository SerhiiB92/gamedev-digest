"""Draws the pictures for an issue with the open FLUX.2 klein model (Apache 2.0).

    python3 scripts/art.py digests/2026-12-29.json [story numbers to redraw]

Draws every story whose picture is missing: assets/art/<art>.jpg from the
story's "scene" (what is shown) and "bg" (background colours). Free and without
limits, runs on the CPU. First run installs packages and downloads 15 GB of
weights into ~/.cache/digest-art (about 5 minutes); a picture then takes about
80 seconds on 4 cores with AMX. Needs 15 GB of memory, so nothing else heavy
should run. Run it in the background and read its output.
"""
import gc, json, os, pathlib, subprocess, sys, time, urllib.request, venv
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = pathlib.Path.home() / ".cache" / "digest-art"
MODEL, ENV = CACHE / "model", CACHE / "venv"
REPO = "black-forest-labs/FLUX.2-klein-4B"
STYLE = ("Premium cinematic 3D render, {scene}. Smooth matte and glossy materials, soft volumetric studio light with "
         "glowing rim light, {bg} background, shallow depth of field, one clear subject centered with space around it, "
         "modern tech magazine cover art, highly detailed. No text, no letters, no logos.")
CHUNK = 256 * 2**20


def say(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def download():
    """Fetches the weights in parallel chunks: one long download tends to stall."""
    with urllib.request.urlopen(f"https://huggingface.co/api/models/{REPO}/tree/main?recursive=true", timeout=60) as r:
        files = [f for f in json.load(r) if f["type"] == "file" and "/" in f["path"]]
    tasks = []
    for f in files:
        out = MODEL / f["path"]
        if out.exists() and out.stat().st_size == f["size"]:
            continue
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out.with_name(out.name + ".part"), "wb") as w:
            w.truncate(f["size"])
        tasks += [(f, out, a, min(f["size"], a + CHUNK) - 1) for a in range(0, f["size"], CHUNK)]

    def get(t):
        f, out, a, b = t
        url = f"https://huggingface.co/{REPO}/resolve/main/{f['path']}"
        for _ in range(5):
            p = subprocess.run(["curl", "-sfL", "-m", "120", "-r", f"{a}-{b}", url], capture_output=True)
            if len(p.stdout) == b - a + 1:
                with open(out.with_name(out.name + ".part"), "r+b") as w:
                    w.seek(a)
                    w.write(p.stdout)
                return
        raise SystemExit(f"download failed: {f['path']}")

    with ThreadPoolExecutor(6) as ex:
        list(ex.map(get, tasks))
    for out in {t[1] for t in tasks}:
        out.with_name(out.name + ".part").rename(out)


def draw(jobs):
    import torch
    from diffusers import Flux2KleinPipeline as Pipe
    # The text encoder and the painter don't fit in memory together.
    pipe = Pipe.from_pretrained(MODEL, transformer=None, vae=None, torch_dtype=torch.bfloat16)
    with torch.inference_mode():
        embeds = [pipe.encode_prompt(prompt=STYLE.format(scene=j["scene"].rstrip("."), bg=j["bg"]), max_sequence_length=256)[0] for j in jobs]
    del pipe
    gc.collect()
    pipe = Pipe.from_pretrained(MODEL, text_encoder=None, tokenizer=None, torch_dtype=torch.bfloat16)
    for j, emb in zip(jobs, embeds):
        im = pipe(prompt_embeds=emb, width=960, height=608, num_inference_steps=4, guidance_scale=1.0,
                  generator=torch.Generator().manual_seed(j["seed"])).images[0]
        im.crop((0, 4, 960, 604)).save(ROOT / "assets" / "art" / f"{j['art']}.jpg", quality=86, optimize=True, progressive=True)
        say("drew", j["art"])


def main():
    issue, redo = json.loads(pathlib.Path(sys.argv[1]).read_text("utf-8")), {int(n) for n in sys.argv[2:]}
    jobs = [{"seed": 7, **i} for n, i in enumerate(issue["items"], 1)
            if i.get("scene") and i.get("bg") and (n in redo or not (ROOT / "assets" / "art" / f"{i['art']}.jpg").exists())]
    if not jobs:
        return say("nothing to draw")
    if not os.environ.get("DIGEST_ART_READY"):
        py = ENV / "bin" / "python"
        if not (ENV / "ok").exists():
            say("installing packages")
            venv.create(ENV, with_pip=True)
            subprocess.run([py, "-m", "pip", "install", "-q", "torch", "diffusers", "transformers", "accelerate", "safetensors", "pillow"], check=True)
            (ENV / "ok").touch()
        say("checking model weights")
        download()
        os.environ["DIGEST_ART_READY"] = "1"
        os.execv(py, [str(py), *sys.argv])
    say(f"drawing {len(jobs)} pictures")
    draw(jobs)


if __name__ == "__main__":
    main()
