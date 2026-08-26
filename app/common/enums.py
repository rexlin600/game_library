from enum import Enum

class PlatformEnum(str, Enum):
    """所属平台枚举"""
    PS5 = "PlayStation 5"
    PS4 = "PlayStation 4"
    SWITCH = "Nintendo Switch"
    SWITCH2 = "Nintendo Switch 2"
    XBOX_SERIES = "Xbox Series X|S"
    PC_STEAM = "PC / Steam"
    PC_EPIC = "PC / Epic"


class MediaTypeEnum(str, Enum):
    """介质版本枚举"""
    PHYSICAL_DISC = "实体光盘"
    PHYSICAL_CARTRIDGE = "实体卡带"
    DIGITAL = "数字版"
    COLLECTORS_EDITION = "典藏限定"


class PlayStatusEnum(str, Enum):
    """游戏游玩状态枚举"""
    UNPLAYED = "unplayed"      # 未开始 / 未开坑
    PLAYING = "playing"        # 游玩中
    COMPLETED = "completed"    # 已通关 / 已通过
    PLATINUM = "platinum"      # 已白金 / 全成就
    ABANDONED = "abandoned"    # 已弃坑
    SOLD = "sold"              # 已出售


class RegionEnum(str, Enum):
    """发行区服枚举"""
    HK = "港区"
    JP = "日区"
    CN = "国行"
    CN_SERVER = "国服"
    CN_STEAM = "国区"
    TW = "台区"
    US = "美区"
    EU = "欧区"
    KR = "韩区"
    GLOBAL = "全区"


class CurrencyEnum(str, Enum):
    """交易结算币种枚举"""
    CNY = "CNY"  # 人民币
    HKD = "HKD"  # 港币
    JPY = "JPY"  # 日元
    USD = "USD"  # 美元


class PurchaseChannelEnum(str, Enum):
    """主流入手平台 / 购买渠道枚举"""
    # 国内主流电商
    PDD = "拼多多"
    JD = "京东自营"
    TB = "淘宝/天猫"
    XIANYU = "闲鱼"
    DOUYIN = "抖音电商"
    
    # 官方数字商店
    PS_STORE = "PlayStation Store"
    ESHOP = "Nintendo eShop"
    XBOX_STORE = "Xbox Store"
    STEAM = "Steam"
    
    # PC 及其他分发渠道
    HEYBOX = "小黑盒"
    SONKWO = "杉果游戏"
    EPIC = "Epic Games Store"
    GOG = "GOG.com"
    UBISOFT = "Ubisoft Connect"
    EA_APP = "EA App"
    
    # 线下与海淘
    HAITAO = "海外海淘"
    OFFLINE_STORE = "线下电玩实体店"
    OTHER = "其他"


class HardwareCategoryEnum(str, Enum):
    """硬件设备主分类枚举"""
    CONSOLE = "游戏主机"           # 游戏主机 (PS5, PS4, Switch, Switch 2, Xbox, etc.)
    PERIPHERALS = "游戏外设"       # 游戏外设 (手柄, 键鼠, 摇杆, 方向盘, etc.)
    PC_HANDHELD = "PC / 掌机"      # PC主机 / 游戏掌机 (Steam Deck, ROG Ally, 游戏本, etc.)
    OTHER = "其他配件"             # 其他配件 (VR头显, 耳机, 拓展坞, 采集卡, etc.)



class HardwareStatusEnum(str, Enum):
    """硬件设备使用状态枚举"""
    ACTIVE = "active"              # 主力服役中
    IDLE = "idle"                  # 闲置备用
    COLLECTED = "collected"        # 收藏封箱
    REPAIRING = "repairing"        # 故障保修
    SOLD = "sold"                  # 已转手回血


class HardwareConditionEnum(str, Enum):
    """硬件成色枚举"""
    BRAND_NEW = "全新未拆"
    LIKE_NEW = "99新/仅拆封"
    VERY_GOOD = "95新/微瑕"
    GOOD = "9成新/正常成色"
    BATTLE_TESTED = "战损/功能完好"
