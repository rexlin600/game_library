from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_, func, desc, exists
from typing import List, Optional
from collections import Counter

from app.core.database import get_db
from app.models.hardware import Hardware, HardwareAsset, GameHardware, GameUserHardware
from app.schemas.hardware import (
    HardwareCreate, HardwareUpdate, HardwareRead,
    HardwareAssetCreate, HardwareAssetUpdate, HardwareAssetRead,
    HardwareStats, ScrapedHardwareItem
)
from app.services.image_service import image_service
from app.services.hardware_scraper import hardware_scraper_service
from app.common.enums import HardwareCategoryEnum, HardwareStatusEnum, CurrencyEnum
from app.common.consts import CURRENCY_EXCHANGE_RATES

router = APIRouter()

@router.get("", response_model=dict, summary="获取硬件设备资产列表 (支持分类筛选与搜索)")
async def list_hardware(
    category: Optional[str] = Query(None, description="硬件分类 (主机, PC/掌机, 手柄, 键鼠, 其他)"),
    status: Optional[str] = Query(None, description="服役状态 (active, idle, collected, repairing, sold)"),
    q: Optional[str] = Query(None, description="搜索关键字 (设备名/品牌/规格/原名)"),
    sort_by: str = Query("created_at_desc", description="排序方式"),
    db: AsyncSession = Depends(get_db)
):
    stmt = select(GameHardware).where(GameHardware.is_deleted == 0)
    conditions = []

    if category and category.strip() and category.strip() != "全部":
        conditions.append(GameHardware.category == category.strip())

    if status and status.strip():
        asset_exists = exists(
            select(1).where(
                GameUserHardware.game_hardware_id == GameHardware.id,
                GameUserHardware.status == status.strip(),
                GameUserHardware.is_deleted == 0
            )
        )
        conditions.append(asset_exists)

    if q and q.strip():
        search_term = f"%{q.strip()}%".lower()
        search_clause = or_(
            func.lower(GameHardware.name).like(search_term),
            func.lower(GameHardware.original_name).like(search_term),
            func.lower(GameHardware.brand).like(search_term),
            func.lower(GameHardware.specs).like(search_term),
            func.lower(GameHardware.summary).like(search_term)
        )
        conditions.append(search_clause)

    if conditions:
        stmt = stmt.where(*conditions)

    if sort_by == "created_at_desc":
        stmt = stmt.order_by(desc(GameHardware.created_at))
    elif sort_by == "release_date_desc":
        stmt = stmt.order_by(desc(GameHardware.release_date))
    else:
        stmt = stmt.order_by(desc(GameHardware.id))

    res = await db.execute(stmt)
    items = res.scalars().all()

    # 统计分类计数
    all_stmt = select(GameHardware).where(GameHardware.is_deleted == 0)
    all_res = await db.execute(all_stmt)
    all_hardware = all_res.scalars().all()
    
    category_counts = Counter()
    for h in all_hardware:
        category_counts[h.category] += 1

    return {
        "items": [HardwareRead.model_validate(h) for h in items],
        "total": len(items),
        "category_counts": dict(category_counts)
    }


@router.get("/stats", response_model=HardwareStats, summary="获取硬件资产统计数据")
async def get_hardware_stats(db: AsyncSession = Depends(get_db)):
    stmt_assets = select(GameUserHardware).where(GameUserHardware.is_deleted == 0)
    res_assets = await db.execute(stmt_assets)
    assets = res_assets.scalars().all()

    stmt_hw = select(GameHardware).where(GameHardware.is_deleted == 0)
    res_hw = await db.execute(stmt_hw)
    hardwares = res_hw.scalars().all()

    total_investment = 0.0
    active_cnt = 0
    idle_cnt = 0
    collected_cnt = 0
    repairing_cnt = 0
    sold_cnt = 0
    cat_counts = Counter()

    for a in assets:
        rate = CURRENCY_EXCHANGE_RATES.get(str(a.purchase_currency).upper(), 1.0)
        total_investment += (a.purchase_price or 0.0) * rate
        status_str = getattr(a.status, "value", a.status)
        if status_str == HardwareStatusEnum.ACTIVE.value:
            active_cnt += 1
        elif status_str == HardwareStatusEnum.IDLE.value:
            idle_cnt += 1
        elif status_str == HardwareStatusEnum.COLLECTED.value:
            collected_cnt += 1
        elif status_str == HardwareStatusEnum.REPAIRING.value:
            repairing_cnt += 1
        elif status_str == HardwareStatusEnum.SOLD.value:
            sold_cnt += 1

    for h in hardwares:
        cat_counts[h.category] += 1

    return HardwareStats(
        total_hardware_types=len(hardwares),
        total_asset_count=len(assets),
        total_investment_cny=round(total_investment, 2),
        active_count=active_cnt,
        idle_count=idle_cnt,
        collected_count=collected_cnt,
        repairing_count=repairing_cnt,
        sold_count=sold_cnt,
        by_category=dict(cat_counts)
    )


@router.post("", response_model=HardwareRead, summary="录入新硬件设备与资产")
async def create_hardware(payload: HardwareCreate, db: AsyncSession = Depends(get_db)):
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

    category_val = payload.category.value if hasattr(payload.category, "value") else str(payload.category)
    currency_val = payload.asset.purchase_currency.value if hasattr(payload.asset.purchase_currency, "value") else str(payload.asset.purchase_currency)
    condition_val = payload.asset.condition.value if hasattr(payload.asset.condition, "value") else str(payload.asset.condition)
    status_val = payload.asset.status.value if hasattr(payload.asset.status, "value") else str(payload.asset.status)

    new_hw = GameHardware(
        source=payload.source or "MANUAL",
        source_id=payload.source_id,
        name=payload.name,
        original_name=payload.original_name,
        category=category_val,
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
        is_deleted=0
    )
    db.add(new_hw)
    await db.flush()

    new_asset = GameUserHardware(
        game_hardware_id=new_hw.id,
        condition=condition_val,
        purchase_price=payload.asset.purchase_price,
        purchase_currency=currency_val,
        purchase_platform=payload.asset.purchase_platform,
        purchase_date=payload.asset.purchase_date,
        serial_number=payload.asset.serial_number,
        status=status_val,
        storage_location=payload.asset.storage_location,
        notes=payload.asset.notes,
        is_deleted=0
    )
    db.add(new_asset)
    await db.commit()
    await db.refresh(new_hw)

    return HardwareRead.model_validate(new_hw)


@router.get("/{hardware_id}", response_model=HardwareRead, summary="获取硬件设备详情")
async def get_hardware(hardware_id: int, db: AsyncSession = Depends(get_db)):
    stmt = select(GameHardware).where(GameHardware.id == hardware_id, GameHardware.is_deleted == 0)
    res = await db.execute(stmt)
    hw = res.scalar_one_or_none()
    if not hw:
        raise HTTPException(status_code=404, detail="硬件档案未找到")
    return HardwareRead.model_validate(hw)


@router.patch("/{hardware_id}", response_model=HardwareRead, summary="更新硬件主档案")
async def update_hardware(hardware_id: int, payload: HardwareUpdate, db: AsyncSession = Depends(get_db)):
    stmt = select(GameHardware).where(GameHardware.id == hardware_id, GameHardware.is_deleted == 0)
    res = await db.execute(stmt)
    hw = res.scalar_one_or_none()
    if not hw:
        raise HTTPException(status_code=404, detail="硬件档案未找到")

    update_data = payload.model_dump(exclude_unset=True)
    if "category" in update_data and hasattr(update_data["category"], "value"):
        update_data["category"] = update_data["category"].value

    if "cover_url" in update_data:
        hw.cover_local_path = await image_service.download_and_cache_image(
            update_data["cover_url"], "hardware", game_title=update_data.get("name") or hw.name
        ) if update_data["cover_url"] else None
    if "banner_url" in update_data:
        hw.banner_local_path = await image_service.download_and_cache_image(
            update_data["banner_url"], "hardware", game_title=update_data.get("name") or hw.name
        ) if update_data["banner_url"] else None

    for k, v in update_data.items():
        setattr(hw, k, v)

    await db.commit()
    await db.refresh(hw)
    return HardwareRead.model_validate(hw)


@router.delete("/{hardware_id}", summary="删除硬件档案及所有关联资产")
async def delete_hardware(hardware_id: int, db: AsyncSession = Depends(get_db)):
    stmt = select(GameHardware).where(GameHardware.id == hardware_id)
    res = await db.execute(stmt)
    hw = res.scalar_one_or_none()
    if not hw:
        raise HTTPException(status_code=404, detail="硬件档案未找到")

    hw.is_deleted = 1
    for a in hw.assets:
        a.is_deleted = 1
    await db.commit()
    return {"message": "硬件设备已删除"}


@router.post("/{hardware_id}/assets", response_model=HardwareAssetRead, summary="为硬件添加新资产条目")
async def add_hardware_asset(hardware_id: int, payload: HardwareAssetCreate, db: AsyncSession = Depends(get_db)):
    stmt = select(GameHardware).where(GameHardware.id == hardware_id, GameHardware.is_deleted == 0)
    res = await db.execute(stmt)
    hw = res.scalar_one_or_none()
    if not hw:
        raise HTTPException(status_code=404, detail="硬件档案未找到")

    existing_asset = await db.scalar(
        select(func.count(GameUserHardware.id)).where(
            GameUserHardware.game_hardware_id == hardware_id,
            GameUserHardware.is_deleted == 0,
        )
    )
    if existing_asset:
        raise HTTPException(status_code=409, detail="每个硬件档案仅允许保留一个个人资产版本，请编辑现有资产信息。")

    currency_val = payload.purchase_currency.value if hasattr(payload.purchase_currency, "value") else str(payload.purchase_currency)
    condition_val = payload.condition.value if hasattr(payload.condition, "value") else str(payload.condition)
    status_val = payload.status.value if hasattr(payload.status, "value") else str(payload.status)

    asset = GameUserHardware(
        game_hardware_id=hardware_id,
        condition=condition_val,
        purchase_price=payload.purchase_price,
        purchase_currency=currency_val,
        purchase_platform=payload.purchase_platform,
        purchase_date=payload.purchase_date,
        serial_number=payload.serial_number,
        status=status_val,
        storage_location=payload.storage_location,
        notes=payload.notes,
        is_deleted=0
    )
    db.add(asset)
    await db.commit()
    await db.refresh(asset)
    return HardwareAssetRead.model_validate(asset)


@router.put("/assets/{asset_id}", response_model=HardwareAssetRead, summary="更新单条硬件资产记录")
async def update_hardware_asset(asset_id: int, payload: HardwareAssetUpdate, db: AsyncSession = Depends(get_db)):
    stmt = select(GameUserHardware).where(GameUserHardware.id == asset_id, GameUserHardware.is_deleted == 0)
    res = await db.execute(stmt)
    asset = res.scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail="硬件资产记录未找到")

    update_data = payload.model_dump(exclude_unset=True)
    if "purchase_currency" in update_data and hasattr(update_data["purchase_currency"], "value"):
        update_data["purchase_currency"] = update_data["purchase_currency"].value
    if "condition" in update_data and hasattr(update_data["condition"], "value"):
        update_data["condition"] = update_data["condition"].value
    if "status" in update_data and hasattr(update_data["status"], "value"):
        update_data["status"] = update_data["status"].value

    for k, v in update_data.items():
        setattr(asset, k, v)

    await db.commit()
    await db.refresh(asset)
    return HardwareAssetRead.model_validate(asset)


@router.delete("/assets/{asset_id}", summary="删除单条硬件资产记录")
async def delete_hardware_asset(asset_id: int, db: AsyncSession = Depends(get_db)):
    stmt = select(GameUserHardware).where(GameUserHardware.id == asset_id)
    res = await db.execute(stmt)
    asset = res.scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail="硬件资产记录未找到")

    asset.is_deleted = 1
    await db.commit()
    return {"message": "硬件资产记录已删除"}


@router.get("/scrape/search", response_model=List[ScrapedHardwareItem], summary="多源搜索硬件设备候选元数据")
async def search_hardware_metadata(query: str = Query(..., min_length=1, description="搜索关键字")):
    return await hardware_scraper_service.search_hardware(query)
