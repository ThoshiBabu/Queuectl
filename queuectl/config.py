"""Configuration management."""

from typing import Dict, Any
from .storage import JobStorage


class ConfigManager:
    """Manages queue configuration."""
    
    def __init__(self, storage: JobStorage):
        self.storage = storage
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value."""
        value = self.storage.get_config(key)
        if value is None:
            return default
        # Try to convert to int if it looks like a number
        try:
            return int(value)
        except ValueError:
            return value
    
    def set(self, key: str, value: Any):
        """Set configuration value."""
        # Normalize key names
        key_map = {
            'max-retries': 'max_retries',
            'max_retries': 'max_retries',
            'backoff-base': 'backoff_base',
            'backoff_base': 'backoff_base',
            'base': 'backoff_base'
        }
        
        normalized_key = key_map.get(key, key)
        
        # Validate value for known keys
        if normalized_key in ('max_retries', 'backoff_base'):
            try:
                int_value = int(value)
                if int_value < 1:
                    raise ValueError(f"{normalized_key} must be >= 1")
                value = str(int_value)
            except ValueError:
                raise ValueError(f"Invalid value for {normalized_key}: must be an integer")
        else:
            value = str(value)
        
        self.storage.set_config(normalized_key, value)
        return value


