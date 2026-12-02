"""events.py - แผนที่สุ่ม, Event, กับดัก, ภาพหลอน และระบบต่อสู้ (Combat)"""
import models
from models import (Item, Monster, EXPERIENCE, ELIXIR_NAME, make_monster,
                    make_guardian, make_boss, make_rogue, random_item, make_elixir)

rng = models.rng

DIRS = {"w": (0, 1), "s": (0, -1), "a": (-1, 0), "d": (1, 0)}
DIR_NAMES = {"w": "ทิศเหนือ", "s": "ทิศใต้", "a": "ทิศตะวันตก", "d": "ทิศตะวันออก"}
MOVE_COST = 3
GOAL_MIN_STEPS = 20
BAD_STRANGER_CHANCE = 0.40   # โอกาสที่คนแปลกหน้าเป็นคนไม่ดี (ตัวหลอกลวง)
ROGUE_RETURN_CHANCE = 0.50   # โอกาสที่ Event ถัดไปจะเป็นการกลับมาเจอคนไม่ดี (ถ้ายังมีตัวหนีอยู่)


# --------------------------------------------------------------------------
# I/O (ถูก patch ได้ใน test)
# --------------------------------------------------------------------------
def say(text: str = "") -> None:
    print(text)


def read(prompt: str) -> str:
    try:
        return input(prompt)
    except EOFError:
        raise SystemExit


def ask(prompt: str, valid=None) -> str:
    """ถามจนกว่าจะได้คำตอบที่อยู่ใน valid (ถ้าระบุ)"""
    while True:
        ans = read(prompt).strip().lower()
        if valid is None or ans in valid:
            return ans
        say(f"  (กรุณาเลือก: {'/'.join(valid)})")


def confirm(prompt: str) -> bool:
    return ask(prompt + " (y/n): ", ["y", "n"]) == "y"


def pause(prompt: str = "\n  [กด Enter เพื่อดำเนินการต่อ...]") -> None:
    """หยุดรอให้ผู้เล่นอ่านเรื่องราวให้ทันก่อนจะแสดงตัวเลือก"""
    read(prompt)


# --------------------------------------------------------------------------
# ASCII Art
# --------------------------------------------------------------------------
ART_CHEST = r"""
        .--------------.
      .'   __________   '.
     /    /  ?    ?  \    \
    |====|============|====|
    |    |   [ () ]   |    |
    |====|____________|====|
    |____/            \____|
"""

ART_TRAP = r"""
     _   _   _   _   _   _
    / \ / \ / \ / \ / \ / \
   /   V   V   V   V   V   \
  |=========================|
  |  .---.   .---.   .---.  |
  |_________________________|
    (พื้นหินดูแปลกตา...)
"""

ART_FOUNTAIN = r"""
          .  *  |  *  .
        .   ~  /|\  ~   .
      .-------'---'-------.
     (  ~  ~  ~  ~  ~  ~   )
      `-._______________.-'
            |       |
          __|_______|__
         [_____________]
"""

ART_GOAL = r"""
          .  *  |  *  .
        *   .  ___  .   *
           .-'     '-.
         .'  .-----.  '.
        /   /  ***  \   \
       |   |  *****  |   |
        \   \  ***  /   /
         '.  '-----'  .'
           '-._____.-'
          /___________\
"""


# --------------------------------------------------------------------------
# Room & Dungeon
# --------------------------------------------------------------------------
class Room:
    def __init__(self, kind="empty", monster=None):
        self.kind = kind            # empty | monster | event | trap | goal | entrance
        self.monster = monster
        self.visited = False
        self.known = False         # เคยหนีมอนสเตอร์ในห้องนี้ (รู้ว่ายังอยู่)


class Dungeon:
    def __init__(self, player):
        self.player = player
        self.pos = (0, 0)
        self.rooms = {(0, 0): Room("entrance")}
        self.rooms[(0, 0)].visited = True
        self.prev_pos = (0, 0)
        self.steps = 0
        self.goal_done = False
        self.rogue = None          # คนไม่ดีที่หลอกเรา/หนีไปแล้ว (อาจกลับมาเจออีก)

    @property
    def depth(self) -> int:
        return self.steps // 10 # ระดับความยาก

    def goal_chance(self) -> float:
        if self.goal_done or self.steps < GOAL_MIN_STEPS:
            return 0.0
        return min(0.5, 0.10 + 0.01 * (self.steps - GOAL_MIN_STEPS))

    def goal_monster(self) -> Monster:
        p = self.player
        if p.key == "warrior":
            return make_boss()
        name = "The Chest Keeper" if p.key == "villager" else "The Mirror Warden"
        return make_guardian(name, self.depth)

    def new_room(self) -> Room:
        if rng.random() < self.goal_chance():
            return Room("goal", self.goal_monster())
        kind = rng.choices(["monster", "event", "trap", "empty"], weights=[30, 22, 15, 33])[0]
        if kind == "monster":
            return Room("monster", make_monster(self.depth))
        return Room(kind)

    def teleport_away(self) -> None:
        """Flee สำเร็จ: วาร์ปไปห้องข้างเคียงแบบสุ่ม (ปลอดภัย)"""
        key = rng.choice(list(DIRS))
        dx, dy = DIRS[key]
        self.pos = (self.pos[0] + dx, self.pos[1] + dy)
        if self.pos not in self.rooms:
            self.rooms[self.pos] = Room("empty")
        self.rooms[self.pos].visited = True
        say(f"เจ้าวิ่งหนีสุดชีวิตและหลุดไปยัง{DIR_NAMES[key]} รอดมาได้อย่างหวุดหวิด")

    def render_map(self, rx: int = 5, ry: int = 3) -> str:
        cx, cy = self.pos
        lines = []
        for y in range(cy + ry, cy - ry - 1, -1):
            row = ""
            for x in range(cx - rx, cx + rx + 1):
                room = self.rooms.get((x, y))
                if (x, y) == self.pos:
                    ch = "@"
                elif room is None:
                    ch = " "
                elif room.kind == "entrance":
                    ch = "E"
                elif room.known and room.monster:
                    ch = "!"
                elif room.visited:
                    ch = "."
                else:
                    ch = "?"
                row += ch + " "
            lines.append("  " + row.rstrip())
        return "\n".join(lines)


# --------------------------------------------------------------------------
# Loot
# --------------------------------------------------------------------------
def trigger_curses(p, trigger: str) -> None:
    """แสดงผลคำสาปของไอเทมที่สวมใส่ (attack | hit | step)"""
    for msg in p.trigger_curses(trigger):
        say("  " + msg)


def give_item(p, item: Item) -> None:
    if p.add_item(item):
        say(f"  >> ได้รับ {item.name}!" + (" (ไอเทมต้องสาป!)" if item.cursed else ""))
        return
    say(f"  >> พบ {item.name} แต่ Inventory เต็ม! ({len(p.inventory)}/{p.inv_capacity})")
    say(f"     {item.describe()}")
    say("  1. ทิ้งของในกระเป๋าหนึ่งชิ้นเพื่อเก็บของใหม่\n  2. ไม่เก็บ (ทิ้งของใหม่ไว้ที่นี่)")
    if ask("เลือก: ", ["1", "2"]) == "2":
        say(f"  >> เจ้าทิ้ง {item.name} ไว้ที่เดิม")
        return
    droppable = [(i, it) for i, it in enumerate(p.inventory) if it.kind != "quest"]
    if not droppable:
        say("  >> ไม่มีของที่ทิ้งได้ ต้องทิ้งของใหม่ไว้")
        return
    for n, (_, it) in enumerate(droppable, 1):
        say(f"  {n}. {it.name}")
    say("  0. ยกเลิก (ไม่เก็บของใหม่)")
    c = ask("ทิ้งชิ้นไหน: ", [str(i) for i in range(len(droppable) + 1)])
    if c == "0":
        say(f"  >> เจ้าทิ้ง {item.name} ไว้ที่เดิม")
        return
    dropped = p.drop_item(droppable[int(c) - 1][0])
    p.add_item(item)
    say(f"  >> ทิ้ง {dropped.name} และเก็บ {item.name} แทน")


# --------------------------------------------------------------------------
# Combat
# --------------------------------------------------------------------------
def monster_attack(p, m: Monster, defending: bool = False, ambush: bool = False) -> None:
    if rng.random() < p.dodge_chance(defending):
        say(f"  {p.title} หลบการโจมตีของ {m.name} ได้!")
        if defending:
            st = min(p.max_stamina - p.stamina, 8)
            p.stamina += st
            san = p.gain_sanity(3)
            say(f"  [Defending] ตั้งหลักได้มั่นคง ฟื้น Stamina +{st}, Sanity +{san}")
        if p.has_passive(EXPERIENCE):
            counter = p.physical_damage()
            m.hp -= counter
            say(f"  [Experience Passive] สวนกลับทันที! {m.name} สร้างความเสียหาย {counter}")
        return
    raw = m.damage * rng.uniform(0.9, 1.1)
    if defending:
        raw *= 0.5

    dmg = p.mitigate(raw)
    note = p.take_damage(dmg)
    verb = "ลอบโจมตี" if ambush else "โจมตี"
    say(f"  {m.name} {verb}! ได้รับความเสียหาย {dmg}")
    if note:
        say(f"  {note}")
    if rng.random() < m.sanity_hit:
        lost = p.lose_sanity(m.sanity_dmg)
        say(f"  สภาพของมันบิดเบี้ยวจนใจสั่น (Sanity -{lost})")


def _status_line(p, m: Monster) -> str:
    return (f"\n[{p.title}] HP {p.hp}/{p.max_hp} | MP {p.mp}/{p.max_mp} | "
            f"ST {p.stamina}/{p.max_stamina} | SAN {p.sanity}"
            + (f" | Barrier {p.barrier}" if p.barrier else "")
            + f"\n[{m.name}] HP {max(0, m.hp)}/{m.max_hp}")


def _skill_menu(p, m: Monster) -> bool:
    say("--- Skills ---")
    for i, sk in enumerate(p.skills, 1):
        extra = f", HP -{sk.hp_cost}" if sk.hp_cost else ""
        say(f" {i}. {sk.name} ({sk.resource.upper()} {sk.cost}{extra}) - {sk.desc}")
    say(" 0. ย้อนกลับ")
    c = ask("เลือกสกิล: ", [str(i) for i in range(len(p.skills) + 1)])
    if c == "0":
        return False
    ok, dmg, text = p.use_skill(p.skills[int(c) - 1])
    say("  " + text)
    if not ok:
        return False
    if dmg:
        m.hp -= dmg
        say(f"  {m.name} เสียหาย {dmg}")
        trigger_curses(p, "attack")
    return True


def _item_menu(p) -> bool:
    cons = p.consumables()
    if not cons:
        say("  ไม่มีไอเทมที่ใช้ได้")
        return False
    say("--- Items ---")
    for n, (_, it) in enumerate(cons, 1):
        say(f" {n}. {it.describe()}")
    say(" 0. ย้อนกลับ")
    c = ask("เลือกไอเทม: ", [str(i) for i in range(len(cons) + 1)])
    if c == "0":
        return False
    it = cons[int(c) - 1][1]
    if it.cursed and not confirm(f"{it.name} ถูกสาป ผลเสียอาจเกิดขึ้น ยังจะใช้หรือไม่?"):
        return False
    say("  " + p.use_from_inventory(cons[int(c) - 1][0]))
    return True


def combat(p, m: Monster, depth: int = 0, force_ambush: bool = False) -> str:
    """คืนค่า 'win' | 'dead' | 'fled'"""
    say(m.art)
    say(f"*** พบ {m.name}! ***")
    if force_ambush or rng.random() < p.ambush_chance(m.ambush_chance):
        say("มันกระโจนออกมาจากเงามืด! (Ambush)")
        monster_attack(p, m, ambush=True)
        if not p.is_alive:
            return "dead"
        if m.hp <= 0:
            return _victory(p, m, depth)
    while True:
        say(_status_line(p, m))
        # Sanity ติดลบ: อาจยืนนิ่ง
        if rng.random() < p.freeze_chance():
            say("ความว่างเปล่าครอบงำจิตใจ... เจ้ายืนนิ่งไม่ขยับ!")
            monster_attack(p, m)
            if not p.is_alive:
                return "dead"
            if m.hp <= 0:
                return _victory(p, m, depth)
            continue
        say("1.Attack  2.Skill  3.Defend  4.Item  5.Flee")
        c = ask("คำสั่ง: ", ["1", "2", "3", "4", "5"])
        defending = False
        if c == "1":
            dmg, text = p.basic_attack()
            dmg = max(1, int(dmg * rng.uniform(0.9, 1.1)))
            m.hp -= dmg
            say(f"  {text}! {m.name} เสียหาย {dmg}")
            trigger_curses(p, "attack")
        elif c == "2":
            if not _skill_menu(p, m):
                continue
        elif c == "3":
            defending = True
            say("  เจ้าตั้งการ์ดแน่น (ลดดาเมจ 50%, หลบง่ายขึ้น)")
        elif c == "4":
            if not _item_menu(p):
                continue
        elif c == "5":
            if rng.random() < p.flee_chance():
                say("  หนีสำเร็จ!")
                return "fled"
            say("  หนีไม่พ้น!")
        if m.hp <= 0:
            return _victory(p, m, depth)
        for msg in p.update_sanity_conditions():
            say("  " + msg)
        monster_attack(p, m, defending)
        if not p.is_alive:
            return "dead"
        if m.hp <= 0:                       # ตายจากการสวนกลับ
            return _victory(p, m, depth)


def _victory(p, m: Monster, depth: int) -> str:
    say(f"\n*** {m.name} ล้มลงแล้ว! ***")
    p.barrier = 0
    if not m.is_boss and rng.random() < 0.5:
        give_item(p, random_item())
    return "win"


def fight(d: Dungeon, monster: Monster, room: Room = None, force_ambush: bool = False) -> str:
    result = combat(d.player, monster, d.depth, force_ambush)
    if result == "fled":
        if room is not None:
            room.monster = monster      # มอนสเตอร์ยังอยู่ที่เดิม (HP ที่เหลือคงไว้)
            room.known = True
        d.teleport_away()
    return result


# --------------------------------------------------------------------------
# Hallucination, Trap, Events
# --------------------------------------------------------------------------
HALLUCINATIONS = [
    "เสียงกระซิบเรียกชื่อเจ้าจากผนังหิน... แต่ไม่มีใครอยู่ตรงนั้น",
    "เงาของเจ้าเดินไปคนละทางกับตัวเจ้า",
    "ผนังดูเหมือนกำลังหายใจ ซี่โครงหินขยับขึ้นลงช้า ๆ",
    "ใบหน้าคนรู้จักโผล่จากความมืด ยิ้มกว้างเกินกว่าจะเป็นมนุษย์",
    "พื้นเบื้องหน้าเหมือนเปลี่ยนเป็นน้ำสีดำ แล้วกลับเป็นหินในพริบตา",
    "เจ้าได้ยินเสียงฝีเท้าตามหลัง แต่ทุกครั้งที่หันไปกลับว่างเปล่า",
    "เจ้าเห็นคนกำลังร้องเพลง และเต้นโดยมีไมค์อยู่ข้างหน้า (Never gonna give you up...)",
]


def maybe_hallucinate(d: Dungeon) -> None:
    p = d.player
    if rng.random() < p.hallucination_chance():
        say("\n[ภาพหลอน] " + rng.choice(HALLUCINATIONS))
        say(f"  (Sanity -{p.lose_sanity(rng.randint(2, 6))})")


def run_trap(d: Dungeon) -> str:
    p = d.player
    say(ART_TRAP)
    say("เจ้าเหยียบแผ่นหินที่ผิดสังเกต...")
    if rng.random() < p.trap_avoid_chance():
        say("แต่ทันใดนั้นเจ้าสังเกตเห็นและหลบกับดักได้ทัน!")
        return "ok"
    kind = rng.choice(["spikes", "gas", "pit"])
    scale = 1 + 0.1 * d.depth
    if kind == "spikes":
        dmg = p.mitigate((rng.randint(15, 25)) * scale)
        say(f"หอกพุ่งขึ้นจากพื้น! ได้รับความเสียหาย {dmg}")
        note = p.take_damage(dmg)
    elif kind == "gas":
        dmg = p.mitigate(rng.randint(8, 14) * scale)
        say(f"ก๊าซพิษพุ่งออกมา! ได้รับความเสียหาย {dmg} (Sanity -{p.lose_sanity(5)})")
        note = p.take_damage(dmg)
    else:
        dmg = p.mitigate(rng.randint(12, 20) * scale)
        loss = min(p.stamina, 15)
        p.stamina -= loss
        say(f"พื้นยุบลงเป็นหลุม! ได้รับความเสียหาย {dmg} (Stamina -{loss})")
        note = p.take_damage(dmg)
    if note:
        say(note)
    return "ok" if p.is_alive else "dead"


def _event_box(d: Dungeon) -> str:
    p = d.player
    say(ART_CHEST)
    say("กล่องปริศนาตั้งอยู่กลางห้อง ฝาปิดสนิท มีรอยขีดข่วนรอบ ๆ")
    pause()
    say("1. เปิดกล่อง\n2. โจมตีทำลายกล่อง\n3. เดินผ่านไป")
    c = ask("เลือก: ", ["1", "2", "3"])
    if c == "3":
        say("เจ้าเดินผ่านไปโดยไม่หันกลับมามอง")
        return "ok"
    if c == "1":
        r = rng.random()
        if r < 0.50:
            give_item(p, random_item())
        elif r < 0.65:
            say("กล่องอ้าปากเผยเขี้ยว! มันคือ Mimic!")
            res = fight(d, make_monster(d.depth), force_ambush=True)
            return "dead" if res == "dead" else "ok"
        elif r < 0.80:
            say(f"ควันสีดำพุ่งออกมากระซิบคำสาป (Sanity -{p.lose_sanity(10)})")
        else:
            say("ข้างในว่างเปล่า มีเพียงกลิ่นอับ")
        return "ok"
    # c == "2"
    cost = min(5, p.stamina)
    p.stamina -= cost
    if rng.random() < 0.25:
        say("กล่องแตกกระจาย... และสิ่งที่อยู่ข้างในลุกขึ้นมาโจมตี!")
        res = fight(d, make_monster(d.depth))
        return "dead" if res == "dead" else "ok"
    say("เจ้าทุบกล่องจนแตกเป็นเสี่ยง ๆ (Stamina -%d)" % cost)
    if rng.random() < 0.5:
        give_item(p, random_item())
    else:
        say("มีเพียงเศษไม้และฝุ่นละออง")
    return "ok"


def _event_fountain(d: Dungeon) -> str:
    p = d.player
    say(ART_FOUNTAIN)
    say("น้ำพุเก่าแก่ยังคงมีน้ำใสไหลริน แต่กลิ่นของมันชวนให้ขนลุก")
    pause()
    say("1. ดื่มน้ำ\n2. เดินผ่านไป")
    if ask("เลือก: ", ["1", "2"]) == "2":
        return "ok"
    if rng.random() < 0.6:
        hp = min(p.max_hp - p.hp, 25)
        p.hp += hp
        say(f"น้ำเย็นชื่นใจ ฟื้น HP {hp} และ Sanity {p.gain_sanity(5)}")
    else:
        dmg = p.mitigate(12)
        say(f"น้ำเป็นพิษ! ท้องไส้ปั่นป่วน ได้รับความเสียหาย {dmg} (Sanity -{p.lose_sanity(4)})")
        note = p.take_damage(dmg)
        if note:
            say(note)
    return "ok" if p.is_alive else "dead"


class Rogue:
    """คนไม่ดีที่แกล้งเป็นเหยื่อ หลอกผู้เล่นแล้วหนีไป (loot = ของที่ขโมยไป)"""

    def __init__(self, loot=None):
        self.loot = loot


def _stranger_betrays(d: Dungeon) -> str:
    """คนแปลกหน้าเป็นตัวหลอกลวง: ทำร้ายผู้เล่น ขโมยของ แล้วหนีไป"""
    p = d.player
    say("ทันทีที่เจ้าก้มลงไปดูอาการ มือที่กำถุงผ้าก็ชักมีดสั้นแทงเข้าที่สีข้างเจ้า!")
    dmg = p.mitigate(rng.randint(8, 14) * (1 + 0.1 * d.depth))
    note = p.take_damage(dmg)
    say(f"  ได้รับความเสียหาย {dmg} (Sanity -{p.lose_sanity(4)})")
    if note:
        say(f"  {note}")
    if not p.is_alive:
        return "dead"
    stealable = [i for i, it in enumerate(p.inventory) if it.kind != "quest"]
    loot = None
    if stealable:
        loot = p.inventory.pop(rng.choice(stealable))
        say(f"  มันฉก {loot.name} ของเจ้าไป แล้ววิ่งหายเข้าไปในความมืด!")
    else:
        say("  มันควานหาในกระเป๋าเจ้าแต่ไม่พบอะไรเลย ก่อนวิ่งหายเข้าไปในความมืดอย่างหัวเสีย")
    d.rogue = Rogue(loot)
    say("เจ้าจำใบหน้านั้นได้ดี... ถ้าได้เจอกันอีก มันต้องชดใช้")
    return "ok"


def _event_stranger(d: Dungeon) -> str:
    p = d.player
    say("ร่างหนึ่งนอนพิงผนัง ลมหายใจแผ่วเบา มือกำถุงผ้าไว้แน่น")
    pause()
    # คนแปลกหน้าอาจเป็นคนดีหรือคนไม่ดี (ผู้เล่นไม่รู้) และมีตัวหลอกลวงที่หนีไปได้ทีละคน
    bad = d.rogue is None and rng.random() < BAD_STRANGER_CHANCE
    say("1. ช่วยเหลือ (เสีย Stamina 10)\n2. ค้นตัว\n3. เดินผ่านไป")
    c = ask("เลือก: ", ["1", "2", "3"])
    if c == "1":
        p.stamina -= min(10, p.stamina)
        if bad:
            return _stranger_betrays(d)
        say(f"เขาขอบคุณและมอบของให้ใจสงบลง (Sanity +{p.gain_sanity(10)})")
        give_item(p, random_item())
    elif c == "2":
        if rng.random() < 0.5:
            say("ร่างนั้นลืมตาขึ้นพร้อมเสียงกรีดร้อง!")
            say(f"(Sanity -{p.lose_sanity(8)})")
            res = fight(d, make_monster(d.depth), force_ambush=True)
            return "dead" if res == "dead" else "ok"
        say("เขาตายไปนานแล้ว...")
        give_item(p, random_item())
    else:
        say("เจ้าก้มหน้าเดินผ่านไป")
    return "ok"


def _event_rogue_return(d: Dungeon) -> str:
    """เจอคนไม่ดีที่เคยหลอกเราอีกครั้ง"""
    p = d.player
    rogue = d.rogue
    say("\nเสียงฝีเท้าคุ้นหูดังขึ้น... ร่างที่เคยแกล้งเป็นเหยื่อปรากฏตัวขึ้นอีกครั้ง!")
    if rogue.loot:
        say(f"ที่เอวมันห้อย {rogue.loot.name} ของเจ้าอยู่")
    pause()
    if rng.random() < 0.30:
        say("มันจำเจ้าได้เช่นกัน และกระโจนเข้าใส่ก่อนเจ้าจะตั้งตัว!")
        res = fight(d, make_rogue(d.depth), force_ambush=True)
    else:
        say("มันยังไม่ทันสังเกตเห็นเจ้า\n1. ไล่ล่าเอาคืน\n2. ปล่อยมันไป")
        if ask("เลือก: ", ["1", "2"]) == "2":
            say("เจ้ากัดฟันปล่อยมันหายเข้าไปในเงามืด... แต่มันอาจกลับมาอีก")
            return "ok"
        res = fight(d, make_rogue(d.depth))
    if res == "dead":
        return "dead"
    if res == "win":
        d.rogue = None
        say("เจ้าก้มลงค้นร่างของมัน...")
        give_item(p, rogue.loot if rogue.loot else random_item())
    return "ok"   # fled: มันยังรอดอยู่และอาจกลับมาเจออีก


HORROR_TEXTS = [
    "บนผนังมีรอยมือสีแดงหมื่นรอย ทุกรอยชี้ไปทางเดียวกัน... ทางที่เจ้ามา",
    "กองกระดูกเรียงเป็นข้อความ: 'อย่าหันหลังกลับ'",
    "ตุ๊กตาผ้าเก่า ๆ วางเรียงรายหันหน้ามาทางเจ้า ดวงตาของมันขยับตาม",
    "เสียงเด็กร้องเพลงกล่อมดังมาจากก้นบ่อที่ไม่มีก้นบ่อ",
    "คุณได้ยินคนถามว่า 'Did you pray today?' จากข้างหลังคุณ แต่ไม่มีใครอยู่ตรงนั้น",
]


def _event_horror(d: Dungeon) -> str:
    p = d.player
    say("\n" + rng.choice(HORROR_TEXTS))
    say(f"(Sanity -{p.lose_sanity(rng.randint(5, 12))})")
    return "ok"


EVENTS = [_event_box, _event_box, _event_fountain, _event_stranger, _event_horror]


def random_event(d: Dungeon) -> str:
    if d.rogue is not None and rng.random() < ROGUE_RETURN_CHANCE:
        return _event_rogue_return(d)
    return rng.choice(EVENTS)(d)


# --------------------------------------------------------------------------
# Goal
# --------------------------------------------------------------------------
ART_DOOR = r"""
          ___________
         /           \
        |  _________  |
        | |  \   /  | |
        | |   \ /   | |
        | |    X    | |
        | |   / \   | |
        | |__/___\__| |
        |      O      |   ~ ~ ~ ~
        |_____________|
      ##################
"""
DOOR_TEXT = {
    "villager": "ประตูหินสลักรูปขวดยาและกะโหลกศีรษะ ลมเย็นเฉียบรั่วออกมาจากรอยแยก...\n"
                "บางสิ่งในนั้นเฝ้าสมบัติของมันอย่างหวงแหน",
    "mage": "ประตูกระจกร้าวสะท้อนใบหน้าเจ้านับพันใบ เสียงเพื่อนเจ้าดังแผ่วจากข้างใน...\n"
            "แต่เสียงนั้นอาจไม่ใช่ของเธอ",
    "warrior": "ประตูเหล็กบานยักษ์สลักรอยเล็บและรอยเลือดแห้งกรัง กลิ่นความตายคละคลุ้ง...\n"
               "เจ้ารู้ได้ทันทีว่านี่คือที่อยู่ของ Boss",
}
OMENS = [
    "อากาศหนักอึ้งขึ้นเรื่อย ๆ ราวกับบางสิ่งกำลังเฝ้ามองอยู่เบื้องหน้า...",
    "เสียงหัวใจเต้นก้องในหูของเจ้า ทั้งที่มันไม่ใช่เสียงของเจ้าเอง",
    "ผนังเต็มไปด้วยรอยข่วนลึก และทุกรอยชี้ไปในทิศที่เจ้ากำลังมุ่งหน้า",
]

GOAL_INTRO = {
    "villager": "หีบหินโบราณตั้งอยู่ใต้แสงสลัว... ผู้พิทักษ์ของมันลุกขึ้นมาขวางทาง!",
    "mage": "เสียงเพื่อนของเจ้าร้องเรียกอ่อนแรงจากหลังกระจกร้าว... ผู้เฝ้ากระจกขวางทางอยู่!",
    "warrior": "ประตูบานสุดท้ายเปิดออก ราชันกลวงโบกมือเชิญเจ้าเข้ามา... นี่แหละจุดสูงสุด!",
}
GOAL_DONE = {
    "villager": "ภายในหีบมีขวดแก้วเรืองแสง... Elixir of Cure! เจ้ากอดมันไว้แน่น นึกถึงรอยยิ้มของน้องสาว",
    "mage": "กระจกแตกออก เพื่อนสนิทของเจ้าล้มลงในอ้อมแขน ยังหายใจอยู่! ทั้งสองรอดมาได้",
    "warrior": "ราชันกลวงล้มลง ดันเจี้ยนสั่นสะเทือน เจ้ายืนอยู่บนจุดสูงสุด ไร้ความกลัวจนถึงวินาทีสุดท้าย",
}


def complete_goal(d: Dungeon) -> str:
    p = d.player
    say(ART_GOAL)
    say(GOAL_DONE[p.key])
    if p.key == "villager":
        p.inventory.append(make_elixir())     # ไอเทมภารกิจ ไม่นับเต็ม Inventory
    d.goal_done = True
    return "victory"


# --------------------------------------------------------------------------
# Exploration
# --------------------------------------------------------------------------
def enter_room(d: Dungeon) -> str:
    p = d.player
    room = d.rooms[d.pos]
    room.visited = True
    if room.kind in ("monster", "goal"):
        if room.kind == "goal":
            say(ART_DOOR)
            say(DOOR_TEXT[p.key])
            pause()
            say("\n!! อันตราย !! ถ้าก้าวผ่านประตูนี้ไป อาจไม่มีทางกลับ")
            if not confirm("ก้าวผ่านประตูเข้าไปหรือไม่?"):
                d.pos = d.prev_pos
                say("เจ้ากลืนน้ำลาย ค่อย ๆ ถอยหลังออกมาจากประตูนั้น...")
                return "ok"
            say(GOAL_INTRO[p.key])
        res = fight(d, room.monster, room)
        if res == "dead":
            return "dead"
        if res == "win":
            was_goal = room.kind == "goal"
            room.kind, room.monster = "empty", None
            if was_goal:
                return complete_goal(d)
        return "ok"
    if room.kind == "event":
        res = random_event(d)
        room.kind = "empty"
        return res
    if room.kind == "trap":
        res = run_trap(d)
        room.kind = "empty"
        return res
    say("ห้องนี้เงียบสงัด ไม่มีอะไรเลย...")
    if not d.goal_done and d.steps >= GOAL_MIN_STEPS and rng.random() < 0.5:
        say("\n" + rng.choice(OMENS))
    return "ok"


def move(d: Dungeon, key: str) -> str:
    """คืนค่า 'ok' | 'dead' | 'victory' | 'surrender' | 'cancel'"""
    p = d.player
    dx, dy = DIRS[key]
    target = (d.pos[0] + dx, d.pos[1] + dy)

    if d.pos == (0, 0) and key == "s":
        if confirm("นั่นคือทางออกของดันเจี้ยน! เจ้าจะยอมแพ้และกลับออกไปจริงหรือ?"):
            return "surrender"
        return "cancel"
    room = d.rooms.get(target)
    if room and room.monster and room.known:
        if not confirm(f"{DIR_NAMES[key]}คือที่ที่ {room.monster.name} ยังรออยู่! จะเดินกลับไปจริงหรือ?"):
            return "cancel"

    if p.stamina >= MOVE_COST:
        p.stamina -= MOVE_COST
    else:
        p.stamina = 0
        say(f"เจ้าเหนื่อยจนก้าวขาแทบไม่ออก (Sanity -{p.lose_sanity(3)})")
    d.prev_pos = d.pos
    d.pos = target
    d.steps += 1
    if target not in d.rooms:
        d.rooms[target] = d.new_room()
    say(f"\nเจ้าเดินไปทาง{DIR_NAMES[key]}...")
    trigger_curses(p, "step")

    for msg in p.update_sanity_conditions():
        say("  " + msg)
    if rng.random() < p.despair_chance():
        say("\nความสิ้นหวังกลืนกินเจ้า... เจ้าก้าวเข้าสู่ความมืดและไม่กลับออกมาอีก")
        p.hp = 0
        return "dead"
    maybe_hallucinate(d)
    if rng.random() < p.freeze_chance():
        say("เจ้ายืนนิ่งอยู่กลางทางเดิน และบางสิ่งก็เข้ามาหา...")
        res = fight(d, make_monster(d.depth), force_ambush=True)
        return "dead" if res == "dead" else "ok"
    return enter_room(d)


def rest(d: Dungeon) -> str:
    p = d.player
    say("\nเจ้านั่งพักและหลับตาลงชั่วครู่...")
    hp = min(p.max_hp - p.hp, max(1, p.max_hp // 10))
    mp = min(p.max_mp - p.mp, p.max_mp // 10)
    st = min(p.max_stamina - p.stamina, p.max_stamina // 4)
    p.hp += hp; p.mp += mp; p.stamina += st
    san = p.gain_sanity(5)
    say(f"  HP +{hp}, MP +{mp}, Stamina +{st}, Sanity +{san}")
    r = rng.random()
    if r < 0.15:
        say("แต่เสียงฝีเท้าดังขึ้นใกล้ ๆ... มีบางสิ่งซุ่มโจมตีเจ้าขณะพัก!")
        res = fight(d, make_monster(d.depth), force_ambush=True)
        return "dead" if res == "dead" else "ok"
    if r < 0.30:
        say("ขณะพัก บางอย่างผิดปกติเกิดขึ้น...")
        return random_event(d)
    return "ok"