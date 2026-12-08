"""Join cached Japanese Thought Map vectors to their English slot by source hash."""

from functools import lru_cache
import os
from pathlib import Path
import sys

import common
import editions as ed


@lru_cache(maxsize=1)
def encoder():
    sys.path.insert(0, str(common.REPO / "10_ThoughtMap" / "web"))
    from api.query_encoder import OnnxQueryEncoder, encoder_manifest

    directory = Path(
        os.environ.get(
            "JINN_ENCODER",
            "D:/AI/Shared/Models/Embedding/paraphrase-multilingual-MiniLM-L12-v2-onnx",
        )
    )
    meta = encoder_manifest(directory)
    return (
        directory,
        meta["revision"],
        OnnxQueryEncoder(
            directory / "model.onnx",
            directory / "tokenizer.json",
            meta["model_id"],
            tokenizer_kind="tokenizers",
        ),
    )


def compare(r, english):
    import numpy as np

    directory, revision, model = encoder()
    key = ed.digest([r["source_hash"], revision, 1]) + ".npy"
    roots = [
        ed.CACHE / "embedding",
        Path(
            os.environ.get(
                "JINN_EMBED_CACHE",
                "D:/JinnProject/koseisha-os/_archive_private/edition-work/embedding",
            )
        ),
    ]
    path = next(
        (root / r["id"] / key for root in roots if (root / r["id"] / key).is_file()),
        None,
    )
    if not path:
        import edition_relations

        edition_relations.analyze([r["id"]], directory, prepare=True)
        path = roots[0] / r["id"] / key
    src = ed.segments(r)[2]
    slots = [
        i
        for i, s in enumerate(src)
        if i and len(s.strip()) >= 16 and not s.startswith("http")
    ]
    if not slots:
        slots = [i for i, s in enumerate(src) if i and s.strip()] or [0]
    ja = np.load(path, allow_pickle=False)
    if ja.shape != (len(slots), 384) or not np.isfinite(ja).all():
        raise ValueError("Invalid source embedding file")
    covered = list(slots)
    # The historical cache excludes short fragments. Encode just those missing spans, so
    # a shifted two-word lyric can still be compared to both of its neighbours.
    cached = set(covered)
    missing = [i for i in range(len(src)) if i not in cached]

    def vectors(texts):
        return np.concatenate(
            [model.encode(texts[i : i + 16]) for i in range(0, len(texts), 16)]
        )

    if missing:
        ja = np.concatenate([ja, vectors([src[i] for i in missing])])
    ja = ja[np.argsort(covered + missing)]
    en = vectors(english)
    normalize = lambda m: m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)
    ja, en = normalize(ja), normalize(en)
    flags = []
    for i, s in enumerate(src):
        if len(s.strip()) < 3:
            continue
        a, b = max(0, i - 4), min(len(src), i + 5)
        sims = ja[a:b] @ en[i]
        best = int(sims.argmax()) + a
        aligned = float(sims[i - a])
        if src[best] != s and float(sims.max()) > max(0.48, aligned + 0.18):
            flags.append(dict(slot=i, nearer_slot=best, cosine=round(aligned, 3)))
    return dict(
        revision=revision,
        cached_slots=len(covered),
        supplemental_slots=len(missing),
        flags=flags,
    )
