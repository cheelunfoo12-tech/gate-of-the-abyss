"""Four-act campaign state, quest objectives, interactions, and story dialogue."""

from dataclasses import dataclass
import math
import random
from typing import List, Tuple

from src.dungeon import Dungeon
from src.items import Item


@dataclass(frozen=True)
class CampaignLine:
    id: str
    speaker: str
    text: str

    @property
    def banner(self) -> str:
        return f"{self.speaker}：{self.text}" if self.speaker != "系统" else self.text


@dataclass(frozen=True)
class CampaignAct:
    number: int
    title: str
    region: str
    boss_name: str
    intro: CampaignLine
    boss_intro: CampaignLine
    phase_lines: Tuple[Tuple[float, CampaignLine], ...]
    boss_defeat: CampaignLine
    objective: str
    wave_count: int = 0


ACTS = (
    CampaignAct(
        1,
        "第一幕：地面",
        "灰烬荒原与陨落修道院",
        "堕落大主教·马修",
        CampaignLine("A1_DLG_001", "系统", "雨水冲不走灰烬。前方的村庄仍有人活着。"),
        CampaignLine("A1_DLG_008", "堕落大主教·马修", "你听见了吗？封印在哭。"),
        ((0.60, CampaignLine("A1_DLG_009", "堕落大主教·马修", "你以为杀了我，门就会闭上？")),),
        CampaignLine("A1_DLG_010", "系统", "马修倒下。圣物徽记从祭坛上滚落。"),
        "救出铁匠，守住铁匠铺，再击败腐化主教。",
        2,
    ),
    CampaignAct(
        2,
        "第二幕：浅层地底",
        "遗忘墓穴与蛛网洞窟",
        "剧毒女皇·阿拉克涅",
        CampaignLine("A2_DLG_001", "系统", "石墙在渗水。那些水，不全是水。"),
        CampaignLine("A2_DLG_009", "剧毒女皇·阿拉克涅", "你踩进了我的巢。现在，连你的影子也归我。"),
        (
            (0.65, CampaignLine("A2_DLG_010", "剧毒女皇·阿拉克涅", "结网！把他们留给孩子们！")),
            (0.30, CampaignLine("A2_DLG_011", "剧毒女皇·阿拉克涅", "毒液会记住你的名字。")),
        ),
        CampaignLine("A2_DLG_012", "系统", "蛛后坠入毒河。深层通路显露出来。"),
        "摧毁三座血肉祭坛，营救秘法学者，再击败蛛后。",
    ),
    CampaignAct(
        3,
        "第三幕：深层地心",
        "黑曜石熔炉与矮人废墟",
        "熔岩泰坦·赫菲斯托斯",
        CampaignLine("A3_DLG_001", "系统", "每一步都在发烫。这里的岩石记得火。"),
        CampaignLine("A3_DLG_008", "熔岩泰坦·赫菲斯托斯", "谁唤醒了熔炉？谁就留下来添火。"),
        (
            (0.70, CampaignLine("A3_DLG_009", "熔岩泰坦·赫菲斯托斯", "熔炉还要烧！")),
            (0.35, CampaignLine("A3_DLG_010", "熔岩泰坦·赫菲斯托斯", "那就一起沉进火里！")),
        ),
        CampaignLine("A3_DLG_011", "系统", "熔岩泰坦沉入冷却池。地狱之门的坐标显现。"),
        "重启三座水闸，收集三枚地心炎晶，再击败熔岩泰坦。",
    ),
    CampaignAct(
        4,
        "第四幕：地狱之门",
        "焦土炼狱与毁灭王座",
        "毁灭领主·巴尔萨泽",
        CampaignLine("A4_DLG_001", "系统", "天空在燃烧。门后没有归途。"),
        CampaignLine("A4_DLG_009", "毁灭领主·巴尔萨泽", "你带着封印而来。很好——我会亲手把它砸碎。"),
        (
            (0.60, CampaignLine("BOSS_BAAL_P1_005", "毁灭领主·巴尔萨泽", "这座王座……还不够深。")),
            (0.20, CampaignLine("BOSS_BAAL_P2_008", "毁灭领主·巴尔萨泽", "不再需要王座。只要你陪我一起燃尽。")),
        ),
        CampaignLine("BOSS_BAAL_P3_005", "系统", "毁灭领主倒下。地狱火之心掉落。"),
        "抵御三波恶魔，摧毁两座灵魂虹吸塔，击败毁灭领主。",
        3,
    ),
)


EXTENDED_ACT_NAMES = (
    ("第五幕：冰封陵寝", "永冻墓地与失落王朝", "冰霜女王·埃琳"),
    ("第六幕：沉没遗迹", "淹没神殿与潮汐深坑", "深渊神使·涅墨西斯"),
    ("第七幕：猩红高塔", "血色尖塔与骑士回廊", "赤红将军·瓦德"),
    ("第八幕：雾月森林", "月光森原与巨兽巢穴", "千角林王·艾里克"),
    ("第九幕：沙暴帝国", "黄金废都与风蚀陵园", "烈阳女王·塞赫"),
    ("第十幕：雷霆要塞", "云端堡垒与破碎天梯", "雷云统领·佐伊"),
    ("第十一幕：虚空裂隙", "星屑边境与失序回廊", "虚空先知·零"),
    ("第十二幕：时钟之墓", "齿轮墓穴与停摆钟楼", "永恒守门人·克洛诺"),
    ("第十三幕：幽影剧院", "无声舞台与镜像迷宫", "影中戏王·莫里斯"),
    ("第十四幕：龙骨山脉", "焚龙峰与远古巢穴", "灾厄龙母·伊斯塔"),
    ("第十五幕：幽蓝深海", "海渊之下与珊瑚祭坛", "裂鲸之王·诺阿"),
    ("第十六幕：锈蚀工业区", "蒸汽废厂与机械心脏", "铸造主宰·泰坦七号"),
    ("第十七幕：梦境迷宫", "棱镜梦界与倒影世界", "梦魇织主·玛蕾"),
    ("第十八幕：末路彼岸", "白骨荒原与寂灭之门", "寂灭骑士·凯因"),
    ("第十九幕：混沌核心", "扭曲原点与世界裂缝", "混沌原体·奥米伽"),
    ("第二十幕：终焉王座", "永夜终界与诸界余烬", "终焉领主·阿兹瑞尔"),
)


def _build_extended_acts() -> Tuple[CampaignAct, ...]:
    acts: List[CampaignAct] = []
    for act_number, (title, region, boss_name) in enumerate(EXTENDED_ACT_NAMES, start=5):
        is_final = act_number == 20
        intro_text = "这片仍在呼吸。通往下一幕的道路已经出现。" if not is_final else "所有道路汇聚于此。终焉领主正在等待。"
        boss_intro_text = f"{boss_name}：你越过的每一道门，都只是通向我的阶梯。"
        defeat_text = "首领倒下了。通往下一幕的传送门已经开启。" if not is_final else "终焉领主灰飞烟灭。永夜王座正在失去力量。"
        objective = "击败区域首领，打开通往下一幕的传送门。" if not is_final else "击败终焉领主，夺回地狱火之心并封闭最终之门。"
        acts.append(
            CampaignAct(
                act_number,
                title,
                region,
                boss_name,
                CampaignLine(f"A{act_number}_DLG_001", "系统", intro_text),
                CampaignLine(f"A{act_number}_BOSS_001", boss_name, boss_intro_text),
                (
                    (0.60, CampaignLine(f"A{act_number}_BOSS_002", boss_name, "我的领域开始收缩！")),
                    (0.25, CampaignLine(f"A{act_number}_BOSS_003", boss_name, "还不够！所有世界都为我献上火焰！")),
                ),
                CampaignLine(f"A{act_number}_BOSS_004", "系统", defeat_text),
                objective,
                0,
            )
        )
    return tuple(acts)


ACTS += _build_extended_acts()


class Campaign:
    """Tracks the player's act, quest flags, markers, and boss progression."""

    def __init__(self, act_number: int = 1) -> None:
        self.act_number = act_number
        self.smith_rescued = False
        self.smith_defense_complete = False
        self.altars_destroyed = set()
        self.scholar_rescued = False
        self.valves_restarted = set()
        self.crystals_collected = set()
        self.waves_cleared = 0
        self.wave_active = act_number == 4
        self.towers_destroyed = set()
        self.boss_spawned = False
        self.boss_defeated = False
        self.heart_collected = False
        self.relic_collected = False
        self.door_sealed = False
        self.phase_index = 0
        self.boss_imp_timer = 30.0
        self.meteor_cooldown = 5.0
        self.meteor_warning = 0.0
        self.meteor_safe_spots: List[Tuple[float, float]] = []
        self.blackfire_timer = 15.0
        self.blackfire_radius = 8.0
        self.blackfire_damage_timer = 0.0

    @property
    def act(self) -> CampaignAct:
        return ACTS[self.act_number - 1]

    @property
    def boss_unlocked(self) -> bool:
        if self.act_number == 1:
            return self.smith_defense_complete
        if self.act_number == 2:
            return len(self.altars_destroyed) == 3 and self.scholar_rescued
        if self.act_number == 3:
            return len(self.valves_restarted) == 3 and len(self.crystals_collected) == 3
        if self.act_number == 4:
            return self.waves_cleared == 3 and len(self.towers_destroyed) == 2
        return True

    @property
    def objective(self) -> str:
        if self.boss_defeated and self.act_number < len(ACTS):
            return "首领已被击败。进入开启的传送门，继续深入。"
        if self.act_number == 1:
            if not self.smith_rescued:
                return "找到铁匠伊芙恩并救出他。"
            if not self.smith_defense_complete:
                return f"守住铁匠铺：第 {min(self.waves_cleared + 1, 2)}/2 波。"
        elif self.act_number == 2:
            if len(self.altars_destroyed) < 3:
                return f"摧毁血肉祭坛：{len(self.altars_destroyed)}/3。"
            if not self.scholar_rescued:
                return "穿过毒雾屏障，营救秘法学者瑟琳。"
        elif self.act_number == 3:
            if len(self.valves_restarted) < 3:
                return f"重启古代水闸：{len(self.valves_restarted)}/3。"
            if len(self.crystals_collected) < 3:
                return f"收集地心炎晶：{len(self.crystals_collected)}/3。"
        elif self.act_number == 4 and self.waves_cleared < 3:
            return f"抵御恶魔军：第 {self.waves_cleared + 1}/3 波。"
        elif self.act_number == 4 and len(self.towers_destroyed) < 2:
            return f"摧毁灵魂虹吸塔：{len(self.towers_destroyed)}/2。"
        if self.act_number == len(ACTS) and self.boss_defeated:
            if not self.heart_collected:
                return "拾取地狱火之心。"
            if not self.door_sealed:
                return "在终焉王座封闭最后的混沌之门。"
            return "终焉之门已封闭。"
        return f"击败{self.act.boss_name}。"

    def initial_line(self) -> CampaignLine:
        return self.act.intro

    def markers(self, dungeon: Dungeon) -> List[Tuple[str, str, float, float]]:
        """Return (id, label, wx, wy) for currently available quest interactions."""
        rooms = dungeon.rooms

        def room_point(index: int) -> Tuple[float, float]:
            room = rooms[min(index, len(rooms) - 1)]
            cx, cy = room.center
            return cx + 0.5, cy + 0.5

        if self.act_number == 1 and not self.smith_rescued:
            return [("smith", "铁匠", *dungeon.spawn_pos)]
        if self.act_number == 2:
            if len(self.altars_destroyed) < 3:
                return [
                    (f"altar_{i}", "血肉祭坛", *room_point(i))
                    for i in range(1, 4)
                    if i not in self.altars_destroyed
                ]
            if not self.scholar_rescued:
                return [("scholar", "学者", *room_point(len(rooms) - 2))]
        if self.act_number == 3:
            if len(self.valves_restarted) < 3:
                return [
                    (f"valve_{i}", "水闸", *room_point(i))
                    for i in range(1, 4)
                    if i not in self.valves_restarted
                ]
            if len(self.crystals_collected) < 3:
                return [
                    (f"crystal_{i}", "炎晶", *room_point(i + 3))
                    for i in range(3)
                    if i not in self.crystals_collected
                ]
        if self.act_number == 4 and self.waves_cleared == 3:
            if len(self.towers_destroyed) < 2:
                return [
                    (f"tower_{i}", "虹吸塔", *room_point(i))
                    for i in range(1, 3)
                    if i not in self.towers_destroyed
                ]
            if not self.boss_spawned:
                return [("boss", self.act.boss_name, *dungeon.boss_pos)]
            if (
                self.boss_defeated
                and self.heart_collected
                and self.relic_collected
                and not self.door_sealed
            ):
                return [("seal", "封印之门", *dungeon.boss_pos)]
        if self.act_number == len(ACTS) and self.boss_defeated:
            if not self.heart_collected:
                return [("heart", "地狱火之心", *dungeon.boss_pos)]
            if not self.door_sealed:
                return [("seal", "终焉封印", *dungeon.boss_pos)]
        return []

    def interact(self, marker_id: str) -> CampaignLine | None:
        if marker_id == "smith" and self.act_number == 1 and not self.smith_rescued:
            self.smith_rescued = True
            self.wave_active = True
            return CampaignLine("A1_DLG_004", "伊芙恩·铁匠", "锁链断了！守住铺子，我要重燃炉火！")
        if marker_id.startswith("altar_") and self.act_number == 2:
            index = int(marker_id.split("_")[1])
            if index not in self.altars_destroyed:
                self.altars_destroyed.add(index)
                return CampaignLine(
                    f"A2_ALTAR_{index:02d}",
                    "系统",
                    f"血肉祭坛 {len(self.altars_destroyed)}/3 已摧毁。毒雾屏障正在减弱。",
                )
        if marker_id == "scholar" and self.act_number == 2 and not self.scholar_rescued:
            self.scholar_rescued = True
            return CampaignLine(
                "A2_DLG_006",
                "秘法学者·瑟琳",
                "我能为你镶嵌宝石，也能替你重整技能。力量不会白来。",
            )
        if marker_id.startswith("valve_") and self.act_number == 3:
            index = int(marker_id.split("_")[1])
            if index not in self.valves_restarted:
                self.valves_restarted.add(index)
                return CampaignLine(
                    f"A3_VALVE_{index:02d}",
                    "系统",
                    f"古代水闸已重启：{len(self.valves_restarted)}/3。岩浆流速正在下降。",
                )
        if marker_id.startswith("crystal_") and self.act_number == 3:
            index = int(marker_id.split("_")[1])
            if index not in self.crystals_collected:
                self.crystals_collected.add(index)
                count = len(self.crystals_collected)
                text = f"地心炎晶已收集：{count}/3。"
                if count == 3:
                    text += "古代熔炉已为你打造抗火传奇装备。"
                return CampaignLine(f"A3_CRYSTAL_{index:02d}", "系统", text)
        if marker_id.startswith("tower_") and self.act_number == 4:
            index = int(marker_id.split("_")[1])
            if index not in self.towers_destroyed:
                self.towers_destroyed.add(index)
                return CampaignLine(
                    f"A4_TOWER_{index:02d}",
                    "系统",
                    f"灵魂虹吸塔已摧毁：{len(self.towers_destroyed)}/2。",
                )
        if (
            marker_id == "seal"
            and (
                (self.act_number == 4 and self.heart_collected and self.relic_collected)
                or (self.act_number == len(ACTS) and self.heart_collected)
            )
        ):
            self.door_sealed = True
            return CampaignLine(
                "END_SCENE_003",
                "守夜人后裔",
                "以守夜人的血脉为誓——门，到此为止。",
            )
        if marker_id == "boss" and self.boss_unlocked:
            return CampaignLine(
                f"A{self.act_number}_BOSS_APPROACH",
                "系统",
                f"前方就是{self.act.boss_name}。按住阵线，准备迎战。",
            )
        return None

    def reward_item(self, hero_class: str) -> Item:
        """Create the current act's class-specific legendary reward."""
        if self.act_number not in (1, 2, 3, 4):
            bonus = 28 + self.act_number * 2
            crit = 0.08 + self.act_number * 0.008
            names = {
                "Barbarian": ("破界斩魂", "击败首领后强化下一次旋风斩。"),
                "Arcanist": ("诸界棱镜", "技能可在首领之间产生余震。"),
                "Demon Hunter": ("无尽猎弓", "连续闪避与射击会累积猎痕。"),
            }
            name, effect = names[hero_class]
            return Item(
                name=name,
                slot="weapon",
                rarity="Legendary",
                damage_bonus=bonus,
                crit_bonus=crit,
                special_effect=effect,
            )
        rewards = {
            1: {
                "Barbarian": ("雨葬者", 18, 0.04, "旋风斩命中群敌后延长持续时间。"),
                "Arcanist": ("灰烬之眼", 10, 0.12, "火球命中燃烧目标时引发小型火环。"),
                "Demon Hunter": ("暮色双弩", 14, 0.12, "双弩连续命中同一目标可积累猎痕。"),
            },
            2: {
                "Barbarian": ("织命者之刃", 22, 0.05, "跳劈命中受控敌人时释放震荡波。"),
                "Arcanist": ("毒冠", 12, 0.14, "火焰可点燃毒雾并提前引爆。"),
                "Demon Hunter": ("蛛行者护胫", 16, 0.15, "闪避穿过敌人时留下陷阱。"),
            },
            3: {
                "Barbarian": ("地心壁垒", 26, 0.06, "旋风斩蓄积护层，结束时释放火焰反击。"),
                "Arcanist": ("冷却核心", 15, 0.16, "火焰技能可引爆冰环并强化下一击。"),
                "Demon Hunter": ("熔炉双弩", 18, 0.17, "陷阱可附着裂隙并触发岩浆喷射。"),
            },
            4: {
                "Barbarian": ("门卫之誓", 32, 0.08, "跳劈穿越敌人并按命中数生成屏障。"),
                "Arcanist": ("深渊棱镜", 20, 0.20, "瞬移后下个元素技能从原地与落点同时释放。"),
                "Demon Hunter": ("终夜双弩", 24, 0.22, "闪避后进入静猎状态，下一轮射击必暴击。"),
            },
        }
        name, damage, crit, effect = rewards[self.act_number][hero_class]
        return Item(
            name=name,
            slot="weapon",
            rarity="Legendary",
            damage_bonus=damage,
            crit_bonus=crit,
            special_effect=effect,
        )

    def clear_wave(self) -> CampaignLine:
        self.wave_active = False
        self.waves_cleared += 1
        if self.waves_cleared < self.act.wave_count:
            self.wave_active = True
            return CampaignLine(
                f"A{self.act_number}_WAVE_{self.waves_cleared + 1:02d}",
                "系统",
                f"第 {self.waves_cleared + 1} 波敌军逼近！",
            )
        if self.act_number == 1:
            self.smith_defense_complete = True
            return CampaignLine("A1_DLG_004", "伊芙恩·铁匠", "炉火重燃了。去修道院地窖，取回圣物徽记！")
        return CampaignLine("A4_DLG_006", "系统", "三波恶魔军已击退。摧毁传送门两侧的灵魂虹吸塔。")

    def phase_line(self, hp_ratio: float) -> CampaignLine | None:
        if self.phase_index >= len(self.act.phase_lines):
            return None
        threshold, line = self.act.phase_lines[self.phase_index]
        if hp_ratio <= threshold:
            self.phase_index += 1
            return line
        return None

    def update_boss_mechanics(
        self,
        dt: float,
        hp_ratio: float,
        dungeon: Dungeon,
        boss_alive: bool,
        player_position: Tuple[float, float],
    ) -> Tuple[CampaignLine | None, bool, bool]:
        """Advance final boss mechanics; returns dialogue, meteor hit, and imp spawn."""
        if self.act_number != 4 or not boss_alive:
            self.meteor_warning = 0.0
            self.meteor_safe_spots.clear()
            return None, False, False

        imp_spawn = False
        if hp_ratio > 0.60:
            self.boss_imp_timer -= dt
            if self.boss_imp_timer <= 0.0:
                self.boss_imp_timer = 30.0
                imp_spawn = True

        meteor_hit = False
        line = None
        if 0.20 < hp_ratio <= 0.60:
            if self.meteor_warning > 0.0:
                self.meteor_warning = max(0.0, self.meteor_warning - dt)
                if self.meteor_warning == 0.0:
                    px, py = player_position
                    meteor_hit = not any(
                        math.hypot(px - sx, py - sy) <= 1.25
                        for sx, sy in self.meteor_safe_spots
                    )
                    self.meteor_safe_spots.clear()
                    self.meteor_cooldown = 13.0
            else:
                self.meteor_cooldown -= dt
                if self.meteor_cooldown <= 0.0:
                    floors = [
                        (tx + 0.5, ty + 0.5)
                        for ty in range(dungeon.height)
                        for tx in range(dungeon.width)
                        if dungeon.is_walkable(tx + 0.5, ty + 0.5)
                        and math.hypot(tx + 0.5 - player_position[0], ty + 0.5 - player_position[1]) <= 5.0
                    ]
                    if len(floors) < 3:
                        floors = [
                            (tx + 0.5, ty + 0.5)
                            for ty in range(dungeon.height)
                            for tx in range(dungeon.width)
                            if dungeon.is_walkable(tx + 0.5, ty + 0.5)
                        ]
                    self.meteor_safe_spots = random.sample(floors, min(3, len(floors)))
                    self.meteor_warning = 3.0
                    line = CampaignLine(
                        "BOSS_BAAL_P2_004",
                        "系统",
                        "末日流星即将坠落！寻找圣光护盾阵并进入光圈。",
                    )

        if hp_ratio <= 0.20:
            self.blackfire_timer -= dt
            if self.blackfire_timer <= 0.0:
                self.blackfire_timer = 15.0
                self.blackfire_radius = max(3.0, self.blackfire_radius - 0.8)
                line = CampaignLine(
                    "BOSS_BAAL_P3_002",
                    "系统",
                    "黑火正在吞噬场地边缘！向中心移动。",
                )
        return line, meteor_hit, imp_spawn

    def advance_act(self) -> bool:
        if self.act_number >= len(ACTS):
            return False
        self.__init__(self.act_number + 1)
        return True
