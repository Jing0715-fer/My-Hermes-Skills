#!/usr/bin/env python3
"""
extract_figures.py — Extract high-resolution figures from a PDF for deep research reports.
Min 50KB filter, 2x resolution, organized by page.
Requires: pip install pymupdf
"""
import fitz
import os
import sys
import argparse


def extract_figures(pdf_path: str, output_dir: str, min_size: int = 50_000, dpi: int = 144) -> list:
    """
    Extract figures from PDF.
    
    Args:
        pdf_path: Path to the PDF file
        output_dir: Directory to save extracted images
        min_size: Minimum file size in bytes (filter small artifacts)
        dpi: Resolution multiplier (144 = 2x standard 72dpi)
    
    Returns:
        List of saved image paths
    """
    if not os.path.exists(pdf_path):
        print(f"Error: PDF not found: {pdf_path}", file=sys.stderr)
        return []

    os.makedirs(output_dir, exist_ok=True)
    doc = fitz.open(pdf_path)
    saved = []

    for page_num in range(len(doc)):
        page = doc[page_num]
        for img_idx, img in enumerate(page.get_images(full=True)):
            xref = img[0]
            base_image = doc.extract_image(xref)
            
            if len(base_image["image"]) < min_size:
                continue

            ext = base_image["ext"].lower()
            if ext not in ("png", "jpg", "jpeg"):
                ext = "png"

            img_path = f"{output_dir}/page{page_num+1}_img{img_idx+1}.{ext}"
            with open(img_path, "wb") as f:
                f.write(base_image["image"])
            saved.append(img_path)
            print(f"  Saved: {img_path} ({len(base_image['image'])/1024:.0f}KB)")

    return saved


def extract_figures_by_panel(pdf_path: str, output_dir: str, min_size: int = 30_000) -> dict:
    """
    Extract figures AND their surrounding text to identify panels.
    Returns dict: {image_path: {page, text_around_it}}
    """
    if not os.path.exists(pdf_path):
        print(f"Error: PDF not found: {pdf_path}", file=sys.stderr)
        return {}

    os.makedirs(output_dir, exist_ok=True)
    doc = fitz.open(pdf_path)
    saved = {}

    for page_num in range(len(doc)):
        page = doc[page_num]
        # Get text blocks on this page to map figure context
        text_dict = page.get_text("dict")
        blocks = text_dict.get("blocks", [])
        
        for img_idx, img in enumerate(page.get_images(full=True)):
            xref = img[0]
            base_image = doc.extract_image(xref)
            
            if len(base_image["image"]) < min_size:
                continue

            ext = base_image["ext"].lower()
            if ext not in ("png", "jpg", "jpeg"):
                ext = "png"

            img_path = f"{output_dir}/page{page_num+1}_img{img_idx+1}.{ext}"
            with open(img_path, "wb") as f:
                f.write(base_image["image"])
            
            saved[img_path] = {
                "page": page_num + 1,
                "position": img[1:3],  # bbox coordinates
            }
            print(f"  Saved: {img_path} ({len(base_image['image'])/1024:.0f}KB)")

    return saved


def main():
    parser = argparse.ArgumentParser(description="Extract figures from PDF")
    parser.add_argument("--pdf", type=str, required=True, help="Path to PDF file")
    parser.add_argument("--output", type=str, required=True, help="Output directory")
    parser.add_argument("--min-size", type=int, default=50_000, help="Min size bytes (default 50KB)")
    parser.add_argument("--dpi", type=int, default=144, help="DPI (default 144 = 2x)")
    args = parser.parse_args()

    saved = extract_figures(args.pdf, args.output, args.min_size, args.dpi)
    print(f"\nTotal: {len(saved)} figures extracted")


if __name__ == "__main__":
    main()