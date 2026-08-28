import re
import html
import asyncio
from datetime import date
from typing import List, Optional, Dict, Any, Tuple
import httpx

from app.core.config import settings
from app.schemas.hardware import ScrapedHardwareItem
from app.common.enums import HardwareCategoryEnum
from app.common.consts import HARDWARE_CATEGORY_ALL


WIKIMEDIA_UA = (
    "GameLibraryHardwareScraper/3.0 "
    "(https://github.com/rexlin; hardware-scraper@gamelib.local)"
)

WIKIDATA_API = "https://www.wikidata.org/w/api.php"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"

# 明确的硬件/外设类型（含 Wikidata 上常见的 *model 类）
HARDWARE_TYPE_IDS = {
    "Q241317",     # video game console
    "Q1966965",    # home video game console
    "Q941818",     # handheld game console
    "Q1191150",    # dedicated video game console
    "Q17589470",   # home video game console
    "Q27496624",   # hybrid video game console
    "Q56682555",   # video game console model
    "Q273140",     # gamepad
    "Q186819",     # video game accessory
    "Q751728",     # joystick
    "Q135911675",  # video game controller model
    "Q16338",      # computer mouse
    "Q192160",     # computer keyboard
    "Q901169",     # computer keyboard
    "Q2428421",    # gaming mouse
    "Q1570753",    # steering wheel
    "Q68",         # computer
    "Q3966",       # computer hardware
    "Q104851",     # laptop
    "Q136352806",  # handheld gaming computer model
    "Q189970",     # headphones
    "Q208167",     # loudspeaker
    "Q25393040",   # virtual reality headset
    "Q17517379",   # head-mounted display
    "Q10929058",   # product model（需结合关键词）
}

REJECT_TYPE_IDS = {
    "Q7889",       # video game
    "Q5",          # human
    "Q11424",      # film
    "Q5398426",    # television series
    "Q15416",      # television program
    "Q4830453",    # business
    "Q43229",      # organization
    "Q783794",     # company
    "Q167037",     # corporation
    "Q6881511",    # enterprise
    "Q4167836",    # Wikimedia category
    "Q11266439",   # Wikimedia template
    "Q13406463",   # Wikimedia list
    "Q4167410",    # disambiguation
    "Q14204246",   # project page
    "Q35127",      # website
    "Q7397",       # software
    "Q166142",     # application
    "Q9135",       # operating system
    "Q2188189",    # musical work
    "Q3305213",    # painting
    "Q215380",     # musical group
    "Q571",        # book
    "Q7725634",    # literary work
    "Q7058673",    # video game series
    "Q210167",     # video game developer
    "Q1137109",    # video game publisher
    "Q659563",     # video game developer
    "Q17633526",   # Wikinews article
    "Q5707594",    # news article
    "Q13442814",   # scholarly article
    "Q732577",     # publication
    "Q191067",     # article
    "Q17232649",   # news
    "Q47461344",   # written work
    "Q1656682",    # event
    "Q132241",     # festival / event
    "Q27968055",   # recurring event
    "Q61697632",   # video game console generation
    "Q4504495",    # award ceremony
    "Q18328126",   # award
    "Q618779",     # award
    "Q107655869",  # awards event
    "Q431289",     # brand
    "Q167270",     # trademark
}

HARDWARE_KEYWORDS = (
    "console", "gamepad", "controller", "handheld", "keyboard", "mouse",
    "headset", "headphone", "laptop", "joystick", "gamepad", "hardware",
    "playstation", "xbox", "nintendo", "switch", "steam deck", "dualsense",
    "dualshock", "game cube", "wii", "vita", "quest", "ally",
    "游戏机", "主机", "掌机", "手柄", "控制器", "键盘", "鼠标", "耳机",
    "头显", "外设", "键鼠", "摇杆", "一体机", "游戏本",
)

REJECT_TITLE_HINTS = (
    "消歧义", "消歧義", "列表", "游戏列表", "disambiguation", "list of",
    "system software", "新闻", "news article",
    "generation of video game", "console generation", "世代游戏机", "awards",
)

PREFERRED_BRAND_HINTS = (
    ("valve", "Valve"),
    ("索尼", "Sony"),
    ("sony", "Sony"),
    ("nintendo", "Nintendo"),
    ("任天堂", "Nintendo"),
    ("microsoft", "Microsoft"),
    ("微软", "Microsoft"),
    ("logitech", "Logitech"),
    ("罗技", "Logitech"),
    ("razer", "Razer"),
    ("雷蛇", "Razer"),
    ("asus", "ASUS"),
    ("华硕", "ASUS"),
    ("meta", "Meta"),
    ("8bitdo", "8BitDo"),
    ("steelseries", "SteelSeries"),
    ("gamesir", "GameSir"),
    ("小鸡", "GameSir"),
    ("盖世小鸡", "GameSir"),
    ("flydigi", "Flydigi"),
    ("飞智", "Flydigi"),
)

QUERY_ALIASES = (
    (r"\bps5\b", "playstation 5"),
    (r"\bps4\b", "playstation 4"),
    (r"\bps3\b", "playstation 3"),
    (r"\bps2\b", "playstation 2"),
    (r"\bpsvr2\b", "playstation vr2"),
    (r"\bpsvr\b", "playstation vr"),
)

BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 "
    "GameLibraryHardwareScraper/3.0"
)

SMZDM_API = "https://api.smzdm.com/v1/list"

COMMONS_BAD_FILE_HINTS = (
    "comparison", "collage", "logo", "icon", "screenshot", "boxart",
    "box_art", "infobox", "wordmark", "signature",
)

CONSOLE_HINTS = (
    "console", "游戏机", "主机", "playstation", "xbox", "nintendo switch",
    "wii", "gamecube", "saturn", "dreamcast",
)
PERIPHERAL_HINTS = (
    "gamepad", "controller", "keyboard", "mouse", "joystick", "wheel",
    "手柄", "键盘", "鼠标", "摇杆", "方向盘", "键鼠",
)
HANDHELD_HINTS = (
    "handheld", "steam deck", "ally", "掌机", "游戏本", "laptop",
    "notebook", "handheld gaming",
)
OTHER_HINTS = (
    "headset", "headphone", "vr", "quest", "耳机", "头显", "virtual reality",
)


def _claim_values(entity: Dict[str, Any], prop: str) -> List[Any]:
    values = []
    for claim in entity.get("claims", {}).get(prop, []):
        dv = claim.get("mainsnak", {}).get("datavalue")
        if not dv:
            continue
        values.append(dv.get("value"))
    return values


def _entity_ids_from_claims(entity: Dict[str, Any], prop: str) -> List[str]:
    ids = []
    for value in _claim_values(entity, prop):
        if isinstance(value, dict) and value.get("id"):
            ids.append(value["id"])
    return ids


def _pick_label(labels: Dict[str, Any], *langs: str) -> Optional[str]:
    for lang in langs:
        val = (labels or {}).get(lang, {}).get("value")
        if val:
            return val
    return None


def _parse_wikidata_time(value: Any) -> Optional[date]:
    if not isinstance(value, dict):
        return None
    time_str = value.get("time") or ""
    precision = value.get("precision") or 11
    m = re.match(r"[+-]?(\d+)-(\d+)-(\d+)", time_str)
    if not m:
        return None
    year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if precision < 9 or year < 1970 or year > 2100:
        return None
    try:
        if precision == 9:
            return date(year, 1, 1)
        if precision == 10:
            return date(year, max(month, 1), 1)
        return date(year, month or 1, day or 1)
    except ValueError:
        return None


def _tokenize(text: str) -> List[str]:
    parts = re.split(r"[\s\-_（）()\[\]/.,:：+]+", (text or "").lower())
    keep = {"pro", "vr", "pc", "xl", "se", "ps"}
    tokens = []
    for p in parts:
        if not p:
            continue
        if p.isdigit() or p in keep:
            tokens.append(p)
        elif re.search(r"[\u4e00-\u9fff]", p) and len(p) >= 2:
            tokens.append(p)
        elif re.search(r"[a-z]", p) and re.search(r"\d", p):
            tokens.append(p)
        elif len(p) >= 3:
            tokens.append(p)
    return tokens


def _normalize_hw_text(text: str) -> str:
    s = (text or "").lower()
    for pat, repl in QUERY_ALIASES:
        s = re.sub(pat, repl, s)
    return s


def _relevance_score(query: str, name: str, original: str, extra: str = "") -> float:
    q = _normalize_hw_text(query).strip()
    n = _normalize_hw_text(f"{name} {original}").strip()
    blob = _normalize_hw_text(f"{name} {original} {extra}")
    if not q:
        return 0.0
    if q == n or q == _normalize_hw_text(name) or q == _normalize_hw_text(original):
        return 120.0
    if q in n:
        return 100.0
    q_tokens = _tokenize(q)
    if not q_tokens:
        return 0.0
    hits = sum(1 for t in q_tokens if t in blob)
    return 100.0 * hits / len(q_tokens)


def _split_model_tokens(text: str) -> str:
    """把「小鸡G7Pro」拆成「小鸡 G7 Pro」，方便别名替换和匹配。"""
    s = (text or "").strip()
    s = re.sub(r"([\u4e00-\u9fff])([A-Za-z0-9])", r"\1 \2", s)
    s = re.sub(r"([A-Za-z0-9])([\u4e00-\u9fff])", r"\1 \2", s)
    s = re.sub(r"([A-Za-z]+)(\d+)", r"\1 \2", s)
    s = re.sub(r"(\d+)([A-Za-z]+)", r"\1 \2", s)
    compact = re.sub(r"\b([A-Za-z]) (\d+)\b", r"\1\2", s)
    return compact


def _expand_search_queries(query: str) -> List[str]:
    raw = (query or "").strip()
    if not raw:
        return []
    spaced = _split_model_tokens(raw)
    variants = [raw]
    if spaced != raw:
        variants.append(spaced)
    return variants[:3]


class HardwareScraperService:
    """硬件刮削：Wikidata / 维基百科 / Wikimedia + 什么值得买（国内数码设备）。"""

    def _headers(self) -> Dict[str, str]:
        return {
            "User-Agent": WIKIMEDIA_UA,
            "Accept": "application/json",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }

    def _client_options(self) -> List[dict]:
        options: List[dict] = []
        if settings.effective_proxy_url:
            options.append({"proxy": settings.effective_proxy_url})
        options.extend([
            {"trust_env": True},
            {"proxy": "http://127.0.0.1:7897"},
            {"proxy": "http://127.0.0.1:7890"},
            {"trust_env": False},
        ])
        # 去重（proxy 可能与 7897 重复）
        seen = set()
        unique = []
        for opt in options:
            key = tuple(sorted(opt.items()))
            if key not in seen:
                seen.add(key)
                unique.append(opt)
        return unique

    async def _get_json(self, client: httpx.AsyncClient, url: str, params: Dict[str, Any]) -> Dict[str, Any]:
        res = await client.get(url, params=params)
        res.raise_for_status()
        return res.json()

    def _combined_text(self, entity: Dict[str, Any]) -> str:
        labels = entity.get("labels") or {}
        descs = entity.get("descriptions") or {}
        bits = [
            _pick_label(labels, "zh-hans", "zh-cn", "zh", "mul", "en") or "",
            _pick_label(descs, "zh-hans", "zh-cn", "zh", "en", "mul") or "",
        ]
        return " ".join(bits).lower()

    def _is_hardware_entity(self, entity: Dict[str, Any]) -> bool:
        title_text = self._combined_text(entity)
        if any(h in title_text for h in REJECT_TITLE_HINTS):
            return False

        type_ids = set(_entity_ids_from_claims(entity, "P31")) | set(_entity_ids_from_claims(entity, "P279"))
        if type_ids & REJECT_TYPE_IDS:
            return False

        hardware_types = type_ids & (HARDWARE_TYPE_IDS - {"Q10929058"})
        if hardware_types:
            return True

        has_product_model = "Q10929058" in type_ids
        has_hw_keyword = any(k in title_text for k in HARDWARE_KEYWORDS)
        if has_product_model and has_hw_keyword:
            return True
        if has_hw_keyword and type_ids:
            # 未知但带硬件描述的型号类实体（如部分掌机）
            return True
        return False

    def _map_category(self, entity: Dict[str, Any]) -> HardwareCategoryEnum:
        type_ids = set(_entity_ids_from_claims(entity, "P31")) | set(_entity_ids_from_claims(entity, "P279"))
        text = self._combined_text(entity)

        if any(k in text for k in ("charging", "charger", "dock", "底座", "充电", "accessory", "配件")):
            if not any(k in text for k in HANDHELD_HINTS + CONSOLE_HINTS):
                return HardwareCategoryEnum.OTHER
            if any(k in text for k in ("charging", "charger", "dock", "底座", "充电", "accessory")):
                return HardwareCategoryEnum.OTHER

        console_types = {
            "Q241317", "Q1966965", "Q941818", "Q1191150", "Q17589470",
            "Q27496624", "Q56682555",
        }
        peripheral_types = {
            "Q273140", "Q186819", "Q751728", "Q135911675", "Q16338",
            "Q192160", "Q901169", "Q2428421", "Q1570753",
        }
        handheld_types = {"Q68", "Q3966", "Q104851", "Q136352806", "Q941818", "Q27496624"}
        other_types = {"Q189970", "Q208167", "Q25393040", "Q17517379"}

        if type_ids & peripheral_types or any(k in text for k in PERIPHERAL_HINTS):
            return HardwareCategoryEnum.PERIPHERALS
        if type_ids & handheld_types and any(k in text for k in HANDHELD_HINTS):
            return HardwareCategoryEnum.PC_HANDHELD
        if type_ids & other_types or any(k in text for k in OTHER_HINTS):
            return HardwareCategoryEnum.OTHER
        if type_ids & console_types or any(k in text for k in CONSOLE_HINTS):
            if any(k in text for k in HANDHELD_HINTS):
                return HardwareCategoryEnum.PC_HANDHELD
            return HardwareCategoryEnum.CONSOLE
        if any(k in text for k in HANDHELD_HINTS):
            return HardwareCategoryEnum.PC_HANDHELD
        if any(k in text for k in PERIPHERAL_HINTS):
            return HardwareCategoryEnum.PERIPHERALS
        return HardwareCategoryEnum.OTHER

    def _resolve_brand(self, entity: Dict[str, Any], brand_entities: Dict[str, Dict[str, Any]]) -> str:
        org_ids = _entity_ids_from_claims(entity, "P178") + _entity_ids_from_claims(entity, "P176")
        labels: List[str] = []
        for oid in org_ids:
            brand_ent = brand_entities.get(oid) or {}
            label = _pick_label(
                brand_ent.get("labels") or {},
                "zh-hans", "zh-cn", "zh", "mul", "en",
            )
            if label:
                labels.append(label)
        text = self._combined_text(entity)
        haystack = (" ".join(labels) + " " + text).lower()
        for hint, canonical in PREFERRED_BRAND_HINTS:
            if hint in haystack:
                return canonical
        if labels:
            return labels[0]
        return "未知"

    async def _search_wikidata_ids(self, client: httpx.AsyncClient, queries: List[str]) -> List[str]:
        ids: List[str] = []

        async def one(q: str, language: str) -> List[str]:
            try:
                data = await self._get_json(client, WIKIDATA_API, {
                    "action": "wbsearchentities",
                    "search": q,
                    "language": language,
                    "uselang": language,
                    "type": "item",
                    "limit": 6,
                    "format": "json",
                })
                return [item["id"] for item in data.get("search", []) if item.get("id")]
            except Exception as e:
                print(f"[Hardware Scraper] Wikidata search ({language}) error: {e}")
                return []

        tasks = []
        for q in queries[:3]:
            tasks.append(one(q, "zh"))
            tasks.append(one(q, "en"))
        batches = await asyncio.gather(*tasks) if tasks else []
        for batch in batches:
            for qid in batch:
                if qid not in ids:
                    ids.append(qid)
        return ids

    async def _search_wikipedia_ids(self, client: httpx.AsyncClient, queries: List[str]) -> List[str]:
        ids: List[str] = []

        async def one(q: str, lang: str) -> List[str]:
            try:
                data = await self._get_json(client, f"https://{lang}.wikipedia.org/w/api.php", {
                    "action": "query",
                    "generator": "search",
                    "gsrsearch": q,
                    "gsrlimit": 5,
                    "prop": "pageprops",
                    "ppprop": "wikibase_item",
                    "format": "json",
                })
                found = []
                for page in (data.get("query") or {}).get("pages", {}).values():
                    title = page.get("title") or ""
                    if any(h in title.lower() for h in REJECT_TITLE_HINTS):
                        continue
                    qid = (page.get("pageprops") or {}).get("wikibase_item")
                    if qid:
                        found.append(qid)
                return found
            except Exception as e:
                print(f"[Hardware Scraper] Wikipedia search ({lang}) error: {e}")
                return []

        tasks = []
        for q in queries[:2]:
            tasks.append(one(q, "zh"))
            tasks.append(one(q, "en"))
        batches = await asyncio.gather(*tasks) if tasks else []
        for batch in batches:
            for qid in batch:
                if qid not in ids:
                    ids.append(qid)
        return ids

    async def _get_entities(self, client: httpx.AsyncClient, ids: List[str]) -> Dict[str, Dict[str, Any]]:
        if not ids:
            return {}
        data = await self._get_json(client, WIKIDATA_API, {
            "action": "wbgetentities",
            "ids": "|".join(ids),
            "props": "labels|descriptions|claims|sitelinks",
            "format": "json",
        })
        return data.get("entities") or {}

    async def _commons_imageinfo(
        self, client: httpx.AsyncClient, filenames: List[str]
    ) -> Dict[str, Tuple[str, str]]:
        """filename -> (cover_url, banner_url)"""
        result: Dict[str, Tuple[str, str]] = {}
        if not filenames:
            return result

        titles = []
        for name in filenames:
            title = name if name.lower().startswith("file:") else f"File:{name}"
            titles.append(title)

        # MediaWiki 一次 titles 不宜过长
        for i in range(0, len(titles), 10):
            chunk = titles[i:i + 10]
            try:
                data = await self._get_json(client, COMMONS_API, {
                    "action": "query",
                    "titles": "|".join(chunk),
                    "prop": "imageinfo",
                    "iiprop": "url",
                    "iiurlwidth": 960,
                    "format": "json",
                })
            except Exception as e:
                print(f"[Hardware Scraper] Commons imageinfo error: {e}")
                continue

            for page in (data.get("query") or {}).get("pages", {}).values():
                title = page.get("title") or ""
                info = (page.get("imageinfo") or [{}])[0]
                cover = info.get("thumburl") or info.get("url")
                if cover:
                    raw_name = title.replace("File:", "").replace("file:", "")
                    result[raw_name] = (cover, cover)
                    result[title] = (cover, cover)
        return result

    def _score_commons_file(self, file_title: str, product_name: str) -> int:
        title = (file_title or "").lower()
        if any(h in title for h in COMMONS_BAD_FILE_HINTS):
            return -1
        tokens = _tokenize(product_name)
        if not tokens:
            return -1
        hits = sum(1 for t in tokens if t in title)
        if hits == 0:
            return -1
        if len(tokens) >= 2 and hits < min(2, len(tokens)):
            return -1
        if len(tokens) == 1 and hits < 1:
            return -1
        return hits * 10 + (5 if "png" in title else 0)

    async def _commons_search_image(
        self, client: httpx.AsyncClient, product_name: str
    ) -> Optional[Tuple[str, str]]:
        try:
            data = await self._get_json(client, COMMONS_API, {
                "action": "query",
                "list": "search",
                "srnamespace": 6,
                "srsearch": product_name,
                "srlimit": 8,
                "format": "json",
            })
        except Exception as e:
            print(f"[Hardware Scraper] Commons search error: {e}")
            return None

        ranked = []
        for item in (data.get("query") or {}).get("search", []):
            title = item.get("title") or ""
            score = self._score_commons_file(title, product_name)
            if score > 0:
                ranked.append((score, title))
        if not ranked:
            return None
        ranked.sort(key=lambda x: x[0], reverse=True)
        best = ranked[0][1]
        filename = best.replace("File:", "").replace("file:", "")
        info = await self._commons_imageinfo(client, [filename])
        return info.get(filename) or info.get(best)

    async def _wikipedia_extracts(
        self, client: httpx.AsyncClient, titles_by_lang: Dict[str, List[str]]
    ) -> Dict[Tuple[str, str], str]:
        extracts: Dict[Tuple[str, str], str] = {}

        async def one(lang: str, titles: List[str]) -> None:
            if not titles:
                return
            try:
                data = await self._get_json(client, f"https://{lang}.wikipedia.org/w/api.php", {
                    "action": "query",
                    "prop": "extracts",
                    "exintro": 1,
                    "explaintext": 1,
                    "exchars": 400,
                    "titles": "|".join(titles[:8]),
                    "format": "json",
                })
                for page in (data.get("query") or {}).get("pages", {}).values():
                    title = page.get("title")
                    extract = (page.get("extract") or "").strip()
                    if title and extract:
                        extracts[(lang, title)] = extract
            except Exception as e:
                print(f"[Hardware Scraper] Wikipedia extract ({lang}) error: {e}")

        await asyncio.gather(*[
            one(lang, titles) for lang, titles in titles_by_lang.items() if titles
        ])
        return extracts

    def _sitelink_title(self, entity: Dict[str, Any], wiki: str) -> Optional[str]:
        link = (entity.get("sitelinks") or {}).get(wiki) or {}
        return link.get("title")

    def _infer_category_from_text(self, text: str) -> HardwareCategoryEnum:
        blob = (text or "").lower()
        if any(k in blob for k in HANDHELD_HINTS):
            return HardwareCategoryEnum.PC_HANDHELD
        if any(k in blob for k in OTHER_HINTS):
            return HardwareCategoryEnum.OTHER
        if any(k in blob for k in PERIPHERAL_HINTS):
            return HardwareCategoryEnum.PERIPHERALS
        if any(k in blob for k in CONSOLE_HINTS):
            return HardwareCategoryEnum.CONSOLE
        return HardwareCategoryEnum.PERIPHERALS

    def _upgrade_smzdm_image(self, url: Optional[str]) -> Optional[str]:
        if not url:
            return None
        if url.startswith("//"):
            url = "https:" + url
        if url.startswith("http://"):
            url = "https://" + url[len("http://"):]
        return re.sub(r"_d\d+\.(jpg|jpeg|png|webp)$", r"_d800.\1", url, flags=re.I)

    def _clean_product_name(self, title: str) -> str:
        name = html.unescape(title or "").strip()
        name = re.split(r"[|｜]", name)[0].strip()
        return name[:255]

    async def _search_smzdm(
        self, queries: List[str]
    ) -> List[Tuple[float, ScrapedHardwareItem]]:
        """什么值得买公开搜索：覆盖国内手柄/键鼠/主机等数码设备，不绑定具体品牌。"""
        keyword = queries[-1] if queries else ""
        if not keyword:
            return []

        options: List[dict] = [{"trust_env": False}]
        if settings.effective_proxy_url:
            options.append({"proxy": settings.effective_proxy_url})
        options.append({"trust_env": True})

        payload = None
        last_error = None
        headers = {
            "User-Agent": BROWSER_UA,
            "Accept": "application/json",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": "https://www.smzdm.com/",
        }
        for opt in options:
            try:
                async with httpx.AsyncClient(
                    timeout=12.0,
                    follow_redirects=True,
                    headers=headers,
                    **opt,
                ) as client:
                    res = await client.get(SMZDM_API, params={"keyword": keyword})
                    res.raise_for_status()
                    payload = res.json()
                    break
            except Exception as e:
                last_error = e
                continue
        if payload is None:
            print(f"[Hardware Scraper] Smzdm search error: {last_error}")
            return []

        rows = ((payload.get("data") or {}).get("rows") or [])
        scored: List[Tuple[float, ScrapedHardwareItem]] = []
        seen_keys = set()

        for row in rows:
            channel = (row.get("article_channel_name") or "").strip()
            if channel == "文章":
                continue
            title = self._clean_product_name(row.get("article_title") or "")
            if not title:
                continue
            extra = " ".join([
                row.get("article_brand") or "",
                row.get("article_subtitle") or "",
            ])
            blob = f"{title} {extra}"
            score = max(_relevance_score(q, title, extra) for q in queries)
            q_tokens = _tokenize(_normalize_hw_text(queries[0]))
            for q in queries[1:]:
                alt = _tokenize(_normalize_hw_text(q))
                if len(alt) > len(q_tokens):
                    q_tokens = alt
            if q_tokens:
                blob_n = _normalize_hw_text(blob)
                hits = sum(1 for t in q_tokens if t in blob_n)
                need = 2 if len(q_tokens) >= 2 else 1
                if hits < need:
                    continue
                core = []
                for t in q_tokens:
                    if re.search(r"[\u4e00-\u9fff]", t) and len(t) >= 2:
                        core.append(t)
                    elif re.search(r"[a-z]", t) and re.search(r"\d", t):
                        core.append(t)
                    elif t.isalpha() and len(t) >= 4:
                        core.append(t)
                if core and not all(t in blob_n for t in core):
                    continue
            if score < 50:
                continue
            if any(x in title for x in ("保护套", "摇杆帽", "充电底座", "贴纸", "贴膜", "收纳包", "数据线")):
                continue
            pic = self._upgrade_smzdm_image(row.get("article_pic"))
            if not pic:
                continue

            key = re.sub(r"\s+", "", _normalize_hw_text(title))[:18]
            if key in seen_keys:
                continue
            seen_keys.add(key)

            brand = (row.get("article_brand") or "").split("/")[-1].strip() or "未知"
            price = (row.get("article_price") or "").strip() or None
            summary = self._clean_product_name(row.get("article_subtitle") or "") or title
            scored.append((score, ScrapedHardwareItem(
                name=title,
                original_name=title,
                category=self._infer_category_from_text(f"{title} {extra}"),
                brand=brand,
                release_date=None,
                official_price=price,
                specs=summary,
                summary=summary,
                cover_url=pic,
                banner_url=pic,
                photos=None,
                source="什么值得买",
            )))

        scored.sort(key=lambda x: x[0], reverse=True)
        return scored[:8]

    async def _search_wikidata_with_client(
        self,
        client: httpx.AsyncClient,
        queries: List[str],
        category: Optional[str],
    ) -> List[Tuple[float, ScrapedHardwareItem]]:
        wd_ids, wp_ids = await asyncio.gather(
            self._search_wikidata_ids(client, queries),
            self._search_wikipedia_ids(client, queries),
            return_exceptions=True,
        )
        if isinstance(wd_ids, Exception):
            print(f"[Hardware Scraper] Wikidata search error: {wd_ids}")
            wd_ids = []
        if isinstance(wp_ids, Exception):
            print(f"[Hardware Scraper] Wikipedia search error: {wp_ids}")
            wp_ids = []
        qids: List[str] = []
        for qid in wd_ids + wp_ids:
            if qid not in qids:
                qids.append(qid)
        qids = qids[:15]
        scored: List[Tuple[float, ScrapedHardwareItem]] = []
        entities = await self._get_entities(client, qids) if qids else {}
        candidates: List[Tuple[str, Dict[str, Any]]] = []
        org_ids: List[str] = []
        p18_files: List[str] = []

        for qid in qids:
            entity = entities.get(qid)
            if not entity or entity.get("missing") is not None:
                continue
            if not self._is_hardware_entity(entity):
                continue
            candidates.append((qid, entity))
            for prop in ("P178", "P176"):
                for mid in _entity_ids_from_claims(entity, prop):
                    if mid not in org_ids:
                        org_ids.append(mid)
            for fname in _claim_values(entity, "P18"):
                if isinstance(fname, str) and fname not in p18_files:
                    p18_files.append(fname)

        brand_entities = await self._get_entities(client, org_ids[:20]) if org_ids else {}
        image_map = await self._commons_imageinfo(client, p18_files)

        titles_by_lang: Dict[str, List[str]] = {"zh": [], "en": []}
        for _, entity in candidates:
            zh_title = self._sitelink_title(entity, "zhwiki")
            en_title = self._sitelink_title(entity, "enwiki")
            if zh_title:
                titles_by_lang["zh"].append(zh_title)
            if en_title:
                titles_by_lang["en"].append(en_title)
        extracts = await self._wikipedia_extracts(client, titles_by_lang)

        missing_image_jobs = []
        missing_image_keys = []
        for qid, entity in candidates:
            labels = entity.get("labels") or {}
            search_name = _pick_label(labels, "en", "mul", "zh-hans", "zh") or ""
            p18s = [v for v in _claim_values(entity, "P18") if isinstance(v, str)]
            has_img = any(
                fname in image_map and self._score_commons_file(fname, search_name) > 0
                for fname in p18s
            )
            if not has_img:
                if search_name:
                    missing_image_keys.append(qid)
                    missing_image_jobs.append(self._commons_search_image(client, search_name))
        commons_fallbacks: Dict[str, Tuple[str, str]] = {}
        if missing_image_jobs:
            fetched = await asyncio.gather(*missing_image_jobs, return_exceptions=True)
            for qid, pair in zip(missing_image_keys, fetched):
                if isinstance(pair, tuple) and pair:
                    commons_fallbacks[qid] = pair

        for qid, entity in candidates:
            labels = entity.get("labels") or {}
            descs = entity.get("descriptions") or {}
            name = _pick_label(labels, "zh-hans", "zh-cn", "zh", "mul", "en")
            original = _pick_label(labels, "en", "mul", "zh-hans", "zh")
            if not name:
                continue

            mapped_cat = self._map_category(entity)
            if category and category.strip() and category.strip() not in (HARDWARE_CATEGORY_ALL, mapped_cat.value):
                continue

            desc_text = _pick_label(descs, "zh-hans", "zh-cn", "zh", "en", "mul") or ""
            score = max(_relevance_score(q, name, original or "", desc_text) for q in queries)
            if score < 50:
                continue

            brand = self._resolve_brand(entity, brand_entities)

            release = None
            for prop in ("P577", "P571"):
                times = _claim_values(entity, prop)
                if times:
                    release = _parse_wikidata_time(times[0])
                    if release:
                        break

            cover_url = None
            banner_url = None
            p18s = [v for v in _claim_values(entity, "P18") if isinstance(v, str)]
            for fname in p18s:
                if self._score_commons_file(fname, original or name) <= 0:
                    continue
                pair = image_map.get(fname)
                if pair:
                    cover_url, banner_url = pair
                    break
            if not cover_url:
                pair = commons_fallbacks.get(qid)
                if pair:
                    cover_url, banner_url = pair

            zh_title = self._sitelink_title(entity, "zhwiki")
            en_title = self._sitelink_title(entity, "enwiki")
            summary = None
            if zh_title:
                summary = extracts.get(("zh", zh_title))
            if not summary and en_title:
                summary = extracts.get(("en", en_title))
            if not summary:
                summary = _pick_label(descs, "zh-hans", "zh-cn", "zh", "en", "mul")

            specs = _pick_label(descs, "zh-hans", "zh-cn", "zh", "en", "mul")
            source = "Wikidata / 维基百科" if (zh_title or en_title) else "Wikidata"

            scored.append((score, ScrapedHardwareItem(
                name=name,
                original_name=original or name,
                category=mapped_cat,
                brand=brand,
                release_date=release,
                official_price=None,
                specs=specs,
                summary=summary,
                cover_url=cover_url,
                banner_url=banner_url or cover_url,
                photos=None,
                source=source,
            )))

        return scored

    async def _search_wikidata(self, queries: List[str], category: Optional[str]) -> List[Tuple[float, ScrapedHardwareItem]]:
        last_error = None
        for opt in self._client_options():
            try:
                async with httpx.AsyncClient(
                    timeout=15.0,
                    headers=self._headers(),
                    follow_redirects=True,
                    **opt,
                ) as client:
                    return await self._search_wikidata_with_client(client, queries, category)
            except Exception as e:
                last_error = e
                continue
        if last_error:
            print(f"[Hardware Scraper] wiki transports failed: {last_error}")
        return []

    async def search_hardware(self, query: str, category: Optional[str] = None) -> List[ScrapedHardwareItem]:
        q_raw = (query or "").strip()
        if not q_raw:
            return []

        queries = _expand_search_queries(q_raw) or [q_raw]
        wiki_scored, smzdm_scored = await asyncio.gather(
            self._search_wikidata(queries, category),
            self._search_smzdm(queries),
            return_exceptions=True,
        )
        if isinstance(wiki_scored, Exception):
            print(f"[Hardware Scraper] wiki search error: {wiki_scored}")
            wiki_scored = []
        if isinstance(smzdm_scored, Exception):
            print(f"[Hardware Scraper] Smzdm search error: {smzdm_scored}")
            smzdm_scored = []

        scored: List[Tuple[float, ScrapedHardwareItem]] = list(wiki_scored)
        seen_names = {_normalize_hw_text(item.name) for _, item in scored}
        for score, item in smzdm_scored:
            key = _normalize_hw_text(item.name)
            if key in seen_names:
                continue
            if category and category.strip() and category.strip() not in (HARDWARE_CATEGORY_ALL, item.category.value):
                continue
            seen_names.add(key)
            scored.append((score, item))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [item for _, item in scored]


hardware_scraper_service = HardwareScraperService()
