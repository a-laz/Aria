"""
Tests for Phase 1: Package Structure and Imports

Validates that all Python packages are properly structured and importable.
"""

import sys
import pytest

sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')


class TestPackageImports:
    """Test that all packages can be imported."""
    
    def test_config_package_importable(self):
        """Test config package can be imported."""
        import config
        assert config is not None
    
    def test_config_settings_importable(self):
        """Test config.settings module can be imported."""
        from config import settings
        assert settings is not None
    
    def test_settings_class_available(self):
        """Test Settings class is available."""
        from config.settings import Settings
        assert Settings is not None
    
    def test_settings_singleton_available(self):
        """Test settings singleton instance is available."""
        from config.settings import settings
        assert settings is not None


class TestSourcePackages:
    """Test that src packages are properly structured."""
    
    def test_src_package_importable(self):
        """Test src package can be imported."""
        import src
        assert src is not None
    
    def test_adapters_package_importable(self):
        """Test src.adapters package can be imported."""
        import src.adapters
        assert src.adapters is not None
    
    def test_agents_package_importable(self):
        """Test src.agents package can be imported."""
        import src.agents
        assert src.agents is not None
    
    def test_api_package_importable(self):
        """Test src.api package can be imported."""
        import src.api
        assert src.api is not None
    
    def test_engine_package_importable(self):
        """Test src.engine package can be imported."""
        import src.engine
        assert src.engine is not None
    
    def test_events_package_importable(self):
        """Test src.events package can be imported."""
        import src.events
        assert src.events is not None
    
    def test_models_package_importable(self):
        """Test src.models package can be imported."""
        import src.models
        assert src.models is not None
    
    def test_store_package_importable(self):
        """Test src.store package can be imported."""
        import src.store
        assert src.store is not None


class TestModuleImports:
    """Test that specific modules can be imported."""
    
    def test_series_adapter_importable(self):
        """Test series_adapter module can be imported."""
        from src.adapters import series_adapter
        assert series_adapter is not None
    
    def test_series_adapter_class_available(self):
        """Test SeriesAdapter class is available."""
        from src.adapters.series_adapter import SeriesAdapter
        assert SeriesAdapter is not None
    
    def test_intro_detector_importable(self):
        """Test intro_detector module can be imported."""
        from src.adapters import intro_detector
        assert intro_detector is not None
    
    def test_kafka_producer_importable(self):
        """Test kafka_producer module can be imported."""
        from src.events import kafka_producer
        assert kafka_producer is not None
    
    def test_kafka_producer_functions_available(self):
        """Test kafka_producer functions are available."""
        from src.events.kafka_producer import (
            publish_event,
            publish_event_async,
            publish_intro_request
        )
        assert publish_event is not None
        assert publish_event_async is not None
        assert publish_intro_request is not None
    
    def test_webhook_server_importable(self):
        """Test webhook_server module can be imported."""
        from src.api import webhook_server
        assert webhook_server is not None
    
    def test_fastapi_app_available(self):
        """Test FastAPI app is available from webhook_server."""
        from src.api.webhook_server import app
        assert app is not None


class TestDockerComposeExists:
    """Test that Docker Compose configuration exists."""
    
    def test_docker_compose_file_exists(self):
        """Test docker-compose.yml exists."""
        import os
        docker_compose_path = '/Users/user/series_hackathon/swarm-backend/docker-compose.yml'
        assert os.path.exists(docker_compose_path), "docker-compose.yml should exist"
    
    def test_docker_compose_is_valid_yaml(self):
        """Test docker-compose.yml is valid YAML."""
        import yaml
        
        docker_compose_path = '/Users/user/series_hackathon/swarm-backend/docker-compose.yml'
        with open(docker_compose_path, 'r') as f:
            config = yaml.safe_load(f)
        
        assert 'services' in config, "docker-compose should have services"
        assert 'kafka' in config['services'], "docker-compose should have kafka service"
        assert 'zookeeper' in config['services'], "docker-compose should have zookeeper service"

