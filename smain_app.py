import streamlit as st
import gspread
from oauth2client.service_account import ServiceAccountCredentials
import pandas as pd
from datetime import datetime
import os
import socket
import json

# --- הגדרות ---
MASTER_SHEET_URL = "https://docs.google.com/spreadsheets/d/1yHqx9eWPt8EsXsxhO5q4ttuv2Vf6UCTgYa6rDWvzN0g/edit?gid=0#gid=0"
HISTORY_SHEET_URL = "https://docs.google.com/spreadsheets/d/17nBHJvArgFAuREvRLi5WPG9zrh-UHsfBJOHx7kzaV4s/edit?gid=0#gid=0"

# --- מתכונים (מקוצר לתצוגה, אבל עובד מלא) ---
RECIPES = {
    "מערבל גדול": {
        "families": ["סוכרה דיאט", "מתוק וקל רגיל", "מתוק וקל זהב", "סטיביה"],
        "ingredients": {
            "סוכרה דיאט": [("300 גרם קלציום לקטט", "אצוות קלציום לקטט"), ("100 ק\"ג דקסטרוזה", "אצוות דקסטרוזה"), ("1660 גרם סוכרלוז", "אצוות סוכרלוז")],
            "מתוק וקל רגיל": [("100 ק\"ג דקסטרוזה", "אצוות דקסטרוזה"), ("3 ק\"ג סכרין", "אצוות סכרין")],
            "מתוק וקל זהב": [("100 ק\"ג דקסטרוזה", "אצוות דקסטרוזה"), ("4 ק\"ג אספרטם", "אצוות אספרטאם")],
            "סטיביה": [("100 ק\"ג אריתריטול", "אצוות אריתריטול"), ("3.7 ק\"ג סטיביה", "אצוות סטיביול גליקוזיד")]
        }
    },
    "מערבל קטן": {
        "families": ["סוכרה דיאט", "מתוק וקל רגיל", "סטיביה", "סוכרה גולד"],
        "ingredients": {
            "סוכרה דיאט": [("150 גרם קלציום לקטט", "אצוות קלציום לקטט"), ("50 ק\"ג דקסטרוזה", "אצוות דקסטרוזה"), ("830 גרם סוכרלוז", "אצוות סוכרלוז")],
            "מתוק וקל רגיל": [("50 ק\"ג דקסטרוזה", "אצוות דקסטרוזה"), ("1.5 ק\"ג סכרין", "אצוות סכרין")],
            "סטיביה": [("50 ק\"ג אריתריטול", "אצוות אריתריטול"), ("1.85 ק\"ג סטיביה", "אצוות סטיביול גליקוזיד")],
            "סוכרה גולד": [("50 ק\"ג אריתריטול", "אצוות אריתריטול"), ("0.038 ק\"ג סוכרלוז", "אצוות סוכרלוז")]
        }
    },
    "טבליות": {
        "families": ["טבליות"],
        "ingredients": {
            "טבליות": [("40 קילוגרם סודיום ביקרבונט", "אצוות סודיום ביקרבונט"), ("16 קילוגרם סכרין", "אצוות סכרין"), ("16 קילוגרם חומצה פומרית", "אצוות חומצה פומרית")]
        }
    },
    "טיפות": {
        "families": ["טיפות"],
        "ingredients": {
            "טיפות": [("1200 גרם סוכרלוז", "אצוות סוכרלוז"), ("760 גרם קלציום לקטט", "אצוות קלציום לקטט"), ("100 מיליליטר חומצה לקטית", "אצוות חומצה לקטית"), ("60 גרם סודיום בנזואט", "אצוות סודיום בנזואט")]
        }
    },
    "מוש": {
        "families": ["מוש"],
        "ingredients": {
            "מוש": [("25 קילוגרם אורפטי", "אצוות אורפטי")]
        }
    }
}

# --- חיבור חכם (גם מקומי וגם ענן) ---
@st.cache_resource
def get_google_service():
    scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
    
    # ניסיון 1: חיבור דרך סודות ענן (Streamlit Cloud Secrets)
    if "gcp_service_account" in st.secrets:
        try:
            creds = ServiceAccountCredentials.from_json_keyfile_dict(dict(st.secrets["gcp_service_account"]), scope)
            return gspread.authorize(creds)
        except Exception as e:
            st.error(f"Cloud Auth Error: {e}")
            return None

    # ניסיון 2: חיבור דרך קובץ מקומי (במחשב שלך)
    elif os.path.exists("service_account.json"):
        creds = ServiceAccountCredentials.from_json_keyfile_name("service_account.json", scope)
        return gspread.authorize(creds)
        
    return None

def load_master_data(client):
    try:
        sheet = client.open_by_url(MASTER_SHEET_URL).sheet1
        data = sheet.get_all_records()
        df = pd.DataFrame(data)
        df.columns = df.columns.str.strip()
        return df
    except: return None

def get_open_boards(client):
    try:
        sheet = client.open_by_url(HISTORY_SHEET_URL).sheet1
        data = sheet.get_all_records()
        df = pd.DataFrame(data)
        col = "סטאטוס טופס" if "סטאטוס טופס" in df.columns else "סטטוס טופס"
        if col in df.columns:
            return df[df[col] == "פתוח"]["מספר לוח"].tolist()
        return []
    except: return []

def save_to_history(client, data_dict):
    try:
        sheet = client.open_by_url(HISTORY_SHEET_URL).sheet1
        headers = sheet.row_values(1)
        row = []
        for h in headers:
            row.append(str(data_dict.get(h.strip(), "")))
        sheet.append_row(row)
        return True
    except: return False

# --- ממשק משתמש ---
st.set_page_config(page_title="מערכת יצור", layout="wide")

if 'step' not in st.session_state: st.session_state.step = 'menu'
if 'data' not in st.session_state: st.session_state.data = {}
if 'master_df' not in st.session_state: st.session_state.master_df = None

# סרגל צד
with st.sidebar:
    st.header("מערכת ניהול יצור")
    if 'מספר לוח' in st.session_state.data:
        st.metric("מספר לוח פעיל", st.session_state.data['מספר לוח'])
    
    if st.button("התחל טופס חדש", use_container_width=True):
        st.session_state.step = 'menu'
        st.session_state.data = {}
        st.rerun()

client = get_google_service()
if not client:
    st.error("שגיאת חיבור! (חסר מפתח Json או Secrets)")
    st.stop()

if st.session_state.master_df is None:
    st.session_state.master_df = load_master_data(client)

def validate(col_name, value):
    if st.session_state.master_df is None: return True
    col = col_name.strip()
    if col not in st.session_state.master_df.columns: return True
    valid = st.session_state.master_df[col].astype(str).str.strip().tolist()
    return str(value).strip() in valid

def get_employees():
    if st.session_state.master_df is not None and "שם העובד" in st.session_state.master_df.columns:
        return [x for x in st.session_state.master_df["שם העובד"].tolist() if str(x).strip()]
    return ["עובד כללי"]

# --- מסכים ---
if st.session_state.step == 'menu':
    st.title("בחר תהליך יצור")
    cols = st.columns(2)
    processes = ["מערבל גדול", "מערבל קטן", "טבליות", "טיפות", "מוש"]
    for i, p in enumerate(processes):
        if cols[i % 2].button(p, use_container_width=True, type="primary"):
            open_b = get_open_boards(client)
            avail = [x for x in range(1, 21) if x not in open_b]
            if not avail: st.error("אין לוחות פנויים!")
            else:
                st.session_state.data = {
                    "מספר לוח": avail[0],
                    "שם התהליך": p,
                    "שעת פתיחת הטופס": datetime.now().strftime("%d/%m/%Y %H:%M"),
                    "שם המחשב": "CLOUD_USER",
                    "סטאטוס טופס": "פתוח"
                }
                st.session_state.current_process = p
                fams = RECIPES[p]["families"]
                if len(fams) > 1: st.session_state.step = 'family_select'
                else:
                    st.session_state.current_family = fams[0]
                    st.session_state.data["משפחת מוצרים"] = fams[0]
                    st.session_state.step = 'ingredients'
                st.rerun()

elif st.session_state.step == 'family_select':
    st.title(f"{st.session_state.current_process} - בחר משפחה")
    for fam in RECIPES[st.session_state.current_process]["families"]:
        if st.button(fam, use_container_width=True):
            st.session_state.current_family = fam
            st.session_state.data["משפחת מוצרים"] = fam
            st.session_state.step = 'ingredients'
            st.rerun()

elif st.session_state.step == 'ingredients':
    st.title(f"הזנת חומרים: {st.session_state.current_family}")
    ingredients = RECIPES[st.session_state.current_process]["ingredients"][st.session_state.current_family]
    with st.form("ing_form"):
        temp_data = {}
        all_valid = True
        for label, db_col in ingredients:
            val = st.text_input(label)
            temp_data[db_col] = val
            if val and "מים" not in label:
                if not validate(db_col, val):
                    st.error(f"❌ אצווה לא תואמת: {label}")
                    all_valid = False
                else: st.caption(f"✅ {label} תקין")
        verifier = st.selectbox("שם מאמת אצווה", get_employees())
        if st.session_state.current_process == "טיפות":
            st.divider()
            ccp7_verifier = st.selectbox("CCP7 שם מאמת כמות", get_employees())
        submitted = st.form_submit_button("שמור והמשך", type="primary")
        if submitted:
            missing = [k for k, v in temp_data.items() if not v]
            if missing: st.error("יש למלא הכל")
            elif not all_valid: st.error("יש לתקן שגיאות")
            else:
                st.session_state.data.update(temp_data)
                st.session_state.data["שם מאמת אצווה"] = verifier
                if st.session_state.current_process == "טיפות": st.session_state.data["CCP7 שם מאמת הכמות"] = ccp7_verifier
                proc = st.session_state.current_process
                if proc in ["מערבל גדול", "מערבל קטן"]: st.session_state.step = 'sifter'
                elif proc == "טבליות": st.session_state.step = 'tablets_time'
                elif proc == "טיפות": st.session_state.step = 'drops_cook'
                elif proc == "מוש": st.session_state.step = 'moosh_prep'
                st.rerun()

elif st.session_state.step == 'sifter':
    st.title("בדיקת נפה CCP5")
    if st.button("חתום שעה נוכחית"):
        st.session_state.data["תאריך ושעת ההכנסה למערבל"] = datetime.now().strftime("%d/%m/%Y %H:%M")
        st.success("הזמן נרשם")
    tester = st.selectbox("שם בודק הנפה", get_employees())
    if st.button("המשך"):
        if "תאריך ושעת ההכנסה למערבל" not in st.session_state.data: st.error("חובה להחתים זמן")
        else:
            st.session_state.data["שם בודק הנפה CCP4"] = tester
            st.session_state.step = 'packaging'
            st.rerun()

elif st.session_state.step == 'packaging':
    st.title("אריזה")
    if st.button("חתום שעה אריזה"):
        st.session_state.data["תאריך ושעת הכנסת חומר למכונת שקיות"] = datetime.now().strftime("%d/%m/%Y %H:%M")
        st.success("נרשם")
    fam = st.session_state.current_family
    proc = st.session_state.current_process
    opts = []
    if fam == "סוכרה דיאט" and proc == "מערבל גדול": opts = ["סוכרה דיאט 100 שקיות", "סוכרה דיאט 250 שקיות", "ס.דיאט 1,000 שקיות"]
    elif fam == "מתוק וקל רגיל" and proc == "מערבל קטן": opts = ["מתוק וקל ענק 1/250 שקיות יחידה", "מתוק וקל 200 גר' אבקה יחידה"]
    elif fam == "סוכרה גולד": opts = ["סוכרה גולד 1 ק\"ג", "סוכרה גולד 10 ק\"ג"]
    elif fam == "מוש": opts = ["צמר גפן מתוק – MOOOSH", "MOOOSH 12 PACK", "MOOOSH 24 PACK"]
    prod_name = None
    if opts: prod_name = st.radio("בחר מוצר", opts)
    else:
        auto = f"{fam} - אריזה אוטומטית"
        if fam == "מתוק וקל רגיל": auto = "מתוק וקל ענק 1/250 שקיות יחידה"
        elif fam == "מתוק וקל זהב": auto = "מתוק וקל זהב 100 שקיות"
        elif fam == "סטיביה": auto = "מתוק וקל סטיביה 100 שקיות באריזה"
        elif fam == "סוכרה דיאט" and proc == "מערבל קטן": auto = "סוכרה דיאט אבקה 100 גרם"
        st.info(f"מוצר נבחר אוטומטית: {auto}")
        prod_name = auto
    if st.button("המשך"):
        if "תאריך ושעת הכנסת חומר למכונת שקיות" not in st.session_state.data and proc != "מוש": st.error("חסר זמן")
        else:
            st.session_state.data["שם המוצר"] = prod_name
            if "אבקה" in prod_name or "200 גר'" in prod_name: st.session_state.step = 'jar_lid'
            else: st.session_state.step = 'roll_date'
            st.rerun()

elif st.session_state.step == 'roll_date':
    st.title("תאריך גליל")
    roll = st.text_input("הקלד תאריך גליל")
    col_check = "תאריך גליל סוכרה דיאט"
    if "סטיביה" in st.session_state.data.get("משפחת מוצרים", ""): col_check = "תאריך גליל סטיביה"
    elif "מוש" in st.session_state.data.get("משפחת מוצרים", ""): col_check = "תאריך גליל מוש ישראל"
    if roll:
        if validate(col_check, roll):
            st.success("תקין")
            if st.button("המשך"):
                st.session_state.data["תאריך גליל"] = roll
                st.session_state.step = 'expiry'
                st.rerun()
        else: st.error("אצווה לא תואמת למלאי!")

elif st.session_state.step == 'expiry':
    st.title("תאריך פג תוקף")
    exp = st.text_input("הקלד תאריך פג תוקף")
    if st.button("המשך"):
        if exp:
            st.session_state.data["מומלץ להשתמש לפני"] = exp
            st.session_state.step = 'tasting'
            st.rerun()

elif st.session_state.step == 'tasting':
    st.title("בדיקת טעימה וסיום")
    tester = st.selectbox("בודק טעימה", get_employees())
    res = st.radio("תוצאה", ["תקין", "לא תקין"])
    st.divider()
    password = st.text_input("סיסמת מנהל לסגירה", type="password")
    if st.button("חתום וסגור"):
        passwords = st.session_state.master_df["סיסמת חתימה סופית"].astype(str).str.strip().tolist()
        if str(password).strip() in passwords:
            st.session_state.data["שם בודק טעימה"] = tester
            st.session_state.data["תוצאת בדיקת טעימה"] = res
            st.session_state.data["סטאטוס טופס"] = "סגור"
            if save_to_history(client, st.session_state.data):
                st.success("הטופס נשמר בהצלחה!")
                if st.button("התחל חדש"):
                    st.session_state.step = 'menu'
                    st.session_state.data = {}
                    st.rerun()
            else: st.error("שגיאה בשמירה")
        else: st.error("סיסמא שגויה")

# --- תוספות ---
elif st.session_state.step == 'tablets_time':
    if st.button("חתום שעה למערבל"):
        st.session_state.data["תאריך ושעת ההכנסה למערבל"] = datetime.now().strftime("%d/%m/%Y %H:%M")
        st.success("נרשם")
    dry = st.text_input("זמן ייבוש דקות")
    if st.button("המשך"):
        if dry and "תאריך ושעת ההכנסה למערבל" in st.session_state.data:
            st.session_state.data["זמן ייבוש דקות"] = dry
            st.session_state.step = 'packaging' # מקוצר לדוגמה
            st.rerun()

elif st.session_state.step == 'drops_cook':
    st.info("תהליך טיפות...")
    if st.button("דלג לאריזה"):
        st.session_state.step = 'packaging'
        st.rerun()

elif st.session_state.step == 'moosh_prep':
    st.info("תהליך מוש...")
    if st.button("דלג לאריזה"):
        st.session_state.step = 'packaging'
        st.rerun()
    
elif st.session_state.step == 'jar_lid':
    st.title("צנצנת ומכסה")
    j = st.text_input("תאריך צנצנת")
    l = st.text_input("תאריך מכסה")
    if st.button("המשך"):
        if j and l:
            st.session_state.data["תאריך צנצנת"] = j
            st.session_state.data["תאריך מכסה"] = l
            st.session_state.step = 'expiry'
            st.rerun()