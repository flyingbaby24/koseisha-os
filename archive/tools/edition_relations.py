"""Propose and verify passage pairs with the existing Thought Map encoder."""

import argparse
import os
import sys
import tempfile
from pathlib import Path

import common
import editions

KINDS = {
    "same_topic",
    "develops",
    "supplements",
    "criticizes",
    "opposes",
    "applies",
    "requires",
    "follows",
}
OUTPUT = common.CONTENT / "edition-relations.json"


def analyze(ids, directory, stop=lambda: False, prepare=False):
    import numpy as np

    sys.path.insert(0, str(common.REPO / "10_ThoughtMap" / "web"))
    from api.query_encoder import OnnxQueryEncoder, encoder_manifest

    info = encoder_manifest(directory)
    encoder = OnnxQueryEncoder(
        directory / "model.onnx",
        directory / "tokenizer.json",
        info["model_id"],
        tokenizer_kind="tokenizers",
    )
    records = {nid: editions.article(nid) for nid in sorted(set(ids))}
    rows = []
    vectors = []
    for nid, r in records.items():
        slots = editions.segments(r)[2]
        # Keep evidence as an exact source passage, not an inferred synopsis.
        group = [
            (nid, i, s)
            for i, s in enumerate(slots)
            if i and len(s.strip()) >= 16 and not s.startswith("http")
        ]
        if not group:
            # Some lyrics consist entirely of short lines. Preserve line boundaries.
            group = [(nid, i, s) for i, s in enumerate(slots) if i and s.strip()] or [
                (nid, 0, slots[0])
            ]
        rows.extend(group)
        folder = editions.CACHE / "embedding" / nid
        cache = folder / (
            editions.digest([r["source_hash"], info["revision"], 1]) + ".npy"
        )
        if not cache.exists():
            chunks = []
            for start in range(0, len(group), 16):
                if stop():
                    raise InterruptedError("関係解析を中断しました")
                chunks.append(encoder.encode([x[2] for x in group[start : start + 16]]))
            folder.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=folder, delete=False) as f:
                np.save(f, np.concatenate(chunks), allow_pickle=False)
            os.replace(f.name, cache)
        if not prepare:
            vectors.append(np.load(cache, allow_pickle=False))
    if prepare:
        return len(rows)
    if not vectors:
        raise ValueError("No source passages")
    mat = np.concatenate(vectors).astype(np.float32)
    mat /= np.maximum(np.linalg.norm(mat, axis=1, keepdims=True), 1e-9)
    groups = {}
    for i, (nid, slot, text) in enumerate(rows):
        groups.setdefault(nid, []).append(i)
    names = list(groups)
    centers = np.stack([mat[indices].mean(axis=0) for indices in groups.values()])
    centers /= np.maximum(np.linalg.norm(centers, axis=1, keepdims=True), 1e-9)
    neighbors = centers @ centers.T
    best = {}
    for i, nid in enumerate(names):
        if stop():
            raise InterruptedError("関係解析を中断しました")
        for j in np.argsort(-neighbors[i])[:5]:
            other = names[j]
            key = tuple(sorted((nid, other)))
            if nid == other or key in best:
                continue
            left = groups[nid]
            right = groups[other]
            block = mat[left] @ mat[right].T
            a, b = np.unravel_index(block.argmax(), block.shape)
            ai, bi = left[a], right[b]
            if block[a, b] >= 0.52 and rows[ai][2].strip() != rows[bi][2].strip():
                best[key] = (float(block[a, b]), ai, bi)
    selected = {}
    for nid in records:
        options = sorted(((v, k) for k, v in best.items() if nid in k), reverse=True)
        if options:
            selected[options[0][1]] = options[0][0]
    old = common.read_json(OUTPUT, {"edges": []})
    selected_ids = set(records)
    edges = [
        e
        for e in old["edges"]
        if e.get("review") in {"quality", "owner"}
        or not {e["source"], e["target"]} <= selected_ids
    ]
    p = common.read_json(editions.POLICY)
    for (left, right), (score, a, b) in sorted(selected.items()):
        if stop():
            raise InterruptedError("関係解析を中断しました")
        source, i, s = rows[a]
        target, j, t = rows[b]
        if any({e["source"], e["target"]} == {source, target} for e in edges):
            continue
        context = []
        for nid, slot in [(source, i), (target, j)]:
            words = editions.segments(records[nid])[2]
            context.append(
                {
                    "title": words[0],
                    "before": words[max(1, slot - 1) : slot],
                    "passage": words[slot],
                    "after": words[slot + 1 : slot + 2],
                }
            )
        cache = (
            editions.CACHE
            / "relations"
            / (editions.digest([p["model"], context, "pairs-v2"]) + ".json")
        )
        result = common.read_json(cache)
        if not result:
            schema = editions.shape(
                {
                    "type": {"type": "string", "enum": sorted(KINDS | {"none"})},
                    "reason": editions.TEXT,
                }
            )
            result = editions.infer(
                p["model"],
                "Compare the two passages in the supplied context. Source to target. Choose none for boilerplate, superficial word overlap or unclear claims. Same_topic needs a specific common question. Do not infer intentions, causal influence, or chronology. Reserve develops, criticizes, opposes, applies, requires and follows for an explicit reference. Give one short Japanese reason.",
                context,
                schema,
            )
            editions.atomic(cache, result)
        if result["type"] == "none":
            continue
        edges.append(
            dict(
                source=source,
                target=target,
                source_hash=records[source]["source_hash"],
                target_hash=records[target]["source_hash"],
                source_slot=i,
                target_slot=j,
                type=result["type"],
                reason=result["reason"],
                cosine=round(score, 4),
                review="machine",
            )
        )
    editions.atomic(
        OUTPUT,
        dict(
            encoder=info["model_id"],
            revision=info["revision"],
            model=p["model"],
            edges=edges,
        ),
    )
    return len(edges)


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
    p.add_argument(
        "--prepare", action="store_true", help="Cache source embeddings only"
    )
    opts = p.parse_args()
    ids = opts.ids or common.read_json(editions.POLICY)["pilot"]
    if opts.prepare:
        print(analyze(ids, opts.encoder, prepare=True))
    else:
        with common.import_lock():
            print(analyze(ids, opts.encoder))
