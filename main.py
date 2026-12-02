"""main.py - Loop หลักของเกม ASCII Dungeon"""
import sys

import events as ev
import models
from models import SLOTS

TITLE_ART = r"""
  ____  _   _ _   _  ____ _____ ___  _   _
 |  _ \| | | | \ | |/ ___| ____/ _ \| \ | |
 | | | | | | |  \| | |  _|  _|| | | |  \| |
 | |_| | |_| | |\  | |_| | |__| |_| | |\  |
 |____/ \___/|_| \_|\____|_____\___/|_| \_|
        A S C I I   D U N G E O N
"""
ENTRANCE_ART = r"""
        _____________
       /  /       \  \
      /  /   ___   \  \
     |  |   /   \   |  |
     |  |  | ... |  |  |
     |__|__|_____|__|__|
     ^^^^^^^^^^^^^^^^^^^
"""
DEATH_ART = r"""
          _____
         /     \
        | R.I.P |
        |       |
        |  YOU  |
       _|_______|_
"""
WIN_ART = r"""
      \\  \\|//  //
    ====  VICTORY  ====
      //  //|\\  \\
"""


def bar(cur: int, mx: int, width: int = 12) -> str:
    if mx <= 0:
        return "[" + "-" * width + "]"
    filled = max(0, min(width, round(width * cur / mx)))
    return "[" + "#" * filled + "-" * (width - filled) + "]"


def hud(d: ev.Dungeon) -> None:
    p = d.player
    print("\n" + "=" * 52)
    print(f" {p.title}  | Depth {d.depth} | Steps {d.steps}")
    print(f" HP  {bar(p.hp, p.max_hp)} {p.hp}/{p.max_hp}")
    print(f" MP  {bar(p.mp, p.max_mp)} {p.mp}/{p.max_mp}")
    print(f" Stamina  {bar(p.stamina, p.max_stamina)} {p.stamina}/{p.max_stamina}")
    print(f" Sanity {p.sanity}/100" + ("  (ติดลบ!)" if p.sanity < 0 else ""))
    print("-" * 52)
    print(d.render_map())
    print("-" * 52)
    print(" [w/a/s/d] เดิน  [r] พัก  [m] Inventory  [t] Status  [q] ออก")


def status_window(p) -> None:
    print("\n=========== STATUS ===========")
    print(f"{p.name} ({p.title})")
    print(f"เป้าหมาย: {p.goal}")
    print(f"HP {p.hp}/{p.max_hp} | MP {p.mp}/{p.max_mp} | "
          f"Stamina {p.stamina}/{p.max_stamina} | Sanity {p.sanity}")
    if p.berserk_bonus():
        print(f"Berserk bonus: +{int(p.berserk_bonus() * 100)}% ดาเมจที่ทำ/ได้รับ")
    print("\n-- Passives --")
    for n, desc in p.passives.items():
        print(f" * {n}: {desc}")
    print("\n-- Skills --")
    for s in p.skills:
        print(f" * {s.name}: {s.desc}")
    print("\n-- Equipment --")
    for n, slot in enumerate(SLOTS, 1):
        it = p.equipment[slot]
        print(f" {n}. {slot:<7}: {it.describe() if it else '-'}")
    line = (f"\nDamage Reduction: {int(min(p.equip_bonus('armor'), 0.6) * 100)}% | "
            f"Dodge: {int(p.dodge_chance() * 100)}%")
    if p.equip_bonus("sanity_heal"):
        line += f" | Sanity Recovery: +{round(p.equip_bonus('sanity_heal') * 100)}%"
    print(line)


def manage_slot(p, slot: str) -> None:
    cur = p.equipment[slot]
    cands = [(i, it) for i, it in enumerate(p.inventory) if it.kind == "equip" and it.slot == slot]
    print(f"\n== ช่อง {slot} == ปัจจุบัน: {cur.describe() if cur else '-'}")
    if not cur and not cands:
        print("ไม่มีไอเทมใน Inventory ที่สวมช่องนี้ได้")
        return
    if cur:
        print(" U. ถอดออก (เก็บเข้า Inventory)")
    for n, (_, it) in enumerate(cands, 1):
        print(f" {n}. สวมใส่ {it.describe()}")
    print(" 0. ย้อนกลับ")
    valid = ["0"] + (["u"] if cur else []) + [str(n) for n in range(1, len(cands) + 1)]
    c = ev.ask("เลือก: ", valid)
    if c == "0":
        return
    if c == "u":
        if p.unequip(slot):
            print(f"ถอด {cur.name} แล้ว")
        else:
            print("Inventory เต็ม ถอดไม่ได้! (ทิ้งของก่อน)")
        return
    if cur and not ev.confirm(f"ช่อง {slot} มี {cur.name} อยู่แล้ว ต้องการเปลี่ยนหรือไม่?"):
        return
    item = cands[int(c) - 1][1]
    if item.cursed and not ev.confirm(f"{item.name} ถูกสาป! ผลเสียเกิดขึ้นทุกครั้งที่ใช้งาน ยังจะสวมใส่หรือไม่?"):
        return
    p.equip_from_inventory(cands[int(c) - 1][0])
    print(f"สวมใส่ {item.name} แล้ว" + (f" (ถอด {cur.name} เก็บเข้า Inventory)" if cur else ""))


def status_menu(p) -> None:
    while True:
        status_window(p)
        print("\nพิมพ์เลข 1-7 เพื่อถอด/สวมไอเทมในช่องนั้น (0 = ปิด)")
        c = ev.ask("เลือก: ", [str(i) for i in range(len(SLOTS) + 1)])
        if c == "0":
            return
        manage_slot(p, SLOTS[int(c) - 1])


def inventory_menu(p) -> None:
    while True:
        print(f"\n=== Inventory ({len(p.inventory)}/{p.inv_capacity}) ===")
        if not p.inventory:
            print(" (ว่างเปล่า)")
            return
        for i, it in enumerate(p.inventory, 1):
            tag = {"equip": "สวมใส่", "consumable": "ใช้", "quest": "ภารกิจ"}[it.kind]
            if it.cursed:
                tag += " | CURSED"
            print(f" {i}. {it.name} ({tag})")
        print(" 0. ปิด")
        c = ev.ask("พิมพ์ตัวเลขเพื่อดูรายละเอียด: ", [str(i) for i in range(len(p.inventory) + 1)])
        if c == "0":
            return
        idx = int(c) - 1
        item = p.inventory[idx]
        print("\n" + item.describe())
        if item.kind == "quest":
            print("(ไอเทมสำคัญ ใช้และทิ้งไม่ได้)")
            continue
        verb = "สวมใส่" if item.kind == "equip" else "ใช้"
        a = ev.ask(f"y = {verb} | d = ทิ้ง | n = ยกเลิก: ", ["y", "d", "n"])
        if a == "n":
            continue
        if a == "d":
            if ev.confirm(f"ทิ้ง {item.name} จริงหรือ? (เอากลับคืนไม่ได้)"):
                p.drop_item(idx)
                print(f"ทิ้ง {item.name} แล้ว")
            continue
        if item.cursed and not ev.confirm(
                f"{item.name} ถูกสาป! ผลเสียเกิดขึ้นทุกครั้งที่ใช้งาน ยังจะ{verb}หรือไม่?"):
            continue
        if item.kind == "equip":
            old = p.equipment[item.slot]
            if old and not ev.confirm(f"ช่อง {item.slot} มี {old.name} อยู่แล้ว ต้องการเปลี่ยนหรือไม่?"):
                continue
            p.equip_from_inventory(idx)
            print(f"สวมใส่ {item.name} แล้ว" + (f" (ถอด {old.name} เก็บเข้า Inventory)" if old else ""))
        else:
            print(p.use_from_inventory(idx))


def choose_character():
    while True:
        p = models.random_character()
        print("\n" + "=" * 52)
        print(f"{p.name}  ({p.title})")
        print(p.story)
        print(f"เป้าหมาย: {p.goal}")
        print(f"HP {p.max_hp} | MP {p.max_mp} | Stamina {p.max_stamina} | Sanity {p.sanity}/100")
        for n, desc in p.passives.items():
            print(f"  Passive - {n}: {desc}")
        print("  อุปกรณ์เริ่มต้น:")
        for slot in SLOTS:
            it = p.equipment[slot]
            if it:
                print(f"    - {it.describe()}")
        if ev.ask("\nใช้ตัวละครนี้? (y = ยืนยัน / n = สุ่มใหม่): ", ["y", "n"]) == "y":
            return p


def ending(d: ev.Dungeon) -> bool:
    """คืนค่า True ถ้าผู้เล่นเลือกจบเกม"""
    print(WIN_ART)
    print(f"*** ภารกิจสำเร็จ: {d.player.goal} ***")
    print("1. จบเกม (Win)\n2. เล่นต่อในโหมด Endless")
    return ev.ask("เลือก: ", ["1", "2"]) == "1"


def game_over(msg: str) -> None:
    print(DEATH_ART)
    print(msg)


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    print(TITLE_ART)
    p = choose_character()
    d = ev.Dungeon(p)
    print(ENTRANCE_ART)
    print("ประตูหินปิดตายอยู่เบื้องหลัง... การผจญภัยเริ่มขึ้น")

    while True:
        hud(d)
        cmd = ev.ask("> ", ["w", "a", "s", "d", "r", "m", "t", "q"])
        result = "ok"
        if cmd in ev.DIRS:
            result = ev.move(d, cmd)
        elif cmd == "r":
            result = ev.rest(d)
        elif cmd == "m":
            inventory_menu(p)
        elif cmd == "t":
            status_menu(p)
        elif cmd == "q":
            if ev.confirm("ออกจากเกม?"):
                return
        if result == "dead" or not p.is_alive:
            game_over("เจ้าล้มลงในความมืดของดันเจี้ยน... GAME OVER")
            return
        if result == "surrender":
            game_over("เจ้าหันหลังและวิ่งออกจากดันเจี้ยน ผู้พ่ายแพ้ที่ยังมีชีวิตอยู่")
            return
        if result == "victory":
            if ending(d):
                print("ขอบคุณที่เล่น! YOU WIN")
                return
            print("เจ้าตัดสินใจเดินต่อไปในความมืด... (Endless Mode)")


if __name__ == "__main__":
    main()