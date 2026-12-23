# Page reading, for the layout study

Reads a PDF page by page, describes each page in numbers, and names its layout: `text`, `table-heavy`,
`figure-heavy`, `scanned` or `mixed`. The small-model study trains on these labels
([results](../results/layout_qlora_2026-10-01.md), [ADR-0012](../docs/adr/0012-slm-cascade.md)).

| File | Job |
|---|---|
| `parse.py` | PDF to text, tables and images, with an OCR fallback |
| `layout_labels.py` | Page numbers, and the free label from a fixed rule |
| `layout_router.py` | Three routers behind one interface: rules, a small model, a large model |
| `state.py`, `storage.py`, `config.py` | Typed records, local disk or S3, settings |

```bash
pip install -r ingestion/requirements.txt
pytest ingestion/tests
python -m eval.layout_eval --fake
```

The full document pipeline for the old chatbot was removed on 23 Dec 2026. It is still in the
[history](https://github.com/hemantsadhwani/yantra-research-lab/tree/75049ee/ingestion).
