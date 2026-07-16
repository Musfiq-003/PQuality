"""Dependency Injection container (dependency-injector)."""
from __future__ import annotations

from dependency_injector import containers, providers

from app.core.config import Settings
from app.infrastructure.cache.redis_client import RedisClient
from app.infrastructure.persistence.database import Database
from app.infrastructure.vector.qdrant_client import QdrantVectorClient


class Container(containers.DeclarativeContainer):
    """Root DI container. Wires infrastructure, repositories, and services."""

    wiring_config = containers.WiringConfiguration(
        packages=["app.api", "app.services"],
    )

    config = providers.Configuration(pydantic_settings=[Settings()])

    # Infrastructure
    database = providers.Singleton(
        Database,
        url=config.database_url,
        pool_size=config.database_pool_size,
        max_overflow=config.database_max_overflow,
        echo=config.database_echo,
    )

    redis_client = providers.Singleton(
        RedisClient,
        url=config.redis_url,
    )

    qdrant_client = providers.Singleton(
        QdrantVectorClient,
        url=config.qdrant_url,
        api_key=config.qdrant_api_key,
    )

    # Repositories and services are registered here as the domain grows,
    # e.g.:
    # user_repository = providers.Factory(UserRepository, session_factory=database.provided.session)
    # user_service = providers.Factory(UserService, repository=user_repository)
