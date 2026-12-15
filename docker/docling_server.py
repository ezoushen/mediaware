"""Use native PDF text and embedded pictures without loading OCR or layout models."""

import uvicorn
from docling.datamodel.backend_options import PdfBackendOptions
from docling.datamodel.pipeline_options import NativePdfPipelineOptions
from docling.document_converter import PdfFormatOption
from docling.pipeline.native_pdf_pipeline import NativePdfPipeline
from docling_serve.app import create_app
from docling_serve.orchestrator_factory import get_async_orchestrator


def native_pdf(request):
    return PdfFormatOption(
        pipeline_cls=NativePdfPipeline,
        pipeline_options=NativePdfPipelineOptions(),
        backend_options=PdfBackendOptions(include_bitmap_images=True),
    )


if __name__ == "__main__":
    get_async_orchestrator().cm.get_pdf_pipeline_opts = native_pdf
    uvicorn.run(create_app(), host="0.0.0.0", port=5001)
