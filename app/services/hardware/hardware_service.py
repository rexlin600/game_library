from typing import Optional

from fastapi import HTTPException
from sqlalchemy import desc, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.consts import DEFAULT_SOURCE, HARDWARE_CATEGORY_ALL
from app.models.hardware import GameHardware, GameUserHardware
from app.schemas.hardware import (
    HardwareAssetCreate,
    HardwareAssetRead,
    HardwareAssetUpdate,
    HardwareCreate,
    HardwareListOut,
    HardwareRead,
    HardwareUpdate,
    ScrapedHardwareItem,
)
from app.services.common.image_service import image_service
from app.utils.enum_util import EnumUtil
from app.utils.game.metadata_util import LOCKED_HARDWARE_ORIGINAL_FIELDS, GameMetadataUtil
from app.utils.game.payload_util import PayloadUtil


class HardwareService:
    _ASSET_UPDATE_FIELDS = frozenset({
        "condition",
        "purchase_price",
        "purchase_currency",
        "purchase_platform",
        "purchase_date",
        "serial_number",
        "status",
        "storage_location",
        "notes",
    })
    _ASSET_NULLABLE_FIELDS = frozenset({
        "purchase_date",
        "serial_number",
        "storage_location",
        "notes",
    })

    async def list_hardware(
        self,
        db: AsyncSession,
        category: Optional[str],
        status: Optional[str],
        q: Optional[str],
        sort_by: str,
        page: int = 1,
        page_size: int = 24,
    ) -> HardwareListOut:
        stmt = select(GameHardware).where(GameHardware.is_deleted == 0)
        conditions = []

        if category and category.strip() and category.strip() != HARDWARE_CATEGORY_ALL:
            conditions.append(GameHardware.category == category.strip())

        if status and status.strip():
            conditions.append(
                exists(
                    select(1).where(
                        GameUserHardware.game_hardware_id == GameHardware.id,
                        GameUserHardware.status == status.strip(),
                        GameUserHardware.is_deleted == 0,
                    )
                )
            )

        if q and q.strip():
            search_term = f"%{q.strip()}%".lower()
            conditions.append(
                or_(
                    func.lower(GameHardware.name).like(search_term),
                    func.lower(GameHardware.original_name).like(search_term),
                    func.lower(GameHardware.brand).like(search_term),
                    func.lower(GameHardware.specs).like(search_term),
                    func.lower(GameHardware.summary).like(search_term),
                )
            )

        if conditions:
            stmt = stmt.where(*conditions)

        count_stmt = select(func.count(GameHardware.id)).where(GameHardware.is_deleted == 0)
        if conditions:
            count_stmt = count_stmt.where(*conditions)
        total = (await db.execute(count_stmt)).scalar() or 0

        if sort_by == "created_at_desc":
            stmt = stmt.order_by(desc(GameHardware.created_at), desc(GameHardware.id))
        elif sort_by == "release_date_desc":
            stmt = stmt.order_by(desc(GameHardware.release_date), desc(GameHardware.id))
        else:
            stmt = stmt.order_by(desc(GameHardware.id))

        offset = (page - 1) * page_size
        items = (await db.execute(stmt.offset(offset).limit(page_size))).scalars().all()
        total_pages = (total + page_size - 1) // page_size if total > 0 else 1
        return HardwareListOut(
            items=[HardwareRead.model_validate(h) for h in items],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    async def hardware_counts(self, db: AsyncSession) -> dict:
        total = (
            await db.execute(select(func.count(GameHardware.id)).where(GameHardware.is_deleted == 0))
        ).scalar() or 0
        return {"total": int(total)}

    async def create_hardware(self, db: AsyncSession, payload: HardwareCreate) -> HardwareRead:
        cover_local = None
        if payload.cover_url:
            cover_local = await image_service.download_and_cache_image(
                payload.cover_url, "hardware", game_title=payload.name
            )
        banner_local = None
        if payload.banner_url:
            banner_local = await image_service.download_and_cache_image(
                payload.banner_url, "hardware", game_title=payload.name
            )

        new_hw = GameHardware(
            source=payload.source or DEFAULT_SOURCE,
            source_id=payload.source_id,
            name=payload.name,
            original_name=GameMetadataUtil.original_on_create(
                payload.name, payload.original_name
            ),
            category=EnumUtil.unwrap(payload.category),
            model_version=payload.model_version,
            color=payload.color,
            brand=payload.brand,
            release_date=payload.release_date,
            official_price=payload.official_price,
            specs=payload.specs,
            summary=payload.summary,
            cover_url=payload.cover_url,
            cover_local_path=cover_local,
            banner_url=payload.banner_url,
            banner_local_path=banner_local,
            photos=payload.photos,
            is_deleted=0,
        )
        db.add(new_hw)
        await db.flush()

        db.add(
            GameUserHardware(
                game_hardware_id=new_hw.id,
                condition=str(EnumUtil.unwrap(payload.asset.condition)),
                purchase_price=payload.asset.purchase_price,
                purchase_currency=str(EnumUtil.unwrap(payload.asset.purchase_currency)),
                purchase_platform=payload.asset.purchase_platform,
                purchase_date=payload.asset.purchase_date,
                serial_number=payload.asset.serial_number,
                status=str(EnumUtil.unwrap(payload.asset.status)),
                storage_location=payload.asset.storage_location,
                notes=payload.asset.notes,
                is_deleted=0,
            )
        )
        await db.commit()
        await db.refresh(new_hw)
        return HardwareRead.model_validate(new_hw)

    async def get_hardware(self, db: AsyncSession, hardware_id: int) -> HardwareRead:
        hw = await self._require_hardware(db, hardware_id)
        return HardwareRead.model_validate(hw)

    async def update_hardware(
        self, db: AsyncSession, hardware_id: int, payload: HardwareUpdate
    ) -> HardwareRead:
        hw = await self._require_hardware(db, hardware_id)
        update_data = GameMetadataUtil.drop_locked_fields(
            payload.model_dump(exclude_unset=True),
            *LOCKED_HARDWARE_ORIGINAL_FIELDS,
        )
        if "category" in update_data:
            update_data["category"] = EnumUtil.unwrap(update_data["category"])

        if "cover_url" in update_data:
            hw.cover_local_path = (
                await image_service.download_and_cache_image(
                    update_data["cover_url"], "hardware", game_title=update_data.get("name") or hw.name
                )
                if update_data["cover_url"]
                else None
            )
        if "banner_url" in update_data:
            hw.banner_local_path = (
                await image_service.download_and_cache_image(
                    update_data["banner_url"], "hardware", game_title=update_data.get("name") or hw.name
                )
                if update_data["banner_url"]
                else None
            )

        for key, value in update_data.items():
            setattr(hw, key, value)
        await db.commit()
        await db.refresh(hw)
        return HardwareRead.model_validate(hw)

    async def delete_hardware(self, db: AsyncSession, hardware_id: int) -> dict:
        stmt = select(GameHardware).where(GameHardware.id == hardware_id)
        hw = (await db.execute(stmt)).scalar_one_or_none()
        if not hw:
            raise HTTPException(status_code=404, detail="硬件档案未找到")
        hw.is_deleted = 1
        for asset in hw.assets:
            asset.is_deleted = 1
        await db.commit()
        return {"message": "硬件设备已删除"}

    async def add_asset(
        self, db: AsyncSession, hardware_id: int, payload: HardwareAssetCreate
    ) -> HardwareAssetRead:
        await self._require_hardware(db, hardware_id)
        existing_asset = await db.scalar(
            select(func.count(GameUserHardware.id)).where(
                GameUserHardware.game_hardware_id == hardware_id,
                GameUserHardware.is_deleted == 0,
            )
        )
        if existing_asset:
            raise HTTPException(
                status_code=409,
                detail="每个硬件档案仅允许保留一个个人资产版本，请编辑现有资产信息。",
            )

        asset = GameUserHardware(
            game_hardware_id=hardware_id,
            condition=str(EnumUtil.unwrap(payload.condition)),
            purchase_price=payload.purchase_price,
            purchase_currency=str(EnumUtil.unwrap(payload.purchase_currency)),
            purchase_platform=payload.purchase_platform,
            purchase_date=payload.purchase_date,
            serial_number=payload.serial_number,
            status=str(EnumUtil.unwrap(payload.status)),
            storage_location=payload.storage_location,
            notes=payload.notes,
            is_deleted=0,
        )
        db.add(asset)
        await db.commit()
        await db.refresh(asset)
        return HardwareAssetRead.model_validate(asset)

    async def update_asset(
        self, db: AsyncSession, hardware_id: int, asset_id: int, payload: HardwareAssetUpdate
    ) -> HardwareAssetRead:
        asset = await self._require_asset(db, hardware_id, asset_id, include_deleted=False)
        for key, value in self._iter_asset_updates(payload):
            setattr(asset, key, value)
        await db.commit()
        await db.refresh(asset)
        return HardwareAssetRead.model_validate(asset)

    @classmethod
    def _iter_asset_updates(cls, payload: HardwareAssetUpdate):
        update_data = PayloadUtil.normalize(payload.model_dump(exclude_unset=True))
        for key, value in update_data.items():
            if key not in cls._ASSET_UPDATE_FIELDS:
                continue
            if value is None and key not in cls._ASSET_NULLABLE_FIELDS:
                continue
            yield key, value

    async def delete_asset(self, db: AsyncSession, hardware_id: int, asset_id: int) -> dict:
        asset = await self._require_asset(db, hardware_id, asset_id, include_deleted=True)
        asset.is_deleted = 1
        await db.commit()
        return {"message": "硬件资产记录已删除"}

    async def calibrate_hardware(
        self, db: AsyncSession, hardware_id: int, payload: ScrapedHardwareItem
    ) -> HardwareRead:
        hw = await self._require_hardware(db, hardware_id)
        public_fields = (
            "name", "original_name", "category", "brand", "model_version", "color",
            "release_date", "official_price", "specs", "summary", "cover_url",
            "banner_url", "photos", "source", "source_id",
        )
        for field in public_fields:
            if field in ("name", *LOCKED_HARDWARE_ORIGINAL_FIELDS):
                continue
            value = getattr(payload, field)
            if field == "category":
                value = EnumUtil.unwrap(value)
            setattr(hw, field, value)

        hw.cover_local_path = (
            await image_service.download_and_cache_image(
                payload.cover_url, "hardware", game_title=payload.name
            )
            if payload.cover_url
            else None
        )
        hw.banner_local_path = (
            await image_service.download_and_cache_image(
                payload.banner_url, "hardware", game_title=payload.name
            )
            if payload.banner_url
            else None
        )
        await db.commit()
        await db.refresh(hw)
        return HardwareRead.model_validate(hw)

    async def _require_hardware(self, db: AsyncSession, hardware_id: int) -> GameHardware:
        stmt = select(GameHardware).where(GameHardware.id == hardware_id, GameHardware.is_deleted == 0)
        hw = (await db.execute(stmt)).scalar_one_or_none()
        if not hw:
            raise HTTPException(status_code=404, detail="硬件档案未找到")
        return hw

    async def _require_asset(
        self,
        db: AsyncSession,
        hardware_id: int,
        asset_id: int,
        *,
        include_deleted: bool,
    ) -> GameUserHardware:
        stmt = select(GameUserHardware).where(GameUserHardware.id == asset_id)
        if not include_deleted:
            stmt = stmt.where(GameUserHardware.is_deleted == 0)
        asset = (await db.execute(stmt)).scalar_one_or_none()
        if not asset or asset.game_hardware_id != hardware_id:
            raise HTTPException(status_code=404, detail="硬件资产记录未找到")
        return asset


hardware_service = HardwareService()
