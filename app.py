import streamlit as st
import pandas as pd
import bcrypt
import os

# -------------------------
# User Auth Setup
# -------------------------
USER_CSV = "users.csv"

def load_users():
    if os.path.exists(USER_CSV):
        return pd.read_csv(USER_CSV)
    else:
        return pd.DataFrame(columns=["name", "email", "password_hash"])

def save_user(name, email, password_hash):
    users = load_users()
    new_row = pd.DataFrame([[name, email, password_hash]], columns=users.columns)
    users = pd.concat([users, new_row], ignore_index=True)
    users.to_csv(USER_CSV, index=False)

def register_user(name, email, password):
    users = load_users()
    if email in users["email"].values:
        return False, "Email already exists!"
    password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    save_user(name, email, password_hash)
    return True, "Registration successful!"

def verify_login(email, password):
    users = load_users()
    user_row = users[users["email"] == email]
    if user_row.empty:
        return False
    stored_hash = user_row.iloc[0]["password_hash"]
    return bcrypt.checkpw(password.encode(), stored_hash.encode())

# -------------------------
# Login & Registration Pages
# -------------------------
def show_login_page():
    st.header("🔐 Login")
    email = st.text_input("Email")
    password = st.text_input("Password", type="password")
    if st.button("Login"):
        if verify_login(email, password):
            st.session_state.authenticated = True
            st.session_state.user_email = email
            st.success("Login successful!")
            st.rerun()  
        else:
            st.error("Invalid email or password.")

    st.info("Don't have an account?")
    if st.button("Go to Registration"):
        st.session_state.page = "register"

def show_registration_page():
    st.header("📝 Register")
    name = st.text_input("Name")
    email = st.text_input("Email")
    password = st.text_input("Password", type="password")
    confirm_password = st.text_input("Confirm Password", type="password")

    if st.button("Register"):
        if password != confirm_password:
            st.error("Passwords do not match!")
        elif not email or not name:
            st.error("Name and Email are required.")
        else:
            success, msg = register_user(name, email, password)
            if success:
                st.success(msg)
                st.session_state.page = "login"
            else:
                st.error(msg)

    if st.button("Back to Login"):
        st.session_state.page = "login"

# ------------------------------------------------------
# BELOW is your original Steps Lookup app (mostly unchanged)
# ------------------------------------------------------

import io
import difflib
from typing import List, Tuple
import streamlit as st

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
    from reportlab.lib import colors
    from reportlab.lib.units import cm
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_LEFT
    REPORTLAB_OK = True
except Exception:
    REPORTLAB_OK = False

st.set_page_config(page_title="Steps Lookup • Title → Steps", page_icon="🧭",
                   layout="wide", initial_sidebar_state="expanded")

CUSTOM_CSS = """
<style>
.block-container {padding-top: 2rem;}
.card { border: 1px solid rgba(0,0,0,0.08); border-radius: 16px; padding: 1.25rem; background: #ffffff; box-shadow: 0 1px 2px rgba(0,0,0,0.04); }
.card-title {font-weight: 700; font-size: 1.05rem; margin-bottom: 0.75rem;}
.step-box {white-space: pre-wrap; border: 1px dashed rgba(0,0,0,0.15); padding: 0.85rem; border-radius: 12px; background: rgba(127,127,127,0.04); }
.small-dim {opacity: 0.7; font-size: 0.9rem;}
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

REQ_TITLE = "Title"
REQ_STEPS = "Steps to Follow"

def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    rename_map = {}
    for c in df.columns:
        c_lower = c.strip().lower()
        if "title" in c_lower:
            rename_map[c] = REQ_TITLE
        elif "step" in c_lower:
            rename_map[c] = REQ_STEPS
    df = df.rename(columns=rename_map)
    if REQ_TITLE not in df.columns or REQ_STEPS not in df.columns:
        raise ValueError("CSV must contain a 'Title' and a 'Steps to Follow' column.")
    return df[[REQ_TITLE, REQ_STEPS]].copy()

def best_matches(df, query, limit=10) -> List[Tuple[str, float]]:
    titles = df[REQ_TITLE].astype(str).tolist()
    close = difflib.get_close_matches(query, titles, n=limit, cutoff=0.4)
    sub_hits = [t for t in titles if query.lower() in t.lower()]
    candidates = list(dict.fromkeys([*sub_hits, *close]))
    scored = []
    for t in candidates:
        ratio = difflib.SequenceMatcher(None, query.lower(), t.lower()).ratio()
        score = round(ratio * 100, 2)
        if query.lower() in t.lower():
            score = min(100.0, score + 10)
        scored.append((t, score))
    scored.sort(key=lambda x: (-x[1], x[0]))
    return scored[:limit]

def render_steps(title, steps):
    st.markdown(f"<div class='card'><div class='card-title'>🧩 {title}</div><div class='step-box'>{steps}</div></div>",
                unsafe_allow_html=True)

def build_pdf(results: List[Tuple[str, str]]) -> bytes:
    if not REPORTLAB_OK:
        raise RuntimeError("reportlab not installed")
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=2*cm, rightMargin=2*cm,
                            topMargin=2*cm, bottomMargin=2*cm)
    styles = getSampleStyleSheet()
    style_title = ParagraphStyle(name='Title', parent=styles['Heading2'], alignment=TA_LEFT,
                                 textColor=colors.black, spaceAfter=8)
    style_steps = ParagraphStyle(name='Steps', parent=styles['BodyText'], leading=15)
    story = [Paragraph("Steps Lookup Results", styles['Title']), Spacer(1, 12)]
    for idx, (t, s) in enumerate(results, start=1):
        story.append(Paragraph(f"{idx}. {t}", style_title))
        s_html = s.replace("\n", "<br/>")
        story.append(Paragraph(s_html, style_steps))
        story.append(Spacer(1, 12))
    doc.build(story)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes

# -------------------------
# Main App With Auth Logic
# -------------------------
def main():
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False
    if "page" not in st.session_state:
        st.session_state.page = "login"

    if not st.session_state.authenticated:
        if st.session_state.page == "login":
            show_login_page()
        elif st.session_state.page == "register":
            show_registration_page()
        return  # stop here until logged in

    # If authenticated, show the Steps Lookup App
    st.sidebar.title(f"👋 Welcome, {st.session_state.user_email.split('@')[0]}!")
    if st.sidebar.button("Logout"):
        st.session_state.authenticated = False
        st.session_state.page = "login"
        st.success("Logged out!")
        st.rerun()  

    # The rest of the code is your original Steps Lookup
    st.sidebar.header("📄 Data Source")
    upload = st.sidebar.file_uploader("Upload CSV (must contain Title and steps column)", type=["csv"])

    @st.cache_data(show_spinner=False)
    def load_data_and_normalize(file):
        if file is not None:
            df_raw = pd.read_csv(file)
            st.sidebar.write("Detected Columns:", list(df_raw.columns))
            try:
                df_norm = normalize_columns(df_raw)
                st.sidebar.success("Using columns: " + ", ".join(df_norm.columns))
                return df_norm
            except Exception as ex:
                st.sidebar.error(str(ex))
                return pd.DataFrame()
        return pd.DataFrame()

    df = load_data_and_normalize(upload)
    data_loaded = not df.empty

    if data_loaded:
        st.sidebar.success(f"Loaded {len(df):,} rows ✓")
    else:
        st.sidebar.info("Please upload a valid CSV with 'Title' and 'Steps' columns.")

    # Session state for search
    if 'query' not in st.session_state:
        st.session_state.query = ""
    if 'selected_title' not in st.session_state:
        st.session_state.selected_title = None
    if 'show_suggestions' not in st.session_state:
        st.session_state.show_suggestions = False

    st.markdown("# 🔎 Steps Lookup\nFind the **steps to follow** for any *Title* in your CSV.")

    with st.form("search_form"):
        q = st.text_input("Enter a Title", value=st.session_state.query, placeholder="e.g., Reset Password, Create Ticket, ...")
        col_a, col_b, col_c = st.columns([1, 1, 1])
        with col_a:
            search_btn = st.form_submit_button("🔍 Search")
        with col_b:
            sugg_btn = st.form_submit_button("💡 Show Suggestions")
        with col_c:
            clear_btn = st.form_submit_button("🧹 Clear")

    if search_btn:
        st.session_state.query = q.strip()
        st.session_state.selected_title = None

    if sugg_btn:
        st.session_state.query = q.strip()
        st.session_state.show_suggestions = True

    if clear_btn:
        st.session_state.query = ""
        st.session_state.selected_title = None
        st.session_state.show_suggestions = False

    if not data_loaded:
        st.stop()

    query = st.session_state.query
    selected_title = st.session_state.selected_title
    exact_rows = pd.DataFrame(columns=[REQ_TITLE, REQ_STEPS])
    if query:
        exact_rows = df[df[REQ_TITLE].str.lower() == query.lower()]

    if query and not exact_rows.empty:
        st.markdown("### ✅ Exact Match")
        for _, r in exact_rows.iterrows():
            render_steps(str(r[REQ_TITLE]), str(r[REQ_STEPS]))
    elif query:
        st.info("No exact match found. Try suggestions.")

    if query and st.session_state.show_suggestions:
        st.markdown("### 🔎 Suggestions")
        suggestions = best_matches(df, query, limit=12)
        if suggestions:
            grid_cols = st.columns(4)
            for i, (title, score) in enumerate(suggestions):
                col = grid_cols[i % 4]
                with col:
                    if st.button(f"{title} ({int(score)})", key=f"sugg_{i}"):
                        st.session_state.selected_title = title
                        st.experimental_rerun()
        else:
            st.caption("No suggestions found.")

    if selected_title:
        st.markdown("### 📌 Selected Suggestion")
        row = df[df[REQ_TITLE] == selected_title].head(1)
        if not row.empty:
            render_steps(str(row.iloc[0][REQ_TITLE]), str(row.iloc[0][REQ_STEPS]))

    export_pairs: List[Tuple[str, str]] = []
    if not exact_rows.empty:
        for _, r in exact_rows.iterrows():
            export_pairs.append((str(r[REQ_TITLE]), str(r[REQ_STEPS])))
    if selected_title:
        row = df[df[REQ_TITLE] == selected_title].head(1)
        if not row.empty:
            pair = (str(row.iloc[0][REQ_TITLE]), str(row.iloc[0][REQ_STEPS]))
            if pair not in export_pairs:
                export_pairs.append(pair)

    st.sidebar.header("⬇️ Export")
    if export_pairs:
        if REPORTLAB_OK:
            try:
                pdf_bytes = build_pdf(export_pairs)
                st.sidebar.download_button(
                    "Download PDF of Results",
                    data=pdf_bytes,
                    file_name="steps_lookup_results.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                )
            except Exception as e:
                st.sidebar.error(f"PDF build failed: {e}")
        else:
            st.sidebar.warning("PDF export needs 'reportlab'.")
    else:
        st.sidebar.caption("Nothing to export yet — run a search or pick a suggestion.")

if __name__ == "__main__":
    main()