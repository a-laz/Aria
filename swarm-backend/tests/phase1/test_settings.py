"""
Tests for Phase 1: Settings and Configuration

Tests the settings module loads correctly and provides proper defaults.
"""

import os
import sys
import pytest
from unittest.mock import patch

sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')


class TestSettingsDefaults:
    """Test that settings have correct default values."""
    
    def test_kafka_default_bootstrap_servers(self):
        """Test default Kafka bootstrap servers."""
        with patch.dict(os.environ, {}, clear=True):
            from config.settings import Settings
            settings = Settings(_env_file=None)
            
            assert settings.KAFKA_BOOTSTRAP_SERVERS == "localhost:9092"
    
    def test_kafka_default_topic(self):
        """Test default Kafka topic."""
        with patch.dict(os.environ, {}, clear=True):
            from config.settings import Settings
            settings = Settings(_env_file=None)
            
            assert settings.KAFKA_TOPIC == "team-swarm"
    
    def test_kafka_default_consumer_group(self):
        """Test default Kafka consumer group."""
        with patch.dict(os.environ, {}, clear=True):
            from config.settings import Settings
            settings = Settings(_env_file=None)
            
            assert settings.KAFKA_CONSUMER_GROUP == "swarm-engine"
    
    def test_profile_store_default_path(self):
        """Test default profile store path."""
        with patch.dict(os.environ, {}, clear=True):
            from config.settings import Settings
            settings = Settings(_env_file=None)
            
            assert settings.PROFILE_STORE_PATH == "./data/profiles.json"


class TestSettingsEnvironmentOverride:
    """Test that environment variables override defaults."""
    
    def test_kafka_bootstrap_servers_override(self):
        """Test KAFKA_BOOTSTRAP_SERVERS can be overridden."""
        with patch.dict(os.environ, {"KAFKA_BOOTSTRAP_SERVERS": "kafka.prod.com:9092"}, clear=True):
            from config.settings import Settings
            settings = Settings(_env_file=None)
            
            assert settings.KAFKA_BOOTSTRAP_SERVERS == "kafka.prod.com:9092"
    
    def test_series_api_key_from_env(self):
        """Test SERIES_API_KEY is loaded from environment."""
        with patch.dict(os.environ, {"SERIES_API_KEY": "my-secret-key"}, clear=True):
            from config.settings import Settings
            settings = Settings(_env_file=None)
            
            assert settings.SERIES_API_KEY == "my-secret-key"
    
    def test_openai_api_key_from_env(self):
        """Test OPENAI_API_KEY is loaded from environment."""
        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test123"}, clear=True):
            from config.settings import Settings
            settings = Settings(_env_file=None)
            
            assert settings.OPENAI_API_KEY == "sk-test123"


class TestKafkaConfig:
    """Test the get_kafka_config() helper method."""
    
    def test_local_kafka_config(self):
        """Test Kafka config for local Docker setup (no SASL)."""
        with patch.dict(os.environ, {"KAFKA_BOOTSTRAP_SERVERS": "localhost:9092"}, clear=True):
            from config.settings import Settings
            settings = Settings(_env_file=None)
            config = settings.get_kafka_config()
            
            assert config["bootstrap_servers"] == ["localhost:9092"]
            assert "security_protocol" not in config
            assert "sasl_mechanism" not in config
    
    def test_sasl_kafka_config(self):
        """Test Kafka config for Confluent Cloud (with SASL)."""
        env_vars = {
            "KAFKA_BOOTSTRAP_SERVERS": "kafka.confluent.cloud:9092",
            "KAFKA_SECURITY_PROTOCOL": "SASL_SSL",
            "KAFKA_SASL_MECHANISM": "PLAIN",
            "KAFKA_SASL_USERNAME": "api-key",
            "KAFKA_SASL_PASSWORD": "api-secret"
        }
        with patch.dict(os.environ, env_vars, clear=True):
            from config.settings import Settings
            settings = Settings(_env_file=None)
            config = settings.get_kafka_config()
            
            assert config["bootstrap_servers"] == ["kafka.confluent.cloud:9092"]
            assert config["security_protocol"] == "SASL_SSL"
            assert config["sasl_mechanism"] == "PLAIN"
            assert config["sasl_plain_username"] == "api-key"
            assert config["sasl_plain_password"] == "api-secret"
    
    def test_multiple_bootstrap_servers(self):
        """Test multiple Kafka bootstrap servers are split correctly."""
        with patch.dict(os.environ, {"KAFKA_BOOTSTRAP_SERVERS": "kafka1:9092,kafka2:9092,kafka3:9092"}, clear=True):
            from config.settings import Settings
            settings = Settings(_env_file=None)
            config = settings.get_kafka_config()
            
            assert config["bootstrap_servers"] == ["kafka1:9092", "kafka2:9092", "kafka3:9092"]


class TestSettingsValidation:
    """Test settings validation and edge cases."""
    
    def test_empty_api_key_defaults(self):
        """Test that API keys default to empty string."""
        with patch.dict(os.environ, {}, clear=True):
            from config.settings import Settings
            settings = Settings(_env_file=None)
            
            assert settings.SERIES_API_KEY == ""
            assert settings.OPENAI_API_KEY == ""
    
    def test_optional_sasl_fields_are_none(self):
        """Test SASL fields are None when not set."""
        with patch.dict(os.environ, {}, clear=True):
            from config.settings import Settings
            settings = Settings(_env_file=None)
            
            assert settings.KAFKA_SECURITY_PROTOCOL is None
            assert settings.KAFKA_SASL_MECHANISM is None
            assert settings.KAFKA_SASL_USERNAME is None
            assert settings.KAFKA_SASL_PASSWORD is None
