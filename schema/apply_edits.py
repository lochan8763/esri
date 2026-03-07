from pydantic import BaseModel
from typing import List, Dict, Optional


class Feature(BaseModel):
    attributes: Dict


class ApplyEditsRequest(BaseModel):
    adds: Optional[List[Feature]] = []
    updates: Optional[List[Feature]] = []
    deletes: Optional[List[int]] = []
