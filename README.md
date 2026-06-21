# OCR PDF Tools — MCP Servers

MCP tools for editing invisible OCR text in PDFs.
OCR has come a long way in recent years but it's not perfect.
Handling huge libraries is hard.
Let your AI agent handle replacing "he110" to hello with MCP tools that respect the invisible text layer over images in PDF without accidentally adding other layers, visible text blocks or ducking up in any other way.

## Servers

### `ocr_read_tools.py`
| Tool | Description |
|---|---|
| `read_ocr_spans` | Extract invisible text spans from a PDF page (returns string) |
| `export_ocr_spans` | Extract invisible text spans to a `.txt` file |
| `extract_page_image` | Render a PDF page to a PNG image (for vision-capable agents) |

### `ocr_edit_tools.py`
| Tool | Description |
|---|---|
| `edit_ocr_spans` | Apply edited span text back to a PDF page |
| `add_ocr_spans` | Insert new invisible text spans onto a PDF page |

## Output files

Every output call creates a new file with an auto-incrementing counter — nothing is ever overwritten.

| Tool | Pattern | Example |
|---|---|---|
| `export_ocr_spans` | `{stem}_page{N}_001.txt` | `report_page1_001.txt` |
| `extract_page_image` | `{stem}_page{N}_001.png` | `report_page1_001.png` |
| `edit_ocr_spans` | `{stem}_replaced_{N}_001.pdf` | `report_replaced_1_001.pdf` |
| `add_ocr_spans` | `{stem}_replaced_{N}_001.pdf` | `report_replaced_1_001.pdf` |

Two separate counter families: `page` (exports/images) and `replaced` (edits/adds).

## Workflow

1. **Read** — `read_ocr_spans("input.pdf", page_num=1)` returns one line per span:
   ```
   b=0 l=0 s=0  y=28  size=20  text='Hello World'
   ```
2. **Edit** — Modify the `text='...'` values in the returned string.
3. **Apply** — `edit_ocr_spans("input.pdf", edited_string, page_num=1)` writes `{stem}_replaced_{1}_001.pdf`.

**Add new spans** — `add_ocr_spans` uses the same format with `x=` added:
```
b=0 l=0 s=0  x=50 y=28  size=20  text='Brand new text'
```

For vision agents: use `extract_page_image` to view the page and spot OCR errors.

## Usage

```bash
pip install -r requirements.txt

python ocr_read_tools.py   # exposes read_ocr_spans, export_ocr_spans, extract_page_image
python ocr_edit_tools.py   # exposes edit_ocr_spans, add_ocr_spans
```

... or just copy the files into your existing setup.
