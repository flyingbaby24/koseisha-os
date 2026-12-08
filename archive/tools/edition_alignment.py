"""Bilingual alignment checks over the existing local Thought Map embeddings."""

import argparse
from difflib import SequenceMatcher
import os
from pathlib import Path
import sys
import numpy as np
import common
import editions


def check(ids, directory):
    sys.path.insert(0, str(common.REPO / "10_ThoughtMap" / "web"))
    from api.query_encoder import OnnxQueryEncoder

    encoder = OnnxQueryEncoder(
        directory / "model.onnx",
        directory / "tokenizer.json",
        tokenizer_kind="tokenizers",
    )
    result = {}
    for nid in ids:
        r = editions.article(nid)
        d = common.read_json(editions.EDITIONS / (nid + ".json"))
        if not d or d["source_hash"] != r["source_hash"]:
            continue
        src = editions.segments(r)[2]

        def encode(lines):
            v = np.concatenate(
                [encoder.encode(lines[i : i + 16]) for i in range(0, len(lines), 16)]
            )
            return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)

        a = encode(src)
        z = encode(d["en"])
        flags = []
        for i, s in enumerate(src):
            if len(s.strip()) < 3:
                continue
            start = max(0, i - 4)
            end = min(len(src), i + 5)
            sims = a[start:end] @ z[i]
            best = start + int(sims.argmax())
            score = float(sims[i - start])
            if src[best] != s and max(sims) > max(0.48, score + 0.18):
                flags.append(
                    dict(slot=i, lang="en", nearer_source=best, cosine=round(score, 3))
                )
            if d["ja"][i] != s:
                sims = [
                    SequenceMatcher(None, d["ja"][i], x).ratio() for x in src[start:end]
                ]
                best = start + int(np.argmax(sims))
                if src[best] != s and max(sims) > max(0.63, sims[i - start] + 0.18):
                    flags.append(
                        dict(
                            slot=i,
                            lang="ja",
                            nearer_source=best,
                            ratio=round(sims[i - start], 3),
                        )
                    )
        result[nid] = dict(
            source_hash=r["source_hash"],
            edition_hash=editions.digest([d["ja"], d["en"]]),
            flags=flags,
        )
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument(
        "--encoder",
        type=Path,
        default=os.environ.get(
            "JINN_ENCODER",
            "D:/AI/Shared/Models/Embedding/paraphrase-multilingual-MiniLM-L12-v2-onnx",
        ),
    )
    p.add_argument("ids", nargs="*")
    a = p.parse_args()
    result = check(a.ids or common.read_json(editions.POLICY)["pilot"], a.encoder)
    editions.atomic(editions.CACHE / "alignment.json", result)
    print({k: len(v["flags"]) for k, v in result.items()})
