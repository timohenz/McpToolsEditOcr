#!/usr/bin/env python3
"""MCP server: read/extract tools for invisible OCR text in PDFs.

Tools:
  - read_ocr_spans       Extract invisible text spans from a PDF page (returns string)
  - export_ocr_spans     Extract invisible text spans to a .txt file
  - extract_page_image   Render a PDF page to a PNG image
"""

import asyncio
import os

import fitz
from mcp.server import Server, InitializationOptions
from mcp.server.stdio import stdio_server
from mcp.types import Tool

server = Server("ocr-read-tools")


def _next_path(base: str, ext: str) -> str:
    counter = 1
    while os.path.exists(f"{base}_{counter:03d}{ext}"):
        counter += 1
    return f"{base}_{counter:03d}{ext}"


def _span_lines(page) -> list[str]:
    lines: list[str] = []
    for bi, block in enumerate(page.get_text("dict")["blocks"]):
        if block["type"] != 0:
            continue
        for li, line_ in enumerate(block["lines"]):
            for si, span in enumerate(line_["spans"]):
                lines.append(
                    f"b={bi} l={li} s={si}  "
                    f"y={span['bbox'][1]:.0f}  "
                    f"size={span['size']:.0f}  "
                    f"text={span['text']!r}"
                )
    return lines


@server.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="read_ocr_spans",
            description="Read invisible OCR text spans from a PDF page. Returns one line per span with block/line/span indices, y-position, font size, and quoted text. Edit the text values and pass the result to edit_ocr_spans.",
            inputSchema={
                "type": "object",
                "properties": {
                    "pdf_path": {
                        "type": "string",
                        "description": "Path to the input PDF file",
                    },
                    "page_num": {
                        "type": "integer",
                        "description": "1-indexed page number (default 1)",
                        "default": 1,
                    },
                },
                "required": ["pdf_path"],
            },
        ),
        Tool(
            name="export_ocr_spans",
            description="Export invisible OCR text spans from a PDF page to a .txt file. Returns the path to the written .txt file ({stem}_page{N}_001.txt). Each call creates a new file with an incremented counter. The file can be edited and passed back via edit_ocr_spans.",
            inputSchema={
                "type": "object",
                "properties": {
                    "pdf_path": {
                        "type": "string",
                        "description": "Path to the input PDF file",
                    },
                    "page_num": {
                        "type": "integer",
                        "description": "1-indexed page number (default 1)",
                        "default": 1,
                    },
                },
                "required": ["pdf_path"],
            },
        ),
        Tool(
            name="extract_page_image",
            description="Render a PDF page to a PNG image file. Useful for agents with vision capabilities to see the page and compare against OCR text. Returns the path to the saved PNG file.",
            inputSchema={
                "type": "object",
                "properties": {
                    "pdf_path": {
                        "type": "string",
                        "description": "Path to the input PDF file",
                    },
                    "page_num": {
                        "type": "integer",
                        "description": "1-indexed page number (default 1)",
                        "default": 1,
                    },
                    "dpi": {
                        "type": "integer",
                        "description": "Resolution in DPI (default 200). Higher = sharper but larger file.",
                        "default": 200,
                    },
                },
                "required": ["pdf_path"],
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list:
    try:
        if name == "read_ocr_spans":
            pdf_path = arguments["pdf_path"]
            page_num = arguments.get("page_num", 1)
            doc = fitz.open(pdf_path)
            page = doc[page_num - 1]
            lines = _span_lines(page)
            doc.close()
            return [{"type": "text", "text": "\n".join(lines)}]

        elif name == "export_ocr_spans":
            pdf_path = arguments["pdf_path"]
            page_num = arguments.get("page_num", 1)
            doc = fitz.open(pdf_path)
            page = doc[page_num - 1]
            lines = _span_lines(page)
            doc.close()
            base, _ = os.path.splitext(pdf_path)
            out_path = _next_path(f"{base}_page{page_num}", ".txt")
            with open(out_path, "w") as f:
                f.write("\n".join(lines) + "\n")
            return [{"type": "text", "text": out_path}]

        elif name == "extract_page_image":
            pdf_path = arguments["pdf_path"]
            page_num = arguments.get("page_num", 1)
            dpi = arguments.get("dpi", 200)
            doc = fitz.open(pdf_path)
            page = doc[page_num - 1]
            pix = page.get_pixmap(dpi=dpi)
            base, _ = os.path.splitext(pdf_path)
            out_path = _next_path(f"{base}_page{page_num}", ".png")
            pix.save(out_path)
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
                server_name="ocr-read-tools",
                server_version="1.0.0",
                capabilities={},
            ),
        )


if __name__ == "__main__":
    asyncio.run(main())
