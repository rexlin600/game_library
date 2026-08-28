from abc import ABC, abstractmethod
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.sync import AuthorizeOut, SyncBoardCard


class SyncPlatformStrategy(ABC):
    platform: str
    env_var_name: str

    @abstractmethod
    async def prepare_authorize(self, payload: Any, *, public_base_url: str) -> AuthorizeOut:
        ...

    @abstractmethod
    async def authorize(self, db: AsyncSession, payload: Any, *, public_base_url: str) -> AuthorizeOut:
        ...

    @abstractmethod
    async def bind(self, db: AsyncSession, payload: Any) -> SyncBoardCard:
        ...

    @abstractmethod
    async def unbind(self) -> None:
        ...

    @abstractmethod
    async def board(self, db: AsyncSession) -> SyncBoardCard:
        ...

    @abstractmethod
    async def run(self) -> dict:
        ...

    @abstractmethod
    def status(self) -> dict:
        ...

    @abstractmethod
    def cancel(self) -> None:
        ...
