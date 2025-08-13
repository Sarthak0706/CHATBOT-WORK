import streamlit as st
import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import re
import bcrypt
import os

# ----------------- CSV STORAGE -----------------
USER_DB_FILE = "user_db.csv"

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

# ----------------- INIT USER DB -----------------
if "user_db" not in st.session_state:
    st.session_state["user_db"] = load_user_db()

# ----------------- CHATBOT CLASS -----------------
class TestCaseChatbot:
    def __init__(self, df):
        self.df = df.copy()
        self.df['processed_title'] = self.df['Title'].apply(self._preprocess_text)
        self.vectorizer = TfidfVectorizer()
        self.title_vectors = self.vectorizer.fit_transform(self.df['processed_title'])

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
                steps = self.df.iloc[idx]['Steps to Follow']
                if pd.isna(steps) or not str(steps).strip():
                    steps = "No steps to follow"
                results.append({
                    "title": self.df.iloc[idx]['Title'],
                    "steps": steps,
                    "similarity": similarities[idx]
                })
        return results

# ----------------- HELPER -----------------
def format_steps_multiline(steps_text: str) -> str:
    text = re.sub(r'\s+', ' ', steps_text.strip())
    text = re.sub(r'(?<=\d)\.\s+', '. ', text)
    text = re.sub(r'(\d+\.\s+)', r'\n\1', text)
    text = re.sub(r'(\s?[-•]\s+)', r'\n\1', text)
    lines = [line.strip() for line in text.strip().split("\n") if line.strip()]
    return "\n".join(lines)

# ----------------- LOGIN & REGISTER -----------------
def login_page():
    st.title("🔐 Login / Register")
    choice = st.radio("Choose action", ["Login", "Register"])

    email = st.text_input("Email")
    password = st.text_input("Password", type="password")
    submit_btn = st.button(choice)

    if submit_btn:
        if not email.strip() or not password.strip():
            st.error("Please enter both email and password.")
            return

        if choice == "Register":
            if email in st.session_state["user_db"]:
                st.error("Email already registered.")
            else:
                hashed_pw = bcrypt.hashpw(password.encode(), bcrypt.gensalt())
                st.session_state["user_db"][email] = hashed_pw
                save_user_db(st.session_state["user_db"])  # Save to CSV
                st.success("Registration successful! You can now log in.")

        elif choice == "Login":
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

        # Initialize query state
        if "query" not in st.session_state:
            st.session_state["query"] = ""

        query = st.text_input("🔍 Enter your test case query:", value=st.session_state["query"])
        st.session_state["query"] = query  # keep synced

        # Clear chat button
        if st.button("Clear Chat"):
            st.session_state["query"] = ""
            # You can also clear results here if you store them in session state
            st.experimental_rerun()

        if query.strip():
            results = chatbot.find_top_matches(query, top_k=5)

            if results:
                best_match = results[0]
                st.subheader(f"✅ Best Match: {best_match['title']}")
                st.markdown("**Steps to Follow:**")
                steps_formatted = format_steps_multiline(best_match['steps'])
                st.text(steps_formatted)

                if len(results) > 1:
                    option = st.selectbox("📌 View Other Relevant Matches", 
                                          [r['title'] for r in results[1:]])
                    match = next(r for r in results[1:] if r['title'] == option)
                    st.markdown(f"**{match['title']}** ({match['similarity']*100:.1f}% match)")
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
    login_page()