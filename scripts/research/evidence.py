"""
Evidence management module.

Stores research evidence and generates SHA-256 fingerprints
for integrity checking.
"""

import json
import hashlib

from pathlib import Path
from datetime import datetime


class EvidenceManager:

    def __init__(self, storage_dir="data/evidence"):

        self.storage_dir = Path(storage_dir)

        self.storage_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        self.index_file = self.storage_dir / "index.json"

        if not self.index_file.exists():
            self._save_index([])

    def _load_index(self):

        with open(
            self.index_file,
            "r",
            encoding="utf-8"
        ) as file:

            return json.load(file)

    def _save_index(self, data):

        with open(
            self.index_file,
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(
                data,
                file,
                ensure_ascii=False,
                indent=4
            )

    def calculate_hash(self, content):

        if isinstance(content, str):
            content = content.encode("utf-8")

        return hashlib.sha256(content).hexdigest()

    def add_evidence(
        self,
        title,
        content,
        source_url="",
        publisher=""
    ):

        if not title or not content:
            raise ValueError(
                "Title and content are required."
            )

        evidence_id = self.calculate_hash(
            title + content
        )[:16]

        evidence = {
            "id": evidence_id,
            "title": title,
            "content": content,
            "source_url": source_url,
            "publisher": publisher,
            "sha256": self.calculate_hash(content),
            "created_at": datetime.utcnow().isoformat(),
        }

        evidence_file = (
            self.storage_dir /
            f"{evidence_id}.json"
        )

        with open(
            evidence_file,
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(
                evidence,
                file,
                ensure_ascii=False,
                indent=4
            )

        index = self._load_index()

        if not any(item["id"] == evidence_id for item in index):
            index.append({
                "id": evidence_id,
                "title": title,
                "created_at": evidence["created_at"]
            })

        self._save_index(index)

        return evidence_id

    def get_evidence(self, evidence_id):

        evidence_file = (
            self.storage_dir /
            f"{evidence_id}.json"
        )

        if not evidence_file.exists():
            return None

        with open(
            evidence_file,
            "r",
            encoding="utf-8"
        ) as file:

            return json.load(file)

    def verify_integrity(self, evidence_id):

        evidence = self.get_evidence(evidence_id)

        if evidence is None:
            return False

        current_hash = self.calculate_hash(
            evidence["content"]
        )

        return current_hash == evidence["sha256"]

    def list_evidence(self):

        return self._load_index()
