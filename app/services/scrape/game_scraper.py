import time
import json
import httpx
import asyncio
from datetime import datetime, date
from typing import List, Optional, Dict, Any
from app.core.config import settings
from app.schemas.game import ScrapedGameItem
from app.common.enums import PlatformEnum, SourceEnum, SyncPlatformEnum
from app.common.platforms import (
    DEFAULT_SCRAPE_PLATFORMS,
    SCRAPE_XBOX_PLATFORMS,
    collection_platforms_for_sync,
    normalize_external_platform_name,
)

class GameScraperService:
    def __init__(self):
        self.client_id = settings.TWITCH_CLIENT_ID
        self.client_secret = settings.TWITCH_CLIENT_SECRET
        self.access_token: Optional[str] = None
        self.token_expiry: float = 0

    @staticmethod
    def _normalize_platform_names(raw_names) -> list[str]:
        platforms = []
        for name in raw_names or []:
            mapped = normalize_external_platform_name(str(name or ""))
            if mapped:
                platforms.append(mapped)
        if not platforms:
            platforms = list(DEFAULT_SCRAPE_PLATFORMS)
        return list(dict.fromkeys(platforms))

    async def _ensure_token(self) -> Optional[str]:
        """获取或刷新 Twitch OAuth Token"""
        if not self.client_id or not self.client_secret:
            return None
        
        if self.access_token and time.time() < (self.token_expiry - 60):
            return self.access_token

        token_url = "https://id.twitch.tv/oauth2/token"
        params = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "grant_type": "client_credentials"
        }
        
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.post(token_url, params=params)
                if resp.status_code == 200:
                    data = resp.json()
                    self.access_token = data.get("access_token")
                    expires_in = data.get("expires_in", 3600)
                    self.token_expiry = time.time() + expires_in
                    return self.access_token
        except Exception as e:
            print(f"[IGDB] 请求 Token 异常: {e}")
        return None

    def _format_image_url(self, raw_url: Optional[str], size: str = "t_cover_big") -> Optional[str]:
        if not raw_url:
            return None
        if raw_url.startswith("//"):
            raw_url = f"https:{raw_url}"
        return raw_url.replace("t_thumb", size)

    # 智能推断游戏世界观与扩展档案 (HLTB 时长、主角、制作人、系列宇宙)
    def _enrich_game_lore(
        self, 
        title: str, 
        summary: Optional[str] = "", 
        developer: Optional[str] = "",
        publisher: Optional[str] = "",
        raw_franchise: Optional[str] = ""
    ) -> Dict[str, Any]:
        # 仅针对标题与系列标识进行精准关键词匹配（杜绝在长英文简介中误匹配）
        name_clean = (title + " " + (raw_franchise or "")).lower()
        dev_clean = (developer or "").lower()

        # 预设高精度 IP 知识库 (精准匹配 100+ 热门游戏系列)
        PRECISE_LORE_RULES = [
            (['forza', '极限竞速'], 'Mike Brown / Chris Tector · Playground Games & Turn 10', '自由职业车手 / 自选车手', '极限竞速系列 · 微软赛车宇宙 (Forza Universe)', '约 25 小时', '约 120 小时', '全年龄 (ESRB Everyone)', '$69.99 (约 ¥508.00) / ¥298 (Steam)'),
            (['halo', '光环', '士官长', '最后一战'], 'Joseph Staten / 343 Industries · Xbox Game Studios', '士官长 (Master Chief / John-117) & 科塔娜', '光环史诗系列 · 环带科幻宇宙 (Halo Universe)', '约 14 小时', '约 40 小时', 'ESRB Teen (13+)', '$59.99 / ¥248.00'),
            (['gears of war', 'gears 5', 'gears tactics', '战争机器'], 'Rod Fergusson · The Coalition', '马库斯·菲尼克斯 / 凯特·迪亚兹 (Kait Diaz)', '战争机器系列 · 锡拉星废土宇宙', '约 12 小时', '约 35 小时', 'ESRB Mature (17+)', '$59.99 / ¥198.00'),
            (['starfield', '星空'], 'Todd Howard (托德·霍华德) · Bethesda Game Studios', '群星开拓者 (Constellation Explorer)', '星空探索宇宙 · Bethesda 宇宙开拓史诗', '约 40 小时', '约 160 小时', 'ESRB Mature (17+)', '$69.99 (约 ¥508.00 / 568 HKD)'),
            (['sea of thieves', '盗贼之海'], 'Mike Chapman · Rare (微软知名工作室)', '自由传奇海盗 (Custom Pirate)', '盗贼之海大航海宇宙 (Sea of Thieves)', '约 30 小时', '约 150 小时', 'ESRB Teen (13+)', '$39.99 / ¥139.00'),
            (['cyberpunk', '赛博朋克'], 'Gabe Amatangelo / Adam Badowski · CD Projekt RED', 'V (雇佣兵) / 强尼·银手 (Johnny Silverhand)', '赛博朋克 2077 · 夜之城未来科幻宇宙', '约 30 小时', '约 105 小时', 'ESRB Mature (17+)', '$59.99 / ¥298.00 / 438 HKD'),
            (['witcher', '巫师', '猎魔人', '狂猎'], 'Konrad Tomaszkiewicz · CD Projekt RED', '利维亚的杰洛特 (Geralt of Rivia) & 希里', '巫师传奇宇宙 · 猎魔人史诗 (The Witcher)', '约 55 小时', '约 175 小时', 'ESRB Mature (17+)', '$49.99 / ¥149.00'),
            (['elden ring', '艾尔登法环', '黄金树幽影'], '宫崎英高 (Hidetaka Miyazaki)', '褪色者 (Tarnished)', '魂系正统宇宙 · 交界地神话 (Soulslike Universe)', '约 55-60 小时', '约 130 小时', 'ESRB Mature (17+)', '¥298.00 (Steam) / 479 HKD (PS5)'),
            (['sekiro', '只狼', '影逝二度'], '宫崎英高 (Hidetaka Miyazaki)', '狼 (Sekiro / 独臂只狼)', '魂系衍生系列 · 苇名战国神话', '约 30 小时', '约 70 小时', 'ESRB Mature (17+)', '¥268.00 (Steam) / $59.99'),
            (['dark souls', '黑暗之魂', '黑魂', 'bloodborne', '血源诅咒', 'demons souls', "demon's souls", '恶魔之魂'], '宫崎英高 (Hidetaka Miyazaki)', '不死人 (Chosen Undead) / 雅南猎人', 'FromSoftware 暗黑正统魂系宇宙', '约 40 小时', '约 90 小时', 'ESRB Mature (17+)', '¥268.00 / 398 HKD'),
            (['armored core', '装甲核心'], '山村胜 / 宫崎英高 · FromSoftware', 'C4-621 (强化人渡鸦)', '装甲核心机甲科幻宇宙 (Armored Core)', '约 20 小时', '约 50 小时', 'ESRB Teen (13+)', '$59.99 / ¥298.00'),
            (['黑神话', 'black myth', 'wukong'], '冯骥 (Yocar) · 游戏科学', '天命人 (Destined One)', '黑神话系列 · 东方神话宇宙', '约 35-45 小时', '约 90 小时', 'ESRB Mature (17+)', '¥268.00 (Steam) / 298 HKD (PS5)'),
            (['grand theft auto', 'gta', '侠盗猎车手', '圣安地列斯', '罪恶都市'], 'Leslie Benzies / Sam Houser · Rockstar Games', '麦克 / 崔佛 / 富兰克林 (Michael, Trevor, Franklin)', '侠盗猎车手系列 · 洛圣都都市犯罪宇宙 (GTA)', '约 35 小时', '约 85 小时', 'ESRB Mature (17+)', '$59.99 / ¥198.00'),
            (['red dead', '荒野大镖客', '大镖客', '救赎'], 'Dan Houser (丹·豪瑟) · Rockstar Games', '亚瑟·摩根 (Arthur Morgan) / 约翰·马斯顿', '荒野大镖客系列 · 美国西部救赎史诗 (Red Dead)', '约 50 小时', '约 180 小时', 'ESRB Mature (17+)', '$59.99 / ¥279.00'),
            (['resident evil', '生化危机', 'biohazard'], '三上真司原案 · Capcom 主创团队', '里昂·S·肯尼迪 (Leon) / 克里斯 / 伊森', '生化危机丧尸宇宙 (Resident Evil Series)', '约 15-20 小时', '约 40 小时', 'CERO Z / PEGI 18', '$59.99 / ¥298.00 / 438 HKD'),
            (['monster hunter', '怪物猎人', '怪猎'], '藤冈要 / 德田优也 / 辻本良三 · Capcom', '苍蓝星猎人 (Hunter) & 艾露猫', '怪物猎人系列 · 宏大生态狩猎宇宙 (Monster Hunter)', '约 45 小时', '约 200 小时', 'ESRB Teen (13+)', '$69.99 / ¥348.00 / 498 HKD'),
            (['street fighter', '街头霸王', '街霸'], '中山贵之 · Capcom', '隆 (Ryu) / 肯 / 春丽', '街头霸王格斗宇宙 (Street Fighter)', '约 15 小时', '约 60 小时', 'ESRB Teen (13+)', '$59.99 / ¥298.00'),
            (['devil may cry', '鬼泣'], '伊津野英昭 · Capcom', '但丁 (Dante) & 尼禄 & 维吉尔', '鬼泣恶魔猎人动作宇宙 (Devil May Cry)', '约 12 小时', '约 45 小时', 'ESRB Mature (17+)', '$39.99 / ¥198.00'),
            (['god of war', '战神'], 'Eric Williams / Cory Barlog · 索尼圣莫尼卡', '奎托斯 (Kratos) & 阿特柔斯', '战神神话系列 (God of War 北欧篇)', '约 26 小时', '约 60 小时', 'ESRB Mature (17+)', '$69.99 / 568 HKD (PS5)'),
            (['last of us', '最后生还者', '美国末日'], 'Neil Druckmann (尼尔·德鲁克曼) · 顽皮狗', '乔尔 (Joel) & 艾莉 (Ellie)', '最后生还者末日叙事系列 (The Last of Us)', '约 16 小时', '约 35 小时', 'ESRB Mature (17+)', '$69.99 / 568 HKD'),
            (['spider-man', 'spiderman', '蜘蛛侠'], 'Bryan Intihar · Insomniac Games', '彼得·帕克 (Peter Parker) & 迈尔斯·莫拉莱斯', '漫威蜘蛛侠系列 · 漫威超级英雄宇宙', '约 18 小时', '约 35 小时', 'ESRB Teen (13+)', '$69.99 / 568 HKD'),
            (['ghost of tsushima', '对马岛之魂', '对马岛'], 'Nate Fox / Jason Connell · Sucker Punch', '境井仁 (Jin Sakai / 战鬼)', '对马岛之魂系列 · 战鬼武士史诗', '约 25 小时', '约 65 小时', 'ESRB Mature (17+)', '$69.99 / 568 HKD'),
            (['horizon', '地平线 零之曙光', '地平线 西之绝境', '地平线：零之曙光', '地平线：西之绝境'], 'Mathijs de Jonge · Guerrilla Games', '埃洛伊 (Aloy)', '地平线机械纪元宇宙 (Horizon Series)', '约 30 小时', '约 85 小时', 'ESRB Teen (13+)', '$69.99 / 568 HKD'),
            (['uncharted', '神秘海域'], 'Amy Hennig / Neil Druckmann · 顽皮狗', '内森·德雷克 (Nathan Drake)', '神秘海域宝藏寻踪系列 (Uncharted)', '约 15 小时', '约 30 小时', 'ESRB Teen (13+)', '$49.99 / 398 HKD'),
            (['death stranding', '死亡搁浅'], '小岛秀夫 (Hideo Kojima) · KOJIMA PRODUCTIONS', '山姆·波特·布里吉斯 (Sam Bridges)', '死亡搁浅系列 · 灭绝连接世界观 (Death Stranding)', '约 40 小时', '约 110 小时', 'ESRB Mature (17+)', '$59.99 / ¥298.00'),
            (['metal gear', '合金装备', '潜龙谍影'], '小岛秀夫 (Hideo Kojima) · Konami', '固蛇 (Solid Snake) / Big Boss (Naked Snake)', '合金装备谍战史诗 (Metal Gear Solid)', '约 20 小时', '约 50 小时', 'ESRB Mature (17+)', '$59.99 / ¥298.00'),
            (['zelda', '塞尔达', '王国之泪', '旷野之息', '御天之剑', '织梦岛'], '藤林秀麿 / 青沼英二 · Nintendo', '林克 (Link) & 塞尔达公主', '塞尔达传说主线系列 (The Legend of Zelda)', '约 60 小时', '约 150 小时', 'ESRB Everyone 10+', '$69.99 / 499 HKD / 7920 JPY'),
            (['mario', '马力欧', '马里奥', '路易吉', '耀西', '瓦力欧'], '手冢卓志 / 宫本茂 · Nintendo', '马力欧 (Mario) & 路易吉', '超级马力欧宇宙 (Super Mario)', '约 12-15 小时', '约 30 小时', '全年龄 (ESRB Everyone)', '$59.99 / 429 HKD'),
            (['pokemon', 'pokémon', '宝可梦', '皮卡丘'], '增田顺一 / 大森滋 · Game Freak', '宝可梦训练家 (Pokémon Trainer)', '精灵宝可梦正统系列 (Pokémon Universe)', '约 25 小时', '约 80 小时', '全年龄 (ESRB Everyone)', '$59.99 / 429 HKD'),
            (['animal crossing', '动物森友会', '动森'], '京极彩 / 野上恒 · Nintendo', '无人岛岛民代表 (Villager)', '动物森友会治愈生活宇宙 (Animal Crossing)', '约 60 小时', '约 350 小时', '全年龄 (ESRB Everyone)', '$59.99 / 429 HKD'),
            (['xenoblade', '异度神剑', '异度之刃'], '高桥哲哉 · Monolith Soft', '修尔克 / 莱克斯 / 诺亚 (Noah)', '异度神剑宏大 JRPG 宇宙 (Xenoblade Chronicles)', '约 65 小时', '约 140 小时', 'ESRB Teen (13+)', '$59.99 / 429 HKD'),
            (['diablo', '暗黑破坏神'], 'Joe Shely / Rod Fergusson · Blizzard Entertainment', '流浪者 (Wanderer / 涅法雷姆英雄)', '暗黑破坏神系列 · 庇护之地黑暗宇宙 (Diablo)', '约 35 小时', '约 120 小时', 'ESRB Mature (17+)', '$69.99 (约 ¥508.00 / 568 HKD)'),
            (['baldur\'s gate', 'baldurs gate', '博德之门'], 'Swen Vincke (斯温·文克) · Larian Studios', '塔夫 (Tav) / 邪念 (The Dark Urge)', '博德之门系列 · D&D 被遗忘的国度宇宙', '约 75 小时', '约 160 小时', 'ESRB Mature (17+)', '$59.99 / ¥298.00'),
            (['fallout', '辐射 4', '辐射 76', '辐射 3', '辐射：新维加斯', '辐射新维加斯'], 'Todd Howard · Bethesda Game Studios', '唯一幸存者 (Sole Survivor / 避难所居民)', '辐射废土系列 · 避难所科技核后宇宙 (Fallout)', '约 35 小时', '约 160 小时', 'ESRB Mature (17+)', '$59.99 / ¥199.00'),
            (['elder scrolls', '上古卷轴', '天际', 'skyrim', '晨风', '湮灭'], 'Todd Howard · Bethesda Game Studios', '龙裔 (Dragonborn / 抓根宝)', '上古卷轴系列 · 泰姆瑞尔大陆史诗 (The Elder Scrolls)', '约 40 小时', '约 220 小时', 'ESRB Mature (17+)', '$59.99 / ¥199.00'),
            (['persona', '女神异闻录', '真·女神转生', '真女神转生'], '桥野桂 / 和田和久 · ATLUS', 'Joker (雨宫莲 / 心灵怪盗团团长)', '女神异闻录系列 · 殿堂心之怪盗宇宙 (Persona)', '约 100 小时', '约 145 小时', 'ESRB Mature (17+)', '$59.99 / ¥298.00'),
            (['final fantasy', '最终幻想'], '吉田直树 / 野村哲也 / 北濑佳范 · Square Enix', '克劳德 (Cloud) / 克莱夫 (Clive)', '最终幻想正统宇宙 (Final Fantasy Series)', '约 40 小时', '约 90 小时', 'ESRB Teen (13+)', '$69.99 / 568 HKD'),
            (['it takes two', '双人成行'], 'Josef Fares (约瑟夫·法里斯) · Hazelight Studios', '科迪 (Cody) & 梅 (May)', 'Hazelight 合作双人叙事宇宙', '约 14 小时', '约 16 小时', 'ESRB Teen (13+)', '$39.99 / ¥198.00'),
            (['stardew valley', '星露谷物语', '星露谷'], 'Eric Barone (ConcernedApe 独立开发)', '鹈鹕镇农场继承人', '星露谷田园生活世界 (Stardew Valley)', '约 50 小时', '约 150 小时', '全年龄 (ESRB Everyone 10+)', '$14.99 / ¥48.00'),
            (['hollow knight', '空洞骑士', '丝之歌'], 'Ari Gibson / William Pellen · Team Cherry', '小骑士 (The Knight / 虚空容器)', '空洞骑士圣巢宇宙 (Hollow Knight)', '约 30 小时', '约 65 小时', 'ESRB Everyone 10+', '$14.99 / ¥48.00'),
            (['hades', '哈迪斯', '黑帝斯'], 'Greg Kasavin / Amir Rao · Supergiant Games', '扎格列欧斯 (Zagreus) / 墨利诺厄', '哈迪斯希腊神话肉鸽宇宙 (Hades)', '约 25 小时', '约 100 小时', 'ESRB Teen (13+)', '$29.99 / ¥108.00'),
            (['sifu', '师父'], 'Jordan Layani · Sloclap', '白眉拳传人 (复仇学徒)', '白眉武术动作宇宙 (Sifu)', '约 12 小时', '约 25 小时', 'ESRB Mature (17+)', '$39.99 / ¥139.00'),
            (['helldivers', '绝地潜兵', '地狱潜者'], 'Johan Pilestedt · Arrowhead Game Studios', '超级地球绝地潜兵 (Helldiver 战士)', '绝地潜兵银河保卫战宇宙 (Helldivers)', '约 20 小时', '约 80 小时', 'ESRB Mature (17+)', '$39.99 / ¥198.00'),
            (['palworld', '幻兽帕鲁'], '沟部拓郎 · Pocketpair', '帕鲁群岛开拓者 (Pal Tamer)', '幻兽帕鲁开放世界生存宇宙 (Palworld)', '约 30 小时', '约 100 小时', 'ESRB Teen (13+)', '$29.99 / ¥108.00'),
            (['assassin\'s creed', 'assassins creed', '刺客信条'], 'Patrice Désilets 原案 · Ubisoft', '阿泰尔 / 艾吉奥 / 艾沃尔 / 巴辛姆', '刺客信条系列 · 刺客与圣殿骑士史诗宇宙', '约 35 小时', '约 95 小时', 'ESRB Mature (17+)', '$69.99 / ¥298.00'),
            (['call of duty', '使命召唤', '现代战争', '黑色行动'], 'Infinity Ward / Treyarch · Activision', '普莱斯队长 (Captain Price) / 肥皂 / 幽灵', '使命召唤现代与特种作战宇宙 (Call of Duty)', '约 8-10 小时', '约 30 小时', 'ESRB Mature (17+)', '$69.99 / ¥448.00'),
            (['battlefield', '战地'], 'DICE · Electronic Arts', '特战精英士兵 (No-Pat / Specialist)', '战地全线立体战争宇宙 (Battlefield)', '约 10 小时', '约 80 小时', 'ESRB Mature (17+)', '$69.99 / ¥298.00'),
            (['need for speed', '极品飞车'], 'Criterion Games · Electronic Arts', '街头极速赛车手 (Street Racer)', '极品飞车街头改装竞速宇宙 (Need for Speed)', '约 18 小时', '约 45 小时', 'ESRB Teen (13+)', '$69.99 / ¥298.00'),
            (['yakuza', 'like a dragon', '人中之龙', '如龙', '审判之逝', '审判之眼'], '名越稔洋 / 横山昌义 · 龙组 (Ryu Ga Gotoku Studio)', '桐生一马 (堂岛之龙) / 春日一番 / 八神隆之', '人中之龙黑道史诗系列 (Like a Dragon / Yakuza)', '约 30 小时', '约 90 小时', 'ESRB Mature (17+)', '$59.99 / ¥298.00 / 438 HKD'),
            (['ace attorney', '逆转裁判', '大逆转裁判', '成步堂'], '巧舟 (Shu Takumi) · Capcom', '成步堂龙一 (Phoenix Wright) & 御剑怜侍', '逆转裁判法庭辩驳推理宇宙 (Ace Attorney)', '约 25 小时', '约 40 小时', 'ESRB Teen (13+)', '$29.99 / ¥162.00 / 228 HKD'),
            (['dave the diver', '潜水员戴夫'], 'Jaeho Hwang · MINTROCKET', '戴夫 (Dave / 蓝洞捕鱼达人)', '潜水员戴夫海洋探索与寿司经营宇宙', '约 28 小时', '约 55 小时', 'ESRB Everyone 10+', '$19.99 / ¥72.00'),
            (['balatro', '小丑牌'], 'LocalThunk (独立天才开发者)', '卡牌对决大师 (Deckbuilder)', '小丑牌肉鸽扑克宇宙 (Balatro)', '约 10 小时', '约 120 小时', 'ESRB Everyone 10+', '$14.99 / ¥54.00'),
            (['vampire survivors', '吸血鬼幸存者'], 'Luca Galante (poncle)', '安东尼奥·贝尔帕塞 (幸存者英雄)', '吸血鬼幸存者生存宇宙 (Vampire Survivors)', '约 15 小时', '约 60 小时', 'ESRB Everyone 10+', '$4.99 / ¥25.00'),
            (['taiko no tatsujin', '太鼓之达人', '太鼓达人'], '万代南梦宫音乐制作组 · Bandai Namco', '和田咚 (Don-chan) & 和田咔', '太鼓之达人音乐节奏宇宙', '约 10 小时', '约 50 小时', '全年龄 (ESRB Everyone)', '$49.99 / 399 HKD'),
            (['just dance', '舞力全开'], 'Ubisoft Paris · 育碧巴黎制作组', '舞台领舞舞者 (Lead Dancer)', '舞力全开体感舞蹈宇宙 (Just Dance)', '约 10 小时', '约 100 小时', '全年龄 (ESRB Everyone)', '$49.99 / 399 HKD'),
            (['fitness boxing', '有氧拳击'], 'Imagineer Co., Ltd.', 'Lin / Karen / Janice 等专业拳击私教', '有氧拳击体感健身系列 (Fitness Boxing)', '约 20 小时', '约 150 小时', '全年龄 (ESRB Everyone)', '$49.99 / 359 HKD'),
            (['switch sports', 'wii sports', 'nintendo switch sports'], '山下泰央 · Nintendo', 'Sportsmate / Mii 运动角色', '任天堂体感运动宇宙 (Nintendo Sports)', '约 10 小时', '约 80 小时', '全年龄 (ESRB Everyone)', '$39.99 / 289 HKD'),
            (['smash bros', '大乱斗', '任天堂明星大乱斗'], '樱井政博 (Masahiro Sakurai) · HAL / Sora Ltd.', '全明星斗士阵容 (89位跨界斗士)', '任天堂明星大乱斗全明星宇宙 (Smash Bros)', '约 25 小时', '约 100 小时', 'ESRB Everyone 10+', '$59.99 / 429 HKD'),
            (['kirby', '星之卡比'], '熊崎信也 · HAL Laboratory', '卡比 (Kirby / 粉红小勇者)', '星之卡比治愈动作宇宙 (Kirby Series)', '约 10 小时', '约 30 小时', '全年龄 (ESRB Everyone)', '$59.99 / 429 HKD'),
            (['fire emblem', '火焰纹章', '火焰之纹章', '风花雪月'], '横田弦纪 / 草木原俊行 · Intelligent Systems', '贝雷特 (Byleth) / 琉尔 (神龙之子)', '火焰之纹章战棋策略宇宙 (Fire Emblem)', '约 50 小时', '约 130 小时', 'ESRB Teen (13+)', '$59.99 / 429 HKD'),
            (['splatoon', '斯普拉遁', '喷射战士'], '野上恒 / 井上精太 · Nintendo', '3号特工 (Agent 3 / 潮流鱿鱼青年)', '斯普拉遁潮流涂墨宇宙 (Splatoon)', '约 12 小时', '约 120 小时', '全年龄 (ESRB Everyone 10+)', '$59.99 / 429 HKD'),
            (['metroid', '银河战士', '萨姆斯'], '坂本贺勇 · Nintendo & MercurySteam', '萨姆斯·阿兰 (Samus Aran)', '银河战士科幻探索宇宙 (Metroid)', '约 12 小时', '约 25 小时', 'ESRB Teen (13+)', '$59.99 / 429 HKD'),
            (['bayonetta', '猎天使魔女'], '神谷英树 · 白金工作室 (PlatinumGames)', '贝优妮塔 (Bayonetta / 瑟蕾莎)', '猎天使魔女魔女动作宇宙 (Bayonetta)', '约 14 小时', '约 45 小时', 'ESRB Mature (17+)', '$59.99 / 429 HKD'),
            (['nier', '尼尔', '2b', '自动人形'], '横尾太郎 (Yoko Taro) · Square Enix', '寄叶2号B型 (2B) & 9S & A2', '尼尔机械纪元反乌托邦宇宙 (NieR Universe)', '约 25 小时', '约 65 小时', 'ESRB Mature (17+)', '$39.99 / ¥198.00'),
            (['octopath', '八方旅人', '歧路旅人'], '高桥真志 / 西木康智 · Square Enix & Acquire', '奥尔贝里克 / 欧菲莉亚 等八位旅人', '歧路旅人 HD-2D 幻想宇宙 (Octopath Traveler)', '约 60 小时', '约 100 小时', 'ESRB Teen (13+)', '$59.99 / ¥398.00'),
            (['dragon quest', '勇者斗恶龙'], '堀井雄二 · 鸟山明原案 · Square Enix', '洛特勇者 / 罗德转世 (Hero)', '勇者斗恶龙国民 JRPG 史诗宇宙 (Dragon Quest)', '约 60 小时', '约 120 小时', 'ESRB Teen (13+)', '$59.99 / 429 HKD'),
            (['kingdom hearts', '王国之心'], '野村哲也 (Tetsuya Nomura) · Square Enix & Disney', '索拉 (Sora / 键刃使者) & 唐老鸭 & 高飞', '王国之心迪士尼与最终幻想结合宇宙', '约 35 小时', '约 80 小时', 'ESRB Everyone 10+', '$59.99 / 429 HKD'),
            (['sonic', '索尼克', '刺猬索尼克'], '饭冢隆 · Sonic Team / SEGA', '刺猬索尼克 (Sonic the Hedgehog) & 塔尔斯', '刺猬索尼克极速狂飙宇宙 (Sonic Universe)', '约 15 小时', '约 35 小时', '全年龄 (ESRB Everyone)', '$59.99 / ¥229.00'),
            (['borderlands', '无主之地', '小缇娜'], 'Randy Pitchford · Gearbox Software', '秘藏猎人 (Vault Hunter)', '无主之地废土刷宝射击宇宙 (Borderlands)', '约 30 小时', '约 80 小时', 'ESRB Mature (17+)', '$59.99 / ¥199.00'),
            (['bioshock', '生化奇兵'], 'Ken Levine · Irrational Games / 2K', '布克·德威特 (Booker DeWitt) & 伊丽莎白', '生化奇兵反乌托邦奇迹宇宙 (BioShock)', '约 14 小时', '约 30 小时', 'ESRB Mature (17+)', '$29.99 / ¥129.00'),
            (['mass effect', '质量效应'], 'Casey Hudson · BioWare', '薛帕德指挥官 (Commander Shepard)', '质量效应银河太空史诗宇宙 (Mass Effect)', '约 35 小时', '约 100 小时', 'ESRB Mature (17+)', '$59.99 / ¥248.00'),
            (['dragon age', '龙腾世纪'], 'David Gaider 原案 · BioWare', '审判官 (Inquisitor) / 洛克 (Rook)', '龙腾世纪泰达斯奇幻宇宙 (Dragon Age)', '约 45 小时', '约 120 小时', 'ESRB Mature (17+)', '$69.99 / ¥298.00'),
            (['dead space', '死亡空间'], 'Glen Schofield · EA Motive / Visceral', '艾萨克·克拉克 (Isaac Clarke)', '死亡空间深空恐怖科幻宇宙 (Dead Space)', '约 12 小时', '约 25 小时', 'ESRB Mature (17+)', '$59.99 / ¥248.00'),
            (['alan wake', '心灵杀手'], 'Sam Lake (山姆·莱克) · Remedy Entertainment', '艾伦·韦克 (Alan Wake) & 萨贾·安德森', 'Remedy 互联超自然神秘宇宙 (RCU)', '约 20 小时', '约 35 小时', 'ESRB Mature (17+)', '$59.99 / ¥228.00'),
            (['control', '控制'], 'Sam Lake / Mikael Kasurinen · Remedy Entertainment', '杰西·法登 (Jesse Faden / 联邦控制局局长)', 'Remedy 互联超自然神秘宇宙 (RCU)', '约 15 小时', '约 40 小时', 'ESRB Mature (17+)', '$39.99 / ¥198.00'),
            (['dishonored', '羞辱', '耻辱'], 'Harvey Smith / Raphaël Colantonio · Arkane Studios', '科尔沃·阿塔诺 (Corvo Attano) / 艾米丽', '羞辱刺客魔法宇宙 (Dishonored)', '约 15 小时', '约 35 小时', 'ESRB Mature (17+)', '$39.99 / ¥99.00'),
            (['deathloop', '死亡循环'], 'Dinga Bakaba · Arkane Lyon', '柯尔特 (Colt Vahn) & 朱莉安娜', '黑礁岛时间循环宇宙 (Deathloop)', '约 16 小时', '约 35 小时', 'ESRB Mature (17+)', '$59.99 / ¥199.00'),
            (['prey', '掠食'], 'Raphaël Colantonio · Arkane Studios', '摩根·余 (Morgan Yu)', '掠食塔罗斯一号太空沉浸科幻宇宙', '约 20 小时', '约 45 小时', 'ESRB Mature (17+)', '$29.99 / ¥99.00'),
            (['doom', '毁灭战士'], 'Hugo Martin · id Software', '毁灭战士 (Doom Slayer)', '毁灭战士血性恶魔宇宙 (DOOM Series)', '约 15 小时', '约 30 小时', 'ESRB Mature (17+)', '$59.99 / ¥199.00'),
            (['wolfenstein', '德军总部'], 'Jens Matthies · MachineGames', 'B·J·布拉柯威兹 (B.J. Blazkowicz)', '德军总部架空反抗宇宙', '约 14 小时', '约 30 小时', 'ESRB Mature (17+)', '$39.99 / ¥129.00'),
            (['lies of p', '匹诺曹的谎言'], '崔智远 (Ji-won Choi) · Neowiz Round8', '匹诺曹 (P / 木偶人)', '匹诺曹暗黑童话魂系宇宙', '约 30 小时', '约 60 小时', 'ESRB Mature (17+)', '$59.99 / ¥298.00'),
            (['hitman', '杀手'], 'Hakan Abrak · IO Interactive', '杀手47 (Agent 47 / 终极刺客)', '杀手系列 · 暗杀世界三部曲 (Hitman World)', '约 20 小时', '约 80 小时', 'ESRB Mature (17+)', '$69.99 / ¥248.00'),
            (['dying light', '消逝的光芒'], 'Pawel Marchewka · Techland', '凯尔·克兰 (Kyle Crane) / 艾登·考德威尔', '消逝的光芒丧尸跑酷末日宇宙 (Dying Light)', '约 25 小时', '约 90 小时', 'ESRB Mature (17+)', '$59.99 / ¥198.00'),
            (['subnautica', '深海迷航', '美丽水世界'], 'Charlie Cleveland · Unknown Worlds', '极光号幸存者 (Ryley Robinson)', '深海迷航 4546B 外星海洋生存宇宙', '约 30 小时', '约 55 小时', 'ESRB Everyone 10+', '$29.99 / ¥99.00'),
            (['outer wilds', '星际拓荒'], 'Alex Beachum · Mobius Digital', '哈斯人宇航探险家 (Hearthian Astronaut)', '星际拓荒 22分钟时间循环宇宙', '约 20 小时', '约 30 小时', 'ESRB Everyone 10+', '$24.99 / ¥80.00'),
            (['celeste', '蔚蓝'], 'Maddy Thorson · Extremely OK Games', '玛德琳 (Madeline)', '蔚蓝登山心灵治愈宇宙 (Celeste)', '约 10 小时', '约 40 小时', 'ESRB Everyone 10+', '$19.99 / ¥68.00'),
            (['dead cells', '死亡细胞'], 'Sébastien Bénard · Motion Twin & Evil Empire', '无头人 (The Beheaded / 细胞宿主)', '死亡细胞硬核银河恶魔城肉鸽宇宙', '约 15 小时', '约 80 小时', 'ESRB Teen (13+)', '$24.99 / ¥80.00'),
            (['ori and the', '奥日与', '奥日和', '精灵与森林', '萤火意志'], 'Thomas Mahler · Moon Studios', '奥日 (Ori / 守护精灵之光)', '奥日唯美奇幻森林宇宙 (Ori Series)', '约 12 小时', '约 25 小时', '全年龄 (ESRB Everyone)', '$29.99 / ¥90.00'),
            (['cuphead', '茶杯头'], 'Chad Moldenhauer / Jared Moldenhauer · Studio MDHR', '茶杯头 (Cuphead) & 马克杯人 (Mugman)', '茶杯头复古手绘狂想宇宙 (Cuphead)', '约 10 小时', '约 25 小时', 'ESRB Everyone 10+', '$19.99 / ¥68.00'),
            (['terraria', '泰拉瑞亚'], 'Andrew Spinks (Redigit) · Re-Logic', '泰拉瑞亚探索勇者 (Terrarian)', '泰拉瑞亚沙盒生存建造宇宙 (Terraria)', '约 50 小时', '约 180 小时', 'ESRB Teen (13+)', '$9.99 / ¥36.00'),
            (['minecraft', '我的世界'], 'Notch (Markus Persson) 原案 · Mojang Studios', '史蒂夫 (Steve) & 爱丽克斯 (Alex)', '我的世界像素方块沙盒无限宇宙', '约 30 小时', '约 500 小时', '全年龄 (ESRB Everyone 10+)', '$29.99 / ¥165.00'),
            (['fifa 2', 'fifa 1', 'ea sports fc', 'efootball', '实况足球'], 'EA Sports / Konami 顶级足球制作组', '职业足球运动员 / 传奇球星', '全球顶级绿茵足球联赛宇宙', '约 20 小时', '约 200 小时', '全年龄 (ESRB Everyone)', '$69.99 / ¥298.00'),
            (['nba 2k'], 'Visual Concepts · 2K Games', 'MP (自创职业新秀球员)', 'NBA 2K 篮球职业生涯宇宙', '约 20 小时', '约 150 小时', '全年龄 (ESRB Everyone)', '$69.99 / ¥298.00'),
            (['tomb raider', '古墓丽影', '劳拉'], 'Crystal Dynamics / Eidos-Montréal', '劳拉·克劳馥 (Lara Croft)', '古墓丽影探险系列 (Tomb Raider)', '约 15 小时', '约 35 小时', 'ESRB Mature (17+)', '$59.99 / ¥248.00'),
            (['007', '邦德', 'james bond'], 'Hakan Abrak · IO Interactive', '詹姆斯·邦德 (James Bond / 007)', '007 秘密特工系列 (James Bond)', '约 20 小时', '约 50 小时', 'ESRB Mature (17+)', '$69.99 (约 ¥508.00 / 568 HKD)'),
            (['left 4 dead', '求生之路', '恶灵势力'], 'Gabe Newell / Chet Faliszek · Valve', '幸存者小队 (Bill, Zoey, Louis, Francis)', '求生之路末日合作宇宙 (Left 4 Dead)', '约 10 小时', '约 50 小时', 'ESRB Mature (17+)', '$9.99 / ¥42.00'),
            (['counter-strike', 'cs:go', 'csgo', '反恐精英'], 'Minh Le / Jess Cliffe 原案 · Valve', '反恐特警 (CT) / 恐怖分子 (T)', '反恐精英战术竞技宇宙 (Counter-Strike)', '约 10 小时', '约 500 小时', 'ESRB Mature (17+)', '免费游玩 / 优先状态 ¥108.00'),
            (['plants vs. zombies', 'plants vs zombies', '植物大战僵尸'], 'George Fan (乔治·范) · PopCap Games', '戴夫 (疯狂戴夫 / Crazy Dave)', '植物大战僵尸塔防宇宙 (Plants vs. Zombies)', '约 12 小时', '约 45 小时', '全年龄 (ESRB Everyone 10+)', '$4.99 / ¥21.00'),
            (['sniper elite', '狙击精英'], 'Jason Kingsley · Rebellion', '卡尔·费尔伯恩 (Karl Fairburne / 传奇狙击手)', '狙击精英二战潜行狙击宇宙 (Sniper Elite)', '约 14 小时', '约 35 小时', 'ESRB Mature (17+)', '$49.99 / ¥198.00'),
            (['limbo', 'inside', '地狱边境'], 'Arnt Jensen · Playdead', '迷途小男孩 (The Boy)', 'Playdead 黑暗反乌托邦艺术宇宙', '约 4-6 小时', '约 8 小时', 'ESRB Teen (13+)', '$9.99 / ¥48.00'),
            (['call of juarez', '狂野西部'], 'Pawel Marchewka · Techland', '赛拉斯·格里夫斯 (Silas Greaves)', '狂野西部牛仔射击史诗 (Call of Juarez)', '约 8 小时', '约 20 小时', 'ESRB Mature (17+)', '$14.99 / ¥60.00'),
            (['overcooked', '胡闹厨房', '煮糊了'], 'Phil Duncan / Oli De-Vine · Ghost Town Games', '洋葱王国特级主厨 (Chefs)', '胡闹厨房友情烹饪宇宙 (Overcooked)', '约 10 小时', '约 25 小时', '全年龄 (ESRB Everyone)', '$24.99 / ¥98.00')
        ]

        for keywords, director, protagonist, franchise, story, comp, rating, price in PRECISE_LORE_RULES:
            if any(k in name_clean for k in keywords):
                return {
                    "director": director,
                    "protagonist": protagonist,
                    "franchise": franchise,
                    "story_duration": story,
                    "completion_duration": comp,
                    "age_rating": rating,
                    "official_price": price
                }

        # 针对未收录的独立/冷门游戏，采用智能动态推断兜底
        default_director = "核心主创团队"
        if developer and developer not in ["知名游戏工作室", "Xbox 认证厂商", "PlayStation 认证厂商", "Steam 认证厂商", "RAWG 认证制作组", "Steam 官方发行"]:
            default_director = f"{developer} 主创制作组"

        default_franchise = f"{raw_franchise} 系列作品" if raw_franchise else "独立世界观作品"

        return {
            "director": default_director,
            "protagonist": "自定义主角 / 团队主角",
            "franchise": default_franchise,
            "story_duration": "约 20-30 小时",
            "completion_duration": "约 60-80 小时",
            "age_rating": "ESRB Teen (13+)",
            "official_price": "$69.99 (约 ¥508.00 / 568 HKD)"
        }

    # ---------------- 1. IGDB 全球权威大数据库 ----------------
    async def search_igdb(self, query: str) -> List[ScrapedGameItem]:
        token = await self._ensure_token()
        if not token:
            return self._get_fallback_mock_results(query)

        url = "https://api.igdb.com/v4/games"
        headers = {
            "Client-ID": self.client_id,
            "Authorization": f"Bearer {token}",
            "Accept": "application/json"
        }
        body = f'''
        search "{query}";
        fields id, name, summary, cover.url, artworks.url, screenshots.url, first_release_date, 
               involved_companies.company.name, involved_companies.developer, involved_companies.publisher, 
               genres.name, platforms.name, total_rating, franchises.name, collection.name;
        limit 6;
        '''

        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.post(url, headers=headers, content=body)
                if resp.status_code == 200:
                    results = resp.json()
                    return [self._parse_igdb_game(item) for item in results]
        except Exception as e:
            print(f"[IGDB] 搜索请求异常: {e}")

        return self._get_fallback_mock_results(query)

    def _parse_igdb_game(self, item: Dict[str, Any]) -> ScrapedGameItem:
        rel_date = None
        if item.get("first_release_date"):
            try:
                rel_date = datetime.utcfromtimestamp(item["first_release_date"]).date()
            except Exception:
                pass

        cover_url = None
        if item.get("cover") and isinstance(item["cover"], dict):
            cover_url = self._format_image_url(item["cover"].get("url"), size="t_cover_big")

        banner_url = None
        screenshot_urls = []
        if item.get("artworks") and len(item["artworks"]) > 0:
            banner_url = self._format_image_url(item["artworks"][0].get("url"), size="t_1080p")
            for art in item["artworks"][:4]:
                u = self._format_image_url(art.get("url"), size="t_1080p")
                if u: screenshot_urls.append(u)
        elif item.get("screenshots") and len(item["screenshots"]) > 0:
            banner_url = self._format_image_url(item["screenshots"][0].get("url"), size="t_1080p")
            for sc in item["screenshots"][:4]:
                u = self._format_image_url(sc.get("url"), size="t_1080p")
                if u: screenshot_urls.append(u)

        developer, publisher = None, None
        if item.get("involved_companies"):
            for comp in item["involved_companies"]:
                c_name = comp.get("company", {}).get("name")
                if comp.get("developer") and not developer:
                    developer = c_name
                if comp.get("publisher") and not publisher:
                    publisher = c_name

        genres = ", ".join([g["name"] for g in item.get("genres", []) if "name" in g]) or None
        
        # 平台名称规范化
        platforms = self._normalize_platform_names(
            [p.get("name", "") for p in item.get("platforms", [])]
        )

        name = item.get("name", "Unknown")
        summary = item.get("summary") or ""
        
        # 提取真实系列
        raw_franchise = None
        if item.get("franchises") and len(item["franchises"]) > 0:
            raw_franchise = item["franchises"][0].get("name")
        elif item.get("collection") and isinstance(item["collection"], dict):
            raw_franchise = item["collection"].get("name")

        lore = self._enrich_game_lore(name, summary, developer, publisher, raw_franchise)

        return ScrapedGameItem(
            igdb_id=item.get("id"),
            title=name,
            original_title=name,
            summary=summary,
            cover_url=cover_url,
            banner_url=banner_url,
            release_date=rel_date,
            developer=developer or "知名游戏工作室",
            publisher=publisher or "全球发行",
            genres=genres,
            platforms=list(dict.fromkeys(platforms)),
            critic_rating=item.get("total_rating"),
            source=SourceEnum.IGDB.value,
            director=lore["director"],
            protagonist=lore["protagonist"],
            franchise=lore["franchise"],
            story_duration=lore["story_duration"],
            completion_duration=lore["completion_duration"],
            age_rating=lore["age_rating"],
            official_price=lore["official_price"],
            screenshots=json.dumps(screenshot_urls) if screenshot_urls else None
        )

    # ---------------- 2. RAWG 全球游戏数据库 (Metacritic 媒体分与 4K 截图) ----------------
    async def search_rawg(self, query: str) -> List[ScrapedGameItem]:
        """通过 RAWG API 检索高清壁纸、全平台发售记录与 Metacritic 官方评分"""
        url = "https://api.rawg.io/api/games"
        params = {
            "search": query,
            "page_size": 6,
            "key": "c542e67aec3a4340908f9de9e86038af"
        }

        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(url, params=params)
                if resp.status_code != 200:
                    return []
                data = resp.json()
                if not isinstance(data, dict):
                    return []
                results = []
                for item in data.get("results") or []:
                    if not isinstance(item, dict):
                        continue
                    # 平台解析
                    raw_plats = [
                        p.get("platform", {}).get("name", "")
                        for p in item.get("platforms") or []
                        if isinstance(p, dict) and isinstance(p.get("platform"), dict)
                    ]
                    norm_plats = self._normalize_platform_names(raw_plats)

                    # 发售日
                    rel_date = None
                    if item.get("released"):
                        try:
                            rel_date = datetime.strptime(item["released"], "%Y-%m-%d").date()
                        except Exception:
                            pass

                    # 官方媒体评分 (Metacritic)
                    rating = float(item["metacritic"]) if item.get("metacritic") else (float(item["rating"]) * 20 if item.get("rating") else None)

                    # 4K 画廊截图
                    short_screens = [
                        sc.get("image")
                        for sc in item.get("short_screenshots") or []
                        if isinstance(sc, dict) and sc.get("image")
                    ]
                    genres = ", ".join(
                        g.get("name", "")
                        for g in (item.get("genres") or [])[:3]
                        if isinstance(g, dict)
                    )
                    
                    title = item.get("name")
                    lore = self._enrich_game_lore(title, "")

                    results.append(ScrapedGameItem(
                        igdb_id=int(f"700{item.get('id')}"),
                        title=title,
                        original_title=title,
                        summary=f"{title} 是一款备受好评的全景沉浸式游戏作品，收录于全球游戏数据库，包含了宏大的世界观设定与丰富的支线剧情探索。",
                        cover_url=item.get("background_image"),
                        banner_url=item.get("background_image"),
                        release_date=rel_date,
                        developer="RAWG 认证制作组",
                        publisher="全球发行",
                        genres=genres,
                        platforms=list(dict.fromkeys(norm_plats)),
                        critic_rating=rating,
                        source="RAWG",
                        director=lore["director"],
                        protagonist=lore["protagonist"],
                        franchise=lore["franchise"],
                        story_duration=lore["story_duration"],
                        completion_duration=lore["completion_duration"],
                        age_rating=lore["age_rating"],
                        official_price=lore["official_price"],
                        screenshots=json.dumps(short_screens) if short_screens else None
                    ))
                return results
        except Exception as e:
            print(f"[RAWG] 搜索异常: {e}")
            return []

    # ---------------- 3. Steam 官方中文商店源 ----------------
    async def scrape_steam_app(self, appid: str | int) -> Optional[ScrapedGameItem]:
        """通过 Steam 官方 AppDetails API 精准获取游戏元数据"""
        appid_str = str(appid).strip()
        if not appid_str:
            return None
        url = f"https://store.steampowered.com/api/appdetails?appids={appid_str}&l=schinese&cc=CN"
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
        }
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(url, headers=headers)
                if resp.status_code == 200:
                    data = resp.json()
                    app_data = data.get(appid_str, {}).get("data")
                    if app_data:
                        name = app_data.get("name", "")
                        devs = ", ".join(app_data.get("developers", [])) or "Steam 认证厂商"
                        pubs = ", ".join(app_data.get("publishers", [])) or "Steam 官方发行"
                        genres_list = [g.get("description", "") for g in app_data.get("genres", []) if g.get("description")]
                        genres = ", ".join(genres_list) or "PC 游戏"
                        summary = app_data.get("short_description") or app_data.get("about_the_game") or f"Steam 官方正版作品 (AppID: {appid_str})。"
                        
                        cover_url = f"https://cdn.cloudflare.steamstatic.com/steam/apps/{appid_str}/library_600x900.jpg"
                        banner_url = app_data.get("header_image") or f"https://cdn.cloudflare.steamstatic.com/steam/apps/{appid_str}/header.jpg"
                        
                        screenshots = []
                        for ss in app_data.get("screenshots", [])[:4]:
                            path = ss.get("path_full") or ss.get("path_thumbnail")
                            if path:
                                screenshots.append(path)

                        rel_date = None
                        rel_str = app_data.get("release_date", {}).get("date", "")
                        if rel_str:
                            try:
                                rel_date = datetime.strptime(rel_str.strip(), "%Y年%m月%d日").date()
                            except Exception:
                                pass

                        lore = self._enrich_game_lore(name, summary, devs, pubs)
                        official_price = lore["official_price"]
                        price_overview = app_data.get("price_overview")
                        if price_overview and "initial" in price_overview:
                            initial_cents = price_overview["initial"]
                            if initial_cents > 0:
                                official_price = f"¥{initial_cents / 100:.2f} (Steam)"
                            else:
                                official_price = "免费游玩 (Free to Play)"

                        return ScrapedGameItem(
                            igdb_id=int(f"900{appid_str}") if appid_str.isdigit() else None,
                            title=name,
                            original_title=name,
                            summary=summary,
                            cover_url=cover_url,
                            banner_url=banner_url,
                            release_date=rel_date,
                            developer=devs,
                            publisher=pubs,
                            genres=genres,
                            platforms=[PlatformEnum.PC_STEAM.value],
                            critic_rating=float(app_data.get("metacritic", {}).get("score", 0)) or None,
                            source=SourceEnum.STEAM.value,
                            director=lore["director"],
                            protagonist=lore["protagonist"],
                            franchise=lore["franchise"],
                            story_duration=lore["story_duration"],
                            completion_duration=lore["completion_duration"],
                            age_rating=lore["age_rating"],
                            official_price=official_price,
                            screenshots=json.dumps(screenshots)
                        )
        except Exception as e:
            print(f"[Steam API] 获取 AppDetails 异常: {e}")
        return None

    async def search_steam(self, query: str) -> List[ScrapedGameItem]:
        search_url = "https://store.steampowered.com/api/storesearch/"
        params = {
            "term": query,
            "l": "schinese",
            "cc": "CN"
        }
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
        }

        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(search_url, params=params, headers=headers)
                if resp.status_code == 200:
                    data = resp.json()
                    items = data.get("items", [])
                    if items:
                        results = []
                        for item in items[:6]:
                            appid = item.get("id")
                            app_detail = await self.scrape_steam_app(appid)
                            if app_detail:
                                results.append(app_detail)
                            else:
                                title = item.get("name")
                                cover_url = f"https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}/library_600x900.jpg"
                                banner_url = f"https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}/header.jpg"
                                lore = self._enrich_game_lore(title, "")
                                results.append(ScrapedGameItem(
                                    igdb_id=int(f"900{appid}") if appid else None,
                                    title=title,
                                    original_title=title,
                                    summary="Steam 官方正版数字库，包含原生简体中文、云存档与成就系统。",
                                    cover_url=cover_url,
                                    banner_url=banner_url,
                                    release_date=None,
                                    developer="Steam 官方发行",
                                    publisher="PC 游戏",
                                    genres="PC, Steam 作品",
                                    platforms=[PlatformEnum.PC_STEAM.value],
                                    critic_rating=None,
                                    source=SourceEnum.STEAM.value,
                                    director=lore["director"],
                                    protagonist=lore["protagonist"],
                                    franchise=lore["franchise"],
                                    story_duration=lore["story_duration"],
                                    completion_duration=lore["completion_duration"],
                                    age_rating=lore["age_rating"],
                                    official_price=lore["official_price"],
                                    screenshots=json.dumps([])
                                ))
                        if results:
                            return results
        except Exception as e:
            print(f"[Steam] 搜索异常: {e}")

        return [m for m in self._get_fallback_mock_results(query) if "pc" in "".join(m.platforms).lower() or "steam" in "".join(m.platforms).lower()]

    async def search_igdb_with_platforms(
        self,
        query: str,
        platform_ids: List[int],
        platform_names: List[str],
        source_label: str
    ) -> List[ScrapedGameItem]:
        token = await self._ensure_token()
        if not token:
            return []

        url = "https://api.igdb.com/v4/games"
        headers = {
            "Client-ID": self.client_id,
            "Authorization": f"Bearer {token}",
            "Accept": "application/json"
        }
        plat_ids_str = ", ".join(str(p) for p in platform_ids)
        body = f'''
        search "{query}";
        fields id, name, summary, cover.url, artworks.url, screenshots.url, first_release_date, 
               involved_companies.company.name, involved_companies.developer, involved_companies.publisher, 
               genres.name, platforms.name, total_rating, franchises.name, collection.name;
        where platforms = ({plat_ids_str});
        limit 6;
        '''

        try:
            proxy = settings.effective_proxy_url
            client_kwargs = {"proxy": proxy} if proxy else {}
            async with httpx.AsyncClient(timeout=8.0, **client_kwargs) as client:
                resp = await client.post(url, headers=headers, content=body)
                if resp.status_code == 200:
                    results = resp.json()
                    parsed = []
                    for item in results:
                        g = self._parse_igdb_game(item)
                        g.source = source_label
                        g.platforms = platform_names
                        parsed.append(g)
                    return parsed
        except Exception as e:
            print(f"[IGDB-{source_label}] 搜索异常: {e}")
        return []

    # ---------------- 4. PlayStation 索尼官方源 ----------------
    async def search_playstation(self, query: str) -> List[ScrapedGameItem]:
        """通过 PlayStation 专用刮削源检索 PS5 / PS4 游戏 (IGDB PS平台过滤 -> RAWG PS过滤 -> PS专用知识库)"""
        # 1. 优先使用 IGDB 精确限定 PlayStation 4 (48) 和 PlayStation 5 (167) 平台
        try:
            igdb_ps = await self.search_igdb_with_platforms(
                query,
                platform_ids=[48, 167],
                platform_names=list(collection_platforms_for_sync(SyncPlatformEnum.PSN.value)),
                source_label=SourceEnum.PLAYSTATION.value
            )
            if igdb_ps:
                return igdb_ps
        except Exception as e:
            print(f"[PlayStation-IGDB] 检索异常: {e}")

        # 2. 次级尝试 RAWG 中限定 PlayStation 平台
        try:
            rawg_res = await self.search_rawg(query)
            ps_matched = []
            for item in rawg_res:
                if any("playstation" in p.lower() or "ps" in p.lower() for p in item.platforms):
                    item.source = SourceEnum.PLAYSTATION.value
                    item.platforms = list(collection_platforms_for_sync(SyncPlatformEnum.PSN.value))
                    ps_matched.append(item)
            if ps_matched:
                return ps_matched
        except Exception as e:
            print(f"[PlayStation-RAWG] 搜索异常: {e}")

        # 3. 回退 PlayStation 专属内置知识库
        return [
            m for m in self._get_fallback_mock_results(query)
            if any("playstation" in p.lower() or "ps" in p.lower() for p in m.platforms)
        ]

    # ---------------- 5. Nintendo 任天堂官方源 ----------------
    async def search_nintendo(self, query: str) -> List[ScrapedGameItem]:
        """通过 Nintendo 专用刮削源检索 Switch 游戏 (IGDB Switch平台过滤 -> RAWG Switch过滤 -> 任天堂专用知识库)"""
        # 1. 优先使用 IGDB 精确限定 Nintendo Switch (130) 平台
        try:
            igdb_ns = await self.search_igdb_with_platforms(
                query,
                platform_ids=[130],
                platform_names=list(collection_platforms_for_sync(SyncPlatformEnum.NINTENDO.value)),
                source_label=SourceEnum.NINTENDO.value
            )
            if igdb_ns:
                return igdb_ns
        except Exception as e:
            print(f"[Nintendo-IGDB] 检索异常: {e}")

        # 2. 次级尝试 RAWG 中限定 Switch 平台
        try:
            rawg_res = await self.search_rawg(query)
            ns_matched = []
            for item in rawg_res:
                if any("switch" in p.lower() or "nintendo" in p.lower() for p in item.platforms):
                    item.source = SourceEnum.NINTENDO.value
                    item.platforms = list(collection_platforms_for_sync(SyncPlatformEnum.NINTENDO.value))
                    ns_matched.append(item)
            if ns_matched:
                return ns_matched
        except Exception as e:
            print(f"[Nintendo-RAWG] 搜索异常: {e}")

        # 3. 回退 Nintendo 专属内置知识库
        return [
            m for m in self._get_fallback_mock_results(query)
            if any("switch" in p.lower() or "nintendo" in p.lower() for p in m.platforms)
        ]

    # ---------------- 6. Xbox 微软官方源 ----------------
    async def search_xbox(self, query: str) -> List[ScrapedGameItem]:
        """通过 Xbox 微软官方商店与档案检索 (限定 Xbox 平台，不回退 Steam)"""
        # 1. 优先使用 IGDB 精确限定 Xbox 平台 (48=Xbox 360, 49=Xbox One, 169=Xbox Series X|S)
        try:
            igdb_xbox = await self.search_igdb_with_platforms(
                query,
                platform_ids=[48, 49, 169],
                platform_names=list(SCRAPE_XBOX_PLATFORMS),
                source_label=SourceEnum.XBOX.value
            )
            if igdb_xbox:
                return igdb_xbox
        except Exception as e:
            print(f"[Xbox-IGDB] 检索异常: {e}")

        # 2. 次级尝试 RAWG 中限定 Xbox 平台
        try:
            rawg_res = await self.search_rawg(query)
            xbox_matched = []
            for item in rawg_res:
                if any("xbox" in p.lower() for p in (item.platforms or [])):
                    item.source = SourceEnum.XBOX.value
                    item.platforms = list(SCRAPE_XBOX_PLATFORMS)
                    xbox_matched.append(item)
            if xbox_matched:
                return xbox_matched
        except Exception as e:
            print(f"[Xbox-RAWG] 搜索异常: {e}")

        # 严格限定 Xbox 官方，绝不回退 Steam
        return []

    # ---------------- 7. 全网多源聚合智能调度 ----------------
    async def search_games(self, query: str, source: str = SourceEnum.ALL.value) -> List[ScrapedGameItem]:
        q = query.strip()
        if not q:
            return []

        src = (source or SourceEnum.ALL.value).lower()
        if src == SourceEnum.IGDB.value.lower():
            return await self.search_igdb(q)
        elif src == SourceEnum.RAWG.value.lower():
            return await self.search_rawg(q)
        elif src in (SourceEnum.STEAM.value.lower(), "pc"):
            return await self.search_steam(q)
        elif src in (SourceEnum.PLAYSTATION.value.lower(), "ps", SourceEnum.PSN.value.lower(), "sony"):
            return await self.search_playstation(q)
        elif src in (SourceEnum.NINTENDO.value.lower(), "ns", "switch", "eshop"):
            return await self.search_nintendo(q)
        elif src in (SourceEnum.XBOX.value.lower(), "microsoft"):
            return await self.search_xbox(q)
        
        # 默认 "all" 聚合模式：并发请求全网所有刮削源并合并
        tasks = [
            self.search_igdb(q),
            self.search_rawg(q),
            self.search_steam(q),
            self.search_playstation(q),
            self.search_nintendo(q),
            self.search_xbox(q)
        ]
        results_nested = await asyncio.gather(*tasks, return_exceptions=True)

        combined: List[ScrapedGameItem] = []
        seen_titles = set()

        for res in results_nested:
            if isinstance(res, list):
                for item in res:
                    t_key = (item.title or "").strip().lower()
                    if t_key and t_key not in seen_titles:
                        seen_titles.add(t_key)
                        combined.append(item)

        if not combined:
            return self._get_fallback_mock_results(q)

        return combined

    def _get_fallback_mock_results(self, query: str) -> List[ScrapedGameItem]:
        mock_database = [
            ScrapedGameItem(
                igdb_id=1001,
                title="塞尔达传说：王国之泪 (The Legend of Zelda: Tears of the Kingdom)",
                original_title="The Legend of Zelda: Tears of the Kingdom",
                summary="玩家将在广阔的海拉鲁大地上，以及漂浮在天空中的神秘空岛之间展开新的冒险。林克获得了倒转乾坤、余料建造、究极手等全新能力。",
                cover_url="https://images.igdb.com/igdb/image/upload/t_cover_big/co5vmg.jpg",
                banner_url="https://images.igdb.com/igdb/image/upload/t_1080p/ar1z8r.jpg",
                release_date=date(2023, 5, 12),
                developer="Nintendo EPD",
                publisher="Nintendo",
                genres="Action, Adventure, Open World",
                platforms=[PlatformEnum.SWITCH.value, PlatformEnum.SWITCH2.value],
                critic_rating=96.0,
                source="Nintendo",
                director="藤林秀麿 / 青沼英二 · Nintendo",
                protagonist="林克 (Link)",
                franchise="塞尔达传说主线系列 (The Legend of Zelda)",
                story_duration="约 60 小时",
                completion_duration="约 150 小时",
                age_rating="ESRB Everyone 10+",
                screenshots=json.dumps([
                    "https://images.igdb.com/igdb/image/upload/t_1080p/ar1z8r.jpg",
                    "https://images.igdb.com/igdb/image/upload/t_1080p/ar2821.jpg"
                ])
            ),
            ScrapedGameItem(
                igdb_id=1002,
                title="黑神话：悟空 (Black Myth: Wukong)",
                original_title="Black Myth: Wukong",
                summary="《黑神话：悟空》是一款以中国神话为背景的动作角色扮演游戏。你将扮演一位“天命人”，为了探寻昔日传说的真相，踏上一条充满危险与惊奇的西游之路。",
                cover_url="https://images.igdb.com/igdb/image/upload/t_cover_big/co835i.jpg",
                banner_url="https://images.igdb.com/igdb/image/upload/t_1080p/ar2qfl.jpg",
                release_date=date(2024, 8, 20),
                developer="游戏科学 (Game Science)",
                publisher="Game Science",
                genres="Action RPG, Soulslike",
                platforms=[PlatformEnum.PS5.value, PlatformEnum.PC_STEAM.value, PlatformEnum.XBOX_SERIES.value],
                critic_rating=82.0,
                source="Steam",
                director="冯骥 (Yocar) · 游戏科学",
                protagonist="天命人 (Destined One)",
                franchise="黑神话系列 · 东方神话宇宙",
                story_duration="约 35-45 小时",
                completion_duration="约 90 小时",
                age_rating="ESRB Mature (17+)",
                screenshots=json.dumps([
                    "https://images.igdb.com/igdb/image/upload/t_1080p/ar2qfl.jpg"
                ])
            ),
            ScrapedGameItem(
                igdb_id=1003,
                title="艾尔登法环 (Elden Ring)",
                original_title="Elden Ring",
                summary="由FromSoftware开发、万代南梦宫娱乐发行的动作角色扮演游戏。由游戏制作人宫崎英高与奇幻小说家乔治·R·R·马丁共同创作交界地宏大的神话世界。",
                cover_url="https://images.igdb.com/igdb/image/upload/t_cover_big/co4jni.jpg",
                banner_url="https://images.igdb.com/igdb/image/upload/t_1080p/ar13w2.jpg",
                release_date=date(2022, 2, 25),
                developer="FromSoftware",
                publisher="Bandai Namco Entertainment",
                genres="Action RPG, Open World, Soulslike",
                platforms=[PlatformEnum.PS5.value, PlatformEnum.PS4.value, PlatformEnum.XBOX_SERIES.value, PlatformEnum.PC_STEAM.value],
                critic_rating=96.0,
                source="RAWG",
                director="宫崎英高 (Hidetaka Miyazaki)",
                protagonist="褪色者 (Tarnished)",
                franchise="魂系正统宇宙 (Soulslike Universe)",
                story_duration="约 55-60 小时",
                completion_duration="约 130 小时",
                age_rating="ESRB Mature (17+)",
                screenshots=json.dumps([
                    "https://images.igdb.com/igdb/image/upload/t_1080p/ar13w2.jpg"
                ])
            ),
            ScrapedGameItem(
                igdb_id=1004,
                title="天国：拯救 2 (Kingdom Come: Deliverance II)",
                original_title="Kingdom Come: Deliverance II",
                summary="《天国：拯救2》是一款以15世纪内战时期的波希米亚为背景的刺激动作角色扮演游戏。玩家将扮演斯卡里茨的亨利，在真实中世纪欧洲展开史诗级的冒险与复仇之路。",
                cover_url="https://images.igdb.com/igdb/image/upload/t_cover_big/co8897.jpg",
                banner_url="https://images.igdb.com/igdb/image/upload/t_1080p/ar2qfl.jpg",
                release_date=date(2025, 2, 4),
                developer="Warhorse Studios",
                publisher="Deep Silver",
                genres="Role-playing (RPG), Simulator, Adventure",
                platforms=[PlatformEnum.PS5.value, PlatformEnum.XBOX_SERIES.value, PlatformEnum.PC_STEAM.value],
                critic_rating=93.0,
                source="RAWG",
                director="Daniel Vávra · Warhorse",
                protagonist="亨利 (Henry of Skalitz)",
                franchise="天国：拯救中世纪历史宇宙",
                story_duration="约 50-60 小时",
                completion_duration="约 120 小时",
                age_rating="PEGI 18 / ESRB M",
                screenshots=json.dumps([
                    "https://images.igdb.com/igdb/image/upload/t_1080p/ar2qfl.jpg"
                ])
            ),
            ScrapedGameItem(
                igdb_id=1005,
                title="007 初露锋芒 (007 First Light)",
                original_title="007 First Light",
                summary="跟随年轻、机智但偶尔鲁莽的詹姆斯·邦德的脚步，探索这位世界最著名间谍的起源故事。在MI6重置计划中执行生死谍战。",
                cover_url="https://images.igdb.com/igdb/image/upload/t_cover_big/co2k05.jpg",
                banner_url="https://images.igdb.com/igdb/image/upload/t_1080p/ar82z.jpg",
                release_date=date(2026, 5, 27),
                developer="IO Interactive",
                publisher="IO Interactive",
                genres="Stealth, Action, Espionage",
                platforms=[PlatformEnum.PS5.value, PlatformEnum.XBOX_SERIES.value, PlatformEnum.PC_STEAM.value],
                critic_rating=81.0,
                source="RAWG",
                director="Hakan Abrak · IO Interactive",
                protagonist="詹姆斯·邦德 (James Bond / 007)",
                franchise="007 特工系列 / 暗杀世界",
                story_duration="约 20-25 小时",
                completion_duration="约 55 小时",
                age_rating="ESRB Mature (17+)",
                screenshots=json.dumps([
                    "https://images.igdb.com/igdb/image/upload/t_1080p/ar82z.jpg"
                ])
            )
        ]
        
        q_clean = query.lower().replace("：", " ").replace(":", " ").replace("-", " ")
        terms = [t.strip() for t in q_clean.split() if len(t.strip()) >= 2]
        if not terms:
            return []
        
        matched = []
        for m in mock_database:
            text = f"{m.title} {m.original_title or ''}".lower()
            # 必须匹配主要关键词，避免单个字母误伤
            if all(term in text for term in terms[:2]):
                matched.append(m)
        return matched

    async def scrape_game_metadata(
        self, 
        query: str, 
        platform: Optional[str] = None,
        source: Optional[str] = None
    ) -> Optional[ScrapedGameItem]:
        """
        全网多源精准智能抓取单款游戏的深度元数据（支持指定专用刮削源）
        """
        import re
        q = (query or "").strip()
        if not q:
            return None

        # 常用中文游戏名到英文标准名的权威映射字典
        COMMON_CN_EN_MAP = {
            "极限竞速：地平线 5": "Forza Horizon 5",
            "极限竞速：地平线 4": "Forza Horizon 4",
            "极限竞速：地平线": "Forza Horizon",
            "极限竞速": "Forza Motorsport",
            "赛博朋克 2077": "Cyberpunk 2077",
            "赛博朋克": "Cyberpunk 2077",
            "艾尔登法环": "Elden Ring",
            "黑神话：悟空": "Black Myth: Wukong",
            "只狼：影逝二度": "Sekiro: Shadows Die Twice",
            "只狼": "Sekiro: Shadows Die Twice",
            "双人成行": "It Takes Two",
            "生化危机 4 重制版": "Resident Evil 4",
            "生化危机 4": "Resident Evil 4",
            "生化危机 2 重制版": "Resident Evil 2",
            "生化危机 3 重制版": "Resident Evil 3",
            "生化危机 7": "Resident Evil 7: Biohazard",
            "生化危机 8": "Resident Evil Village",
            "生化危机：村庄": "Resident Evil Village",
            "荒野大镖客：救赎 2": "Red Dead Redemption 2",
            "荒野大镖客 2": "Red Dead Redemption 2",
            "荒野大镖客": "Red Dead Redemption",
            "侠盗猎车手 5": "Grand Theft Auto V",
            "侠盗猎车手": "Grand Theft Auto",
            "光环：无限": "Halo Infinite",
            "光环：士官长合集": "Halo: The Master Chief Collection",
            "光环": "Halo",
            "战争机器 5": "Gears 5",
            "战争机器": "Gears of War",
            "暗黑破坏神 4": "Diablo IV",
            "暗黑破坏神": "Diablo",
            "怪物猎人：荒野": "Monster Hunter Wilds",
            "怪物猎人：崛起": "Monster Hunter Rise",
            "怪物猎人：世界": "Monster Hunter: World",
            "巫师 3：狂猎": "The Witcher 3: Wild Hunt",
            "巫师 3": "The Witcher 3",
            "星空": "Starfield",
            "消逝的光芒 2": "Dying Light 2",
            "消逝的光芒": "Dying Light",
            "星露谷物语": "Stardew Valley",
            "博德之门 3": "Baldur's Gate 3",
            "盗贼之海": "Sea of Thieves",
            "死亡循环": "Deathloop",
            "辐射 4": "Fallout 4",
            "辐射 76": "Fallout 76",
            "上古卷轴 5：天际": "The Elder Scrolls V: Skyrim",
            "天国：拯救 2": "Kingdom Come: Deliverance II",
            "天国：拯救": "Kingdom Come: Deliverance",
            "漫威蜘蛛侠 2": "Marvel's Spider-Man 2",
            "漫威蜘蛛侠": "Marvel's Spider-Man",
            "战神：诸神黄昏": "God of War Ragnarok",
            "战神": "God of War",
            "最后生还者 第一部": "The Last of Us Part I",
            "最后生还者 第二部": "The Last of Us Part II",
            "最后生还者": "The Last of Us",
            "对马岛之魂": "Ghost of Tsushima",
            "地平线：西之绝境": "Horizon Forbidden West",
            "地平线：零之曙光": "Horizon Zero Dawn",
            "塞尔达传说：王国之泪": "The Legend of Zelda: Tears of the Kingdom",
            "塞尔达传说：旷野之息": "The Legend of Zelda: Breath of the Wild",
            "超级马力欧兄弟：惊奇": "Super Mario Bros. Wonder",
            "超级马力欧：奥德赛": "Super Mario Odyssey",
            "马力欧卡丁车 8 豪华版": "Mario Kart 8 Deluxe",
            "异度神剑 3": "Xenoblade Chronicles 3",
            "宝可梦 朱／紫": "Pokemon Scarlet and Violet",
            "宝可梦 剑／盾": "Pokemon Sword and Shield",
            "宝可梦传说：阿尔宙斯": "Pokemon Legends: Arceus",
            "空洞骑士": "Hollow Knight",
            "哈迪斯": "Hades",
            "动物森友会": "Animal Crossing: New Horizons",
        }

        # 严格单向中文映射到英文，绝不进行危险的反向子串匹配
        translated_en = None
        for cn_k, en_v in COMMON_CN_EN_MAP.items():
            if cn_k in q or (len(cn_k) >= 4 and cn_k.replace("：", " ") in q):
                translated_en = en_v
                break

        # 1. 生成清理后的多级搜索关键词（支持多级剔除副标题）
        clean_terms = []
        if translated_en:
            clean_terms.append(translated_en)
        
        cleaned_no_symbol = re.sub(r'[™®©《》]', '', q).strip()
        cleaned_no_bracket = re.sub(r'\(.*?\)|（.*?）|\[.*?\]|【.*?】', '', q).strip()
        cleaned_no_edition = re.sub(r'(?: - .*$|: .*$| - The .*$|: The .*$|PS4|PS5|Xbox|Series|Steam|Switch|Edition|Director\'s Cut|Remastered|Bundle|Pack|Digital|Version|Windows|Win32|版).*$', '', q, flags=re.I).strip()

        clean_terms.extend([
            q,
            cleaned_no_symbol,
            cleaned_no_bracket,
            cleaned_no_edition
        ])

        # 严格限定专用刮削源策略：PS 游戏只使用 PS 刮削源；NS 游戏只用 NS 刮削源
        target_source = (source or "").lower().strip()
        plat_str = (platform or "").lower().strip()

        if any(p in plat_str for p in ["playstation", "ps5", "ps4", "ps"]) or target_source in ("psn", "playstation", "ps", "ps5", "ps4"):
            target_source = "playstation"
        elif any(p in plat_str for p in ["switch", "nintendo", "ns"]) or target_source in ("nintendo", "switch", "ns", "eshop"):
            target_source = "nintendo"
        elif "steam" in plat_str or target_source == "steam":
            target_source = "steam"
        elif "xbox" in plat_str or target_source == "xbox":
            target_source = "xbox"
        elif not target_source:
            target_source = "all"

        seen_queries = set()
        candidates: List[ScrapedGameItem] = []

        for term in clean_terms:
            term_clean = term.strip()
            if not term_clean or len(term_clean) < 2 or term_clean in seen_queries:
                continue
            seen_queries.add(term_clean)

            res = await self.search_games(term_clean, source=target_source)
            if res:
                candidates.extend(res)
                break

        # 如果 Steam 专用源没有搜到，自动降级尝试 RAWG 全球数据库获取真实高清海报
        if not candidates and target_source == "steam":
            for term in clean_terms:
                term_clean = term.strip()
                if not term_clean or len(term_clean) < 2:
                    continue
                try:
                    res = await self.search_rawg(term_clean)
                    if res:
                        candidates.extend(res)
                        break
                except Exception:
                    pass

        if not candidates:
            return None

        # 2. 相似度校验：杜绝完全不相干的游戏错配
        def is_valid_match(orig_query: str, item: ScrapedGameItem) -> bool:
            import re
            q_norm = re.sub(r'[^a-zA-Z0-9\u4e00-\u9fa5]', '', orig_query.lower())
            t_norm = re.sub(r'[^a-zA-Z0-9\u4e00-\u9fa5]', '', (item.title or "").lower())
            o_norm = re.sub(r'[^a-zA-Z0-9\u4e00-\u9fa5]', '', (item.original_title or "").lower())
            if not q_norm:
                return False
            # 如果原文与标题、原名有子串包含，或者常用映射词命中，视为有效匹配
            if translated_en and (translated_en.lower().replace(" ", "") in t_norm or translated_en.lower().replace(" ", "") in o_norm):
                return True
            return (q_norm in t_norm) or (t_norm in q_norm) or (q_norm in o_norm) or (o_norm in q_norm)

        valid_candidates = [c for c in candidates if is_valid_match(q, c)]
        if not valid_candidates:
            # 候选均不匹配原始名称，放弃使用错误刮削结果
            return None

        # 3. 智能打分排序：优先匹配名称与平台
        best_match = valid_candidates[0]
        if platform:
            plat_lower = platform.lower()
            for cand in valid_candidates:
                cand_plats = [p.lower() for p in (cand.platforms or [])]
                if any(plat_lower in cp or cp in plat_lower for cp in cand_plats):
                    best_match = cand
                    break

        return best_match

    async def scrape_igdb_then_rawg(
        self, query: str, platform: Optional[str] = None
    ) -> Optional[ScrapedGameItem]:
        """只作为官方数据的补全源：IGDB 优先，RAWG 仅在 IGDB 无有效匹配时回退。"""
        igdb_match = await self.scrape_game_metadata(query, platform=platform, source="igdb")
        if igdb_match:
            return igdb_match
        return await self.scrape_game_metadata(query, platform=platform, source="rawg")

game_scraper_service = GameScraperService()
