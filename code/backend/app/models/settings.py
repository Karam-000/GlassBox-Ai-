from sqlalchemy import Column, String
from app.core.database import Base

class SystemSetting(Base):
    __tablename__ = "system_settings"

    key = Column(String, primary_key=True)
    value = Column(String, nullable=False)
    value_type = Column(String, nullable=False) # 'int', 'float', 'string'
    description = Column(String) # Tooltip text for frontend