"""Unit tests (pytest) - รันด้วยคำสั่ง: pytest"""
import pytest

import events
import models
from models import (Item, make_villager, make_mage, make_warrior, Monster,
                    BASE_AMBUSH, BASE_INVENTORY, WARRIOR_START_HP, WARRIOR_MAX_HP)


@pytest.fixture(autouse=True)
def seed():
    models.rng.seed(1234)


@pytest.fixture(autouse=True)
def no_pause(monkeypatch):
    """ข้ามการรอกด Enter ใน test"""
    monkeypatch.setattr(events, "pause", lambda *a, **k: None)


def armor(name="Plate", slot="Body", v=0.10):
    return Item(name, "equip", "", slot, {"armor": v})


# ---------------- Starting stats / weapons ----------------
def test_starting_stats_and_weapons():
    v, m, w = make_villager(), make_mage(), make_warrior()
    assert (v.hp, v.mp, v.stamina, v.sanity) == (100, 15, 150, 100)
    assert (m.hp, m.mp, m.stamina, m.sanity) == (75, 350, 80, 50)
    assert (w.hp, w.mp, w.stamina, w.sanity) == (WARRIOR_START_HP, 0, 80, 0)
    assert (WARRIOR_START_HP, w.max_hp) == (200, WARRIOR_MAX_HP) and w.max_hp == 250
    assert v.equipment["Weapon"].name == "Rusty Knife"
    assert m.equipment["Weapon"].name == "Apprentice Staff"
    assert w.equipment["Weapon"].name == "Old Greatsword"
    assert all(len(c.skills) == 2 for c in (v, m, w))


# ---------------- Damage ----------------
def test_physical_damage_scales_with_stamina_and_weapon():
    v = make_villager()                      # base 10 + 150*0.25 = 47.5 ; x1.05
    assert v.physical_damage() == round(47.5 * 1.05)
    v.stamina = 0
    assert v.physical_damage() == round(10 * 1.05)


def test_magic_damage_uses_mp_and_staff():
    m = make_mage()                          # base 10 + 350*0.1 = 45 ; x1.2
    assert m.magic_damage() == round(45 * 1.2)


def test_basic_attack_costs_resources():
    v = make_villager()
    dmg, _ = v.basic_attack()
    assert v.stamina == 150 - 8 and dmg > 0
    m = make_mage()
    m.basic_attack()
    assert m.mp == 350 - 15


# ---------------- Passives ----------------
def test_villager_halves_sanity_loss():
    v = make_villager()
    assert v.lose_sanity(10) == 5 and v.sanity == 95


def test_never_give_up_survives_with_sanity():
    v = make_villager()
    v.hp = 10
    note = v.take_damage(30)                 # เกิน 21 -> หัก Sanity 21
    assert v.hp == 1 and v.sanity == 100 - 21 and note


def test_never_give_up_fails_when_sanity_negative():
    v = make_villager()
    v.hp, v.sanity = 5, -1
    v.take_damage(50)
    assert v.hp == 0 and not v.is_alive


def test_mage_magic_expert_fallback_mp_stamina_hp():
    m = make_mage()
    m.mp, m.stamina, m.hp = 5, 4, 50
    m.pay_magic_cost(15)                     # MP 5 + ST 4 + HP 6
    assert (m.mp, m.stamina, m.hp) == (0, 0, 44)


def test_mage_ambush_reduced_70_percent():
    m, v = make_mage(), make_villager()
    assert v.ambush_chance() == BASE_AMBUSH == 0.30
    assert m.ambush_chance() == pytest.approx(0.09)


def test_mage_dodge_bonus():
    assert make_mage().dodge_chance() == pytest.approx(0.35)
    assert make_villager().dodge_chance() == pytest.approx(0.05)


def test_warrior_berserk_scaling_and_cap():
    w = make_warrior()
    assert w.berserk_bonus() == 0
    w.sanity = -10
    assert w.berserk_bonus() == pytest.approx(0.30)
    w.sanity = -80
    assert w.berserk_bonus() == pytest.approx(1.50)
    base = 10 + w.stamina * 0.25
    assert w.physical_damage() == round(base * (1 + 0.15 + 1.5))


def test_warrior_berserk_increases_damage_taken():
    w = make_warrior()
    w.equipment = {s: None for s in models.SLOTS}   # ถอดเกราะเริ่มต้นเพื่อทดสอบสูตรล้วน ๆ
    w.sanity = -50
    assert w.mitigate(10) == 25               # x2.5


def test_warrior_immune_to_negative_sanity_effects():
    w, v = make_warrior(), make_villager()
    w.sanity = v.sanity = -20
    assert w.hallucination_chance() == 0 and w.freeze_chance() == 0 and w.despair_chance() == 0
    assert v.freeze_chance() > 0 and v.despair_chance() > 0


def test_warrior_experience_dodge_and_trap():
    w = make_warrior()
    assert w.dodge_chance() == pytest.approx(0.50)
    assert w.trap_avoid_chance() == pytest.approx(0.60)   # Sanity 0 (<40) หลบยากขึ้น 15%
    w.sanity = -5                                          # ติดลบ: ไม่มีผลเสียทางจิตใจ
    assert w.trap_avoid_chance() == pytest.approx(0.75)


def test_warrior_counters_when_dodging(monkeypatch):
    w = make_warrior()
    mon = Monster("Dummy", 100, 100, 10)
    monkeypatch.setattr(events.rng, "random", lambda: 0.0)   # หลบสำเร็จเสมอ
    events.monster_attack(w, mon)
    assert mon.hp < 100 and w.hp == WARRIOR_START_HP


# ---------------- Sanity ----------------
def test_low_sanity_raises_hallucination_and_traps():
    v = make_villager()
    assert v.hallucination_chance() == 0
    base_trap = v.trap_avoid_chance()
    v.sanity = 20
    assert v.hallucination_chance() > 0
    assert v.trap_avoid_chance() < base_trap


def test_sanity_conditions():
    m = make_mage()
    m.mp = 0
    m.hp = 10
    before = m.sanity
    msgs = m.update_sanity_conditions()
    assert len(msgs) == 2 and m.sanity < before


def test_sanity_can_go_negative_and_max_100():
    w = make_warrior()
    w.lose_sanity(5)
    assert w.sanity < 0
    v = make_villager()
    v.gain_sanity(50)
    assert v.sanity == 100


# ---------------- Equipment / Inventory ----------------
def test_equip_swaps_and_returns_old_item():
    v = make_villager()
    sword = Item("Iron Sword", "equip", "", "Weapon", {"phys": 0.12})
    v.add_item(sword)
    old = v.equip_from_inventory(0)
    assert old.name == "Rusty Knife"
    assert v.equipment["Weapon"].name == "Iron Sword"
    assert [i.name for i in v.inventory] == ["Rusty Knife"]


def test_seven_slots():
    assert models.SLOTS == ["Neck", "Head", "Body", "Legs", "Feet", "Hands", "Weapon"]


def test_armor_reduces_damage_cap_60():
    v = make_villager()
    v.equipment["Body"] = armor(v=0.9)
    assert v.mitigate(100) == 40


def test_barrier_absorbs():
    m = make_mage()
    m.equipment = {s: None for s in models.SLOTS}   # ถอดเกราะเริ่มต้นเพื่อทดสอบสูตรล้วน ๆ
    ok, _, _ = m.use_skill(m.skills[1])
    assert ok and m.barrier == 40
    assert m.mitigate(30) == 1 or m.barrier == 10   # ถูกดูดซับ
    assert m.barrier == 10


def test_inventory_capacity_and_pouch():
    v = make_villager()
    for _ in range(BASE_INVENTORY):
        assert v.add_item(Item("x", "consumable", effects={"hp": 1}))
    assert not v.add_item(Item("y", "consumable"))
    v.add_item  # ยังเต็มอยู่
    v.inventory[0] = Item("Pouch", "consumable", effects={"inv": 5})
    v.use_from_inventory(0)
    assert v.inv_capacity == 15 and v.add_item(Item("y", "consumable"))


def test_use_consumable_caps_at_max():
    v = make_villager()
    v.hp = 90
    v.add_item(Item("Potion", "consumable", effects={"hp": 60}))
    v.use_from_inventory(0)
    assert v.hp == 100


def test_skill_requires_resources():
    v = make_villager()
    v.stamina = 5
    ok, dmg, _ = v.use_skill(v.skills[0])
    assert not ok and dmg == 0 and v.stamina == 5


def test_flee_chance_bounds():
    v = make_villager()
    assert 0.1 <= v.flee_chance() <= 0.85
    v.stamina, v.hp, v.sanity = 0, 1, -50
    assert v.flee_chance() == pytest.approx(0.25 + 0.15 / 100)


# ---------------- Dungeon / Goal ----------------
def test_surrender_warning_at_entrance(monkeypatch):
    d = events.Dungeon(make_villager())
    monkeypatch.setattr(events, "ask", lambda *a, **k: "y")
    assert events.move(d, "s") == "surrender"
    monkeypatch.setattr(events, "ask", lambda *a, **k: "n")
    assert events.move(d, "s") == "cancel" and d.pos == (0, 0)


def test_goal_monster_by_character():
    assert events.Dungeon(make_warrior()).goal_monster().is_boss
    assert not events.Dungeon(make_mage()).goal_monster().is_boss


def test_complete_goal_villager_gets_elixir():
    d = events.Dungeon(make_villager())
    assert events.complete_goal(d) == "victory"
    assert d.player.has_item(models.ELIXIR_NAME) and d.goal_done


def test_goal_chance_only_after_min_steps():
    d = events.Dungeon(make_villager())
    assert d.goal_chance() == 0
    d.steps = 30
    assert d.goal_chance() > 0
    d.goal_done = True
    assert d.goal_chance() == 0


def test_flee_teleports_and_keeps_monster(monkeypatch):
    d = events.Dungeon(make_villager())
    d.pos = (3, 3)
    mon = Monster("Rat", 10, 30, 5)
    room = events.Room("monster", mon)
    d.rooms[(3, 3)] = room
    monkeypatch.setattr(events, "combat", lambda *a, **k: "fled")
    assert events.fight(d, mon, room) == "fled"
    assert d.pos != (3, 3) and room.known and room.monster is mon


# ---------------- Drop / Unequip / Door ----------------
def test_drop_item_and_quest_protected():
    v = make_villager()
    v.add_item(Item("Junk", "consumable"))
    assert v.drop_item(0).name == "Junk" and not v.inventory
    v.inventory.append(models.make_elixir())
    with pytest.raises(ValueError):
        v.drop_item(0)


def test_unequip_and_full_inventory():
    v = make_villager()
    assert v.unequip("Weapon") and v.equipment["Weapon"] is None
    assert v.inventory[0].name == "Rusty Knife"
    assert not v.unequip("Weapon")                     # ช่องว่าง
    v.equipment["Head"] = armor("Cap", "Head")
    while v.add_item(Item("x", "consumable")):
        pass
    assert not v.unequip("Head") and v.equipment["Head"]


def test_give_item_full_inventory_discard_and_keep(monkeypatch):
    v = make_villager()
    while v.add_item(Item("Old", "consumable")):
        pass
    new = Item("Shiny", "consumable")
    answers = iter(["2"])                               # ไม่เก็บ
    monkeypatch.setattr(events, "ask", lambda *a, **k: next(answers))
    events.give_item(v, new)
    assert not v.has_item("Shiny")
    answers = iter(["1", "1"])                          # ทิ้งชิ้นแรกแล้วเก็บของใหม่
    events.give_item(v, new)
    assert v.has_item("Shiny") and len(v.inventory) == v.inv_capacity


def test_door_warning_before_goal(monkeypatch):
    d = events.Dungeon(make_warrior())
    d.prev_pos, d.pos = (0, 0), (0, 1)
    d.rooms[(0, 1)] = events.Room("goal", models.make_boss())
    monkeypatch.setattr(events, "ask", lambda *a, **k: "n")   # ไม่เข้าประตู
    assert events.enter_room(d) == "ok" and d.pos == (0, 0)
    assert d.rooms[(0, 1)].kind == "goal"


# ---------------- Stranger / Rogue / Pause ----------------
def test_event_pauses_before_choices(monkeypatch):
    log = []
    monkeypatch.setattr(events, "pause", lambda *a, **k: log.append("pause"))
    monkeypatch.setattr(events, "ask", lambda *a, **k: log.append("ask") or "3")
    d = events.Dungeon(make_villager())
    for ev_fn in (events._event_box, events._event_fountain, events._event_stranger):
        log.clear()
        ev_fn(d)
        assert log[0] == "pause" and "ask" in log


def test_bad_stranger_betrays_steals_and_flees(monkeypatch):
    d = events.Dungeon(make_villager())
    d.player.add_item(Item("Potion", "consumable", effects={"hp": 10}))
    monkeypatch.setattr(events.rng, "random", lambda: 0.0)        # เป็นคนไม่ดีเสมอ
    monkeypatch.setattr(events, "ask", lambda *a, **k: "1")       # เลือกช่วยเหลือ
    assert events._event_stranger(d) == "ok"
    assert d.rogue is not None and d.rogue.loot.name == "Potion"
    assert not d.player.has_item("Potion") and d.player.hp < 100


def test_good_stranger_still_gives_item(monkeypatch):
    d = events.Dungeon(make_villager())
    monkeypatch.setattr(events.rng, "random", lambda: 0.99)       # เป็นคนดี
    monkeypatch.setattr(events, "ask", lambda *a, **k: "1")
    events._event_stranger(d)
    assert d.rogue is None and len(d.player.inventory) == 1


def test_only_one_rogue_at_a_time(monkeypatch):
    d = events.Dungeon(make_villager())
    d.rogue = events.Rogue(None)
    monkeypatch.setattr(events.rng, "random", lambda: 0.0)
    monkeypatch.setattr(events, "ask", lambda *a, **k: "1")
    events._event_stranger(d)
    assert d.player.hp == 100                                     # ไม่ถูกหลอกซ้ำ


def test_betrayal_can_kill(monkeypatch):
    d = events.Dungeon(make_mage())
    d.player.hp = 1
    d.player.sanity = 0
    monkeypatch.setattr(events.rng, "random", lambda: 0.0)
    monkeypatch.setattr(events, "ask", lambda *a, **k: "1")
    assert events._event_stranger(d) == "dead"


def test_rogue_return_win_recovers_loot(monkeypatch):
    d = events.Dungeon(make_villager())
    d.rogue = events.Rogue(Item("Potion", "consumable", effects={"hp": 10}))
    monkeypatch.setattr(events.rng, "random", lambda: 0.9)        # ไม่โดนลอบโจมตี
    monkeypatch.setattr(events, "ask", lambda *a, **k: "1")       # ไล่ล่า
    monkeypatch.setattr(events, "combat", lambda *a, **k: "win")
    assert events._event_rogue_return(d) == "ok"
    assert d.rogue is None and d.player.has_item("Potion")


def test_rogue_return_let_go_or_flee_keeps_rogue(monkeypatch):
    d = events.Dungeon(make_villager())
    d.pos = (2, 2)
    d.rogue = events.Rogue(None)
    monkeypatch.setattr(events.rng, "random", lambda: 0.9)
    monkeypatch.setattr(events, "ask", lambda *a, **k: "2")       # ปล่อยไป
    events._event_rogue_return(d)
    assert d.rogue is not None
    monkeypatch.setattr(events, "ask", lambda *a, **k: "1")
    monkeypatch.setattr(events, "combat", lambda *a, **k: "fled")
    events._event_rogue_return(d)
    assert d.rogue is not None


def test_random_event_can_bring_rogue_back(monkeypatch):
    d = events.Dungeon(make_villager())
    monkeypatch.setattr(events, "_event_rogue_return", lambda dd: "rogue")
    monkeypatch.setattr(events, "EVENTS", [lambda dd: "normal"])
    assert events.random_event(d) == "normal"                     # ไม่มี rogue -> Event ปกติ
    d.rogue = events.Rogue(None)
    monkeypatch.setattr(events.rng, "random", lambda: 0.0)
    assert events.random_event(d) == "rogue"


def test_warrior_starts_wounded_but_can_heal_to_max():
    w = make_warrior()
    assert w.hp == 200 and w.max_hp == 250
    w.add_item(Item("Big Potion", "consumable", effects={"hp": 500}))
    w.use_from_inventory(0)
    assert w.hp == 250


# ---------------- Starting equipment ----------------
def test_everyone_starts_with_full_gear():
    for c in (make_villager(), make_mage(), make_warrior()):
        assert all(c.equipment[s] is not None for s in models.SLOTS)
        assert all(it.slot == s for s, it in c.equipment.items())
        assert c.equip_bonus("armor") <= 0.6 and not c.inventory


def test_mage_starts_with_friend_locket():
    m = make_mage()
    locket = m.equipment["Neck"]
    assert locket.name == models.FRIEND_LOCKET == "Friend's Locket"
    assert m.equip_bonus("sanity_heal") == pytest.approx(0.20)
    assert "+20% Sanity Recovery" in locket.describe()
    assert make_villager().equip_bonus("sanity_heal") == 0
    assert make_warrior().equip_bonus("sanity_heal") == 0


def test_locket_boosts_sanity_recovery_by_20_percent():
    m, v = make_mage(), make_villager()
    m.sanity = v.sanity = 0
    assert m.gain_sanity(5) == 6 and m.gain_sanity(10) == 12
    assert v.gain_sanity(5) == 5
    m.sanity = 95
    assert m.gain_sanity(10) == 5                      # ยังจำกัดที่ 100
    m.sanity = 0
    m.add_item(Item("Herb", "consumable", effects={"sanity": 25}))
    m.use_from_inventory(0)
    assert m.sanity == 30
    m.unequip("Neck")                                  # ถอดสร้อย = โบนัสหาย
    m.sanity = 0
    assert m.gain_sanity(5) == 5


def test_locket_does_not_boost_sanity_loss_or_skill_loss():
    m = make_mage()
    assert m.lose_sanity(10) == 10 and m.sanity == 40


# ---------------- Cursed items ----------------
def cursed(name="Cursed", slot="Weapon", effects=None, curse=None, trigger="attack", **kw):
    return Item(name, "equip", "", slot, effects or {"phys": 0.5}, curse or {"hp": 4}, trigger, **kw)


def test_cursed_item_describe_and_copy():
    it = cursed(curse={"hp": 4, "sanity": 2})
    assert it.cursed and "CURSED" in it.describe() and "HP -4, Sanity -2" in it.describe()
    c = it.copy()
    assert c.curse == it.curse and c.curse is not it.curse and c.curse_trigger == "attack"
    assert not Item("Plain", "equip", "", "Head", {"armor": 0.1}).cursed


def test_cursed_weapon_boosts_damage_and_costs_on_attack(monkeypatch):
    v = make_villager()
    base = v.physical_damage()
    v.inventory.append(cursed("Blade", effects={"phys": 0.45}, curse={"hp": 4, "sanity": 2}))
    v.equip_from_inventory(0)
    assert v.physical_damage() > base
    msgs = v.trigger_curses("attack")
    assert msgs and v.hp == 96 and v.sanity == 99          # Villager ลด Sanity ครึ่งหนึ่ง (ceil(2*0.5)=1)
    assert v.trigger_curses("hit") == [] and v.trigger_curses("step") == []


def test_curse_never_kills_hp_floor_is_one():
    v = make_villager()
    v.equipment["Weapon"] = cursed(curse={"hp": 50})
    v.hp = 3
    v.trigger_curses("attack")
    assert v.hp == 1 and v.is_alive
    assert v.trigger_curses("attack") == []                 # HP เหลือ 1 แล้ว ไม่มีอะไรให้กิน


def test_cursed_armor_costs_when_hit_but_not_when_dodged():
    w = make_warrior()
    w.equipment["Body"] = cursed("Plate", "Body", {"armor": 0.2}, {"sanity": 3}, "hit")
    s0 = w.sanity
    w.take_damage(10)
    assert w.sanity == s0 - 3 and w.hp == 190
    w.take_damage(0)
    assert w.sanity == s0 - 3


def test_hit_curse_not_triggered_by_fatal_damage():
    v = make_villager()
    v.equipment["Body"] = cursed("Plate", "Body", {"armor": 0.2}, {"sanity": 3}, "hit")
    v.sanity = -1                                          # Never give up ใช้ไม่ได้
    v.hp = 5
    v.take_damage(50)
    assert not v.is_alive and v.sanity == -1


def test_cursed_boots_drain_on_each_step(monkeypatch):
    v = make_villager()
    v.equipment["Feet"] = cursed("Boots", "Feet", {"armor": 0.12}, {"hp": 1}, "step")
    d = events.Dungeon(v)
    monkeypatch.setattr(events, "enter_room", lambda d: "ok")
    for _ in range(3):
        events.move(d, "w")
    assert v.hp == 97


def test_cursed_weapon_triggers_in_combat_attack(monkeypatch):
    v = make_villager()
    v.equipment["Weapon"] = cursed("Blade", effects={"phys": 0.45}, curse={"hp": 4})
    m = Monster("Dummy", 5000, 5000, 0)
    answers = iter(["1", "1", "5"])
    monkeypatch.setattr(events, "read", lambda p: next(answers))
    monkeypatch.setattr(models.rng, "random", lambda: 0.99)      # ไม่ ambush / ไม่หลบ / หนีไม่พ้น
    monkeypatch.setattr(events, "say", lambda *a, **k: None)
    with pytest.raises(StopIteration):
        events.combat(v, m)
    # โจมตี 2 ครั้ง ครั้งละ HP -4 และมอนสเตอร์ตีกลับต่ำสุด 1 ดาเมจ x3 รอบ (2 โจมตี + 1 หนีพลาด)
    assert v.hp == 100 - 8 - 3


def test_forbidden_fruit_good_outcome(monkeypatch):
    v = make_villager()
    v.hp, v.stamina, v.sanity = 40, 50, 50
    fruit = models.CURSED_POOL[-2][0].copy()
    assert fruit.name == models.FORBIDDEN_FRUIT and fruit.gamble == 0.5
    v.inventory.append(fruit)
    monkeypatch.setattr(models.rng, "random", lambda: 0.10)       # < 0.5 = โชคดี
    text = v.use_from_inventory(0)
    assert "โชคดี" in text and v.hp == 100 and v.stamina == 110 and not v.inventory
    assert v.sanity > 50


def test_forbidden_fruit_bad_outcome(monkeypatch):
    v = make_villager()
    fruit = models.CURSED_POOL[-2][0].copy()
    v.inventory.append(fruit)
    monkeypatch.setattr(models.rng, "random", lambda: 0.90)       # >= 0.5 = โชคร้าย
    text = v.use_from_inventory(0)
    assert "โชคร้าย" in text
    assert v.hp == 70 and v.stamina == 120 and v.sanity < 100


def test_forbidden_fruit_is_roughly_half_and_half():
    good = 0
    for _ in range(2000):
        v = make_villager()
        v.hp = 50
        v.inventory.append(models.CURSED_POOL[-2][0].copy())
        if "โชคดี" in v.use_from_inventory(0):
            good += 1
    assert 900 < good < 1100


def test_demons_blood_always_heals_and_always_costs():
    v = make_villager()
    v.hp, v.stamina = 10, 20
    blood = models.CURSED_POOL[-1][0].copy()
    v.inventory.append(blood)
    text = v.use_from_inventory(0)
    assert v.hp == 100 and v.stamina == 100 and v.sanity < 100 and "CURSE" in text


def test_random_item_can_drop_cursed(monkeypatch):
    seen = {models.random_item().name for _ in range(500)}
    cursed_names = {it.name for it, _ in models.CURSED_POOL}
    assert seen & cursed_names
    assert all(it.cursed for it, _ in models.CURSED_POOL)
    assert {it.slot for it, _ in models.CURSED_POOL if it.kind == "equip"} == set(models.SLOTS)


def test_give_item_marks_cursed(monkeypatch):
    out = []
    monkeypatch.setattr(events, "say", lambda t="": out.append(t))
    events.give_item(make_villager(), models.CURSED_POOL[0][0].copy())
    assert any("ต้องสาป" in line for line in out)