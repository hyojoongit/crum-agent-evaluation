"""Configuration management"""

import os
import yaml
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional, Dict, Any
from dotenv import load_dotenv

# Load .env file
load_dotenv()


@dataclass
class APIConfig:
    """API configuration"""
    openai_key: str
    model: str = "gpt-4o-mini"
    max_retries: int = 3
    retry_delay: float = 1.0


@dataclass
class OmniParserConfig:
    """OmniParser configuration"""
    model_path: str = "weights/icon_detect/model.pt"
    caption_model_path: str = "weights/icon_caption_florence"
    box_threshold: float = 0.03
    iou_threshold: float = 0.7
    batch_size: int = 8


@dataclass
class BrowserConfig:
    """Browser configuration"""
    browser_type: str = "chromium"  # chromium, firefox, or webkit
    headless: bool = False
    viewport_width: int = 1280
    viewport_height: int = 720
    timeout: int = 30000


@dataclass
class AutomationConfig:
    """Automation configuration"""
    max_steps: int = 10
    auto_close: bool = False
    results_dir: str = "poc_results/agent"


@dataclass
class OCRConfig:
    """OCR configuration"""
    text_threshold: float = 0.8
    cleanup_enabled: bool = True


@dataclass
class VisionConfig:
    """Vision configuration"""
    image_detail: str = "low"  # low, high, auto
    output_coord_in_ratio: bool = False


@dataclass
class Config:
    """Main configuration"""
    api: APIConfig
    omniparser: OmniParserConfig
    browser: BrowserConfig
    automation: AutomationConfig
    ocr: OCRConfig
    vision: VisionConfig

    @classmethod
    def from_yaml(cls, yaml_path: Optional[str] = None) -> 'Config':
        """
        Load configuration from YAML file.

        Args:
            yaml_path: Path to YAML config file (default: config.yaml)

        Returns:
            Config instance
        """
        if yaml_path is None:
            yaml_path = Path(__file__).parent.parent.parent / "config.yaml"

        # Load YAML
        if Path(yaml_path).exists():
            with open(yaml_path, 'r') as f:
                data = yaml.safe_load(f) or {}
        else:
            data = {}

        # Substitute environment variables
        data = cls._substitute_env_vars(data)

        # Create config objects
        api_config = APIConfig(
            openai_key=data.get('api', {}).get('openai_key', os.getenv('OPENAI_API_KEY', '')),
            model=data.get('api', {}).get('model', 'gpt-4o-mini'),
            max_retries=data.get('api', {}).get('max_retries', 3),
            retry_delay=data.get('api', {}).get('retry_delay', 1.0)
        )

        omniparser_config = OmniParserConfig(
            **data.get('omniparser', {})
        )

        browser_data = data.get('browser', {})
        viewport = browser_data.get('viewport', {})
        browser_config = BrowserConfig(
            browser_type=browser_data.get('browser_type', 'chromium'),
            headless=browser_data.get('headless', False),
            viewport_width=viewport.get('width', 1280),
            viewport_height=viewport.get('height', 720),
            timeout=browser_data.get('timeout', 30000)
        )

        automation_config = AutomationConfig(
            **data.get('automation', {})
        )

        ocr_config = OCRConfig(
            **data.get('ocr', {})
        )

        vision_config = VisionConfig(
            **data.get('vision', {})
        )

        return cls(
            api=api_config,
            omniparser=omniparser_config,
            browser=browser_config,
            automation=automation_config,
            ocr=ocr_config,
            vision=vision_config
        )

    @classmethod
    def from_defaults(cls) -> 'Config':
        """Create configuration with default values."""
        return cls(
            api=APIConfig(openai_key=os.getenv('OPENAI_API_KEY', '')),
            omniparser=OmniParserConfig(),
            browser=BrowserConfig(),
            automation=AutomationConfig(),
            ocr=OCRConfig(),
            vision=VisionConfig()
        )

    @staticmethod
    def _substitute_env_vars(data: Any) -> Any:
        """Recursively substitute ${VAR} with environment variables."""
        if isinstance(data, dict):
            return {k: Config._substitute_env_vars(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [Config._substitute_env_vars(item) for item in data]
        elif isinstance(data, str) and data.startswith('${') and data.endswith('}'):
            var_name = data[2:-1]
            return os.getenv(var_name, data)
        return data

    def override(self, **kwargs) -> 'Config':
        """
        Override configuration values.

        Args:
            **kwargs: Key-value pairs to override (e.g., max_steps=5)

        Returns:
            New Config instance with overrides
        """
        # This is a simple implementation
        # You could make it more sophisticated to handle nested keys
        import copy
        new_config = copy.deepcopy(self)

        for key, value in kwargs.items():
            # Try to find the attribute in sub-configs
            for attr_name in ['api', 'omniparser', 'browser', 'automation', 'ocr', 'vision']:
                sub_config = getattr(new_config, attr_name)
                if hasattr(sub_config, key):
                    setattr(sub_config, key, value)
                    break

        return new_config
