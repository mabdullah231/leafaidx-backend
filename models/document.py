from tortoise import fields
from tortoise.models import Model
from enum import Enum
class DocumentType(str, Enum):
    FILE = "file"

class Document(Model):
    id = fields.IntField(pk=True)
    name = fields.CharField(max_length=255)
    status = fields.BooleanField(default=True)
    path = fields.TextField(null =True)
    type = fields.CharEnumField(enum_type=DocumentType, max_length=30, default=DocumentType.FILE)  
    updated_at = fields.DatetimeField(auto_now=True)
    

   