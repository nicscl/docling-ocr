import os
import uuid
from pathlib import Path

from flask import Flask, render_template, request, jsonify
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.datamodel.base_models import InputFormat, ConversionStatus

app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = Path(__file__).parent / "uploads"
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50 MB

ALLOWED_EXTENSIONS = {
    "pdf", "png", "jpg", "jpeg", "tiff", "tif",
    "docx", "pptx", "xlsx", "html", "htm", "md", "txt",
}

# Initialize converter once (models load on first use)
pdf_options = PdfPipelineOptions(
    do_ocr=True,
    force_full_page_ocr=True,
)
converter = DocumentConverter(
    format_options={
        InputFormat.PDF: PdfFormatOption(pipeline_options=pdf_options),
    }
)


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

    # Save with unique name to avoid collisions
    ext = file.filename.rsplit(".", 1)[1].lower()
    safe_name = f"{uuid.uuid4().hex}.{ext}"
    filepath = app.config["UPLOAD_FOLDER"] / safe_name
    file.save(filepath)

    try:
        result = converter.convert(str(filepath))

        if result.status == ConversionStatus.SUCCESS:
            markdown = result.document.export_to_markdown()
            return jsonify({
                "status": "success",
                "filename": file.filename,
                "markdown": markdown,
            })
        elif result.status == ConversionStatus.PARTIAL_SUCCESS:
            markdown = result.document.export_to_markdown()
            return jsonify({
                "status": "partial",
                "filename": file.filename,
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
