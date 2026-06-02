# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "markitdown",
# ]
# ///
import argparse
import os
import sys
import tempfile
import urllib.request
import subprocess
from typing import BinaryIO, Any
from markitdown import MarkItDown, DocumentConverter, DocumentConverterResult, StreamInfo

class LocalAudioConverter(DocumentConverter):
    def __init__(self, whisper_path: str, model_path: str, threads: int = 4, no_gpu: bool = False, language: str = "en"):
        super().__init__()
        self.whisper_path = whisper_path
        self.model_path = model_path
        self.threads = threads
        self.no_gpu = no_gpu
        self.language = language

    def accepts(self, file_stream: BinaryIO, stream_info: StreamInfo, **kwargs: Any) -> bool:
        ext = (stream_info.extension or "").lower()
        return ext in [".wav", ".mp3", ".ogg", ".flac"]

    def convert(self, file_stream: BinaryIO, stream_info: StreamInfo, **kwargs: Any) -> DocumentConverterResult:
        ext = (stream_info.extension or "").lower()
        if not ext:
            ext = ".wav"  # Default fallback
            
        # Write stream to a temporary file
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
            tmp.write(file_stream.read())
            tmp_path = tmp.name
            
        try:
            # Build CLI command for whisperfile.exe
            cmd = [
                self.whisper_path,
                "-m", self.model_path,
                "-f", tmp_path,
                "-t", str(self.threads),
                "-l", self.language,
                "-np"  # Print only the transcription results
            ]
            if self.no_gpu:
                cmd.append("-ng")
                
            # Run the command and capture output
            result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
            
            if result.returncode != 0:
                error_msg = result.stderr.strip() or result.stdout.strip() or f"Exit code {result.returncode}"
                raise RuntimeError(f"Whisperfile transcription failed: {error_msg}")
                
            transcription = result.stdout.strip()
            
            # Format as simple Markdown document
            markdown_content = f"## Transcription\n\n{transcription}\n"
            return DocumentConverterResult(markdown_content)
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass

def download_model(model_path: str):
    url = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.en.bin"
    os.makedirs(os.path.dirname(model_path), exist_ok=True)
    print(f"Whisper model not found at: {model_path}")
    print("Downloading whisper model (base.en, ~142MB) from Hugging Face...")
    
    def report_hook(block_num, block_size, total_size):
        downloaded = block_num * block_size
        if total_size > 0:
            percent = min(100.0, downloaded * 100.0 / total_size)
            sys.stdout.write(f"\rDownloading: {percent:.2f}% ({downloaded / (1024*1024):.2f} MB / {total_size / (1024*1024):.2f} MB)")
        else:
            sys.stdout.write(f"\rDownloading: {downloaded / (1024*1024):.2f} MB")
        sys.stdout.flush()
        
    try:
        urllib.request.urlretrieve(url, model_path, reporthook=report_hook)
        print("\nDownload complete successfully.")
    except Exception as e:
        print(f"\nFailed to download whisper model: {e}")
        if os.path.exists(model_path):
            try:
                os.remove(model_path)
            except Exception:
                pass
        raise

def main():
    parser = argparse.ArgumentParser(description="Local MarkItDown Audio transcription via whisperfile")
    parser.add_argument("input", help="Path to input audio file (wav, mp3, ogg, flac)")
    parser.add_argument("-o", "--output", default="output.md", help="Output Markdown file name")
    parser.add_argument("-m", "--model", default=None, help="Path to whisper model (.bin file)")
    parser.add_argument("-t", "--threads", type=int, default=4, help="Number of threads (default: 4)")
    parser.add_argument("-ng", "--no-gpu", action="store_true", help="Disable GPU execution")
    parser.add_argument("-l", "--language", default="en", help="Language code (default: en, use 'auto' for auto-detect)")
    
    args = parser.parse_args()
    
    script_dir = os.path.dirname(os.path.abspath(__file__))
    
    # 1. Resolve whisperfile.exe path
    whisper_path = os.path.join(script_dir, "whisperfile.exe")
    if not os.path.exists(whisper_path):
        # Fallback to searching in system PATH
        import shutil
        found_whisper = shutil.which("whisperfile.exe") or shutil.which("whisperfile")
        if found_whisper:
            whisper_path = found_whisper
        else:
            print(f"Error: whisperfile.exe not found at {whisper_path} or in PATH.", file=sys.stderr)
            sys.exit(1)
            
    # 2. Resolve model path
    if args.model:
        model_path = os.path.abspath(args.model)
    else:
        model_path = os.path.join(script_dir, "models", "ggml-base.en.bin")
        
    # 3. Ensure model is present, download if needed
    if not os.path.exists(model_path):
        try:
            download_model(model_path)
        except Exception as e:
            print(f"Error: Model file is missing and download failed. {e}", file=sys.stderr)
            sys.exit(1)
            
    # Initialize MarkItDown and register custom local converter
    md = MarkItDown()
    audio_converter = LocalAudioConverter(
        whisper_path=whisper_path,
        model_path=model_path,
        threads=args.threads,
        no_gpu=args.no_gpu,
        language=args.language
    )
    md.register_converter(audio_converter)
    
    print(f"Processing '{args.input}' via local whisperfile...")
    try:
        result = md.convert(args.input)
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(result.text_content)
        print(f"Success. Saved transcription to {args.output}")
    except Exception as e:
        print(f"Extraction failed: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
