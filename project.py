import pandas as pd
import plotly.graph_objects as go
from solver import a_star_settle, calculate_balances, traditional_settle
import streamlit as st

st.set_page_config(page_title="SettleUp AI", page_icon="💸", layout="wide")

st.title("💸 SettleUp AI ")
st.write(
    "تطبيق ذكي بيستخدم خوارزمية **A* Search** لتصفية حسابات"
    " أقل عدد تحويلات ممكن."
)

# تهيئة قوائم فاضية تماماً
if "members" not in st.session_state:
    st.session_state.members = []

if "expenses" not in st.session_state:
    st.session_state.expenses = []

# الشريط الجانبي لإضافة أو مسح الأشخاص
with st.sidebar:
    st.header("👥Persons & Members")
    with st.form("add_member_form", clear_on_submit=True):
        new_name = st.text_input("person name:")
        if st.form_submit_button("add person ➕", use_container_width=True):
            if (
                new_name.strip()
                and new_name.strip() not in st.session_state.members
            ):
                st.session_state.members.append(new_name.strip())
                st.rerun()

    if st.session_state.members:
        st.write("**Members:**")
        for idx, m in enumerate(st.session_state.members):
            c_name, c_rm = st.columns([4, 1])
            c_name.write(f"• {m}")
            if c_rm.button("✖", key=f"rm_m_{idx}"):
                st.session_state.members.pop(idx)
                st.rerun()
    else:
        st.info("Add Members to the list.")

    st.divider()

    if st.button("Clear All 🗑️", use_container_width=True):
        st.session_state.members = []
        st.session_state.expenses = []
        st.rerun()

# التحقق من وجود شخصين على الأقل قبل عرض فورم الفواتير
if len(st.session_state.members) < 2:
    st.warning(
        "👈 Start by adding at least two members from the sidebar to record expenses."
    )
    st.stop()

# تقسيم الشاشة لإضافة الفواتير وعرضها
col1, col2 = st.columns([1, 1.3])

with col1:
    st.subheader("🧾 Adding a New Expense")
    with st.form("add_exp_form", clear_on_submit=True):
        title = st.text_input("Item ")
        payer = st.selectbox("Who paid?", st.session_state.members)
        amount = st.number_input(
            "Amount (EGP)", min_value=1.0, value=100.0, step=10.0
        )
        participants = st.multiselect(
            "Who shared the expense?",
            st.session_state.members,
            default=st.session_state.members,
        )

        if st.form_submit_button(
            "➕", use_container_width=True, type="primary"
        ):
            if title.strip() and participants:
                st.session_state.expenses.append({
                    "title": title.strip(),
                    "payer": payer,
                    "amount": amount,
                    "participants": participants,
                })
                st.rerun()
            else:
                st.error("اكتب اسم البند واختار شخص واحد على الأقل!")

with col2:
    st.subheader("📋 الفواتير المسجلة")
    if not st.session_state.expenses:
        st.info("لا توجد فواتير مسجلة حالياً. أضف أول فاتورة من اليمين.")
    else:
        for i, exp in enumerate(st.session_state.expenses):
            c_txt, c_btn = st.columns([5, 1])
            c_txt.write(
                f"**{exp['title']}** — دفع **{exp['payer']}** مبلغ"
                f" **{exp['amount']} ج** (على {len(exp['participants'])} أفراد)"
            )
            if c_btn.button("❌", key=f"del_{i}"):
                st.session_state.expenses.pop(i)
                st.rerun()

st.divider()

# زر تشغيل الخوارزمية وعرض النتائج
if st.session_state.expenses:
    if st.button(
        "🧠 calculate ",
        type="primary",
        use_container_width=True,
    ):
        balances = calculate_balances(
            st.session_state.members, st.session_state.expenses
        )
        trad_tx = traditional_settle(st.session_state.expenses)
        smart_tx, explored = a_star_settle(balances)

        saved = len(trad_tx) - len(smart_tx)
        pct = round((saved / len(trad_tx)) * 100, 1) if trad_tx else 0

        # أرقام المقارنة
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("التحويلات بالطريقة العادية", f"{len(trad_tx)} تحويلة")
        m2.metric(
            "التحويلات بخوارزمية A*",
            f"{len(smart_tx)} تحويلة",
            delta=f"-{saved} تحويلات",
        )
        m3.metric("نسبة التوفير في التحويلات", f"{pct}%")
        m4.metric("الحالات المفحوصة ", f"{explored} حالة")

        # جدول التحويلات ورسالة الواتساب
        st.subheader("✅ خطة التحويلات النهائية")
        if not smart_tx:
            st.success("الحسابات متصفرة تماماً!")
        else:
            df_tx = pd.DataFrame(
                smart_tx, columns=["من (المدين)", "إلى (الدائن)", "المبلغ (جنيه)"]
            )
            st.table(df_tx)

            msg = "💸 *خطة التحويلات النهائية*\n\n"
            for s, r, a in smart_tx:
                msg += f"• ({s}) Transfer to ({r}): `{a} EGP`\n"
            st.code(msg, language="markdown")

        