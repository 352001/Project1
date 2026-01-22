# ==========================================================
# Client Query Analysis System – FINAL WORKING VERSION- 7
# ==========================================================

import re
import streamlit as st
import pandas as pd
from datetime import datetime
import mysql.connector

# ==========================================================
# PAGE CONFIG
# ==========================================================
st.set_page_config(page_title="Client Query Analysis System", layout="wide")

# ==========================================================
# DB CONNECTION (SAFE)
# ==========================================================
def get_db():
    try:
        return mysql.connector.connect(
            host="localhost",
            user="Customer_queries",
            password="Support",
            database="customer_queries",
            autocommit=True,
            auth_plugin="mysql_native_password",
        )
    except mysql.connector.Error as e:
        st.error(f"❌ Database connection failed: {e}")
        st.stop()


mydb = get_db()

# ==========================================================
# VALIDATION HELPERS
# ==========================================================
EMAIL_REGEX = r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"


def is_valid_email(email: str) -> bool:
    return bool(re.match(EMAIL_REGEX, email.strip()))


def is_valid_mobile(mobile: str) -> bool:
    mobile = mobile.strip()
    return mobile.isdigit() and len(mobile) == 10


# ==========================================================
# HELPERS
# ==========================================================
def format_datetime_cols(df: pd.DataFrame) -> pd.DataFrame:
    for col in ("created_at", "closed_at"):
        if col in df.columns:
            df[col] = (
                pd.to_datetime(df[col], errors="coerce")
                .dt.strftime("%d-%m-%Y %H:%M:%S")
                .fillna("")
            )

    if "remarks" in df.columns:
        df["remarks"] = df["remarks"].fillna("")

    return df


def fetch_complaints(email=None, mobile=None, status="all", limit=200) -> pd.DataFrame:
    try:
        cur = mydb.cursor()

        sql = """
            SELECT query_id, name, email, mobile,
                   query_heading, query_description,
                   status, created_at, closed_at, remarks
            FROM customer_data
            WHERE 1=1
        """
        params = []

        if email:
            sql += " AND email=%s"
            params.append(email)

        if mobile:
            sql += " AND mobile=%s"
            params.append(mobile)

        if status != "all":
            sql += " AND status=%s"
            params.append(status)

        sql += " ORDER BY created_at DESC LIMIT %s"
        params.append(limit)

        cur.execute(sql, params)
        rows = cur.fetchall()
        cols = [c[0] for c in cur.description]
        cur.close()

        df = pd.DataFrame(rows, columns=cols)
        return format_datetime_cols(df)

    except mysql.connector.Error as e:
        st.error(f"❌ Fetch failed: {e}")
        return pd.DataFrame()


def insert_complaint(name, email, mobile, heading, description) -> int:
    try:
        cur = mydb.cursor()
        cur.execute(
            """
            INSERT INTO customer_data
            (name, email, mobile, query_heading, query_description, status, created_at)
            VALUES (%s,%s,%s,%s,%s,'open',%s)
            """,
            (name, email, mobile, heading, description, datetime.now()),
        )
        cid = cur.lastrowid
        cur.close()
        return cid

    except mysql.connector.Error as e:
        st.error(f"❌ Insert failed: {e}")
        return 0


def update_complaint(cid, status, remarks) -> None:
    try:
        cur = mydb.cursor()
        cur.execute(
            """
            UPDATE customer_data
            SET status=%s,
                closed_at=%s,
                remarks=%s
            WHERE query_id=%s
            """,
            (
                status,
                datetime.now() if status == "closed" else None,
                remarks,
                cid,
            ),
        )
        cur.close()

    except mysql.connector.Error as e:
        st.error(f"❌ Update failed: {e}")


# ==========================================================
# USERS
# ==========================================================
clients = {
    "selva": {"password": "1111", "email": "selva@gmail.com", "mobile": "9000000001"},
    "sri": {"password": "2222", "email": "sri@gmail.com", "mobile": "9000000002"},
}

# ==========================================================
# SUPPORT CREDENTIALS
# ==========================================================
SUPPORT_USER = "Support"
SUPPORT_PASS = "1234"

# ==========================================================
# SESSION STATE DEFAULTS
# ==========================================================
SESSION_KEYS = [
    "auth",
    "role",
    "user",
    "email",
    "mobile",
    "selected_cid",
    "support_msg",
    "support_remarks",
]
for k in SESSION_KEYS:
    st.session_state.setdefault(k, "")

# ==========================================================
# LOGIN PAGE
# ==========================================================
if not st.session_state["auth"]:
    _, col, _ = st.columns([1, 2, 1])

    with col:
        st.title("🔐 Login")

        with st.form("login"):
            uname = st.text_input("Username")
            pwd = st.text_input("Password", type="password")
            login_btn = st.form_submit_button("Login")

        if login_btn:
            # Support Login
            if uname == SUPPORT_USER and pwd == SUPPORT_PASS:
                st.session_state.update(auth=True, role="support", user=uname)
                st.rerun()

            # Client Login
            elif uname in clients and clients[uname]["password"] == pwd:
                st.session_state.update(
                    auth=True,
                    role="client",
                    user=uname,
                    email=clients[uname]["email"],
                    mobile=clients[uname]["mobile"],
                )
                st.rerun()

            else:
                st.error("Invalid credentials")

    st.stop()

# ==========================================================
# CLIENT DASHBOARD
# ==========================================================
if st.session_state["role"] == "client":
    st.title("Customer Dashboard")
    st.write(f"Logged in as **{st.session_state['user']}**")

    if st.button("Logout"):
        st.session_state.clear()
        st.rerun()

    tab_new, tab_status = st.tabs(["New Query", "Check Status"])

    # ------------------------------
    # TAB 1: NEW QUERY
    # ------------------------------
    with tab_new:
        st.subheader("Raise New Query")

        with st.form("raise_query_form", clear_on_submit=True):
            name = st.text_input("Name")

            # Prevent user from changing email/mobile
            email = st.text_input("Email", st.session_state["email"], disabled=True)
            mobile = st.text_input("Mobile", st.session_state["mobile"], disabled=True)

            heading = st.text_input("Query Heading")
            desc = st.text_area("Query Description")
            confirm = st.checkbox("I confirm the details")

            submit_btn = st.form_submit_button("Raise Query")

        if submit_btn:
            if not all([name, heading, desc, confirm]):
                st.error("Fill all fields and confirm")
            
            #elif not is_valid_email(email):
                #st.error("❌ Invalid email format")
            #elif not is_valid_mobile(mobile):
                #st.error("❌ Invalid mobile number (10 digits required)")
            
            elif len(heading.strip()) < 3:
                    st.error("❌ Query Heading is too short")
            elif len(desc.strip()) < 5:
                    st.error("❌ Query Description is too short")
            elif len(heading) > 100:
                    st.error("❌ Query Heading must be within 100 characters")
            elif len(desc) > 500:
                    st.error("❌ Query Description must be within 500 characters")
            else:
                    cid = insert_complaint(name, email, mobile, heading, desc)
                    if cid:
                        st.success(f"✅ Query raised successfully! ID: {cid}")

    # ------------------------------
    # TAB 2: CHECK STATUS (Refresh )
    # ------------------------------
    with tab_status:
        st.subheader("Your Queries")

        c1, c2, c3 = st.columns([2, 1, 1])

        with c1:
            status = st.selectbox("Status", ["all", "open", "In Progress", "closed"])

        with c2:
            refresh_btn = st.button("🔄 Refresh")


        if refresh_btn:
            st.rerun()

        df = fetch_complaints(st.session_state["email"], st.session_state["mobile"], status)
        st.dataframe(df, use_container_width=True)

## ==========================================================
# SUPPORT DASHBOARD
# ==========================================================
else:
    st.title("Support Dashboard")

    # -------------------------------
    # Logout
    # -------------------------------
    if st.button("Logout"):
        st.session_state.clear()
        st.rerun()

    # -------------------------------
    # Success Message (after update)
    # -------------------------------
    if st.session_state.get("support_msg"):
        st.success(st.session_state["support_msg"])
        st.session_state["support_msg"] = ""

    # -------------------------------
    # Status Filter
    # -------------------------------
    status_filter = st.selectbox(
        "Filter by Status",
        ["open", "In Progress", "closed", "all"]
    )

    # -------------------------------
    # Fetch Complaints
    # -------------------------------
    df = fetch_complaints(status=status_filter, limit=200)

    st.dataframe(df, use_container_width=True)

    if df.empty:
        st.info("No complaints available")
        st.stop()

    # -------------------------------
    # Keep Selected CID (safe)
    # -------------------------------
    if "selected_cid" not in st.session_state or st.session_state["selected_cid"] not in list(df["query_id"]):
        st.session_state["selected_cid"] = int(df["query_id"].iloc[0])

    cid_list = list(df["query_id"])

    # -------------------------------
    # Complaint ID Selectbox
    # -------------------------------
    cid = st.selectbox(
        "Select Complaint ID",
        cid_list,
        index=cid_list.index(st.session_state["selected_cid"])
        if st.session_state["selected_cid"] in cid_list
        else 0
    )

    st.session_state["selected_cid"] = int(cid)

    # -------------------------------
    # Selected Complaint Row
    # -------------------------------
    row = df[df["query_id"] == cid].iloc[0]

    # -------------------------------
    # Complaint Details
    # -------------------------------
    st.write("### Complaint Details")
    details_df = pd.DataFrame(row.to_dict().items(), columns=["Field", "Value"])
    st.table(details_df)

    # ==========================================================
    # UPDATE FORM (remarks mandatory)
    # ==========================================================
    with st.form("support_update_form", clear_on_submit=True):

        new_status = st.radio(
            "Update Status",
            ["open", "In Progress", "closed"],
            index=["open", "In Progress", "closed"].index(row["status"])
        )

        remarks = st.text_area("Remarks")   # ❌ no key -> no session_state error

        update_btn = st.form_submit_button("Update")

    # -------------------------------
    # Update Action
    # -------------------------------
    if update_btn:
        if not remarks.strip():
            st.error("❌ Remarks is mandatory to update the complaint")
        else:
            update_complaint(int(cid), new_status, remarks)
            st.session_state["support_msg"] = "✅ Complaint updated successfully"
            st.rerun()
