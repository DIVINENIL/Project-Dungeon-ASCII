# Project-Dungeon-ASCII

เกม Text-based RPG แนว Roguelike ใน Terminal เขียนด้วย **Pure Python** (ไม่ใช้ Library ภายนอก ยกเว้น `pytest` สำหรับทดสอบ)
เล่าเรื่องและเหตุการณ์เป็นภาษาไทย ส่วนศัพท์เกม (Status, Item, Passive, Skill) เป็นภาษาอังกฤษ

> ระบบ **Sanity** ผูกกับกลไกเกม: ยิ่งจิตใจย่ำแย่ ยิ่งเจอภาพหลอน โดนกับดักง่าย และอาจเสียการควบคุม

## เนื้อเรื่อง
ผู้กล้าสามคนเข้าสู่ดันเจี้ยนต้องสาปด้วยเหตุผลต่างกัน ตัวละครถูกสุ่มตอนเริ่มเกม (กดยืนยันหรือสุ่มใหม่ได้)

| ตัวละคร | เป้าหมาย (Win Condition) | จุดเด่น |
|---|---|---|
| **The Villager** | หาไอเทม `Elixir of Cure` ให้เจอ | Sanity เสียน้อยลง 50%, `Never give up` |
| **The Mage** | พบและช่วยเพื่อนสาวในชั้นลึก | MP 350, โดนลอบโจมตีน้อย, หลบง่าย |
| **The Old Warrior** | สังหาร Dungeon Boss (`The Hollow King`) | HP 300, ยิ่ง Sanity ติดลบยิ่งแรง |

เมื่อทำเป้าหมายสำเร็จ จะมีฉากจบ และเลือกได้ว่าจะ **จบเกม (Win)** หรือ **เล่นต่อแบบ Endless**

## วิธีติดตั้งและเล่น
```bash
git clone https://github.com/DIVINENIL/Project-Dungeon-ASCII.git
cd Project-Dungeon-ASCII
python main.py          # ต้องใช้ Python 3.8+
```
ถ้าตัวอักษรไทยเพี้ยนบน Windows ให้ใช้ Windows Terminal หรือรัน `chcp 65001` ก่อน

## วิธีเล่น
| ปุ่ม | การทำงาน |
|---|---|
| `w` `a` `s` `d` | เดินเหนือ/ตะวันตก/ใต้/ตะวันออก (เสีย Stamina 3) สุ่มเจอ Monster / Event / กับดัก / ห้องว่าง |
| `r` | พักฟื้น HP/MP/Stamina/Sanity เล็กน้อย **แต่เสี่ยงโดนลอบโจมตีหรือเกิด Event** |
| `m` | เปิด Inventory (เริ่มต้น 10 ช่อง) พิมพ์เลขเพื่อดูรายละเอียด แล้วเลือก `y` ใช้/สวมใส่ หรือ `n` ยกเลิก |
| `t` | ดู Status, Passive, Skill และของที่สวมใส่ |
| `q` | ออกจากเกม |

- ทางออกอยู่ที่ `E` บนแผนที่ (จุดเริ่มต้น) เดิน `s` ที่นั่นจะมีคำเตือนก่อนยอมแพ้
- `@` = ตัวคุณ, `.` = ห้องที่เคยผ่าน, `?` = ห้องที่ยังไม่เคยเข้า, `!` = ห้องที่มีมอนสเตอร์ซึ่งคุณเคยหนีมา

## กลไกเกม
### Equipment (7 ช่อง)
`Neck`, `Head`, `Body`, `Legs`, `Feet`, `Hands`, `Weapon` (เกราะลดดาเมจรวมสูงสุด 60%)

### Sanity (สูงสุด 100, ติดลบได้)
Sanity ลดจาก: HP < 30%, Stamina หมด, นักเวทที่ MP หมด, Event สยองขวัญ, ศัตรูบางชนิด

| ช่วง | ผล |
|---|---|
| < 40 | โอกาสเกิดภาพหลอนเพิ่มขึ้น และหลบกับดักยากขึ้น |
| < 0 | มีโอกาสยืนนิ่งให้มอนสเตอร์ตีฟรี และอาจเกิด Event สิ้นหวังจนตัวละครตาย (**Old Warrior ไม่โดนผลเสียเหล่านี้**) |

### Combat (Turn-based)
มอนสเตอร์มีโอกาส **ลอบโจมตี 30%** ตอนเริ่มต่อสู้ (Mage ลดเหลือ 9%)

1. `Attack` – สายกายภาพคำนวณจาก Stamina ปัจจุบัน (เสีย 8) / Mage ใช้เวทจาก MP ปัจจุบัน (เสีย 15, ถ้าหมดดึง Stamina แล้ว HP)
2. `Skill` – สกิลเฉพาะตัวละคร ตัวละครละ 2 สกิล
3. `Defend` – ลดดาเมจ 50% และเพิ่มโอกาสหลบตาม Sanity และ HP
4. `Item` – ใช้ไอเทมฟื้นฟู
5. `Flee` – โอกาสหนีคำนวณจาก Stamina, HP, Sanity ถ้าสำเร็จจะวาร์ปไปห้องข้างเคียง (มอนสเตอร์ยังอยู่ที่เดิม เดินกลับไปจะมีคำเตือน)

### Skills
| ตัวละคร | Skill |
|---|---|
| Villager | `Desperate Strike` (x1.8), `Prayer for Sister` (ฟื้น HP/Sanity) |
| Mage | `Fireball` (x2.5), `Arcane Barrier` (เกราะ 40) |
| Old Warrior | `Reckless Slash` (x2.2, เสีย HP 10), `Battle Cry` (ฟื้น Stamina, เสีย Sanity 5) |

## โครงสร้างไฟล์
```
main.py        Loop หลัก, UI, ASCII Art, Inventory menu
models.py      Character, Monster, Item, Skill, สูตรคำนวณ (ไม่มี I/O)
events.py      แผนที่สุ่ม, Event, กับดัก, ภาพหลอน, Combat
test_game.py   Unit test ด้วย pytest
```

## ทดสอบ
```bash
pip install -r requirements.txt
pytest
```
ครอบคลุม: ดาเมจ, Passive ทั้ง 6, การสวมใส่ไอเทม, Inventory, เงื่อนไข Sanity ติดลบ, เงื่อนไขชนะ

## License
MIT
