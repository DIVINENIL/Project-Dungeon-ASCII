"""Unit tests (pytest) - รันด้วยคำสั่ง: pytest"""
import pytest

import events
import models
from models import (Item, make_villager, make_mage, make_warrior, Monster,
                    BASE_AMBUSH, BASE_INVENTORY)


@pytest.fixture(autouse=True)
def seed():
    models.rng.seed(1234)


def armor(name="Plate", slot="Body", v=0.10):
    return Item(name, "equip", "", slot, {"armor": v})


# ---------------- Starting stats / weapons ----------------
def test_starting_stats_and_weapons():
    v, m, w = make_villager(), make_mage(), make_warrior()
    assert (v.hp, v.mp, v.stamina, v.sanity) == (100, 15, 150, 100)
    assert (m.hp, m.mp, m.stamina, m.sanity) == (75, 350, 80, 50)
    assert (w.hp, w.mp, w.stamina, w.sanity) == (300, 0, 80, 0)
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
    assert mon.hp < 100 and w.hp == 300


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
