
import json
from pathlib import Path


def get_partition_path(partitions_ref: str , mode:str):
    # Read the path for a dataset split (train, validation, or test) from the manifest.
    manifest_path = Path(partitions_ref)
    manifest = json.loads(manifest_path.read_text())

    # print(f"Loaded manifest from {manifest_path}: {manifest}")
    return manifest["paths"][mode]  # Assuming mode is a list with one element, e.g., ["train"]


def getAttributeFromJson(json_path: str, attribute: str):
    path = Path(json_path)
    data = json.loads(path.read_text())
    return data.get(attribute, None)