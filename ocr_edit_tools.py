#!/usr/bin/env python3
"""MCP server: edit tools for invisible OCR text in PDFs.

Tools:
  - edit_ocr_spans   Apply edited span text back to a PDF page
  - add_ocr_spans    Insert new invisible text spans onto a PDF page
"""

import ast
import asyncio
import os
import re

import fitz
from mcp.server import Server, InitializationOptions
from mcp.server.stdio import stdio_server
from mcp.types import Tool

server = Server("ocr-edit-tools")


def _next_path(base: str, ext: str) -> str:
    counter = 1
    while os.path.exists(f"{base}_{counter:03d}{ext}"):
        counter += 1
    return f"{base}_{counter:03d}{ext}"


def _output_path_for(pdf_path: str, page_num: int) -> str:
    base, _ = os.path.splitext(pdf_path)
    return _next_path(f"{base}_replaced_{page_num}", ".pdf")


def _parse_span_data(data: str) -> dict[tuple[int, int, int], str]:
    spans: dict[tuple[int, int, int], str] = {}
    for line in data.strip().splitlines():
        line = line.strip()
        if not line:
            continue
        m = re.match(r"b=(\d+) l=(\d+) s=(\d+).*?text=", line)
        if not m:
            continue
        b, l, s = int(m.group(1)), int(m.group(2)), int(m.group(3))
        text_part = line[m.end():]
        try:
            text = ast.literal_eval(text_part)
        except (ValueError, SyntaxError):
            text = text_part.strip().strip("'\"")
        spans[(b, l, s)] = text
    return spans


def _parse_add_spans(data: str) -> list[dict]:
    spans: list[dict] = []
    for line in data.strip().splitlines():
        line = line.strip()
        if not line:
            continue
        m = re.match(
            r"b=\d+ l=\d+ s=\d+\s+x=([\d.]+)\s+y=([\d.]+)\s+size=([\d.]+)\s+text=",
            line,
        )
        if not m:
            continue
        x = float(m.group(1))
        y = float(m.group(2))
        size = float(m.group(3))
        text_part = line[m.end():]
        try:
            text = ast.literal_eval(text_part)
        except (ValueError, SyntaxError):
            text = text_part.strip().strip("'\"")
        spans.append({"origin": (x, y), "size": size, "text": text})
    return spans


@server.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="edit_ocr_spans",
            description="Apply edited span text to a PDF's invisible text layer. The span_data must use the same format returned by read_ocr_spans. Spans are matched by (block, line, span) index. Only spans whose text differs from the original are updated. Adding or removing lines is not supported. Returns the path to the saved output PDF.",
            inputSchema={
                "type": "object",
                "properties": {
                    "pdf_path": {
                        "type": "string",
                        "description": "Path to the input PDF file",
                    },
                    "span_data": {
                        "type": "string",
                        "description": "Edited span data string (format from read_ocr_spans)",
                    },
                    "page_num": {
                        "type": "integer",
                        "description": "1-indexed page number (default 1)",
                        "default": 1,
                    },
                },
                "required": ["pdf_path", "span_data"],
            },
        ),
        Tool(
            name="add_ocr_spans",
            description="Insert new invisible text spans onto a PDF page. Accepts lines in read_ocr_spans format extended with x= coordinate. Format: b=0 l=0 s=0  x=50 y=28  size=20  text='Hello World'. The b/l/s indices are ignored — only x, y, size, and text are used. Returns the path to the saved PDF.",
            inputSchema={
                "type": "object",
                "properties": {
                    "pdf_path": {
                        "type": "string",
                        "description": "Path to the input PDF file",
                    },
                    "span_data": {
                        "type": "string",
                        "description": "One or more lines in add format: b=0 l=0 s=0  x=<x> y=<y>  size=<size>  text='...'",
                    },
                    "page_num": {
                        "type": "integer",
                        "description": "1-indexed page number (default 1)",
                        "default": 1,
                    },
                },
                "required": ["pdf_path", "span_data"],
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list:
    try:
        if name == "edit_ocr_spans":
            pdf_path = arguments["pdf_path"]
            span_data = arguments["span_data"]
            page_num = arguments.get("page_num", 1)
            txt_spans = _parse_span_data(span_data)
            doc = fitz.open(pdf_path)
            page = doc[page_num - 1]
            blocks = page.get_text("dict")["blocks"]
            redact_rects: list[fitz.Rect] = []
            new_spans: list[dict] = []
            for bi, block in enumerate(blocks):
                if block["type"] != 0:
                    continue
                for li, line_ in enumerate(block["lines"]):
                    for si, span in enumerate(line_["spans"]):
                        key = (bi, li, si)
                        text = txt_spans.get(key, span["text"])
                        redact_rects.append(fitz.Rect(span["bbox"]))
                        new_spans.append({
                            "origin": span["origin"],
                            "size": span["size"],
                            "text": text,
                        })
            for r in redact_rects:
                page.add_redact_annot(r, fill=None)
            page.apply_redactions(images=0, graphics=0, text=0)
            for sp in new_spans:
                if sp["text"]:
                    page.insert_text(
                        sp["origin"],
                        sp["text"],
                        fontsize=sp["size"],
                        fontname="helv",
                        color=(1, 1, 1),
                        render_mode=3,
                    )
            out_path = _output_path_for(pdf_path, page_num)
            doc.save(out_path, garbage=4, deflate=True)
            doc.close()
            return [{"type": "text", "text": out_path}]

        elif name == "add_ocr_spans":
            pdf_path = arguments["pdf_path"]
            span_data = arguments["span_data"]
            page_num = arguments.get("page_num", 1)
            new_spans = _parse_add_spans(span_data)
            doc = fitz.open(pdf_path)
            page = doc[page_num - 1]
            for sp in new_spans:
                if sp["text"]:
                    page.insert_text(
                        sp["origin"],
                        sp["text"],
                        fontsize=sp["size"],
                        fontname="helv",
                        color=(1, 1, 1),
                        render_mode=3,
                    )
            out_path = _output_path_for(pdf_path, page_num)
            doc.save(out_path, garbage=4, deflate=True)
            doc.close()
            return [{"type": "text", "text": out_path}]

        else:
            raise ValueError(f"Unknown tool: {name}")

    except Exception as e:
        return [{"type": "text", "text": f"An error occurred: {str(e)}"}]


async def main():
    async with stdio_server() as (read, write):
        await server.run(
            read,
            write,
            InitializationOptions(
                server_name="ocr-edit-tools",
                server_version="1.0.0",
                capabilities={},
            ),
        )


if __name__ == "__main__":
    asyncio.run(main())
