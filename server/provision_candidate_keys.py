"""Write the two candidate client credentials into an owner-private directory."""
import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path
import secrets


def enable_bridge_speech(directory):
    registry_path = directory / "registry.json"
    digest = hashlib.sha256((directory / "bridge.key").read_bytes().strip()).hexdigest()
    registry = json.loads(registry_path.read_text(encoding="utf-8-sig"))
    scopes = registry.get(digest)
    if not isinstance(scopes, list) or "transcription" not in scopes:
        raise ValueError("The Bridge key is not registered for transcription here.")
    if "speech" in scopes:
        return
    scopes.append("speech")
    with tempfile.NamedTemporaryFile(dir=directory, delete=False) as file:
        temporary = Path(file.name)
    try:
        temporary.write_text(json.dumps(registry, indent=2), encoding="utf-8")
        os.replace(temporary, registry_path)
    finally:
        temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--enable-bridge-speech", action="store_true",
                        help="Grant speech to the existing Bridge key in this private registry.")
    args = parser.parse_args()
    directory = args.directory
    if args.enable_bridge_speech:
        enable_bridge_speech(directory)
        return
    if any(directory.iterdir()):
        parser.error("Provision keys in an empty, owner-private directory.")

    clients = {"local-dictation.key": ["transcription", "speech", "models"],
               "bridge.key": ["transcription"]}
    registry = {}
    for filename, scopes in clients.items():
        key = secrets.token_urlsafe(32)
        with (directory / filename).open("x", encoding="ascii") as handle:
            handle.write(key + "\n")
        registry[hashlib.sha256(key.encode("ascii")).hexdigest()] = scopes
    with (directory / "registry.json").open("x", encoding="utf-8") as handle:
        json.dump(registry, handle, indent=2)


if __name__ == "__main__":
    main()
