"""Download all model weights from Hugging Face into local folders."""

import logging
from pathlib import Path
from huggingface_hub import snapshot_download

logger = logging.getLogger(__name__)

# Model definitions matching config.yaml
MODELS = [
    {
        "name": "chatterbox_egyptian",
        "repo_id": "oddadmix/chatterbox-egyptian-v0",
        "subfolder": "chatterbox_egyptian",
    },
    {
        "name": "lahgtna",
        "repo_id": "oddadmix/lahgtna-omnivoice-v2",
        "subfolder": "lahgtna",
    },
    {
        "name": "habibi",
        "repo_id": "SWivid/Habibi-TTS",
        "subfolder": "habibi",
    },
    {
        "name": "egtts_v01",
        "repo_id": "OmarSamir/EGTTS-V0.1",
        "subfolder": "egtts_v01",
    },
]

def download_all_models(weights_dir: Path = None) -> None:
    if weights_dir is None:
        weights_dir = Path("model_weights")
    weights_dir.mkdir(parents=True, exist_ok=True)

    for model in MODELS:
        subfolder = weights_dir / model["subfolder"]
        logger.info(f"Downloading {model['name']} to {subfolder}")
        snapshot_download(
            repo_id=model["repo_id"],
            cache_dir=str(subfolder),
        )
        logger.info(f"Downloaded {model['name']} to {subfolder}")

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    download_all_models()
    print("All model weights downloaded successfully.")
