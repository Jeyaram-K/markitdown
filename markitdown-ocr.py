# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "markitdown",
#     "markitdown-ocr",
#     "openai",
#     "Pillow",
# ]
# ///
import argparse
import sys
from markitdown import MarkItDown
from openai import OpenAI
from PIL import Image

# Prevent DecompressionBombWarning for large images
Image.MAX_IMAGE_PIXELS = None

def main():
    parser = argparse.ArgumentParser(description="Local MarkItDown OCR via llama.cpp")
    parser.add_argument("input", help="Path to input PDF")
    parser.add_argument("-o", "--output", default="output.md", help="Output Markdown file name")
    parser.add_argument("--port", default="8080", help="Port for llama-server (default: 8080)")
    
    args = parser.parse_args()
    
    # Force the OpenAI client to talk to your local llama.cpp server
    client = OpenAI(base_url=f"http://localhost:{args.port}/v1", api_key="local-key")
    
    # Initialize MarkItDown properly so it actually runs the OCR plugin
    md = MarkItDown(enable_plugins=True, llm_client=client, llm_model="local-vlm")
    
    print(f"Processing '{args.input}' via local VLM on port {args.port}...")
    try:
        result = md.convert(args.input)
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(result.text_content)
        print(f"Success. Saved to {args.output}")
    except Exception as e:
        print(f"Extraction failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()