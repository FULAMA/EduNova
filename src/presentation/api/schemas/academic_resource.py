from pydantic import BaseModel


class AcademicResourceItemResponse(BaseModel):
    title: str
    url: str
    excerpt: str


class AcademicResourceSearchResponse(BaseModel):
    query: str
    source: str
    source_url: str
    license_name: str
    license_url: str
    resources: list[AcademicResourceItemResponse]
