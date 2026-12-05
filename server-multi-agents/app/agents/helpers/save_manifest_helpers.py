

import json


def toJsonManifest(
    manifest_path,
    manifest,
):
    """
    Save the manifest as a JSON file.
    """
    manifest_path.write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8",
    )