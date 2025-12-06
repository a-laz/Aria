from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional
import os

class Settings(BaseSettings):
    # Series API
    SERIES_API_BASE_URL: str = os.getenv("SERIES_API_BASE_URL", "")
    SERIES_API_KEY: str = os.getenv("SERIES_API_KEY", "")
    SERIES_API_SECRET: str = os.getenv("SERIES_API_SECRET", "")
    SERIES_SENDER_PHONE: str = ""  # Assigned sender phone number
    
    # Series Kafka (Confluent Cloud) - for receiving iMessage events
    SERIES_KAFKA_BOOTSTRAP_SERVERS: str = ""
    SERIES_KAFKA_TOPIC: str = ""
    SERIES_KAFKA_CONSUMER_GROUP: str = ""
    SERIES_KAFKA_CLIENT_ID: str = ""
    
    # Internal Kafka - Local defaults (Docker) for internal event processing
    # When using Series Kafka (cloud), these can be used for internal events
    # or you can use the same cloud Kafka for both Series events and internal events
    KAFKA_BOOTSTRAP_SERVERS: str = "localhost:9092"
    KAFKA_TOPIC: str = "team-swarm"  # Topic for internal events (match_request, match_found, etc.)
    KAFKA_CONSUMER_GROUP: str = "swarm-engine"
    KAFKA_PRODUCER_ENABLED: bool = True  # Enable to publish match events to Kafka
    
    # Kafka SASL - For Confluent Cloud / production
    KAFKA_SECURITY_PROTOCOL: Optional[str] = None  # e.g., "SASL_SSL"
    KAFKA_SASL_MECHANISM: Optional[str] = None  # e.g., "PLAIN"
    KAFKA_SASL_USERNAME: Optional[str] = None
    KAFKA_SASL_PASSWORD: Optional[str] = None
    
    # OpenAI API (used by intro detector and CrewAI default)
    OPENAI_API_KEY: str = ""
    
    # Anthropic API (optional - for using Claude with CrewAI)
    ANTHROPIC_API_KEY: Optional[str] = None
    
    # Swarm Engine Configuration
    SWARM_LLM_PROVIDER: str = "openai"  # "openai" or "anthropic"
    SWARM_LLM_MODEL: str = "gpt-4o-mini"  # Model name for CrewAI agents
    SWARM_APPROVAL_THRESHOLD: int = 60  # Default score threshold for approval
    
    # Profile Store
    PROFILE_STORE_PATH: str = "./data/profiles.json"
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )
    
    def get_kafka_config(self) -> dict:
        """Get Kafka configuration dict for internal consumers/producers."""
        config = {
            "bootstrap_servers": self.KAFKA_BOOTSTRAP_SERVERS.split(","),
        }
        
        # Add SASL config if security protocol is set
        if self.KAFKA_SECURITY_PROTOCOL:
            config["security_protocol"] = self.KAFKA_SECURITY_PROTOCOL
            config["sasl_mechanism"] = self.KAFKA_SASL_MECHANISM
            config["sasl_plain_username"] = self.KAFKA_SASL_USERNAME
            config["sasl_plain_password"] = self.KAFKA_SASL_PASSWORD
        
        return config
    
    def get_series_kafka_config(self) -> dict:
        """Get Kafka configuration dict for Series Confluent Cloud consumer."""
        config = {
            "bootstrap_servers": self.SERIES_KAFKA_BOOTSTRAP_SERVERS.split(","),
        }
        
        # Series Kafka always uses SASL_SSL
        if self.KAFKA_SECURITY_PROTOCOL:
            config["security_protocol"] = self.KAFKA_SECURITY_PROTOCOL
            config["sasl_mechanism"] = self.KAFKA_SASL_MECHANISM
            config["sasl_plain_username"] = self.KAFKA_SASL_USERNAME
            config["sasl_plain_password"] = self.KAFKA_SASL_PASSWORD
        
        # Add client ID for Series
        if self.SERIES_KAFKA_CLIENT_ID:
            config["client_id"] = self.SERIES_KAFKA_CLIENT_ID
        
        return config


# Singleton instance
settings = Settings()
