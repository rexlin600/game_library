import os
import re
import json
import hashlib
import unicodedata
import httpx
import asyncio
from pathlib import Path
from typing import Optional, List, Union
from app.core.config import settings

def slugify_text(text: Optional[str], default: str = "item") -> str:
    """
    将任意文本安全转换为规范的英文小写、数字、下划线字符串 (如 'Cyberpunk 2077' -> 'cyberpunk_2077')
    """
    if not text:
        return default
    text = unicodedata.normalize('NFKD', text)
    text = re.sub(r'[\s\-:：\/\\\.#\'\"’“”™®]+', '_', text.strip())
    slug = re.sub(r'[^a-zA-Z0-9_]', '', text).lower()
    slug = re.sub(r'_+', '_', slug).strip('_')
    if not slug:
        h = hashlib.md5(text.encode('utf-8')).hexdigest()[:8]
        return f"{default}_{h}"
    return slug[:64]

def slugify_platform(platform: Optional[str]) -> str:
    """标准化游戏平台英文标识"""
    if not platform:
        return "general"
    p = platform.lower()
    if "ps5" in p or "playstation 5" in p:
        return "ps5"
    if "ps4" in p or "playstation 4" in p or "playstation" in p:
        return "ps4"
    if "xbox" in p:
        return "xbox"
    if "steam" in p or "pc" in p:
        return "steam"
    if "switch" in p or "nintendo" in p:
        return "switch"
    if "hardware" in p:
        return "hardware"
    return slugify_text(platform, default="general")

def slugify_game(title: Optional[str] = "", original_title: Optional[str] = "") -> str:
    """标准化游戏英文目录名"""
    for candidate in [original_title, title]:
        if candidate:
            text = unicodedata.normalize('NFKD', candidate)
            text = re.sub(r'[\s\-:：\/\\\.#\'\"’“”™®]+', '_', text.strip())
            slug = re.sub(r'[^a-zA-Z0-9_]', '', text).lower()
            slug = re.sub(r'_+', '_', slug).strip('_')
            if slug and not slug.startswith("game_"):
                return slug[:64]
    seed = (original_title or title or "game").strip()
    h = hashlib.md5(seed.encode('utf-8')).hexdigest()[:8]
    return f"game_{h}"

class ImageService:
    @staticmethod
    async def download_and_cache_image(
        url: Optional[str], 
        folder_type: str = "covers",
        platform: Optional[str] = None,
        game_title: Optional[str] = None,
        original_title: Optional[str] = None,
        is_hardware: bool = False
    ) -> Optional[str]:
        """
        异步下载远程图片并缓存在本地磁盘规范化的平台/游戏子目录中，
        返回前端可直接访问的相对静态路径 (如 /static/games/steam/cyberpunk_2077/covers/xxx.jpg)
        folder_type: "covers", "banners", or "screenshots"
        """
        if not url or not url.startswith("http"):
            return url

        # 根据 url 计算 md5 唯一文件名
        ext = os.path.splitext(url.split("?")[0])[-1] or ".jpg"
        if ext.lower() not in [".jpg", ".jpeg", ".png", ".webp"]:
            ext = ".jpg"
            
        file_hash = hashlib.md5(url.encode("utf-8")).hexdigest()
        filename = f"{file_hash}{ext}"
        
        # 确定目标分层子目录 (纯英文、数字、下划线)
        if is_hardware or (platform and "hardware" in platform.lower()):
            hw_slug = slugify_text(game_title or original_title or "device", default="device")
            rel_dir = Path("hardware") / hw_slug / folder_type
        else:
            plat_slug = slugify_platform(platform)
            g_slug = slugify_game(game_title, original_title)
            rel_dir = Path("games") / plat_slug / g_slug / folder_type
            
        target_dir = settings.STATIC_DIR / rel_dir
        target_dir.mkdir(parents=True, exist_ok=True)
        
        target_path = target_dir / filename
        web_path = f"/static/{rel_dir.as_posix()}/{filename}"
        
        # 如果本地已缓存，直接返回本地路径
        if target_path.exists() and target_path.stat().st_size > 0:
            return web_path
        
        # 异步下载图片
        try:
            async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
                resp = await client.get(url, headers={"User-Agent": "Mozilla/5.0 GameNASVault/1.0"})
                if resp.status_code == 200:
                    with open(target_path, "wb") as f:
                        f.write(resp.content)
                    return web_path
        except Exception as e:
            print(f"[ImageService] 下载图片失败 {url}: {e}")
            
        # 失败时降级返回原始网络链接
        return url

    @classmethod
    async def download_and_save(
        cls, 
        url: Optional[str], 
        prefix: str = "covers",
        platform: Optional[str] = None,
        game_title: Optional[str] = None,
        original_title: Optional[str] = None
    ) -> Optional[str]:
        """兼容性包装方法"""
        folder_type = "banners" if "banner" in prefix else ("screenshots" if "screen" in prefix or "photo" in prefix else "covers")
        return await cls.download_and_cache_image(
            url, 
            folder_type=folder_type, 
            platform=platform, 
            game_title=game_title, 
            original_title=original_title
        )

    @classmethod
    async def cache_screenshots(
        cls, 
        raw_screenshots: Optional[Union[str, List[str]]],
        platform: Optional[str] = None,
        game_title: Optional[str] = None,
        original_title: Optional[str] = None,
        is_hardware: bool = False
    ) -> Optional[str]:
        """批量异步下载实机剧照/照片画廊并缓存至平台/游戏子目录"""
        if not raw_screenshots:
            return None
        
        urls = []
        if isinstance(raw_screenshots, str):
            try:
                urls = json.loads(raw_screenshots)
            except Exception:
                urls = [raw_screenshots]
        elif isinstance(raw_screenshots, list):
            urls = raw_screenshots

        if not urls:
            return None

        tasks = [
            cls.download_and_cache_image(
                u, 
                folder_type="screenshots", 
                platform=platform, 
                game_title=game_title, 
                original_title=original_title,
                is_hardware=is_hardware
            ) 
            for u in urls if u
        ]
        local_urls = await asyncio.gather(*tasks, return_exceptions=False)
        valid_locals = [lu for lu in local_urls if lu]
        return json.dumps(valid_locals) if valid_locals else None

image_service = ImageService()
