import streamlit as st
import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import re
import bcrypt
import os
from datetime import datetime

# ----------------- CSS STYLING -----------------
st.markdown("""
<style>
/* Style for Login and Register buttons */
div.stButton > button:first-child {
    background-color: white !important;
    color: black !important;
    border: 1px solid #ccc !important;
    transition: all 0.3s ease;
}
div.stButton > button:first-child:hover {
    background-color: #ffccd5 !important; /* Light pink */
    color: black !important;
    border: 1px solid #ff99aa !important;
}
/* Register button hover can be light blue */
div[data-testid="column"]:nth-child(2) div.stButton > button:first-child:hover {
    background-color: #cce5ff !important; /* Light blue */
    border: 1px solid #99ccff !important;
}
/* Style for last edited info */
.last-edited {
    font-size: 0.8em;
    color: #666;
    margin-top: -10px;
    margin-bottom: 10px;
}
</style>
""", unsafe_allow_html=True)

# ----------------- CSV STORAGE -----------------
USER_DB_FILE = "user_db.csv"
EDITED_CASES_FILE = "edited_test_cases.csv"

def load_user_db():
    if os.path.exists(USER_DB_FILE):
        df = pd.read_csv(USER_DB_FILE)
        return {row['email']: row['password'].encode() for _, row in df.iterrows()}
    return {}

def save_user_db(user_db):
    df = pd.DataFrame(
        [{"email": email, "password": hashed.decode()} for email, hashed in user_db.items()]
    )
    df.to_csv(USER_DB_FILE, index=False)

def load_edited_cases():
    if os.path.exists(EDITED_CASES_FILE):
        return pd.read_csv(EDITED_CASES_FILE)
    return pd.DataFrame(columns=["Title", "Steps to Follow", "Last Updated"])

def save_edited_case(title, steps):
    edited_cases = load_edited_cases()
    
    # Check if this title already exists
    existing_index = edited_cases[edited_cases['Title'] == title].index
    
    # Prepare new data
    new_data = {
        "Title": title,
        "Steps to Follow": steps,
        "Last Updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    
    if not existing_index.empty:
        # Update existing entry
        edited_cases.loc[existing_index[0]] = new_data
    else:
        # Add new entry
        edited_cases = pd.concat([edited_cases, pd.DataFrame([new_data])], ignore_index=True)
    
    # Save back to file
    edited_cases.to_csv(EDITED_CASES_FILE, index=False)
    return new_data["Last Updated"]

# ----------------- INIT USER DB -----------------
if "user_db" not in st.session_state:
    st.session_state["user_db"] = load_user_db()
if "show_login" not in st.session_state:
    st.session_state["show_login"] = False
if "show_register" not in st.session_state:
    st.session_state["show_register"] = False

# ----------------- CHATBOT CLASS -----------------
class TestCaseChatbot:
    def __init__(self, df):
        self.df = df.copy()
        self.df['processed_title'] = self.df['Title'].apply(self._preprocess_text)
        self.vectorizer = TfidfVectorizer()
        self.title_vectors = self.vectorizer.fit_transform(self.df['processed_title'])
        self.edited_cases = load_edited_cases()

    def _preprocess_text(self, text):
        if pd.isna(text):
            return ""
        text = text.lower()
        text = re.sub(r'[^\w\s]', '', text)
        return text.strip()

    def find_top_matches(self, query, top_k=5):
        processed_query = self._preprocess_text(query)
        query_vector = self.vectorizer.transform([processed_query])
        similarities = cosine_similarity(query_vector, self.title_vectors)[0]
        top_indices = np.argsort(similarities)[::-1][:top_k]

        results = []
        for idx in top_indices:
            if similarities[idx] > 0:
                title = self.df.iloc[idx]['Title']
                steps = self.df.iloc[idx]['Steps to Follow']
                if pd.isna(steps) or not str(steps).strip():
                    steps = "No steps to follow"
                
                # Check if this test case has been edited before
                edited_case = self.edited_cases[self.edited_cases['Title'] == title]
                last_updated = edited_case['Last Updated'].values[0] if not edited_case.empty else None
                
                results.append({
                    "title": title,
                    "steps": steps,
                    "similarity": similarities[idx],
                    "last_updated": last_updated
                })
        return results

# ----------------- HELPER -----------------
def format_steps_multiline(steps_text: str) -> str:
    text = re.sub(r'\s+', ' ', str(steps_text).strip())
    potential_steps = re.split(r'(?:\d+\s*[\.\-]\s*|[-•]\s*)', text)
    potential_steps = [s.strip() for s in potential_steps if s.strip()]
    numbered_steps = [f"{i+1}. {step}" for i, step in enumerate(potential_steps)]
    return "\n".join(numbered_steps)

# ----------------- LOGIN & REGISTER -----------------
def login_register_page():
    st.title("🔐 Login / Register")
    st.write("\n")
    
    col1, col2 = st.columns([1,1])
    with col1:
        if st.button("Login", key="login_btn"):
            st.session_state["show_login"] = True
            st.session_state["show_register"] = False
    with col2:
        if st.button("Register", key="register_btn"):
            st.session_state["show_register"] = True
            st.session_state["show_login"] = False

    if st.session_state["show_login"]:
        show_login_form()
    elif st.session_state["show_register"]:
        show_register_form()

def show_login_form():
    st.subheader("Login")
    email = st.text_input("Email", key="login_email")
    password = st.text_input("Password", type="password", key="login_password")
    if st.button("Submit Login", key="submit_login"):
        if not email.strip() or not password.strip():
            st.error("Please enter both email and password.")
            return
        if email in st.session_state["user_db"]:
            stored_hash = st.session_state["user_db"][email]
            if bcrypt.checkpw(password.encode(), stored_hash):
                st.session_state["logged_in"] = True
                st.session_state["email"] = email
                st.success("Login successful!")
                st.rerun()
            else:
                st.error("Invalid password.")
        else:
            st.error("Email not registered.")

def show_register_form():
    st.subheader("Register")
    email = st.text_input("Email", key="reg_email")
    password = st.text_input("Password", type="password", key="reg_password")
    if st.button("Submit Registration", key="submit_reg"):
        if not email.strip() or not password.strip():
            st.error("Please enter both email and password.")
            return
        if email in st.session_state["user_db"]:
            st.error("Email already registered.")
        else:
            hashed_pw = bcrypt.hashpw(password.encode(), bcrypt.gensalt())
            st.session_state["user_db"][email] = hashed_pw
            save_user_db(st.session_state["user_db"])
            st.success("Registration successful! You can now log in.")
            st.session_state["show_register"] = False

# ----------------- CHATBOT PAGE -----------------
def chatbot_page():
    st.set_page_config(page_title="TF-IDF Test Case Chatbot", layout="wide")
    st.title("🧪 TF-IDF Test Case Chatbot")
    st.write(f"Welcome **{st.session_state.get('email', '')}**! Upload your test case CSV and ask questions.")

    uploaded_file = st.file_uploader("Upload CSV file", type=["csv"], key="testcase_csv_uploader")

    if uploaded_file:
        df = pd.read_csv(uploaded_file)

        if 'Title' not in df.columns or 'Steps to Follow' not in df.columns:
            st.error("CSV must contain 'Title' and 'Steps to Follow' columns.")
            st.stop()

        chatbot = TestCaseChatbot(df)

        if "query" not in st.session_state:
            st.session_state["query"] = ""
        if "edit_mode" not in st.session_state:
            st.session_state["edit_mode"] = False
        if "edited_steps" not in st.session_state:
            st.session_state["edited_steps"] = ""

        query = st.text_area("🔍 Enter your test case query:", value=st.session_state["query"], height=100)
        st.session_state["query"] = query

        if st.button("Clear Chat", key="clear_chat"):
            st.session_state["query"] = ""
            st.session_state["edit_mode"] = False
            st.session_state["edited_steps"] = ""
            st.rerun()

        if query.strip():
            results = chatbot.find_top_matches(query, top_k=5)

            if results:
                best_match = results[0]
                st.subheader(f"✅ Best Match: {best_match['title']}")

                # Display last edited information if available
                if best_match['last_updated']:
                    st.markdown(f'<div class="last-edited">Last edited: {best_match["last_updated"]}</div>', unsafe_allow_html=True)

                if not st.session_state["edit_mode"]:
                    st.markdown("**Steps to Follow:**")
                    steps_formatted = format_steps_multiline(best_match['steps'])
                    st.text(steps_formatted)

                    if st.button("Edit Steps", key="edit_steps"):
                        st.session_state["edit_mode"] = True
                        st.session_state["edited_steps"] = best_match['steps']
                        st.rerun()
                else:
                    edited_text = st.text_area("Edit Steps:", value=st.session_state["edited_steps"], height=200)
                    st.session_state["edited_steps"] = edited_text

                    col1, col2 = st.columns([1, 1])
                    with col1:
                        if st.button("Save Changes", key="save_changes"):
                            # Save to the single edited cases file
                            last_updated = save_edited_case(best_match['title'], edited_text)
                            
                            # Update in chatbot memory too
                            idx = chatbot.df[chatbot.df['Title'] == best_match['title']].index[0]
                            chatbot.df.at[idx, 'Steps to Follow'] = edited_text
                            best_match['steps'] = edited_text
                            best_match['last_updated'] = last_updated

                            st.session_state["edit_mode"] = False
                            st.success(f"Steps updated and saved to '{EDITED_CASES_FILE}'!")
                            st.rerun()

                    with col2:
                        if st.button("Cancel", key="cancel_edit"):
                            st.session_state["edit_mode"] = False
                            st.session_state["edited_steps"] = ""
                            st.rerun()

                if len(results) > 1:
                    option = st.selectbox("📌 View Other Relevant Matches", [r['title'] for r in results[1:]])
                    match = next(r for r in results[1:] if r['title'] == option)
                    st.markdown(f"**{match['title']}** ({match['similarity']*100:.1f}% match)")
                    
                    # Display last edited information for other matches if available
                    if match['last_updated']:
                        st.markdown(f'<div class="last-edited">Last edited: {match["last_updated"]}</div>', unsafe_allow_html=True)
                    
                    st.text(format_steps_multiline(match['steps']))
            else:
                st.warning("No similar test cases found.")
    else:
        st.info("Please upload a CSV file to get started.")

# ----------------- APP FLOW -----------------
if "logged_in" not in st.session_state:
    st.session_state["logged_in"] = False

if st.session_state["logged_in"]:
    chatbot_page()
else:
    login_register_page()