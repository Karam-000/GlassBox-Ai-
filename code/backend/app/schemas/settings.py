from pydantic import BaseModel, Field

class SettingResponse(BaseModel):
    key: str
    value: str
    value_type: str
    description: str | None

    class Config:
        from_attributes = True

class SettingUpdate(BaseModel):
    value: str
