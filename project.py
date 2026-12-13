from datetime import datetime
import io
import json
import os
import re
import time
import numpy as np
import pandas as pd
import requests
import streamlit as st
import streamlit.components.v1 as components

try:
    from PIL import Image
    from rapidocr_onnxruntime import RapidOCR
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False

from solver import a_star_settle, calculate_balances, traditional_settle

st.set_page_config(
    page_title="SettleUp AI",
    page_icon="💸",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# --- قاموس الترجمة الكامل (عربي / إنجليزي) ---
TEXTS = {
    "ar": {
        "dir": "rtl",
        "align": "right",
        "opp_align": "left",
        "border_side": "border-right",
        "lang_btn": "🌐 English",
        "room_settings": "🏠 إعدادات الغرفة",
        "room_code": "كود الغرفة",
        "refresh_help": "تحديث البيانات من السيرفر",
        "refreshed": "تم تحديث بيانات الغرفة!",
        "last_update": "🕒 آخر تحديث:",
        "enter_pin": "أدخل رمز الدخول:",
        "unlock_btn": "دخول للغرفة 🔓",
        "wrong_pin": "الرمز غير صحيح!",
        "base_curr": "العملة الأساسية للتسوية:",
        "members_header": "👥 أفراد المجموعة",
        "user_name": "اسم العضو",
        "add_user": "إضافة عضو ➕",
        "user_exists": "الاسم موجود بالفعل",
        "cant_del_user": "لا يمكن حذف ({m}) لوجود فواتير مسجلة باسمه!",
        "adv_opts": "⚙️ خيارات متقدمة (PIN، مسارات، نسخ احتياطي)",
        "pin_label": "رمز حماية الغرفة (PIN اختياري):",
        "req_app": "احتساب الفواتير الموافق عليها فقط",
        "pref_route": "**⭐ تفضيل مسار تحويل:**",
        "block_route": "**🚫 منع مسار تحويل:**",
        "from": "من",
        "to": "إلى",
        "add_pref": "إضافة تفضيل ➕",
        "add_block": "إضافة منع 🚫",
        "dl_backup": "⬇️ تحميل نسخة احتياطية (.json)",
        "ul_backup": "⬆️ استعادة نسخة احتياطية",
        "restore_now": "استعادة الملف الآن",
        "clear_room": "مسح بيانات الغرفة بالكامل 🗑️",
        "subtitle": "الغرفة الحالية: **{room}** | العملة الأساسية: **{curr}**",
        "need_2": "👈 افتح القائمة الجانبية وأضف شخصين على الأقل للبدء",
        "edit_bill": "✏️ تعديل فاتورة",
        "add_bill": "🧾 إضافة فاتورة جديدة",
        "record_transfer": "🤝 تسجيل تحويل تم بين شخصين",
        "editing_warn": "أنت الآن تعدّل فاتورة: **{title}**",
        "cancel_edit": "إلغاء التعديل ❌",
        "mode_manual": "✍️ يدوي",
        "mode_voice": "🎙️ صوتي",
        "mode_receipt": "📷 صورة فاتورة",
        "cam_tab": "📷 تصوير بالكاميرا",
        "up_tab": "📁 رفع صورة موجودة",
        "cam_label": "صوّر الفاتورة بالكاميرا:",
        "up_label": "ارفع صورة الفاتورة لقراءة المبلغ تلقائياً:",
        "ocr_success": "تم استخراج: **{title}** بمبلغ **{amt}**",
        "ocr_fail": "لم يتم العثور على رقم واضح، أدخل البيانات يدوياً.",
        "rec_start": "🎙️ ابدأ التسجيل",
        "rec_stop": "⏹️ إيقاف وحفظ",
        "rec_live": "🔴 جاري التسجيل...",
        "rec_no_speech": "❌ لم يتم التقاط كلام.",
        "rec_no_browser": "استخدم متصفح Chrome لدعم الصوت.",
        "voice_ok": "🎤 تم تسجيل: **\"{q}\"** ➔ تم تحديد البيانات!",
        "voice_heard": "🎤 الكلام المسموع: **{q}**",
        "clear_voice": "مسح النص الصوتي ✖",
        "bill_desc": "وصف الفاتورة:",
        "total_amt": "المبلغ الإجمالي ({curr}):",
        "currency": "العملة:",
        "rate_to": "سعر التحويل إلى {curr}:",
        "who_paid": "مين دفع الفاتورة؟",
        "one_payer": "شخص واحد",
        "multi_payer": "أكثر من شخص (دفع مشترك)",
        "split_method": "طريقة تقسيم الفاتورة:",
        "split_equal": "بالتساوي على المشاركين",
        "split_exact": "مبالغ محددة لكل شخص",
        "split_pct": "نسب مئوية (%)",
        "split_shares": "حصص / أسهم (1x, 2x...)",
        "payer_name": "اسم الدافع:",
        "each_paid": "**المبلغ الذي دفعه كل شخص ({curr}):**",
        "paid_by_m": "دفع {m}:",
        "participants": "المشاركون في هذه الفاتورة:",
        "exact_each": "**نصيب كل شخص ({curr}):**",
        "share_of_m": "نصيب {m}:",
        "pct_each": "**النسبة المئوية لكل شخص (المجموع 100%):**",
        "pct_of_m": "نسبة {m} (%):",
        "shares_each": "**عدد الحصص لكل شخص (1 لشخص، 2 لشخصين):**",
        "shares_of_m": "حصص {m}:",
        "save_edits": "حفظ التعديلات ✅",
        "submit_bill": "إضافة الفاتورة ➕",
        "err_title": "يرجى كتابة وصف للمصروف!",
        "err_part": "يرجى التأكد من إدخال مبلغ صحيح واختيار مشارك واحد على الأقل!",
        "err_sum_paid": "مجموع ما دفعه الأفراد ({s}) لا يساوي إجمالي الفاتورة ({t})!",
        "err_sum_pct": "مجموع النسب المئوية ({s}%) يجب أن يساوي 100%!",
        "transfer_hint": "استخدم هذا القسم إذا قام أحد الأفراد بتحويل مبلغ لصديقه بالفعل.",
        "sender": "مين حوّل الفلوس؟",
        "receiver": "مين استلم الفلوس؟",
        "transfer_amt": "المبلغ المحوّل:",
        "transfer_curr": "عملة التحويل:",
        "submit_transfer": "تسجيل التحويل ✅",
        "err_self_transfer": "لا يمكن للشخص التحويل لنفسه!",
        "log_header": "📋 سجل المصاريف ({n})",
        "no_bills": "لم يتم تسجيل أي فواتير بعد.",
        "paid_by_label": "دفعها:",
        "prev_transfers": "#### 🤝 التحويلات المسجلة مسبقاً",
        "status_header": "📊 موقف كل شخص في المجموعة ({curr})",
        "owed": "ليه فلوس",
        "owes": "عليه فلوس",
        "settled": "خالص",
        "calc_btn": "🚀 احسب أفضل خطة تسوية",
        "trad_tx": "التحويلات بالطريقة العادية",
        "smart_tx": "التحويلات الذكية",
        "tx_unit": "{n} تحويلة",
        "saved_tx": "وفّرنا {n} تحويلات",
        "save_pct": "نسبة التوفير",
        "final_plan": "✅ خطة التحويلات النهائية ({curr})",
        "all_settled": "🎉 جميع الحسابات متصفرة تماماً ولا يوجد أي ديون!",
        "col_from": "من (يدفع)",
        "col_to": "إلى (يستلم)",
        "col_amt": "المبلغ ({curr})",
        "wa_msg_title": "💸 *ملخص تسوية غرفة {room}*\n\n",
        "wa_msg_line": "• [{s}] يحوّل إلى [{r}]: {a} {curr}\n",
        "copy_wa": "📋 انسخ الملخص لإرساله على واتساب:",
    },
    "en": {
        "dir": "ltr",
        "align": "left",
        "opp_align": "right",
        "border_side": "border-left",
        "lang_btn": "🌐 عربي",
        "room_settings": "🏠 Room Settings",
        "room_code": "Room Code",
        "refresh_help": "Refresh room data",
        "refreshed": "Room data refreshed!",
        "last_update": "🕒 Last updated:",
        "enter_pin": "Enter Room PIN:",
        "unlock_btn": "Unlock Room 🔓",
        "wrong_pin": "Incorrect PIN!",
        "base_curr": "Base Settlement Currency:",
        "members_header": "👥 Group Members",
        "user_name": "Member Name",
        "add_user": "Add Member ➕",
        "user_exists": "Member already exists",
        "cant_del_user": "Cannot remove ({m}) because they have recorded bills!",
        "adv_opts": "⚙️ Advanced Options (PIN, Routes, Backup)",
        "pin_label": "Room PIN (Optional):",
        "req_app": "Count approved bills only",
        "pref_route": "**⭐ Prefer Transfer Route:**",
        "block_route": "**🚫 Block Transfer Route:**",
        "from": "From",
        "to": "To",
        "add_pref": "Add Preference ➕",
        "add_block": "Block Route 🚫",
        "dl_backup": "⬇️ Download Backup (.json)",
        "ul_backup": "⬆️ Restore Backup",
        "restore_now": "Restore File Now",
        "clear_room": "Clear All Room Data 🗑️",
        "subtitle": "Current Room: **{room}** | Base Currency: **{curr}**",
        "need_2": "👈 Open the sidebar and add at least 2 members to start",
        "edit_bill": "✏️ Edit Bill",
        "add_bill": "🧾 Add New Bill",
        "record_transfer": "🤝 Record Direct Transfer",
        "editing_warn": "Editing bill: **{title}**",
        "cancel_edit": "Cancel Edit ❌",
        "mode_manual": "✍️ Manual",
        "mode_voice": "🎙️ Voice",
        "mode_receipt": "📷 Scan Receipt",
        "cam_tab": "📷 Take Photo",
        "up_tab": "📁 Upload Image",
        "cam_label": "Capture receipt with camera:",
        "up_label": "Upload receipt image to auto-read amount:",
        "ocr_success": "Detected: **{title}** — Amount: **{amt}**",
        "ocr_fail": "No clear total found, please enter manually.",
        "rec_start": "🎙️ Start Recording",
        "rec_stop": "⏹️ Stop & Save",
        "rec_live": "🔴 Recording...",
        "rec_no_speech": "❌ No speech captured.",
        "rec_no_browser": "Use Chrome for voice input.",
        "voice_ok": "🎤 Recorded: **\"{q}\"** ➔ Fields populated!",
        "voice_heard": "🎤 Heard: **{q}**",
        "clear_voice": "Clear Voice Text ✖",
        "bill_desc": "Bill Description:",
        "total_amt": "Total Amount ({curr}):",
        "currency": "Currency:",
        "rate_to": "Exchange rate to {curr}:",
        "who_paid": "Who paid the bill?",
        "one_payer": "Single Payer",
        "multi_payer": "Multiple Payers (Split Payment)",
        "split_method": "Split Method:",
        "split_equal": "Equally among participants",
        "split_exact": "Exact amounts per person",
        "split_pct": "Percentages (%)",
        "split_shares": "Shares / Weights (1x, 2x...)",
        "payer_name": "Paid By:",
        "each_paid": "**Amount paid by each person ({curr}):**",
        "paid_by_m": "{m} paid:",
        "participants": "Participants in this bill:",
        "exact_each": "**Share for each person ({curr}):**",
        "share_of_m": "{m}'s share:",
        "pct_each": "**Percentage per person (Total 100%):**",
        "pct_of_m": "{m}'s %:",
        "shares_each": "**Shares per person (e.g., 1 for single, 2 for couple):**",
        "shares_of_m": "{m}'s shares:",
        "save_edits": "Save Changes ✅",
        "submit_bill": "Add Bill ➕",
        "err_title": "Please enter a bill description!",
        "err_part": "Please enter a valid amount and select at least one participant!",
        "err_sum_paid": "Sum of payments ({s}) does not equal total bill ({t})!",
        "err_sum_pct": "Sum of percentages ({s}%) must equal 100%!",
        "transfer_hint": "Use this if someone already transferred money directly to another member.",
        "sender": "Sender:",
        "receiver": "Receiver:",
        "transfer_amt": "Amount Transferred:",
        "transfer_curr": "Transfer Currency:",
        "submit_transfer": "Record Transfer ✅",
        "err_self_transfer": "Cannot transfer to the same person!",
        "log_header": "📋 Expense Log ({n})",
        "no_bills": "No bills recorded yet.",
        "paid_by_label": "Paid by:",
        "prev_transfers": "#### 🤝 Recorded Direct Transfers",
        "status_header": "📊 Group Balances ({curr})",
        "owed": "Is owed",
        "owes": "Owes",
        "settled": "Settled",
        "calc_btn": "🚀 Calculate Optimal Settlement",
        "trad_tx": "Traditional Transfers",
        "smart_tx": "Smart AI Transfers",
        "tx_unit": "{n} transfers",
        "saved_tx": "Saved {n} transfers",
        "save_pct": "Reduction",
        "final_plan": "✅ Optimal Settlement Plan ({curr})",
        "all_settled": "🎉 Everyone is completely settled up!",
        "col_from": "From (Payer)",
        "col_to": "To (Receiver)",
        "col_amt": "Amount ({curr})",
        "wa_msg_title": "💸 *Settlement Summary for Room {room}*\n\n",
        "wa_msg_line": "• [{s}] transfers to [{r}]: {a} {curr}\n",
        "copy_wa": "📋 Copy summary to send on WhatsApp:",
    },
}

if "lang" not in st.session_state:
    st.session_state.lang = "ar"

t = TEXTS[st.session_state.lang]

# --- Fintech Dark UI CSS + خط Cairo و Inter ---
st.markdown(
    f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&family=Inter:wght@400;600;700&display=swap');

    html, body, [class*="css"] {{
        font-family: 'Cairo', 'Inter', sans-serif !important;
    }}

    .stApp {{
        background-color: #0F172A;
        color: #F8FAFC;
    }}

    [data-testid="stSidebar"] {{
        background-color: #1E293B !important;
        border-inline-end: 1px solid rgba(255, 255, 255, 0.08);
    }}

    .block-container {{
        padding-top: 1.3rem;
        padding-bottom: 2.5rem;
        padding-left: 1.2rem;
        padding-right: 1.2rem;
        direction: {t['dir']};
    }}

    /* حواف دائرية 12px لجميع المدخلات والأزرار والكروت */
    div[data-baseweb="input"],
    div[data-baseweb="select"] > div,
    .stNumberInput input,
    .stTextInput input,
    .stTextArea textarea {{
        border-radius: 12px !important;
        background-color: #0F172A !important;
        border: 1px solid rgba(255, 255, 255, 0.1) !important;
        color: #F8FAFC !important;
    }}

    .stButton > button,
    div[data-testid="stFormSubmitButton"] > button {{
        border-radius: 12px !important;
        font-weight: 700 !important;
        transition: all 0.2s ease;
    }}

    div[data-testid="stFormSubmitButton"] > button[kind="primary"],
    .stButton > button[kind="primary"] {{
        background-color: #10B981 !important;
        color: #FFFFFF !important;
        border: none !important;
        box-shadow: 0 4px 14px rgba(16, 185, 129, 0.3);
    }}

    div[data-testid="stFormSubmitButton"] > button[kind="primary"]:hover,
    .stButton > button[kind="primary"]:hover {{
        background-color: #059669 !important;
        transform: translateY(-1px);
    }}

    /* كروت المصاريف Fintech Card */
    .expense-card {{
        background-color: #1E293B;
        border: 1px solid rgba(255, 255, 255, 0.08);
        {t['border_side']}: 4px solid #10B981;
        border-radius: 12px;
        padding: 14px 16px;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.22);
        margin-bottom: 8px;
    }}
    .exp-header {{
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 10px;
        margin-bottom: 8px;
    }}
    .exp-title {{
        font-size: 1.08rem;
        font-weight: 700;
        color: #F8FAFC;
    }}
    .exp-amount {{
        font-size: 1.15rem;
        font-weight: 800;
        color: #34D399;
        direction: ltr;
        white-space: nowrap;
    }}
    .exp-sub {{
        font-size: 0.85rem;
        color: #94A3B8;
        margin-bottom: 8px;
    }}
    .badge-wrap {{
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
    }}
    .member-badge {{
        background-color: rgba(16, 185, 129, 0.15);
        color: #34D399;
        border-radius: 999px;
        padding: 2px 10px;
        font-size: 0.78rem;
        font-weight: 600;
    }}

    @media (max-width: 768px) {{
        .stButton > button,
        div[data-testid="stFormSubmitButton"] > button {{
            width: 100%;
            min-height: 44px;
            font-size: 15px;
        }}
    }}
    </style>
    """,
    unsafe_allow_html=True,
)


# --- 1. جلب أسعار الصرف اللحظية بالنسبة لأي عملة أساسية ---
@st.cache_data(ttl=3600)
def get_live_rates(base_currency="EGP"):
    defaults = {
        "EGP": {"EGP": 1.0, "USD": 50.0, "EUR": 54.0, "SAR": 13.3},
        "USD": {"USD": 1.0, "EGP": 0.02, "EUR": 1.08, "SAR": 0.27},
        "EUR": {"EUR": 1.0, "EGP": 0.0185, "USD": 0.92, "SAR": 0.25},
        "SAR": {"SAR": 1.0, "EGP": 0.075, "USD": 3.75, "EUR": 4.05},
    }
    fallback = defaults.get(base_currency, defaults["EGP"])
    try:
        res = requests.get(f"https://open.er-api.com/v6/latest/{base_currency}", timeout=1)
        if res.status_code == 200:
            rates = res.json().get("rates", {})
            result = {}
            for curr in ["EGP", "USD", "EUR", "SAR"]:
                if curr == base_currency:
                    result[curr] = 1.0
                elif rates.get(curr):
                    result[curr] = round(1 / rates[curr], 4)
                else:
                    result[curr] = fallback[curr]
            return result
    except Exception:
        pass
    return fallback


# --- 2. محرك قراءة الفواتير الذكي (OCR + Cache) ---
@st.cache_resource
def load_ocr_engine():
    return RapidOCR()


@st.cache_data(show_spinner=False)
def extract_receipt_bytes(image_bytes):
    if not OCR_AVAILABLE or not image_bytes:
        return "", 0.0
    try:
        engine = load_ocr_engine()
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        img.thumbnail((1200, 1200))
        result, _ = engine(np.array(img))
        if not result:
            return "", 0.0

        lines = [item[1].strip() for item in result if item[1].strip()]
        detected_title = "فاتورة مصورة" if st.session_state.get("lang", "ar") == "ar" else "Scanned Receipt"
        for line in lines[:3]:
            if len(line) >= 3 and not line.replace(".", "").isdigit():
                detected_title = line[:35]
                break

        keywords = ["total", "amount due", "net", "grand", "اجمالي", "إجمالي", "المجموع", "الصافي", "المطلوب"]
        keyword_amounts = []
        all_valid_nums = []

        for line in lines:
            lower_line = line.lower()
            nums = re.findall(r"(?<!\d)\d{1,6}(?:[.,]\d{1,2})?(?!\d)", line)
            parsed = []
            for n in nums:
                val = float(n.replace(",", "."))
                if 1.0 <= val <= 200000.0:
                    parsed.append(val)
                    all_valid_nums.append(val)

            if parsed and any(k in lower_line for k in keywords):
                keyword_amounts.extend(parsed)

        if keyword_amounts:
            detected_total = max(keyword_amounts)
        elif all_valid_nums:
            detected_total = max(all_valid_nums)
        else:
            detected_total = 0.0

        return detected_title, detected_total
    except Exception:
        return "", 0.0


# --- 2.5 تحليل النص الصوتي ---
def parse_voice_text(text, members):
    split_match = re.split(r"(?:\s+لـ?\s*|\s+على\s+|\s+عشان\s+|\bل(?=[أ-ي])|\s+for\s+)", text, flags=re.IGNORECASE)
    payer_part = split_match[0]
    participants_part = " ".join(split_match[1:]) if len(split_match) > 1 else ""

    detected_payers = {}
    for m in members:
        pair_matches = re.findall(
            rf"{re.escape(m)}\s+(?:دفع|دفعت|دفعوا|بـ|ب|paid)?\s*(\d+(?:\.\d+)?)",
            payer_part,
            flags=re.IGNORECASE,
        )
        if pair_matches:
            detected_payers[m] = float(pair_matches[-1])

    all_nums = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", payer_part)]

    if not detected_payers:
        payer_segment = re.split(r"دفعوا|دفعت|دفع|paid", payer_part, maxsplit=1, flags=re.IGNORECASE)[0] if re.search(r"دفعوا|دفعت|دفع|paid", payer_part, flags=re.IGNORECASE) else payer_part
        found_names = [m for m in members if m.lower() in payer_segment.lower()]
        if not found_names:
            found_names = [m for m in members if m.lower() in payer_part.lower()]

        total_amount = all_nums[0] if all_nums else 0.0
        if len(found_names) > 1 and total_amount > 0:
            each_paid = round(total_amount / len(found_names), 2)
            for m in found_names:
                detected_payers[m] = each_paid
        elif len(found_names) == 1 and total_amount > 0:
            detected_payers[found_names[0]] = total_amount
    else:
        total_amount = sum(detected_payers.values())

    detected_participants = []
    if participants_part:
        for m in members:
            if m.lower() in participants_part.lower() and m not in detected_participants:
                detected_participants.append(m)

    clean_title = re.sub(r"\d+(?:\.\d+)?", "", text)
    for m in members:
        clean_title = re.sub(rf"(?:لـ?|و)?{re.escape(m)}", "", clean_title, flags=re.IGNORECASE)

    stop_words = ["دفع", "دفعت", "دفعوا", "جنيه", "بـ", "ب", "في", "من", "حساب", "فاتورة", "ريال", "دولار", "يورو", "على", "عشان", "لـ", "و", "paid", "for", "and"]
    words = [w for w in clean_title.split() if w.lower() not in stop_words]
    clean_title = " ".join(words) or ("مصروف صوتي" if st.session_state.get("lang", "ar") == "ar" else "Voice Expense")

    return clean_title, total_amount, detected_payers, detected_participants


# --- 2.8 تسريع حساب التسوية بالكاش ---
@st.cache_data(show_spinner=False)
def cached_settlement(balances_items, pref_tuple, block_tuple, expenses_json, require_approval):
    balances = dict(balances_items)
    expenses = json.loads(expenses_json)
    trad_tx = traditional_settle(expenses, require_approval=require_approval)
    smart_tx, explored, algo_used = a_star_settle(balances, list(pref_tuple), list(block_tuple))
    return trad_tx, smart_tx


# --- 3. إدارة الغرف والتخزين الآمن ---
def get_room_file(room_code):
    safe_code = re.sub(r"[^a-zA-Z0-9_-]", "", room_code.strip()) or "TRIP1"
    return f"room_{safe_code.upper()}.json"


def load_room_data(room_code):
    path = get_room_file(room_code)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                data.setdefault("members", [])
                data.setdefault("expenses", [])
                data.setdefault("partial_payments", [])
                data.setdefault("base_currency", "EGP")
                data.setdefault("pin", "")
                data.setdefault("require_approval", False)
                data.setdefault("preferred_pairs", [])
                data.setdefault("blocked_pairs", [])
                data.setdefault("updated_at", "")
                return data
        except Exception:
            pass
    return {
        "members": [],
        "expenses": [],
        "partial_payments": [],
        "base_currency": "EGP",
        "pin": "",
        "require_approval": False,
        "preferred_pairs": [],
        "blocked_pairs": [],
        "updated_at": "",
    }


def save_room_data(room_code):
    path = get_room_file(room_code)
    lock_path = path + ".lock"
    for _ in range(10):
        if not os.path.exists(lock_path):
            break
        time.sleep(0.05)
    try:
        with open(lock_path, "w") as lf:
            lf.write("1")
        st.session_state.updated_at = datetime.now().strftime("%I:%M:%S %p")
        data = {
            "members": st.session_state.members,
            "expenses": st.session_state.expenses,
            "partial_payments": st.session_state.partial_payments,
            "base_currency": st.session_state.base_currency,
            "pin": st.session_state.room_pin,
            "require_approval": st.session_state.require_approval,
            "preferred_pairs": st.session_state.preferred_pairs,
            "blocked_pairs": st.session_state.blocked_pairs,
            "updated_at": st.session_state.updated_at,
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    finally:
        if os.path.exists(lock_path):
            os.remove(lock_path)


def sync_session_from_room(code):
    loaded = load_room_data(code)
    st.session_state.members = loaded["members"]
    st.session_state.expenses = loaded["expenses"]
    st.session_state.partial_payments = loaded["partial_payments"]
    st.session_state.base_currency = loaded["base_currency"]
    st.session_state.room_pin = loaded["pin"]
    st.session_state.require_approval = loaded["require_approval"]
    st.session_state.preferred_pairs = loaded["preferred_pairs"]
    st.session_state.blocked_pairs = loaded["blocked_pairs"]
    st.session_state.updated_at = loaded["updated_at"]


def is_member_used(member_name):
    for exp in st.session_state.expenses:
        if exp.get("payer") == member_name:
            return True
        if member_name in exp.get("payers", {}):
            return True
        if member_name in exp.get("participants", []):
            return True
    for pay in st.session_state.partial_payments:
        if pay.get("from") == member_name or pay.get("to") == member_name:
            return True
    return False


# تهيئة الحالة
if "room_code" not in st.session_state:
    st.session_state.room_code = "TRIP1"
    st.session_state.unlocked_rooms = set()
    st.session_state.editing_exp_idx = None
    sync_session_from_room("TRIP1")

# --- الشريط الجانبي (يحتوي على زرار اللغة فقط) ---
with st.sidebar:
    if st.button(t["lang_btn"], key="side_lang_btn", use_container_width=True):
        st.session_state.lang = "en" if st.session_state.lang == "ar" else "ar"
        st.rerun()

    st.header(t["room_settings"])
    c_rc, c_ref = st.columns([3, 1])
    new_room = c_rc.text_input(t["room_code"], value=st.session_state.room_code)
    if c_ref.button("🔄", help=t["refresh_help"]):
        sync_session_from_room(st.session_state.room_code)
        st.toast(t["refreshed"])
        st.rerun()

    if new_room.strip().upper() != st.session_state.room_code:
        st.session_state.room_code = new_room.strip().upper() or "TRIP1"
        st.session_state.editing_exp_idx = None
        sync_session_from_room(st.session_state.room_code)
        st.rerun()

    if st.session_state.updated_at:
        st.caption(f"{t['last_update']} {st.session_state.updated_at}")

    if st.session_state.room_pin and st.session_state.room_code not in st.session_state.unlocked_rooms:
        st.warning("🔒 PIN")
        entered_pin = st.text_input(t["enter_pin"], type="password")
        if st.button(t["unlock_btn"], use_container_width=True):
            if entered_pin == st.session_state.room_pin:
                st.session_state.unlocked_rooms.add(st.session_state.room_code)
                st.rerun()
            else:
                st.error(t["wrong_pin"])
        st.stop()

    curr_options = ["EGP", "USD", "EUR", "SAR"]
    new_base = st.selectbox(
        t["base_curr"],
        curr_options,
        index=curr_options.index(st.session_state.base_currency) if st.session_state.base_currency in curr_options else 0,
    )
    if new_base != st.session_state.base_currency:
        st.session_state.base_currency = new_base
        save_room_data(st.session_state.room_code)
        st.rerun()

    st.divider()
    st.header(t["members_header"])
    with st.form("add_member_form", clear_on_submit=True):
        new_name = st.text_input(t["user_name"])
        if st.form_submit_button(t["add_user"], use_container_width=True):
            clean = new_name.strip()
            if clean and clean not in st.session_state.members:
                st.session_state.members.append(clean)
                save_room_data(st.session_state.room_code)
                st.rerun()
            elif clean in st.session_state.members:
                st.warning(t["user_exists"])

    if st.session_state.members:
        for idx, m in enumerate(st.session_state.members):
            c_name, c_rm = st.columns([4, 1])
            c_name.write(f"• **{m}**")
            if c_rm.button("✖", key=f"rm_m_{idx}"):
                if is_member_used(m):
                    st.error(t["cant_del_user"].format(m=m))
                else:
                    st.session_state.members.pop(idx)
                    save_room_data(st.session_state.room_code)
                    st.rerun()

    st.divider()
    with st.expander(t["adv_opts"]):
        pin_input = st.text_input(t["pin_label"], value=st.session_state.room_pin, type="password")
        req_app = st.checkbox(t["req_app"], value=st.session_state.require_approval)
        if pin_input != st.session_state.room_pin or req_app != st.session_state.require_approval:
            st.session_state.room_pin = pin_input
            st.session_state.require_approval = req_app
            if pin_input:
                st.session_state.unlocked_rooms.add(st.session_state.room_code)
            save_room_data(st.session_state.room_code)

        if len(st.session_state.members) >= 2:
            st.markdown(t["pref_route"])
            c_pf, c_pt = st.columns(2)
            pf = c_pf.selectbox(t["from"], st.session_state.members, key="pf_sel")
            pt = c_pt.selectbox(t["to"], st.session_state.members, key="pt_sel")
            if st.button(t["add_pref"], use_container_width=True) and pf != pt:
                pair = [pf, pt]
                if pair not in st.session_state.preferred_pairs:
                    st.session_state.preferred_pairs.append(pair)
                    save_room_data(st.session_state.room_code)
                    st.rerun()
            for p in st.session_state.preferred_pairs:
                st.caption(f"⭐ {p[0]} ➔ {p[1]}")

            st.markdown(t["block_route"])
            c_bf, c_bt = st.columns(2)
            bf = c_bf.selectbox(t["from"], st.session_state.members, key="bf_sel")
            bt = c_bt.selectbox(t["to"], st.session_state.members, key="bt_sel")
            if st.button(t["add_block"], use_container_width=True) and bf != bt:
                pair = [bf, bt]
                if pair not in st.session_state.blocked_pairs:
                    st.session_state.blocked_pairs.append(pair)
                    save_room_data(st.session_state.room_code)
                    st.rerun()
            for p in st.session_state.blocked_pairs:
                st.caption(f"🚫 {p[0]} ✕ {p[1]}")

        st.markdown("---")
        export_json = json.dumps(load_room_data(st.session_state.room_code), ensure_ascii=False, indent=2)
        st.download_button(
            t["dl_backup"],
            data=export_json,
            file_name=f"{st.session_state.room_code}_backup.json",
            mime="application/json",
            use_container_width=True,
        )
        uploaded_backup = st.file_uploader(t["ul_backup"], type=["json"])
        if uploaded_backup is not None and st.button(t["restore_now"], use_container_width=True):
            restored = json.load(uploaded_backup)
            st.session_state.members = restored.get("members", [])
            st.session_state.expenses = restored.get("expenses", [])
            st.session_state.partial_payments = restored.get("partial_payments", [])
            st.session_state.base_currency = restored.get("base_currency", "EGP")
            save_room_data(st.session_state.room_code)
            st.rerun()

        if st.button(t["clear_room"], use_container_width=True):
            st.session_state.members = []
            st.session_state.expenses = []
            st.session_state.partial_payments = []
            st.session_state.preferred_pairs = []
            st.session_state.blocked_pairs = []
            save_room_data(st.session_state.room_code)
            st.rerun()

# --- رأس الصفحة ---
base_curr = st.session_state.base_currency
live_rates = get_live_rates(base_curr)

st.title("💸 SettleUp AI")
st.caption(t["subtitle"].format(room=st.session_state.room_code, curr=base_curr))

if len(st.session_state.members) < 2:
    st.info(t["need_2"])
    st.stop()

# --- الشاشة الرئيسية ---
col1, col2 = st.columns([1.15, 1.15])

with col1:
    is_editing = st.session_state.editing_exp_idx is not None
    edit_data = dict(st.session_state.expenses[st.session_state.editing_exp_idx]) if is_editing else {}

    tab_label = t["edit_bill"] if is_editing else t["add_bill"]
    tab1, tab2 = st.tabs([tab_label, t["record_transfer"]])

    with tab1:
        if is_editing:
            st.warning(t["editing_warn"].format(title=edit_data.get("title")))
            if st.button(t["cancel_edit"]):
                st.session_state.editing_exp_idx = None
                st.rerun()

        ocr_title, ocr_amount = edit_data.get("title", ""), float(edit_data.get("amount", 100.0))

        # تبويبات مدمجة (يدوي / صوتي / صورة فاتورة) والكاميرا لا تفتح إلا عند اختيارها
        if not is_editing:
            m_manual, m_voice, m_receipt = st.tabs([t["mode_manual"], t["mode_voice"], t["mode_receipt"]])
            with m_manual:
                pass
            with m_voice:
                speech_lang = "ar-EG" if st.session_state.lang == "ar" else "en-US"
                components.html(
                    f"""
                    <div style="display:flex; gap:10px; align-items:center; flex-wrap:wrap; font-family:'Cairo',sans-serif;">
                        <button id="start-btn" onclick="startDictation()" style="
                            background-color:#334155; color:#F8FAFC; border:1px solid rgba(255,255,255,0.1); padding:10px 16px;
                            border-radius:12px; cursor:pointer; font-size:14px; font-weight:bold; flex:1; min-width:130px;">
                            {t['rec_start']}
                        </button>
                        <button id="stop-btn" onclick="stopAndSave()" disabled style="
                            background-color:#10B981; color:#FFFFFF; border:none; padding:10px 16px;
                            border-radius:12px; cursor:pointer; font-size:14px; font-weight:bold; opacity:0.45; flex:1; min-width:130px;">
                            {t['rec_stop']}
                        </button>
                    </div>
                    <div id="status" style="margin-top:4px; color:#94A3B8; font-size:12px; font-family:'Cairo',sans-serif;"></div>
                    <div id="live-preview" style="margin-top:4px; color:#34D399; font-size:13px; font-family:'Cairo',sans-serif;"></div>
                    <script>
                    let recognition = null;
                    let finalTranscript = '';

                    function startDictation() {{
                        const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
                        if (!SpeechRecognition) {{
                            document.getElementById('status').innerText = "{t['rec_no_browser']}";
                            return;
                        }}
                        finalTranscript = '';
                        recognition = new SpeechRecognition();
                        recognition.lang = '{speech_lang}';
                        recognition.continuous = true;
                        recognition.interimResults = true;

                        const sBtn = document.getElementById('start-btn');
                        const stBtn = document.getElementById('stop-btn');
                        sBtn.disabled = true;
                        sBtn.style.backgroundColor = '#EF4444';
                        stBtn.disabled = false;
                        stBtn.style.opacity = '1';
                        document.getElementById('status').innerText = "{t['rec_live']}";

                        recognition.onresult = function(event) {{
                            let interim = '';
                            finalTranscript = '';
                            for (let i = 0; i < event.results.length; i++) {{
                                if (event.results[i].isFinal) {{
                                    finalTranscript += event.results[i][0].transcript + ' ';
                                }} else {{
                                    interim += event.results[i][0].transcript;
                                }}
                            }}
                            document.getElementById('live-preview').innerText = finalTranscript + interim;
                        }};

                        recognition.onerror = function(event) {{
                            document.getElementById('status').innerText = "⚠️ " + event.error;
                        }};

                        recognition.start();
                    }}

                    function stopAndSave() {{
                        if (recognition) {{
                            recognition.stop();
                        }}
                        const textToSave = document.getElementById('live-preview').innerText.trim();
                        if (textToSave) {{
                            const url = new URL(window.parent.location.href);
                            url.searchParams.set('voice_text', textToSave);
                            window.parent.history.replaceState({{}}, '', url);
                            window.parent.location.reload();
                        }} else {{
                            document.getElementById('status').innerText = "{t['rec_no_speech']}";
                        }}
                    }}
                    </script>
                    """,
                    height=75,
                )
            with m_receipt:
                up_tab, cam_tab = st.tabs([t["up_tab"], t["cam_tab"]])
                active_receipt = None
                with up_tab:
                    uploaded_photo = st.file_uploader(t["up_label"], type=["png", "jpg", "jpeg"])
                    if uploaded_photo is not None:
                        active_receipt = uploaded_photo
                with cam_tab:
                    cam_photo = st.camera_input(t["cam_label"])
                    if cam_photo is not None:
                        active_receipt = cam_photo

                if active_receipt is not None:
                    ext_title, ext_amt = extract_receipt_bytes(active_receipt.getvalue())
                    if ext_amt > 0:
                        ocr_title = ext_title
                        ocr_amount = ext_amt
                        st.success(t["ocr_success"].format(title=ext_title, amt=ext_amt))
                    else:
                        st.info(t["ocr_fail"])

            voice_query = st.query_params.get("voice_text", "")
            if voice_query:
                v_title, v_amt, v_payers, v_parts = parse_voice_text(voice_query, st.session_state.members)
                if v_amt > 0:
                    ocr_title = v_title
                    ocr_amount = v_amt
                    if len(v_payers) > 1:
                        edit_data["payers"] = v_payers
                        edit_data["payer"] = max(v_payers.items(), key=lambda x: x[1])[0]
                    elif len(v_payers) == 1:
                        only_p = next(iter(v_payers))
                        edit_data["payer"] = only_p
                        edit_data["payers"] = {only_p: v_amt}
                    if v_parts:
                        edit_data["participants"] = v_parts
                    st.success(t["voice_ok"].format(q=voice_query))
                else:
                    st.info(t["voice_heard"].format(q=voice_query))
                if st.button(t["clear_voice"]):
                    st.query_params.clear()
                    st.rerun()

        # العملة وسعر التحويل في سطر واحد مضغوط
        c_curr, c_rate = st.columns([1, 2])
        default_curr_idx = curr_options.index(edit_data.get("currency", base_curr)) if edit_data.get("currency", base_curr) in curr_options else 0
        currency = c_curr.selectbox(t["currency"], curr_options, index=default_curr_idx)
        default_rate = float(edit_data.get("rate", live_rates.get(currency, 1.0)))
        rate = c_rate.number_input(
            t["rate_to"].format(curr=base_curr),
            min_value=0.0001,
            value=default_rate if currency != base_curr else 1.0,
            step=0.1,
            disabled=(currency == base_curr),
        )

        payer_mode = st.radio(
            t["who_paid"],
            [t["one_payer"], t["multi_payer"]],
            horizontal=True,
            index=1 if len(edit_data.get("payers", {})) > 1 else 0,
        )

        split_labels = {
            "equal": t["split_equal"],
            "exact": t["split_exact"],
            "percentage": t["split_pct"],
            "shares": t["split_shares"],
        }
        split_keys = list(split_labels.keys())
        default_split_idx = split_keys.index(edit_data.get("split_type", "equal")) if edit_data.get("split_type", "equal") in split_keys else 0
        selected_split_label = st.radio(
            t["split_method"],
            list(split_labels.values()),
            horizontal=True,
            index=default_split_idx,
        )
        split_mode = split_keys[list(split_labels.values()).index(selected_split_label)]

        with st.form("add_exp_form", clear_on_submit=not is_editing):
            # أهم خانتين (وصف الفاتورة والمبلغ الإجمالي) في أول الفورم من فوق
            c_top1, c_top2 = st.columns([1.4, 1])
            title = c_top1.text_input(t["bill_desc"], value=ocr_title)

            payers_dict = {}
            if payer_mode == t["one_payer"]:
                total_paid_input = c_top2.number_input(
                    t["total_amt"].format(curr=currency),
                    min_value=0.1,
                    value=ocr_amount,
                    step=10.0,
                    disabled=(split_mode == "exact"),
                )
                default_payer = edit_data.get("payer", st.session_state.members[0])
                p_idx = st.session_state.members.index(default_payer) if default_payer in st.session_state.members else 0
                single_payer = st.selectbox(t["payer_name"], st.session_state.members, index=p_idx)
            else:
                c_top2.info(f"{currency}")
                st.write(t["each_paid"].format(curr=currency))
                old_payers = edit_data.get("payers", {})
                cols_p = st.columns(2)
                for idx, m in enumerate(st.session_state.members):
                    val = cols_p[idx % 2].number_input(
                        t["paid_by_m"].format(m=m),
                        min_value=0.0,
                        value=float(old_payers.get(m, 0.0)),
                        step=10.0,
                        key=f"pay_{m}",
                    )
                    if val > 0:
                        payers_dict[m] = val
                total_paid_input = sum(payers_dict.values())

            st.markdown("---")
            exact_splits, pct_splits, unit_shares = {}, {}, {}
            participants = []

            if split_mode == "equal":
                default_parts = [p for p in edit_data.get("participants", st.session_state.members) if p in st.session_state.members]
                participants = st.multiselect(t["participants"], st.session_state.members, default=default_parts)
                final_amount = total_paid_input

            elif split_mode == "exact":
                st.write(t["exact_each"].format(curr=currency))
                old_ex = edit_data.get("exact_splits", {})
                cols_s = st.columns(2)
                for idx, m in enumerate(st.session_state.members):
                    val = cols_s[idx % 2].number_input(
                        t["share_of_m"].format(m=m),
                        min_value=0.0,
                        value=float(old_ex.get(m, 0.0)),
                        step=10.0,
                        key=f"ex_{m}",
                    )
                    if val > 0:
                        exact_splits[m] = val
                participants = list(exact_splits.keys())
                final_amount = sum(exact_splits.values())

            elif split_mode == "percentage":
                st.write(t["pct_each"])
                old_pct = edit_data.get("pct_splits", {})
                cols_pct = st.columns(2)
                for idx, m in enumerate(st.session_state.members):
                    val = cols_pct[idx % 2].number_input(
                        t["pct_of_m"].format(m=m),
                        min_value=0.0,
                        max_value=100.0,
                        value=float(old_pct.get(m, 0.0)),
                        step=5.0,
                        key=f"pct_{m}",
                    )
                    if val > 0:
                        pct_splits[m] = val
                participants = list(pct_splits.keys())
                final_amount = total_paid_input

            elif split_mode == "shares":
                st.write(t["shares_each"])
                old_sh = edit_data.get("unit_shares", {})
                cols_sh = st.columns(2)
                for idx, m in enumerate(st.session_state.members):
                    val = cols_sh[idx % 2].number_input(
                        t["shares_of_m"].format(m=m),
                        min_value=0.0,
                        value=float(old_sh.get(m, 1.0)),
                        step=0.5,
                        key=f"sh_{m}",
                    )
                    if val > 0:
                        unit_shares[m] = val
                participants = list(unit_shares.keys())
                final_amount = total_paid_input

            btn_text = t["save_edits"] if is_editing else t["submit_bill"]
            if st.form_submit_button(btn_text, use_container_width=True, type="primary"):
                if payer_mode == t["one_payer"]:
                    payers_dict = {single_payer: final_amount}
                    main_payer = single_payer
                else:
                    main_payer = max(payers_dict.items(), key=lambda x: x[1])[0] if payers_dict else ""

                if not title.strip():
                    st.error(t["err_title"])
                elif not participants or final_amount <= 0:
                    st.error(t["err_part"])
                elif payer_mode != t["one_payer"] and abs(sum(payers_dict.values()) - final_amount) > 0.05:
                    st.error(t["err_sum_paid"].format(s=sum(payers_dict.values()), t=final_amount))
                elif split_mode == "percentage" and abs(sum(pct_splits.values()) - 100.0) > 0.1:
                    st.error(t["err_sum_pct"].format(s=sum(pct_splits.values())))
                else:
                    new_record = {
                        "title": title.strip(),
                        "payer": main_payer,
                        "payers": payers_dict,
                        "amount": round(final_amount, 2),
                        "currency": currency,
                        "rate": rate,
                        "split_type": split_mode,
                        "participants": participants,
                        "exact_splits": exact_splits,
                        "pct_splits": pct_splits,
                        "unit_shares": unit_shares,
                        "approved_by": edit_data.get("approved_by", list(payers_dict.keys())),
                    }
                    if is_editing:
                        st.session_state.expenses[st.session_state.editing_exp_idx] = new_record
                        st.session_state.editing_exp_idx = None
                    else:
                        st.session_state.expenses.append(new_record)

                    if "voice_text" in st.query_params:
                        st.query_params.clear()
                    save_room_data(st.session_state.room_code)
                    st.rerun()

    with tab2:
        st.caption(t["transfer_hint"])
        with st.form("partial_pay_form", clear_on_submit=True):
            p_sender = st.selectbox(t["sender"], st.session_state.members)
            p_receiver = st.selectbox(t["receiver"], st.session_state.members)
            c_pa, c_pc = st.columns(2)
            p_amount = c_pa.number_input(t["transfer_amt"], min_value=0.1, value=50.0, step=10.0)
            p_curr = c_pc.selectbox(t["transfer_curr"], curr_options, index=curr_options.index(base_curr))

            if st.form_submit_button(t["submit_transfer"], use_container_width=True, type="primary"):
                if p_sender != p_receiver:
                    st.session_state.partial_payments.append({
                        "from": p_sender,
                        "to": p_receiver,
                        "amount": p_amount,
                        "currency": p_curr,
                        "rate": live_rates.get(p_curr, 1.0),
                    })
                    save_room_data(st.session_state.room_code)
                    st.rerun()
                else:
                    st.error(t["err_self_transfer"])

# --- العمود الثاني: سجل المصاريف بكروت Fintech ---
with col2:
    st.subheader(t["log_header"].format(n=len(st.session_state.expenses)))
    if not st.session_state.expenses and not st.session_state.partial_payments:
        st.info(t["no_bills"])
    else:
        for i, exp in enumerate(st.session_state.expenses):
            curr = exp.get("currency", base_curr)
            rt = exp.get("rate", 1.0)
            base_eq = round(exp["amount"] * rt, 2)
            curr_note = f" (= {base_eq} {base_curr})" if curr != base_curr else ""

            payers_map = exp.get("payers") or {exp["payer"]: exp["amount"]}
            payers_str = " + ".join([f"{k} ({v})" for k, v in payers_map.items()])
            badges_html = "".join([f'<span class="member-badge">{p}</span>' for p in exp["participants"]])

            c_card, c_btns = st.columns([4.4, 0.8])
            with c_card:
                st.markdown(
                    f"""
                    <div class="expense-card">
                        <div class="exp-header">
                            <span class="exp-title">🧾 {exp['title']}</span>
                            <span class="exp-amount">{curr} {exp['amount']:,.1f}</span>
                        </div>
                        <div class="exp-sub">{t['paid_by_label']} {payers_str}{curr_note}</div>
                        <div class="badge-wrap">{badges_html}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            with c_btns:
                if st.button("✏️", key=f"edit_{i}"):
                    st.session_state.editing_exp_idx = i
                    st.rerun()
                if st.button("🗑️", key=f"del_{i}"):
                    st.session_state.expenses.pop(i)
                    if st.session_state.editing_exp_idx == i:
                        st.session_state.editing_exp_idx = None
                    save_room_data(st.session_state.room_code)
                    st.rerun()

        if st.session_state.partial_payments:
            st.markdown(t["prev_transfers"])
            for j, pay in enumerate(st.session_state.partial_payments):
                c_ptxt, c_pbtn = st.columns([5, 1])
                p_c = pay.get("currency", base_curr)
                c_ptxt.write(f"💸 **{pay['from']}** ➔ **{pay['to']}** : **{pay['amount']} {p_c}**")
                if c_pbtn.button("🗑️", key=f"del_p_{j}"):
                    st.session_state.partial_payments.pop(j)
                    save_room_data(st.session_state.room_code)
                    st.rerun()

st.divider()

# --- 3. قسم الحساب والتسوية النهائية ---
if st.session_state.expenses:
    balances = calculate_balances(
        st.session_state.members,
        st.session_state.expenses,
        st.session_state.partial_payments,
        require_approval=st.session_state.require_approval,
    )

    st.subheader(t["status_header"].format(curr=base_curr))
    cols_bal = st.columns(min(len(st.session_state.members), 4))
    for idx, (person, bal) in enumerate(balances.items()):
        with cols_bal[idx % len(cols_bal)]:
            if bal > 0.01:
                st.metric(person, f"+{bal} {base_curr}", delta=t["owed"], delta_color="normal")
            elif bal < -0.01:
                st.metric(person, f"{bal} {base_curr}", delta=t["owes"], delta_color="inverse")
            else:
                st.metric(person, f"0.00 {base_curr}", delta=t["settled"], delta_color="off")

    st.markdown("---")
    if st.button(t["calc_btn"], type="primary", use_container_width=True):
        pref_tuple = tuple(tuple(p) for p in st.session_state.preferred_pairs)
        block_tuple = tuple(tuple(p) for p in st.session_state.blocked_pairs)
        expenses_json = json.dumps(st.session_state.expenses, sort_keys=True)

        trad_tx, smart_tx = cached_settlement(
            tuple(sorted(balances.items())),
            pref_tuple,
            block_tuple,
            expenses_json,
            st.session_state.require_approval,
        )
        saved = max(0, len(trad_tx) - len(smart_tx))
        pct = round((saved / len(trad_tx)) * 100, 1) if trad_tx else 0

        m1, m2, m3 = st.columns(3)
        m1.metric(t["trad_tx"], t["tx_unit"].format(n=len(trad_tx)))
        m2.metric(t["smart_tx"], t["tx_unit"].format(n=len(smart_tx)), delta=t["saved_tx"].format(n=saved))
        m3.metric(t["save_pct"], f"{pct}%")

        st.subheader(t["final_plan"].format(curr=base_curr))
        if not smart_tx:
            st.success(t["all_settled"])
        else:
            df_tx = pd.DataFrame(smart_tx, columns=[t["col_from"], t["col_to"], t["col_amt"].format(curr=base_curr)])
            st.dataframe(df_tx, use_container_width=True, hide_index=True)

            msg = t["wa_msg_title"].format(room=st.session_state.room_code)
            for s, r, a in smart_tx:
                msg += t["wa_msg_line"].format(s=s, r=r, a=a, curr=base_curr)
            st.text_area(t["copy_wa"], value=msg, height=140)
