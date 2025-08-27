from tortoise import fields, models
from tortoise.contrib.pydantic import pydantic_model_creator

class ScrapedData(models.Model):
    id = fields.IntField(pk=True)
    source_url = fields.CharField(max_length=500)
    data = fields.JSONField()  # Stores raw JSON data
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)
    processed = fields.BooleanField(default=False)
    processing_result = fields.JSONField(null=True)

    class Meta:
        table = "scraped_data"

ScrapedData_Pydantic = pydantic_model_creator(ScrapedData)