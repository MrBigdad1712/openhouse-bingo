from __future__ import annotations

import json
import random
import re
from pathlib import Path
from typing import Any

CUSTOM_DECKS_PATH = Path(__file__).parent / "custom_decks.json"

PRESET_DECKS: dict[str, dict[str, Any]] = {
    "math_quick": {
        "id": "math_quick",
        "title": "คณิตคิดไว (Quick Math)",
        "description": "จอใหญ่สุ่มโจทย์คณิต มือถือหาคำตอบแล้วกดเอง",
        "items": [
            {"id": "m1", "prompt": "7 × 8 = ?", "answer": "56", "speech": "เจ็ด คูณ แปด เท่ากับเท่าไร"},
            {"id": "m2", "prompt": "9 × 6 = ?", "answer": "54", "speech": "เก้า คูณ หก เท่ากับเท่าไร"},
            {"id": "m3", "prompt": "12 × 12 = ?", "answer": "144", "speech": "สิบสอง คูณ สิบสอง เท่ากับเท่าไร"},
            {"id": "m4", "prompt": "15 × 4 = ?", "answer": "60", "speech": "สิบห้า คูณ สี่ เท่ากับเท่าไร"},
            {"id": "m5", "prompt": "144 ÷ 12 = ?", "answer": "12", "speech": "หนึ่งร้อยสี่สิบสี่ หาร สิบสอง เท่ากับเท่าไร"},
            {"id": "m6", "prompt": "√81 = ?", "answer": "9", "speech": "รากที่สองของ แปดสิบเอ็ด เท่ากับเท่าไร"},
            {"id": "m7", "prompt": "√169 = ?", "answer": "13", "speech": "รากที่สองของ หนึ่งร้อยหกสิบเก้า เท่ากับเท่าไร"},
            {"id": "m8", "prompt": "2⁵ = ?", "answer": "32", "speech": "สอง ยกกำลัง ห้า เท่ากับเท่าไร"},
            {"id": "m9", "prompt": "3³ = ?", "answer": "27", "speech": "สาม ยกกำลัง สาม เท่ากับเท่าไร"},
            {"id": "m10", "prompt": "25% ของ 200", "answer": "50", "speech": "ยี่สิบห้า เปอร์เซ็นต์ ของ สองร้อย เท่ากับเท่าไร"},
            {"id": "m11", "prompt": "10% ของ 450", "answer": "45", "speech": "สิบ เปอร์เซ็นต์ ของ สี่ร้อยห้าสิบ เท่ากับเท่าไร"},
            {"id": "m12", "prompt": "3x = 21, x = ?", "answer": "7", "speech": "สาม เอ็กซ์ เท่ากับ ยี่สิบเอ็ด แล้ว เอ็กซ์ เท่ากับเท่าไร"},
            {"id": "m13", "prompt": "2x + 5 = 15, x = ?", "answer": "5", "speech": "สอง เอ็กซ์ บวก ห้า เท่ากับ สิบห้า แล้ว เอ็กซ์ เท่ากับเท่าไร"},
            {"id": "m14", "prompt": "x - 8 = 11, x = ?", "answer": "19", "speech": "เอ็กซ์ ลบ แปด เท่ากับ สิบเอ็ด แล้ว เอ็กซ์ เท่ากับเท่าไร"},
            {"id": "m15", "prompt": "ผลบวกมุมภายในสามเหลี่ยม", "answer": "180°", "speech": "ผลบวกมุมภายในรูปสามเหลี่ยม เท่ากับกี่องศา"},
            {"id": "m16", "prompt": "มุมฉากกางกี่องศา", "answer": "90°", "speech": "มุมฉาก กางกี่องศา"},
            {"id": "m17", "prompt": "100 - 37 = ?", "answer": "63", "speech": "หนึ่งร้อย ลบ สามสิบเจ็ด เท่ากับเท่าไร"},
            {"id": "m18", "prompt": "48 + 36 = ?", "answer": "84", "speech": "สี่สิบแปด บวก สามสิบหก เท่ากับเท่าไร"},
            {"id": "m19", "prompt": "75 ÷ 5 = ?", "answer": "15", "speech": "เจ็ดสิบห้า หาร ห้า เท่ากับเท่าไร"},
            {"id": "m20", "prompt": "11 × 11 = ?", "answer": "121", "speech": "สิบเอ็ด คูณ สิบเอ็ด เท่ากับเท่าไร"},
            {"id": "m21", "prompt": "พื้นที่สี่เหลี่ยมจัตุรัสด้านละ 6", "answer": "36", "speech": "พื้นที่สี่เหลี่ยมจัตุรัส ด้านละ หก หน่วย เท่ากับเท่าไร"},
            {"id": "m22", "prompt": "ความยาวรอบรูปสามเหลี่ยมด้านเท่า ยาวด้านละ 8", "answer": "24", "speech": "ความยาวรอบรูปสามเหลี่ยมด้านเท่า ยาวด้านละ แปด เท่ากับเท่าไร"},
            {"id": "m23", "prompt": "จำนวนเฉพาะที่น้อยที่สุด", "answer": "2", "speech": "จำนวนเฉพาะที่น้อยที่สุด คือเลขอะไร"},
            {"id": "m24", "prompt": "ห.ร.ม. ของ 12 และ 18", "answer": "6", "speech": "หอ รอ มอ ของ สิบสอง และ สิบแปด คือเท่าไร"},
            {"id": "m25", "prompt": "ค.ร.น. ของ 4 และ 10", "answer": "20", "speech": "คอ รอ นอ ของ สี่ และ สิบ คือเท่าไร"},
            {"id": "m26", "prompt": "1 ชั่วโมงมีกี่นาที", "answer": "60 นาที", "speech": "หนึ่งชั่วโมง มีกี่นาที"},
            {"id": "m27", "prompt": "1 สัปดาห์มีกี่วัน", "answer": "7 วัน", "speech": "หนึ่งสัปดาห์ มีกี่วัน"},
            {"id": "m28", "prompt": "8 × 9 = ?", "answer": "72", "speech": "แปด คูณ เก้า เท่ากับเท่าไร"},
            {"id": "m29", "prompt": "13 × 3 = ?", "answer": "39", "speech": "สิบสาม คูณ สาม เท่ากับเท่าไร"},
            {"id": "m30", "prompt": "200 ÷ 8 = ?", "answer": "25", "speech": "สองร้อย หาร แปด เท่ากับเท่าไร"},
        ],
    },
    "eng_vocab": {
        "id": "eng_vocab",
        "title": "ศัพท์อังกฤษพิชิตบูธ (English Vocab)",
        "description": "จอใหญ่สุ่มคำศัพท์ภาษาอังกฤษ มือถือหาคำแปลภาษาไทย",
        "items": [
            {"id": "e1", "prompt": "Photosynthesis", "answer": "สังเคราะห์แสง", "speech": "Photosynthesis แปลว่าอะไร"},
            {"id": "e2", "prompt": "Gravity", "answer": "แรงโน้มถ่วง", "speech": "Gravity แปลว่าอะไร"},
            {"id": "e3", "prompt": "Algorithm", "answer": "ขั้นตอนวิธี", "speech": "Algorithm แปลว่าอะไร"},
            {"id": "e4", "prompt": "Library", "answer": "ห้องสมุด", "speech": "Library แปลว่าอะไร"},
            {"id": "e5", "prompt": "Experiment", "answer": "การทดลอง", "speech": "Experiment แปลว่าอะไร"},
            {"id": "e6", "prompt": "Triangle", "answer": "สามเหลี่ยม", "speech": "Triangle แปลว่าอะไร"},
            {"id": "e7", "prompt": "Geometry", "answer": "เรขาคณิต", "speech": "Geometry แปลว่าอะไร"},
            {"id": "e8", "prompt": "Velocity", "answer": "ความเร็ว", "speech": "Velocity แปลว่าอะไร"},
            {"id": "e9", "prompt": "Environment", "answer": "สิ่งแวดล้อม", "speech": "Environment แปลว่าอะไร"},
            {"id": "e10", "prompt": "Innovation", "answer": "นวัตกรรม", "speech": "Innovation แปลว่าอะไร"},
            {"id": "e11", "prompt": "Probability", "answer": "ความน่าจะเป็น", "speech": "Probability แปลว่าอะไร"},
            {"id": "e12", "prompt": "Atmosphere", "answer": "ชั้นบรรยากาศ", "speech": "Atmosphere แปลว่าอะไร"},
            {"id": "e13", "prompt": "Microscope", "answer": "กล้องจุลทรรศน์", "speech": "Microscope แปลว่าอะไร"},
            {"id": "e14", "prompt": "Telescope", "answer": "กล้องโทรทรรศน์", "speech": "Telescope แปลว่าอะไร"},
            {"id": "e15", "prompt": "Renewable", "answer": "หมุนเวียนได้", "speech": "Renewable แปลว่าอะไร"},
            {"id": "e16", "prompt": "Equation", "answer": "สมการ", "speech": "Equation แปลว่าอะไร"},
            {"id": "e17", "prompt": "Fraction", "answer": "เศษส่วน", "speech": "Fraction แปลว่าอะไร"},
            {"id": "e18", "prompt": "Percentage", "answer": "ร้อยละ", "speech": "Percentage แปลว่าอะไร"},
            {"id": "e19", "prompt": "Satellite", "answer": "ดาวเทียม", "speech": "Satellite แปลว่าอะไร"},
            {"id": "e20", "prompt": "Electricity", "answer": "ไฟฟ้า", "speech": "Electricity แปลว่าอะไร"},
            {"id": "e21", "prompt": "Magnet", "answer": "แม่เหล็ก", "speech": "Magnet แปลว่าอะไร"},
            {"id": "e22", "prompt": "Solution", "answer": "สารละลาย", "speech": "Solution แปลว่าอะไร"},
            {"id": "e23", "prompt": "Challenge", "answer": "ความท้าทาย", "speech": "Challenge แปลว่าอะไร"},
            {"id": "e24", "prompt": "Knowledge", "answer": "ความรู้", "speech": "Knowledge แปลว่าอะไร"},
            {"id": "e25", "prompt": "Volunteer", "answer": "อาสาสมัคร", "speech": "Volunteer แปลว่าอะไร"},
            {"id": "e26", "prompt": "Schedule", "answer": "ตารางเวลา", "speech": "Schedule แปลว่าอะไร"},
            {"id": "e27", "prompt": "Certificate", "answer": "เกียรติบัตร", "speech": "Certificate แปลว่าอะไร"},
            {"id": "e28", "prompt": "Success", "answer": "ความสำเร็จ", "speech": "Success แปลว่าอะไร"},
            {"id": "e29", "prompt": "Creativity", "answer": "ความคิดสร้างสรรค์", "speech": "Creativity แปลว่าอะไร"},
            {"id": "e30", "prompt": "Teamwork", "answer": "ทำงานเป็นทีม", "speech": "Teamwork แปลว่าอะไร"},
        ],
    },
    "sci_gk": {
        "id": "sci_gk",
        "title": "วิทย์สนุก & ความรู้รอบตัว",
        "description": "คำถามสนุก ๆ เหมาะกับทั้งนักเรียนและผู้ปกครอง",
        "items": [
            {"id": "s1", "prompt": "ดาวเคราะห์ที่อยู่ใกล้ดวงอาทิตย์ที่สุด", "answer": "ดาวพุธ", "speech": "ดาวเคราะห์ที่อยู่ใกล้ดวงอาทิตย์ที่สุด คือดาวอะไร"},
            {"id": "s2", "prompt": "ดาวเคราะห์สีแดงในระบบสุริยะ", "answer": "ดาวอังคาร", "speech": "ดาวเคราะห์สีแดงในระบบสุริยะ คือดาวอะไร"},
            {"id": "s3", "prompt": "แก๊สที่มนุษย์ใช้หายใจเข้า", "answer": "ออกซิเจน", "speech": "แก๊สที่มนุษย์ใช้หายใจเข้า คือแก๊สอะไร"},
            {"id": "s4", "prompt": "แก๊สที่พืชใช้สังเคราะห์แสง", "answer": "คาร์บอนไดออกไซด์", "speech": "แก๊สที่พืชใช้ในการสังเคราะห์แสง คือแก๊สอะไร"},
            {"id": "s5", "prompt": "สูตรเคมีของน้ำ", "answer": "H₂O", "speech": "สูตรเคมีของน้ำ เขียนอย่างไร"},
            {"id": "s6", "prompt": "จุดเดือดของน้ำที่ความดันปกติ", "answer": "100 °C", "speech": "จุดเดือดของน้ำที่ความดันปกติ คือกี่องศาเซลเซียส"},
            {"id": "s7", "prompt": "จุดเยือกแข็งของน้ำ", "answer": "0 °C", "speech": "จุดเยือกแข็งของน้ำ คือกี่องศาเซลเซียส"},
            {"id": "s8", "prompt": "อวัยวะที่สูบฉีดเลือดไปทั่วร่างกาย", "answer": "หัวใจ", "speech": "อวัยวะที่ทำหน้าที่สูบฉีดเลือดไปทั่วร่างกาย คืออะไร"},
            {"id": "s9", "prompt": "วิตามินที่ได้จากแสงแดดยามเช้า", "answer": "วิตามิน D", "speech": "วิตามินที่ได้จากแสงแดดยามเช้า คือวิตามินอะไร"},
            {"id": "s10", "prompt": "วิตามินที่ช่วยบำรุงสายตา", "answer": "วิตามิน A", "speech": "วิตามินที่ช่วยบำรุงสายตา คือวิตามินอะไร"},
            {"id": "s11", "prompt": "สัตว์เลี้ยงลูกด้วยนมที่บินได้", "answer": "ค้างคาว", "speech": "สัตว์เลี้ยงลูกด้วยนมที่บินได้ คือสัตว์ชนิดใด"},
            {"id": "s12", "prompt": "โลหะที่เป็นของเหลวที่อุณหภูมิห้อง", "answer": "ปรอท", "speech": "โลหะที่เป็นของเหลวที่อุณหภูมิห้อง คืออะไร"},
            {"id": "s13", "prompt": "แร่ธาตุธรรมชาติที่แข็งที่สุด", "answer": "เพชร", "speech": "แร่ธาตุธรรมชาติที่แข็งที่สุด คืออะไร"},
            {"id": "s14", "prompt": "แรงที่ดึงวัตถุให้ตกลงสู่พื้นโลก", "answer": "แรงโน้มถ่วง", "speech": "แรงที่ดึงวัตถุให้ตกลงสู่พื้นโลก เรียกว่าแรงอะไร"},
            {"id": "s15", "prompt": "ทวีปที่ใหญ่ที่สุดในโลก", "answer": "เอเชีย", "speech": "ทวีปที่ใหญ่ที่สุดในโลก คือทวีปอะไร"},
            {"id": "s16", "prompt": "มหาสมุทรที่ใหญ่ที่สุดในโลก", "answer": "แปซิฟิก", "speech": "มหาสมุทรที่ใหญ่ที่สุดในโลก คือมหาสมุทรอะไร"},
            {"id": "s17", "prompt": "ดาวเคราะห์ที่มีวงแหวนชัดเจนที่สุด", "answer": "ดาวเสาร์", "speech": "ดาวเคราะห์ที่มีวงแหวนชัดเจนที่สุด คือดาวอะไร"},
            {"id": "s18", "prompt": "หน่วยวัดความถี่ของเสียง", "answer": "เฮิรตซ์ (Hz)", "speech": "หน่วยวัดความถี่ของเสียง เรียกว่าอะไร"},
            {"id": "s19", "prompt": "สารสีเขียวในใบพืช", "answer": "คลอโรฟิลล์", "speech": "สารสีเขียวในใบพืช เรียกว่าอะไร"},
            {"id": "s20", "prompt": "กลุ่มดาวที่ช่วยบอกทิศเหนือ", "answer": "ดาวเหนือ", "speech": "ดาวที่ช่วยบอกทิศเหนือบนท้องฟ้า คือดาวอะไร"},
            {"id": "s21", "prompt": "สัตว์บกที่วิ่งเร็วที่สุดในโลก", "answer": "เสือชีตาห์", "speech": "สัตว์บกที่วิ่งเร็วที่สุดในโลก คือสัตว์ชนิดใด"},
            {"id": "s22", "prompt": "อวัยวะที่ใช้แลกเปลี่ยนแก๊สในร่างกาย", "answer": "ปอด", "speech": "อวัยวะที่ใช้แลกเปลี่ยนแก๊สในร่างกาย คืออะไร"},
            {"id": "s23", "prompt": "เครื่องมือวัดอุณหภูมิ", "answer": "เทอร์โมมิเตอร์", "speech": "เครื่องมือที่ใช้สำหรับวัดอุณหภูมิ เรียกว่าอะไร"},
            {"id": "s24", "prompt": "แสงสีรุ้งมีทั้งหมดกี่สี", "answer": "7 สี", "speech": "แสงสีรุ้งมีทั้งหมดกี่สี"},
            {"id": "s25", "prompt": "ส่วนของพืชที่ดูดน้ำและแร่ธาตุ", "answer": "ราก", "speech": "ส่วนใดของพืชที่ทำหน้าที่ดูดน้ำและแร่ธาตุ"},
            {"id": "s26", "prompt": "จังหวัดที่มีพื้นที่ใหญ่ที่สุดในไทย", "answer": "นครราชสีมา", "speech": "จังหวัดที่มีพื้นที่ใหญ่ที่สุดในประเทศไทย คือจังหวัดใด"},
            {"id": "s27", "prompt": "แม่น้ำสายสำคัญของภาคกลางไทย", "answer": "เจ้าพระยา", "speech": "แม่น้ำสายสำคัญของภาคกลางประเทศไทย คือแม่น้ำอะไร"},
            {"id": "s28", "prompt": "สิ่งมีชีวิตที่สร้างอาหารเองได้", "answer": "พืช", "speech": "สิ่งมีชีวิตกลุ่มใดที่สามารถสร้างอาหารเองได้"},
            {"id": "s29", "prompt": "หน่วยพื้นฐานของสิ่งมีชีวิต", "answer": "เซลล์", "speech": "หน่วยพื้นฐานที่เล็กที่สุดของสิ่งมีชีวิต เรียกว่าอะไร"},
            {"id": "s30", "prompt": "จำนวนวันในปีอธิกสุรทิน (กุมภาพันธ์ 29 วัน)", "answer": "366 วัน", "speech": "ปีอธิกสุรทิน มีทั้งหมดกี่วัน"},
        ],
    },
}


def load_all_decks() -> dict[str, dict[str, Any]]:
    decks = {k: dict(v) for k, v in PRESET_DECKS.items()}
    if CUSTOM_DECKS_PATH.exists():
        try:
            raw = json.loads(CUSTOM_DECKS_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                for k, v in raw.items():
                    if isinstance(v, dict) and isinstance(v.get("items"), list) and len(v["items"]) >= 16:
                        decks[k] = v
        except Exception:
            pass
    return decks


def save_custom_deck(deck_id: str, title: str, description: str, items: list[dict[str, str]]) -> dict[str, Any]:
    existing: dict[str, Any] = {}
    if CUSTOM_DECKS_PATH.exists():
        try:
            loaded = json.loads(CUSTOM_DECKS_PATH.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                existing = loaded
        except Exception:
            existing = {}

    clean_id = re.sub(r"[^a-zA-Z0-9_-]", "_", deck_id).strip("_") or "custom_deck"
    normalized_items = []
    for idx, it in enumerate(items, start=1):
        prompt = str(it.get("prompt", "")).strip()
        answer = str(it.get("answer", "")).strip()
        speech = str(it.get("speech", "")).strip() or prompt
        if prompt and answer:
            normalized_items.append({
                "id": f"{clean_id}_{idx}",
                "prompt": prompt,
                "answer": answer,
                "speech": speech,
            })

    if len(normalized_items) < 16:
        raise ValueError("ต้องมีอย่างน้อย 16 ข้อขึ้นไป เพื่อให้สร้างกระดาน 4×4 ได้ไม่ซ้ำค่ะ")

    deck_obj = {
        "id": clean_id,
        "title": title.strip() or "ชุดคำถามกำหนดเอง",
        "description": description.strip() or "ชุดคำถามจากหน้าบูธ",
        "items": normalized_items,
        "custom": True,
    }
    existing[clean_id] = deck_obj
    CUSTOM_DECKS_PATH.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")
    return deck_obj


def delete_custom_deck(deck_id: str) -> bool:
    if not CUSTOM_DECKS_PATH.exists():
        return False
    try:
        existing = json.loads(CUSTOM_DECKS_PATH.read_text(encoding="utf-8"))
        if isinstance(existing, dict) and deck_id in existing:
            del existing[deck_id]
            CUSTOM_DECKS_PATH.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")
            return True
    except Exception:
        pass
    return False


MATH_LETTERS = ["M", "A", "T", "H"]
MATH_THAI = {"M": "เอ็ม", "A": "เอ", "T": "ที", "H": "เอช"}


def build_number_pool(pool_size: int) -> list[dict[str, str]]:
    pool_size = pool_size if pool_size in (24, 40, 60) else 40
    per_col = pool_size // 4
    items: list[dict[str, str]] = []
    for n in range(1, pool_size + 1):
        col_idx = (n - 1) // per_col
        letter = MATH_LETTERS[col_idx]
        items.append({
            "id": f"num_{n}",
            "label": f"{letter}-{n}",
            "prompt": f"{letter}-{n}",
            "answer": str(n),
            "col_letter": letter,
            "number": str(n),
            "speech": f"{MATH_THAI[letter]} {n}",
        })
    return items


def generate_board(
    mode: str,
    pool_size: int,
    deck_id: str,
    free_center: bool = False,
) -> tuple[list[list[dict[str, Any]]], list[list[bool]]]:
    board: list[list[dict[str, Any]]] = [[{} for _ in range(4)] for _ in range(4)]
    marked: list[list[bool]] = [[False for _ in range(4)] for _ in range(4)]

    if mode == "numbers":
        pool_size = pool_size if pool_size in (24, 40, 60) else 40
        per_col = pool_size // 4
        for c in range(4):
            start = c * per_col + 1
            nums = random.sample(range(start, start + per_col), 4)
            for r in range(4):
                n = nums[r]
                board[r][c] = {
                    "id": f"num_{n}",
                    "text": str(n),
                    "sub": MATH_LETTERS[c],
                    "is_free": False,
                }
    else:
        decks = load_all_decks()
        deck = decks.get(deck_id) or decks["math_quick"]
        items = deck["items"]
        chosen = random.sample(items, 16)
        idx = 0
        for r in range(4):
            for c in range(4):
                it = chosen[idx]
                idx += 1
                board[r][c] = {
                    "id": it["id"],
                    "text": it["answer"],
                    "sub": MATH_LETTERS[c],
                    "is_free": False,
                }

    if free_center:
        fr, fc = random.choice([(1, 1), (1, 2), (2, 1), (2, 2)])
        board[fr][fc] = {
            "id": "FREE",
            "text": "FREE",
            "sub": "BONUS",
            "is_free": True,
        }
        marked[fr][fc] = True

    return board, marked


def evaluate_lines(marked: list[list[bool]]) -> tuple[list[list[tuple[int, int]]], int]:
    """Return all completed 4-cell lines and the minimum unmarked count across all 10 lines."""
    all_lines: list[list[tuple[int, int]]] = []
    for r in range(4):
        all_lines.append([(r, c) for c in range(4)])
    for c in range(4):
        all_lines.append([(r, c) for r in range(4)])
    all_lines.append([(i, i) for i in range(4)])
    all_lines.append([(i, 3 - i) for i in range(4)])

    completed: list[list[tuple[int, int]]] = []
    min_missing = 4
    for line in all_lines:
        missing = sum(1 for r, c in line if not marked[r][c])
        if missing == 0:
            completed.append(line)
        if missing < min_missing:
            min_missing = missing
    return completed, min_missing


def check_win(marked: list[list[bool]], win_mode: str) -> tuple[bool, list[list[tuple[int, int]]], int]:
    completed, min_missing = evaluate_lines(marked)
    if win_mode == "full":
        total_marked = sum(1 for r in range(4) for c in range(4) if marked[r][c])
        missing_full = 16 - total_marked
        won = total_marked == 16
        all_cells = [[(r, c) for r in range(4) for c in range(4)]] if won else []
        return won, all_cells, missing_full
    if win_mode == "2lines":
        won = len(completed) >= 2
        if len(completed) == 0:
            return False, [], min_missing
        all_lines: list[list[tuple[int, int]]] = []
        for r in range(4):
            all_lines.append([(r, c) for c in range(4)])
        for c in range(4):
            all_lines.append([(r, c) for r in range(4)])
        all_lines.append([(i, i) for i in range(4)])
        all_lines.append([(i, 3 - i) for i in range(4)])
        next_min = min(
            (sum(1 for r, c in line if not marked[r][c]) for line in all_lines if sum(1 for r, c in line if not marked[r][c]) > 0),
            default=0,
        )
        return won, completed, 0 if won else next_min
    won = len(completed) >= 1
    return won, completed, 0 if won else min_missing
