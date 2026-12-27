"""Download the CPU models once. Run this before starting the app."""
from pathlib import Path
from urllib.request import urlopen
from shutil import copyfileobj

ROOT = Path(__file__).resolve().parent / "models"
MODELS = {
    "all-MiniLM-L6-v2": ["model"],
    "ms-marco-MiniLM-L-6-v2": ["model"],
    "flan-t5-small": ["encoder_model", "decoder_model"],
}


def download():
    for model, networks in MODELS.items():
        folder = ROOT / model
        folder.mkdir(parents=True, exist_ok=True)
        files = ["tokenizer.json"] + [f"onnx/{name}_quantized.onnx" for name in networks]
        for name in files:
            target = folder / Path(name).name
            if target.exists():
                continue
            print(f"Downloading {model}/{name}", flush=True)
            url = f"https://huggingface.co/Xenova/{model}/resolve/main/{name}"
            with urlopen(url, timeout=90) as response:
                with target.with_suffix(".part").open("wb") as file:
                    copyfileobj(response, file)
                target.with_suffix(".part").replace(target)


if __name__ == "__main__":
    download()
