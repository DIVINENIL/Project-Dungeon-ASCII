"""models.py - Character, Monster, Item, Inventory logic for ASCII Dungeon.

ไฟล์นี้เก็บเฉพาะ "ตรรกะเกม" (ไม่มีการ print/input) เพื่อให้ทดสอบด้วย pytest ได้ง่าย
"""
import math
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

# ตัวสุ่มกลางของเกม (ใน test สามารถ seed ได้: models.rng.seed(1))
rng = random.Random()

SLOTS = ["Neck", "Head", "Body", "Legs", "Feet", "Hands", "Weapon"]
BASE_INVENTORY = 10
MAX_SANITY = 100
BASE_AMBUSH = 0.30          # โอกาสลอบโจมตีพื้นฐานของมอนสเตอร์
BASE_DODGE = 0.05
BASIC_PHYS_COST = 8         # Stamina ที่ใช้ต่อการโจมตีกายภาพ
BASIC_MAGIC_COST = 15       # MP ที่ใช้ต่อการโจมตีเวท
ELIXIR_NAME = "Elixir of Cure"

# ชื่อ Passive
ALL_FOR_FAMILY = "All for my only family"
NEVER_GIVE_UP = "Never give up"
MAGIC_EXPERT = "Magic Expert"
CHARMING_GIRL = "Charming girl"
NO_FEAR = "No fear upon death"
EXPERIENCE = "Experience"


# --------------------------------------------------------------------------
# Item
# --------------------------------------------------------------------------
@dataclass
class Item:
    name: str
    kind: str                      # "equip" | "consumable" | "quest"
    desc: str = ""
    slot: Optional[str] = None     # เฉพาะ equip
    effects: Dict[str, float] = field(default_factory=dict)

    def copy(self) -> "Item":
        return Item(self.name, self.kind, self.desc, self.slot, dict(self.effects))

    def describe(self) -> str:
        labels = {"phys": "Physical Damage", "magic": "Magic Damage",
                  "armor": "Damage Reduction", "sanity_resist": "Sanity Loss Reduction"}
        parts = []
        for k, v in self.effects.items():
            if k in labels:
                parts.append(f"+{int(v * 100)}% {labels[k]}")
            elif k == "inv":
                parts.append(f"+{int(v)} Inventory slots")
            else:
                parts.append(f"{k.upper() if k in ('hp', 'mp') else k.capitalize()} +{int(v)}")
        head = f"{self.name}"
        if self.slot:
            head += f" [{self.slot}]"
        return f"{head}: {self.desc} ({', '.join(parts)})" if parts else f"{head}: {self.desc}"


# --------------------------------------------------------------------------
# Skill
# --------------------------------------------------------------------------
@dataclass
class Skill:
    name: str
    desc: str
    resource: str = "stamina"      # "stamina" | "mp"
    cost: int = 0
    hp_cost: int = 0
    power: float = 0.0             # 0 = ไม่ทำดาเมจ
    magic: bool = False
    heal_hp: int = 0
    heal_stamina: int = 0
    heal_mp: int = 0
    sanity: int = 0                # + ฟื้น / - เสีย
    barrier: int = 0


# --------------------------------------------------------------------------
# Character
# --------------------------------------------------------------------------
class Character:
    def __init__(self, key, name, title, story, goal, hp, mp, stamina, sanity,
                 passives: Dict[str, str], skills: List[Skill], weapon: Item):
        self.key = key
        self.name = name
        self.title = title
        self.story = story
        self.goal = goal
        self.max_hp = self.hp = hp
        self.max_mp = self.mp = mp
        self.max_stamina = self.stamina = stamina
        self.sanity = sanity
        self.passives = passives
        self.skills = skills
        self.equipment: Dict[str, Optional[Item]] = {s: None for s in SLOTS}
        self.equipment["Weapon"] = weapon
        self.inventory: List[Item] = []
        self.extra_slots = 0
        self.barrier = 0

    # ---- helpers ----
    def has_passive(self, name: str) -> bool:
        return name in self.passives

    @property
    def is_alive(self) -> bool:
        return self.hp > 0

    @property
    def is_magic_user(self) -> bool:
        return self.has_passive(MAGIC_EXPERT)

    def equip_bonus(self, key: str) -> float:
        return sum(it.effects.get(key, 0) for it in self.equipment.values() if it)

    # ---- Inventory ----
    @property
    def inv_capacity(self) -> int:
        return BASE_INVENTORY + self.extra_slots + int(self.equip_bonus("inv"))

    def add_item(self, item: Item) -> bool:
        if len(self.inventory) >= self.inv_capacity:
            return False
        self.inventory.append(item)
        return True

    def has_item(self, name: str) -> bool:
        return any(i.name == name for i in self.inventory)

    def consumables(self) -> List[Tuple[int, Item]]:
        return [(i, it) for i, it in enumerate(self.inventory) if it.kind == "consumable"]

    def equip_from_inventory(self, index: int) -> Optional[Item]:
        """สวมใส่ไอเทมจากช่อง index คืนค่าไอเทมเดิมที่ถูกถอด (ถ้ามี) และใส่กลับเข้า Inventory"""
        item = self.inventory[index]
        if item.kind != "equip" or item.slot not in SLOTS:
            raise ValueError("ไอเทมนี้สวมใส่ไม่ได้")
        self.inventory.pop(index)
        old = self.equipment[item.slot]
        self.equipment[item.slot] = item
        if old:
            self.inventory.append(old)
        return old

    def use_from_inventory(self, index: int) -> str:
        item = self.inventory[index]
        if item.kind != "consumable":
            raise ValueError("ไอเทมนี้ใช้ไม่ได้")
        self.inventory.pop(index)
        e = item.effects
        notes = []
        if "hp" in e:
            g = min(self.max_hp - self.hp, int(e["hp"])); self.hp += g; notes.append(f"HP +{g}")
        if "mp" in e and self.max_mp > 0:
            g = min(self.max_mp - self.mp, int(e["mp"])); self.mp += g; notes.append(f"MP +{g}")
        if "stamina" in e:
            g = min(self.max_stamina - self.stamina, int(e["stamina"])); self.stamina += g
            notes.append(f"Stamina +{g}")
        if "sanity" in e:
            g = self.gain_sanity(int(e["sanity"])); notes.append(f"Sanity +{g}")
        if "inv" in e:
            self.extra_slots += int(e["inv"]); notes.append(f"Inventory +{int(e['inv'])}")
        return f"ใช้ {item.name}: " + ", ".join(notes)

    # ---- Sanity ----
    def lose_sanity(self, amount: int) -> int:
        """ลด Sanity (คำนึงถึง Passive และไอเทมต้านทาน) คืนค่าจำนวนที่ลดจริง"""
        if amount <= 0:
            return 0
        factor = 1.0
        if self.has_passive(ALL_FOR_FAMILY):
            factor *= 0.5
        factor *= (1 - min(self.equip_bonus("sanity_resist"), 0.8))
        real = max(1, math.ceil(amount * factor))
        self.sanity -= real
        return real

    def gain_sanity(self, amount: int) -> int:
        before = self.sanity
        self.sanity = min(MAX_SANITY, self.sanity + amount)
        return self.sanity - before

    @property
    def mentally_immune(self) -> bool:
        """Old Warrior: Sanity ติดลบแล้วไม่เกิดผลเสียทางจิตใจ"""
        return self.has_passive(NO_FEAR) and self.sanity < 0

    def berserk_bonus(self) -> float:
        """No fear upon death: ทุก -1 Sanity = +3% (สูงสุด -50 => +150%)"""
        if self.has_passive(NO_FEAR) and self.sanity < 0:
            return min(-self.sanity, 50) * 0.03
        return 0.0

    def update_sanity_conditions(self) -> List[str]:
        """เช็กเงื่อนไขที่ทำให้ Sanity ลด: HP<30%, Stamina หมด, นักเวทที่ MP หมด"""
        msgs = []
        if self.hp / self.max_hp < 0.30:
            msgs.append(f"ร่างกายบาดเจ็บหนัก จิตใจสั่นคลอน (Sanity -{self.lose_sanity(2)})")
        if self.max_stamina > 0 and self.stamina <= 0:
            msgs.append(f"หมดแรงจนความกลัวเข้าครอบงำ (Sanity -{self.lose_sanity(2)})")
        if self.is_magic_user and self.max_mp > 0 and self.mp <= 0:
            msgs.append(f"พลังเวทเหือดแห้ง ความว่างเปล่ากัดกินใจ (Sanity -{self.lose_sanity(3)})")
        return msgs

    # ---- Chances ----
    def ambush_chance(self, base: float = BASE_AMBUSH) -> float:
        if self.has_passive(CHARMING_GIRL):
            return base * 0.30           # ลดลง 70%
        return base

    def dodge_chance(self, defending: bool = False) -> float:
        c = BASE_DODGE
        if self.has_passive(CHARMING_GIRL):
            c += 0.30
        if self.has_passive(EXPERIENCE):
            c = 0.50                     # Experience: หลบ 50% พอดี
        if defending:
            c += 0.15 + 0.15 * max(0, self.hp) / self.max_hp \
                 + 0.15 * max(0, min(self.sanity, MAX_SANITY)) / MAX_SANITY
        return max(0.0, min(c, 0.90))

    def trap_avoid_chance(self) -> float:
        c = 0.25
        if self.has_passive(EXPERIENCE):
            c += 0.50
        if self.sanity < 40 and not self.mentally_immune:
            c -= 0.15
        return max(0.05, min(c, 0.90))

    def hallucination_chance(self) -> float:
        if self.sanity >= 40 or self.mentally_immune:
            return 0.0
        return min(0.60, 0.15 + (40 - self.sanity) * 0.005)

    def freeze_chance(self) -> float:
        """Sanity ติดลบ: โอกาสยืนนิ่งให้มอนสเตอร์ตีฟรี"""
        return 0.0 if (self.sanity >= 0 or self.mentally_immune) else 0.20

    def despair_chance(self) -> float:
        """Sanity ติดลบ: โอกาสเกิด Event จบชีวิตตัวเองต่อก้าว"""
        return 0.0 if (self.sanity >= 0 or self.mentally_immune) else 0.05

    def flee_chance(self) -> float:
        c = 0.25 + 0.25 * self.stamina / max(1, self.max_stamina) \
            + 0.15 * max(0, self.hp) / self.max_hp \
            + 0.15 * max(0, min(self.sanity, MAX_SANITY)) / MAX_SANITY
        return max(0.10, min(c, 0.85))

    # ---- Damage ----
    def physical_damage(self, mult: float = 1.0) -> int:
        base = 10 + self.stamina * 0.25
        total = base * mult * (1 + self.equip_bonus("phys") + self.berserk_bonus())
        return int(round(total))

    def magic_damage(self, mult: float = 1.0) -> int:
        base = 10 + max(0, self.mp) * 0.10
        total = base * mult * (1 + self.equip_bonus("magic") + self.berserk_bonus())
        return int(round(total))

    def mitigate(self, raw: float) -> int:
        """คำนวณดาเมจที่ได้รับ: เกราะ, Berserk (Old Warrior), และ Barrier"""
        dmg = raw * (1 - min(self.equip_bonus("armor"), 0.60)) * (1 + self.berserk_bonus())
        dmg = max(1, int(round(dmg)))
        if self.barrier > 0:
            absorbed = min(self.barrier, dmg)
            self.barrier -= absorbed
            dmg -= absorbed
        return dmg

    def take_damage(self, amount: int) -> str:
        amount = max(0, int(amount))
        if amount == 0:
            return ""
        if self.hp - amount <= 0 and self.has_passive(NEVER_GIVE_UP) and self.sanity >= 0:
            overflow = amount - (self.hp - 1)
            self.hp = 1
            self.sanity -= overflow       # หัก Sanity แทน HP (ตรง ๆ ไม่ลดตาม Passive)
            return f"Never give up! ยังไม่ยอมล้มทั้งที่ร่างกายแหลกสลาย (Sanity -{overflow})"
        self.hp = max(0, self.hp - amount)
        return ""

    # ---- Actions ----
    def pay_magic_cost(self, cost: int) -> None:
        """Magic Expert: MP -> Stamina -> HP (HP จะไม่ลดต่ำกว่า 1 จากการร่ายเอง)"""
        use = min(cost, self.mp); self.mp -= use; cost -= use
        use = min(cost, self.stamina); self.stamina -= use; cost -= use
        if cost > 0:
            self.hp = max(1, self.hp - cost)

    def basic_attack(self) -> Tuple[int, str]:
        if self.is_magic_user:
            dmg = self.magic_damage()
            self.pay_magic_cost(BASIC_MAGIC_COST)
            return dmg, "ร่ายเวทโจมตี"
        dmg = self.physical_damage()
        self.stamina -= min(BASIC_PHYS_COST, self.stamina)
        return dmg, "ฟาดฟันอย่างสุดแรง"

    def use_skill(self, sk: Skill) -> Tuple[bool, int, str]:
        pool = self.mp if sk.resource == "mp" else self.stamina
        if pool < sk.cost:
            return False, 0, f"{sk.resource.upper()} ไม่พอสำหรับ {sk.name}"
        if sk.hp_cost and self.hp <= sk.hp_cost:
            return False, 0, f"HP ไม่พอสำหรับ {sk.name}"
        dmg = 0
        if sk.power > 0:
            dmg = self.magic_damage(sk.power) if sk.magic else self.physical_damage(sk.power)
        if sk.resource == "mp":
            self.mp -= sk.cost
        else:
            self.stamina -= sk.cost
        self.hp -= sk.hp_cost
        self.hp = min(self.max_hp, self.hp + sk.heal_hp)
        self.stamina = min(self.max_stamina, self.stamina + sk.heal_stamina)
        self.mp = min(self.max_mp, self.mp + sk.heal_mp)
        if sk.sanity > 0:
            self.gain_sanity(sk.sanity)
        elif sk.sanity < 0:
            self.lose_sanity(-sk.sanity)
        if sk.barrier:
            self.barrier += sk.barrier
        return True, dmg, f"ใช้สกิล {sk.name}!"


# --------------------------------------------------------------------------
# Character factories
# --------------------------------------------------------------------------
def make_villager() -> Character:
    return Character(
        "villager", "The Villager", "ชาวบ้านชาย",
        "น้องสาวคนเดียวของเขาป่วยหนักจนหมอยอมแพ้ ชายผู้ไม่เคยจับอาวุธมาก่อน\n"
        "จึงก้าวเข้าดันเจี้ยนต้องสาปเพื่อตามหายาวิเศษ",
        "ค้นหาไอเทม Elixir of Cure ให้พบ",
        100, 15, 150, 100,
        {ALL_FOR_FAMILY: "ลดอัตราการเสีย Sanity ลง 50% จากทุกแหล่ง",
         NEVER_GIVE_UP: "เมื่อ HP เหลือ 1 จะไม่ตายตราบใดที่ Sanity >= 0 (หัก Sanity แทน HP)"},
        [Skill("Desperate Strike", "ฟันสุดชีวิต ดาเมจ x1.8", "stamina", 20, power=1.8),
         Skill("Prayer for Sister", "ภาวนาถึงน้องสาว ฟื้น HP 20 และ Sanity 15", "stamina", 15,
               heal_hp=20, sanity=15)],
        Item("Rusty Knife", "equip", "มีดสนิมเขรอะ", "Weapon", {"phys": 0.05}),
    )


def make_mage() -> Character:
    return Character(
        "mage", "The Mage", "นักเวทสาว",
        "เพื่อนสนิทของเธอหายตัวไปในดันเจี้ยนเมื่อสามวันก่อน\n"
        "เธอยอมเสี่ยงตายเข้าไปคนเดียวเพื่อพาเพื่อนกลับมา",
        "พบและช่วยเหลือเพื่อนสาวในชั้นลึก",
        75, 350, 80, 50,
        {MAGIC_EXPERT: "โจมตีปกติเป็นเวท ใช้ MP -> Stamina -> HP ตามลำดับเมื่อทรัพยากรหมด",
         CHARMING_GIRL: "ลดโอกาสถูกลอบโจมตี 70% และเพิ่มโอกาสหลบหลีก 30%"},
        [Skill("Fireball", "ลูกไฟขนาดใหญ่ ดาเมจ x2.5", "mp", 30, power=2.5, magic=True),
         Skill("Arcane Barrier", "สร้างเกราะดูดซับ 40 ดาเมจ และฟื้น Sanity 5", "mp", 25,
               barrier=40, sanity=5)],
        Item("Apprentice Staff", "equip", "ไม้เท้าของนักเวทฝึกหัด", "Weapon", {"magic": 0.20}),
    )


def make_warrior() -> Character:
    return Character(
        "warrior", "The Old Warrior", "นักรบชายแก่",
        "ผ่านสมรภูมิมานับไม่ถ้วน เขาไม่เหลืออะไรให้สูญเสียอีกแล้ว\n"
        "ดันเจี้ยนแห่งนี้คือจุดสูงสุดสุดท้ายที่เขาอยากพิชิต",
        "สังหาร Dungeon Boss ให้สำเร็จ",
        300, 0, 80, 0,
        {NO_FEAR: "Sanity < 0 ไม่เกิดภาพหลอน/ผลเสียทางจิตใจ แต่ทุก -1 Sanity ดาเมจที่ทำและที่ได้รับ +3% (สูงสุด +150%)",
         EXPERIENCE: "หลบหลีกการโจมตี/ลอบโจมตี 50% และสวนกลับ 100% เมื่อหลบได้ หลบกับดักง่ายขึ้น 50%"},
        [Skill("Reckless Slash", "ฟันบ้าระห่ำ ดาเมจ x2.2 (เสีย HP 10)", "stamina", 30,
               hp_cost=10, power=2.2),
         Skill("Battle Cry", "คำรามก้อง ฟื้น Stamina 30 แต่เสีย Sanity 5", "stamina", 10,
               heal_stamina=30, sanity=-5)],
        Item("Old Greatsword", "equip", "ดาบใหญ่เก่าคร่ำครึ", "Weapon", {"phys": 0.15}),
    )


CHARACTER_FACTORIES = [make_villager, make_mage, make_warrior]


def random_character() -> Character:
    return rng.choice(CHARACTER_FACTORIES)()


# --------------------------------------------------------------------------
# Monster
# --------------------------------------------------------------------------
@dataclass
class Monster:
    name: str
    hp: int
    max_hp: int
    damage: int
    art: str = ""
    sanity_hit: float = 0.25       # โอกาสที่การโจมตีทำให้เสีย Sanity
    sanity_dmg: int = 3
    ambush_chance: float = BASE_AMBUSH
    is_boss: bool = False

    @property
    def alive(self) -> bool:
        return self.hp > 0


ART_RAT = r"""
      (\,;;;/)
      (  o o )      ~~~
     (  =^=  )___ ~
      \  ~  /    \_
       `---'~~~~~~~
"""
ART_SKELETON = r"""
       .-.
      (o.o)
       |=|
      __|__
     //.=|=.\\
    // .=|=. \\
       / \
      /   \
"""
ART_SPIDER = r"""
    /\  .-~~~-.  /\
   //\\/  ,,,  \//\\
   |/\| ,;;;;;, |/\|
   //\\\;-~~~-;///\\
  //  \/   .   \/  \\
 (/    \ _ _ _ /    \)
"""
ART_GHOUL = r"""
      ,   ,
     /(   )\
    ( (o_o) )
     \ ~v~ /
     /|\_/|\
    / | | | \
   ~  ^ ^ ^  ~
"""
ART_WRAITH = r"""
       ___
     .'   '.
    /  o o  \
   |    ^    |
    \  ===  /
   ~~\  ~  /~~
  ~~~~`---'~~~~
"""
ART_BOSS = r"""
        _/|\_
      _/ \|/ \_
     /  ( o o )  \
    |  /|  W  |\  |
    | / |/\_/\| \ |
     \  \_____/  /
   ,--'==|=|=|==`--.
  /_/   _|_|_|_   \_\
      (_________)
   << THE HOLLOW KING >>
"""
ART_GUARD = r"""
      .-=-.
     / o o \
    ( \_^_/ )
   /|`-.|.-'|\
  / |  /|\  | \
 /__|_/ | \_|__\
"""

MONSTER_TEMPLATES = [
    # name, hp, dmg, art, sanity_hit, sanity_dmg
    ("Giant Rat", 30, 7, ART_RAT, 0.05, 2),
    ("Skeleton", 45, 10, ART_SKELETON, 0.15, 3),
    ("Cave Spider", 38, 9, ART_SPIDER, 0.30, 3),
    ("Ghoul", 60, 12, ART_GHOUL, 0.30, 4),
    ("Shadow Wraith", 55, 14, ART_WRAITH, 0.50, 5),
]


def make_monster(depth: int = 0) -> Monster:
    name, hp, dmg, art, sh, sd = rng.choice(MONSTER_TEMPLATES)
    scale = 1 + 0.12 * depth
    hp = int(hp * scale)
    return Monster(name, hp, hp, max(1, int(dmg * scale)), art, sh, sd)


def make_guardian(name: str, depth: int = 0) -> Monster:
    scale = 1 + 0.10 * depth
    hp = int(130 * scale)
    return Monster(name, hp, hp, int(15 * scale), ART_GUARD, 0.4, 5)


def make_boss() -> Monster:
    return Monster("The Hollow King (Dungeon Boss)", 300, 300, 24, ART_BOSS, 0.5, 6, is_boss=True)


# --------------------------------------------------------------------------
# Item pool
# --------------------------------------------------------------------------
ITEM_POOL: List[Tuple[Item, int]] = [
    (Item("Bandage", "consumable", "ผ้าพันแผลเก่า", effects={"hp": 30}), 10),
    (Item("Health Potion", "consumable", "ยาสีแดงรสขม", effects={"hp": 60}), 6),
    (Item("Mana Potion", "consumable", "ของเหลวเรืองแสงสีฟ้า", effects={"mp": 80}), 5),
    (Item("Stamina Tonic", "consumable", "ยาชูกำลัง", effects={"stamina": 50}), 6),
    (Item("Calming Herb", "consumable", "สมุนไพรกลิ่นหอมช่วยสงบจิต", effects={"sanity": 25}), 6),
    (Item("Stale Bread", "consumable", "ขนมปังแข็ง ๆ", effects={"stamina": 20, "hp": 10}), 6),
    (Item("Traveler's Pouch", "consumable", "ถุงผ้าขยายพื้นที่เก็บของถาวร", effects={"inv": 5}), 2),
    (Item("Leather Cap", "equip", "หมวกหนังเก่า", "Head", {"armor": 0.03}), 3),
    (Item("Iron Helmet", "equip", "หมวกเหล็กหนัก", "Head", {"armor": 0.06}), 2),
    (Item("Lucky Charm", "equip", "เครื่องรางที่ช่วยให้ใจสงบ", "Neck", {"sanity_resist": 0.15}), 2),
    (Item("Leather Armor", "equip", "เกราะหนังแข็ง", "Body", {"armor": 0.08}), 3),
    (Item("Chainmail", "equip", "เสื้อเกราะโซ่", "Body", {"armor": 0.12}), 1),
    (Item("Worn Greaves", "equip", "เกราะขาสึกหรอ", "Legs", {"armor": 0.04}), 3),
    (Item("Old Boots", "equip", "รองเท้าบูทเก่า", "Feet", {"armor": 0.03}), 3),
    (Item("Work Gloves", "equip", "ถุงมือช่างหนา ๆ", "Hands", {"phys": 0.05}), 2),
    (Item("Iron Sword", "equip", "ดาบเหล็กธรรมดา", "Weapon", {"phys": 0.12}), 2),
    (Item("Oak Staff", "equip", "ไม้เท้าโอ๊ก", "Weapon", {"magic": 0.15}), 2),
    (Item("Bone Dagger", "equip", "กริชกระดูก", "Weapon", {"phys": 0.08}), 2),
]


def random_item() -> Item:
    items, weights = zip(*ITEM_POOL)
    return rng.choices(items, weights=weights, k=1)[0].copy()


def make_elixir() -> Item:
    return Item(ELIXIR_NAME, "quest", "ยาวิเศษที่เล่าขานกันว่ารักษาได้ทุกโรค")
