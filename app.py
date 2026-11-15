import os
import threading
import uuid
from pathlib import Path

from flask import Flask, render_template, request, jsonify
from docling.backend.docling_parse_v4_backend import DoclingParseV4DocumentBackend
from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
from docling.datamodel.base_models import ConversionStatus, InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions, VlmPipelineOptions
from docling.datamodel import vlm_model_specs
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.pipeline.vlm_pipeline import VlmPipeline

app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = Path(__file__).parent / "uploads"
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50 MB

ALLOWED_EXTENSIONS = {
    "pdf", "png", "jpg", "jpeg", "tiff", "tif",
    "docx", "pptx", "xlsx", "html", "htm", "md", "txt",
}

ACCELERATOR = AcceleratorOptions(
    num_threads=8,
    device=AcceleratorDevice.MPS,
)

_converters = {}
_converters_lock = threading.Lock()


def get_converter(mode: str) -> DocumentConverter:
    """Lazily build one converter per mode (VLM downloads its model on first use)."""
    with _converters_lock:
        if mode in _converters:
            return _converters[mode]

        if mode == "vlm":
            # SmolDocling via MLX: best quality on scanned/complex docs,
            # hardware-accelerated on Apple Silicon.
            vlm_options = VlmPipelineOptions(
                vlm_options=vlm_model_specs.SMOLDOCLING_MLX,
            )
            converter = DocumentConverter(
                format_options={
                    InputFormat.PDF: PdfFormatOption(
                        pipeline_cls=VlmPipeline,
                        pipeline_options=vlm_options,
                    ),
                }
            )
        else:
            # docling-parse v4 + MPS threads: fastest high-quality path for
            # digital PDFs. OCR auto-triggers only on bitmap areas.
            pdf_options = PdfPipelineOptions(
                do_ocr=True,
                accelerator_options=ACCELERATOR,
            )
            converter = DocumentConverter(
                format_options={
                    InputFormat.PDF: PdfFormatOption(
                        backend=DoclingParseV4DocumentBackend,
                        pipeline_options=pdf_options,
                    ),
                }
            )

        _converters[mode] = converter
        return converter


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload():
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files["file"]
    if file.filename == "" or not file.filename:
        return jsonify({"error": "No file selected"}), 400

    if not allowed_file(file.filename):
        return jsonify({"error": f"Unsupported file type. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}"}), 400

    mode = request.form.get("mode", "standard")
    if mode not in ("standard", "vlm"):
        return jsonify({"error": f"Unknown mode: {mode}"}), 400

    # Save with unique name to avoid collisions
    ext = file.filename.rsplit(".", 1)[1].lower()
    safe_name = f"{uuid.uuid4().hex}.{ext}"
    filepath = app.config["UPLOAD_FOLDER"] / safe_name
    file.save(filepath)

    try:
        converter = get_converter(mode)
        result = converter.convert(str(filepath))

        if result.status == ConversionStatus.SUCCESS:
            markdown = result.document.export_to_markdown()
            return jsonify({
                "status": "success",
                "filename": file.filename,
                "mode": mode,
                "markdown": markdown,
            })
        elif result.status == ConversionStatus.PARTIAL_SUCCESS:
            markdown = result.document.export_to_markdown()
            return jsonify({
                "status": "partial",
                "filename": file.filename,
                "mode": mode,
                "markdown": markdown,
                "warning": "Some parts of the document could not be fully converted.",
            })
        else:
            return jsonify({"error": "Conversion failed"}), 500

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        filepath.unlink(missing_ok=True)


if __name__ == "__main__":
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    app.run(debug=True, port=5050)
