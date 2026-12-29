from pydantic import PositiveInt, model_validator
from .common import DocumentRef


class Evidence(DocumentRef):
    id: str
    page_number: PositiveInt | None = None
    paragraph_number: PositiveInt | None = None
    original_text: str
    verified: bool = False

    @model_validator(mode="after")
    def one_reference(self):
        if (self.page_number is None) == (self.paragraph_number is None):
            raise ValueError("Specify either a PDF page or a DOCX paragraph.")
        return self
