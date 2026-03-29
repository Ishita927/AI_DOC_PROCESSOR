class DocumentProcessingError(Exception):
    """Raised when document extraction/processing fails."""


class UnsupportedDocumentTypeError(DocumentProcessingError):
    """Raised when the uploaded document type can't be processed."""

