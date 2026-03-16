"""Project settings for Thesis Guard."""

import os
from dataclasses import dataclass


@dataclass
class Settings:
    """Basic runtime settings."""

    app_name: str = "Thesis Guard"
    use_mock_nova: bool = os.getenv("NOVA_USE_MOCK", "false").lower() == "true"
    aws_region: str = os.getenv("AWS_REGION", "us-east-1")
    nova_model_id: str = os.getenv("NOVA_MODEL_ID", "us.amazon.nova-lite-v1:0")


settings = Settings()
