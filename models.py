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
FRIEND_LOCKET = "Friend's Locket"   # สร้อยรูปเพื่อน: นักเวทสาวเริ่มเกมด้วยของชิ้นนี้
LOCKET_SANITY_HEAL = 0.20           # เพิ่มอัตราฟื้น Sanity +20%
WARRIOR_START_HP = 200      # Old Warrior เริ่มเกมด้วย HP 200 (แผลเก่า)
WARRIOR_MAX_HP = 250        # แต่ HP เต็มได้จริงสูงสุด 250

# ไอเทมต้องสาป: ผลดีแรงมาก แต่ต้องจ่ายราคาทุกครั้งที่ใช้งาน
FORBIDDEN_FRUIT = "Forbidden Fruit"
CURSE_TRIGGERS = {"attack": "ทุกครั้งที่โจมตี", "hit": "ทุกครั้งที่ถูกโจมตี", "step": "ทุกก้าวที่เดิน"}
CURSE_LABELS = {"hp": "HP", "mp": "MP", "stamina": "Stamina", "sanity": "Sanity"}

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
    # --- ไอเทมต้องสาป ---
    # curse: ราคาที่ต้องจ่าย {"hp": n, "mp": n, "stamina": n, "sanity": n}
    #   - equip: จ่ายทุกครั้งที่ curse_trigger เกิดขึ้น ("attack" | "hit" | "step")
    #   - consumable: จ่ายทุกครั้งที่ใช้ (ถ้า gamble > 0 จะจ่ายเฉพาะตอนโชคร้าย)
    curse: Dict[str, float] = field(default_factory=dict)
    curse_trigger: str = ""
    gamble: float = 0.0            # consumable: โอกาสได้ผลดี (0 = ไม่เสี่ยงดวง, 0.5 = ครึ่งต่อครึ่ง)

    @property
    def cursed(self) -> bool:
        return bool(self.curse)

    def copy(self) -> "Item":
        return Item(self.name, self.kind, self.desc, self.slot, dict(self.effects),
                    dict(self.curse), self.curse_trigger, self.gamble)

    def _effect_parts(self) -> List[str]:
        labels = {"phys": "Physical Damage", "magic": "Magic Damage",
                  "armor": "Damage Reduction", "sanity_resist": "Sanity Loss Reduction",
                  "sanity_heal": "Sanity Recovery"}
        parts = []
        for k, v in self.effects.items():
            if k in labels:
                parts.append(f"+{int(v * 100)}% {labels[k]}")
            elif k == "inv":
                parts.append(f"+{int(v)} Inventory slots")
            else:
                parts.append(f"{k.upper() if k in ('hp', 'mp') else k.capitalize()} +{int(v)}")
        return parts

    def describe(self) -> str:
        parts = self._effect_parts()
        head = f"{self.name}"
        if self.slot:
            head += f" [{self.slot}]"
        if self.gamble > 0:
            good = int(round(self.gamble * 100))
            return (f"{head}: {self.desc} [CURSED - เสี่ยงดวง] "
                    f"ผลดี {good}%: {', '.join(parts)} | "
                    f"ผลเสีย {100 - good}%: {cost_text(self.curse)}")
        text = f"{head}: {self.desc} ({', '.join(parts)})" if parts else f"{head}: {self.desc}"
        if self.curse:
            when = CURSE_TRIGGERS.get(self.curse_trigger, "ทุกครั้งที่ใช้")
            text += f" [CURSED: {when} {cost_text(self.curse)}]"
        return text


def cost_text(cost: Dict[str, float]) -> str:
    """แปลงราคาคำสาปเป็นข้อความ เช่น 'HP -4, Sanity -2'"""
    return ", ".join(f"{CURSE_LABELS.get(k, k)} -{int(v)}" for k, v in cost.items())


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
                 passives: Dict[str, str], skills: List[Skill], weapon: Item,
                 max_hp: Optional[int] = None,
                 gear: Optional[Dict[str, Item]] = None):
        self.key = key
        self.name = name
        self.title = title
        self.story = story
        self.goal = goal
        self.hp = hp
        self.max_hp = max_hp if max_hp is not None else hp
        self.max_mp = self.mp = mp
        self.max_stamina = self.stamina = stamina
        self.sanity = sanity
        self.passives = passives
        self.skills = skills
        self.equipment: Dict[str, Optional[Item]] = {s: None for s in SLOTS}
        self.equipment["Weapon"] = weapon
        for slot, item in (gear or {}).items():     # อุปกรณ์เริ่มต้นช่องอื่น ๆ
            assert slot in SLOTS and item.slot == slot
            self.equipment[slot] = item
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

    def drop_item(self, index: int) -> Item:
        """ทิ้งไอเทมจาก Inventory (ไอเทมภารกิจทิ้งไม่ได้)"""
        if self.inventory[index].kind == "quest":
            raise ValueError("ไอเทมภารกิจทิ้งไม่ได้")
        return self.inventory.pop(index)

    def unequip(self, slot: str) -> bool:
        """ถอดของจากช่องสวมใส่เข้า Inventory คืน False ถ้า Inventory เต็ม/ช่องว่าง"""
        item = self.equipment.get(slot)
        if not item:
            return False
        capacity_after = self.inv_capacity - int(item.effects.get("inv", 0))
        if len(self.inventory) >= capacity_after:
            return False
        self.equipment[slot] = None
        self.inventory.append(item)
        return True

    def _apply_effects(self, e: Dict[str, float]) -> List[str]:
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
        return notes

    def use_from_inventory(self, index: int) -> str:
        item = self.inventory[index]
        if item.kind != "consumable":
            raise ValueError("ไอเทมนี้ใช้ไม่ได้")
        self.inventory.pop(index)
        if item.gamble > 0:                       # Forbidden Fruit: ผลดี/ผลเสียแบบสุ่ม
            if rng.random() < item.gamble:
                notes = self._apply_effects(item.effects)
                return f"ใช้ {item.name}: รสหวานฉ่ำแผ่ซ่านไปทั่วร่าง! (โชคดี) " + ", ".join(notes)
            paid = self.pay_curse(item.curse)
            return (f"ใช้ {item.name}: รสขมเฝื่อนเผาผลาญจากภายใน! (โชคร้าย) "
                    + (", ".join(paid) if paid else "แต่ร่างกายไม่เหลืออะไรให้กัดกินอีกแล้ว"))
        notes = self._apply_effects(item.effects)
        if item.curse:                            # ของต้องสาปที่ผลดีแน่นอน แต่จ่ายราคาเสมอ
            paid = self.pay_curse(item.curse)
            if paid:
                notes.append("[CURSE] " + ", ".join(paid))
        return f"ใช้ {item.name}: " + ", ".join(notes)

    # ---- Curse ----
    def pay_curse(self, cost: Dict[str, float]) -> List[str]:
        """จ่ายราคาคำสาป (HP จะไม่ถูกกินจนตายเอง เหลือ 1 เสมอ) คืนค่ารายการที่จ่ายจริง"""
        paid = []
        hp = min(int(cost.get("hp", 0)), max(0, self.hp - 1))
        if hp > 0:
            self.hp -= hp; paid.append(f"HP -{hp}")
        mp = min(int(cost.get("mp", 0)), max(0, self.mp))
        if mp > 0:
            self.mp -= mp; paid.append(f"MP -{mp}")
        st = min(int(cost.get("stamina", 0)), max(0, self.stamina))
        if st > 0:
            self.stamina -= st; paid.append(f"Stamina -{st}")
        if cost.get("sanity", 0) > 0:
            paid.append(f"Sanity -{self.lose_sanity(int(cost['sanity']))}")
        return paid

    def trigger_curses(self, trigger: str) -> List[str]:
        """เรียกเมื่อเกิดเหตุการณ์ attack/hit/step: ของสวมใส่ที่ต้องสาปจะกินทรัพยากร"""
        msgs = []
        for it in self.equipment.values():
            if it and it.curse and it.curse_trigger == trigger:
                paid = self.pay_curse(it.curse)
                if paid:
                    msgs.append(f"[CURSE] {it.name} กัดกินเจ้า ({', '.join(paid)})")
        return msgs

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
        """ฟื้น Sanity (คำนึงถึงไอเทมเพิ่มการฟื้น เช่น Friend's Locket +20%) คืนค่าจำนวนที่ฟื้นจริง"""
        if amount > 0:
            amount = int(math.floor(amount * (1 + self.equip_bonus("sanity_heal")) + 0.5))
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
        note = ""
        if self.hp - amount <= 0 and self.has_passive(NEVER_GIVE_UP) and self.sanity >= 0:
            overflow = amount - (self.hp - 1)
            self.hp = 1
            self.sanity -= overflow       # หัก Sanity แทน HP (ตรง ๆ ไม่ลดตาม Passive)
            note = f"Never give up! ยังไม่ยอมล้มทั้งที่ร่างกายแหลกสลาย (Sanity -{overflow})"
        else:
            self.hp = max(0, self.hp - amount)
        if self.is_alive:                 # เกราะต้องสาป: กินทรัพยากรทุกครั้งที่ถูกโจมตี
            msgs = self.trigger_curses("hit")
            if msgs:
                note = "\n  ".join([m for m in [note] + msgs if m])
        return note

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
        gear={
            "Neck": Item("Sister's Charm", "equip", "เครื่องรางผ้าถักฝีมือน้องสาว", "Neck",
                         {"sanity_resist": 0.05}),
            "Head": Item("Straw Hat", "equip", "หมวกฟางกันแดดของชาวไร่", "Head", {"armor": 0.01}),
            "Body": Item("Patched Tunic", "equip", "เสื้อผ้าฝ้ายปะชุนหลายรอย", "Body", {"armor": 0.02}),
            "Legs": Item("Linen Trousers", "equip", "กางเกงผ้าลินินเนื้อหยาบ", "Legs", {"armor": 0.01}),
            "Feet": Item("Worn Sandals", "equip", "รองเท้าแตะสึกหรอ", "Feet", {"armor": 0.01}),
            "Hands": Item("Farm Gloves", "equip", "ถุงมือทำไร่เก่า ๆ", "Hands", {"armor": 0.01}),
        },
    )


def make_mage() -> Character:
    return Character(
        "mage", "The Mage", "นักเวทสาว",
        "เพื่อนสนิทของเธอหายตัวไปในดันเจี้ยนเมื่อสามวันก่อน\n"
        "เธอยอมเสี่ยงตายเข้าไปคนเดียวเพื่อพาเพื่อนกลับมา",
        "พบและช่วยเหลือเพื่อนสาวที่ถูกขังอยู่ในชั้นลึก",
        75, 350, 80, 50,
        {MAGIC_EXPERT: "โจมตีปกติเป็นเวท ใช้ MP -> Stamina -> HP ตามลำดับเมื่อทรัพยากรหมด",
         CHARMING_GIRL: "ลดโอกาสถูกลอบโจมตี 70% และเพิ่มโอกาสหลบหลีก 30%"},
        [Skill("Fireball", "ลูกไฟขนาดใหญ่ ดาเมจ x2.5", "mp", 30, power=2.5, magic=True),
         Skill("Arcane Barrier", "สร้างเกราะดูดซับ 40 ดาเมจ และฟื้น Sanity 5", "mp", 25,
               barrier=40, sanity=5)],
        Item("Apprentice Staff", "equip", "ไม้เท้าของนักเวทฝึกหัด", "Weapon", {"magic": 0.20}),
        gear={
            "Neck": Item(FRIEND_LOCKET, "equip", "สร้อยที่มีรูปเพื่อนสนิทอยู่ข้างใน มองทีไรใจก็สงบลง",
                         "Neck", {"sanity_heal": LOCKET_SANITY_HEAL}),
            "Head": Item("Apprentice Hat", "equip", "หมวกปีกกว้างของนักเวทฝึกหัด", "Head", {"armor": 0.01}),
            "Body": Item("Apprentice Robe", "equip", "ชุดคลุมของนักเวทฝึกหัด", "Body", {"armor": 0.02}),
            "Legs": Item("Cloth Skirt", "equip", "กระโปรงผ้าหนายาวคลุมเข่า", "Legs", {"armor": 0.01}),
            "Feet": Item("Soft Boots", "equip", "รองเท้าบูทหนังนุ่ม", "Feet", {"armor": 0.01}),
            "Hands": Item("Silk Gloves", "equip", "ถุงมือผ้าไหมบางเบา", "Hands", {"armor": 0.01}),
        },
    )


def make_warrior() -> Character:
    return Character(
        "warrior", "The Old Warrior", "นักรบชายแก่",
        "ผ่านสมรภูมิมานับไม่ถ้วน เขาไม่เหลืออะไรให้สูญเสียอีกแล้ว\n"
        "ดันเจี้ยนแห่งนี้คือจุดสูงสุดสุดท้ายที่เขาอยากพิชิต",
        "สังหาร Dungeon Boss (The Hollow King) ให้สำเร็จ",
        WARRIOR_START_HP, 0, 80, 0,
        {NO_FEAR: "Sanity < 0 ไม่เกิดภาพหลอน/ผลเสียทางจิตใจ แต่ทุก -1 Sanity ดาเมจที่ทำและที่ได้รับ +3% (สูงสุด +150%)",
         EXPERIENCE: "หลบหลีกการโจมตี/ลอบโจมตี 50% และสวนกลับ 100% เมื่อหลบได้ หลบกับดักง่ายขึ้น 50%"},
        [Skill("Reckless Slash", "ฟันบ้าระห่ำ ดาเมจ x2.2 (เสีย HP 10)", "stamina", 30,
               hp_cost=10, power=2.2),
         Skill("Battle Cry", "คำรามก้อง ฟื้น Stamina 30 แต่เสีย Sanity 5", "stamina", 10,
               heal_stamina=30, sanity=-5)],
        Item("Old Greatsword", "equip", "ดาบใหญ่เก่าคร่ำครึ", "Weapon", {"phys": 0.15}),
        max_hp=WARRIOR_MAX_HP,
        gear={
            "Neck": Item("Veteran's Dog Tag", "equip", "ป้ายทหารผ่านศึกที่ถูกขีดข่วนจนอ่านชื่อไม่ออก",
                         "Neck", {"armor": 0.01}),
            "Head": Item("Dented Helm", "equip", "หมวกเหล็กบุบจากสมรภูมิ", "Head", {"armor": 0.03}),
            "Body": Item("Scarred Breastplate", "equip", "เกราะอกเต็มไปด้วยรอยฟัน", "Body", {"armor": 0.06}),
            "Legs": Item("Battered Greaves", "equip", "เกราะขาที่บุบบี้", "Legs", {"armor": 0.03}),
            "Feet": Item("Iron Boots", "equip", "รองเท้าบูทเหล็กหนักอึ้ง", "Feet", {"armor": 0.02}),
            "Hands": Item("Leather Gauntlets", "equip", "ถุงมือหนังเสริมเหล็ก", "Hands", {"armor": 0.02}),
        },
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
       _     _
      ( \---/ )
       ) . . (       _ _..._
      (   =   )     /       \
      _`--V--'_...-'-..      )
     (   \__/   \      _.-'-'
      `-._______/-._.-'
        / |   | \
       (___) (___)
"""

ART_SKELETON = r"""
         .---.
        /  _  \
       |  (o)(o)  |
        \   ^   /
         '-----'
          __||__
        .'  ||  '.
       / |======| \
      || |======| ||
       \  \====/  /
        '--||||--'
           ||||
          /    \
         /  /\  \
        |  |  |  |
        |__|  |__|
"""

ART_SPIDER = r"""
         \     /
     \    \___/    /
   \  _.-' .-. '-._  /
    \(   ( o.o )   )/
  ==  \   \_v_/   /  ==
    /  './     \.'  \
   /   /`-.____.-'\   \
  /   /            \   \
"""

ART_GHOUL = r"""
         .---.
        / o_o \
       (   _   )
        '--V--'
        .-|||-.
       /  |||  \
     ((   |||   ))
       \ /|||\ /
        V  |||  V
          / \
         /   \
        (___)(___)
"""

ART_WRAITH = r"""
          .---.
        .'     '.
       /   O_O   \
      |    ___    |
       \  '---'  /
       /`-------'\
      / / |   | \ \
     / /  |   |  \ \
    (_/   |   |   \_)
         /     \
        /       \
       /_________\
       ~~~~~ ~~~~~
"""

ART_BOSS = r"""
             /\
            /  \
         /\/\  /\/\
        /  \ \/ /  \
       |  ( o  o )  |
       |    _--_    |
       |   /====\   |
      /`------------'\
     /  |  \____/  |  \
    |   | [======] |   |
    |   |  | || |  |   |
    |   |  | || |  |   |
    |   |  | || |  |   |
    |___|  |_||_|  |___|
    /   \  /    \  /   \
   |_____|/______\|_____|

    << THE HOLLOW KING >>
"""

ART_ROGUE = r"""
          .---.
         / .-. \
        | (o o) |
        |  \=/  |
       _`--'-'--`_
      / \   _   / \
     /   \ (_) /   \  ,--.
    |     \___/     |/    )
    |   |       |   |'---'
    |   |_______|   |
    |___|       |___|
     | |         | |
     |_|         |_|
"""

ART_GUARD = r"""
          .---.
         /=====\
        | [===] |
         \  =  /
       _.-'-'-'-._
      /  |     |  \
     /   |=====|   \
    |    |=====|    |
    |    |_____|    |
    |     |   |     |
    |     |   |     |
    |____/     \____|
    [____]     [____]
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


def make_rogue(depth: int = 0) -> Monster:
    """คนไม่ดีที่เคยหลอกผู้เล่น (Event Stranger) แล้วกลับมาเจออีกครั้ง"""
    scale = 1 + 0.10 * depth
    hp = int(60 * scale)
    return Monster("Treacherous Stranger", hp, hp, max(1, int(11 * scale)), ART_ROGUE, 0.10, 3)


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

# ไอเทมต้องสาป: ผลดีแรงกว่าของปกติมาก แต่กินทรัพยากรทุกครั้งที่ใช้งาน (ดรอปน้อย)
CURSED_POOL: List[Tuple[Item, int]] = [
    # --- อาวุธ (จ่ายทุกครั้งที่โจมตี) ---
    (Item("Bloodthirst Blade", "equip", "ดาบหิวเลือด ดื่มเลือดผู้ถือทุกครั้งที่ฟัน", "Weapon",
          {"phys": 0.45}, {"hp": 4, "sanity": 2}, "attack"), 1),
    (Item("Madman's Cleaver", "equip", "ขวานปังตอของคนบ้า แรงมหาศาลแต่เสียงหัวเราะดังในหัว", "Weapon",
          {"phys": 0.80}, {"hp": 6, "sanity": 4}, "attack"), 1),
    (Item("Whisperwood Staff", "equip", "ไม้เท้าที่กระซิบความลับต้องห้าม เวทแรงขึ้นแต่ใจสั่นคลอน", "Weapon",
          {"magic": 0.60}, {"sanity": 3, "hp": 2}, "attack"), 1),
    (Item("Blood-Soaked Gauntlets", "equip", "ถุงมือเปื้อนเลือดแห้งกรัง กำหมัดทีไรเลือดซึมทุกที", "Hands",
          {"phys": 0.25, "armor": 0.04}, {"hp": 2}, "attack"), 1),
    # --- เกราะ (จ่ายทุกครั้งที่ถูกโจมตี) ---
    (Item("Martyr's Plate", "equip", "เกราะอกแห่งผู้พลีชีพ ป้องกันเหลือเชื่อแต่ทุกแผลทิ่มลึกถึงใจ", "Body",
          {"armor": 0.20}, {"sanity": 3}, "hit"), 1),
    (Item("Rotting Greaves", "equip", "เกราะขาเน่าเปื่อยแต่แข็งแกร่ง แรงเรี่ยวไหลหายทุกครั้งที่โดนตี", "Legs",
          {"armor": 0.10}, {"stamina": 5}, "hit"), 1),
    # --- เครื่องประดับ/ของพกพา (จ่ายทุกก้าวที่เดิน) ---
    (Item("Hollow Crown", "equip", "มงกุฎร้าวของราชันที่ล่มสลาย ให้พลังแต่ดึงจิตใจเข้าสู่ความว่างเปล่า", "Head",
          {"armor": 0.10, "phys": 0.10, "magic": 0.10}, {"sanity": 1}, "step"), 1),
    (Item("Gravewalker Boots", "equip", "รองเท้าบูทที่เคยเดินบนหลุมศพ ปกป้องแต่ดูดชีวิตทุกก้าว", "Feet",
          {"armor": 0.12}, {"hp": 1}, "step"), 1),
    (Item("Devil's Pendant", "equip", "จี้ปีศาจที่เต้นเป็นจังหวะหัวใจ พลังโจมตีล้นแต่ชีวิตค่อย ๆ ไหลออก", "Neck",
          {"phys": 0.20, "magic": 0.20}, {"hp": 1}, "step"), 1),
    # --- ของใช้ต้องสาป ---
    (Item(FORBIDDEN_FRUIT, "consumable", "ผลไม้ต้องห้ามสีแดงเข้ม กลิ่นหอมหวานเกินห้ามใจ",
          effects={"hp": 60, "mp": 60, "stamina": 60, "sanity": 20},
          curse={"hp": 30, "stamina": 30, "sanity": 25}, gamble=0.5), 3),
    (Item("Demon's Blood", "consumable", "เลือดปีศาจในขวดดำ ฟื้นพลังมหาศาลแต่ทิ้งรอยแผลในจิตใจ",
          effects={"hp": 120, "stamina": 80}, curse={"sanity": 15}), 2),
]
CURSED_DROP_CHANCE = 0.15     # โอกาสที่ของที่สุ่มได้จะเป็นไอเทมต้องสาป


def random_cursed_item() -> Item:
    items, weights = zip(*CURSED_POOL)
    return rng.choices(items, weights=weights, k=1)[0].copy()


def random_item() -> Item:
    if rng.random() < CURSED_DROP_CHANCE:
        return random_cursed_item()
    items, weights = zip(*ITEM_POOL)
    return rng.choices(items, weights=weights, k=1)[0].copy()


def make_elixir() -> Item:
    return Item(ELIXIR_NAME, "quest", "ยาวิเศษที่เล่าขานกันว่ารักษาได้ทุกโรค")