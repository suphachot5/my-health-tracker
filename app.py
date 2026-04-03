import streamlit as st
import google.generativeai as genai
from PIL import Image
import json
import gspread
from google.oauth2.service_account import Credentials
import pandas as pd
from datetime import datetime, timedelta

# ==========================================
# 1. การตั้งค่าหน้าเว็บ
# ==========================================
st.set_page_config(page_title="Smart Health Tracker", page_icon="🥗")

# ==========================================
# 2. ฟังก์ชันเชื่อมต่อระบบหลังบ้าน
# ==========================================
@st.cache_resource
def init_sheets():
    # เชื่อมต่อ Google Sheets
    creds_dict = json.loads(st.secrets["GOOGLE_CREDENTIALS"])
    scopes = ["https://www.googleapis.com/auth/spreadsheets"]
    creds = Credentials.from_service_account_info(creds_dict, scopes=scopes)
    client = gspread.authorize(creds)
    return client.open("Health_Tracker_DB").worksheet("Log")

def analyze_with_gemini(image):
    # เชื่อมต่อ AI Gemini
    genai.configure(api_key=st.secrets["GEMINI_API_KEY"])
    model = genai.GenerativeModel('gemini-1.5-pro')
    prompt = """
    วิเคราะห์รูปอาหารนี้และตอบเป็น JSON เท่านั้น:
    {
        "sugar_score": 0-10,
        "salt_score": 0-10,
        "effort_score": 0-10,
        "feedback": "คำแนะนำสั้นๆ 1-2 ประโยค"
    }
    """
    response = model.generate_content([prompt, image])
    cleaned_text = response.text.replace('```json', '').replace('```', '').strip()
    return json.loads(cleaned_text)

def save_to_sheet(sheet, user, sugar, salt, effort, feedback):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    sheet.append_row([now, user, sugar, salt, effort, feedback])

# ==========================================
# 3. หน้าจอแอปพลิเคชัน (UI)
# ==========================================
st.title("🥗 AI Health Companion")

tab1, tab2 = st.tabs(["📝 เช็กอินสุขภาพ", "🏆 กระดานผู้นำ"])

# --- TAB 1: เช็กอิน ---
with tab1:
    user_name = st.text_input("กรอกชื่อเล่นของคุณ:")
    
    if user_name:
        st.success(f"สวัสดีครับคุณ {user_name} 👋")
        uploaded_file = st.file_uploader("📸 ถ่ายรูปหรือเลือกรูปมื้ออาหารของคุณ", type=["jpg", "png", "jpeg"])
        
        if uploaded_file:
            img = Image.open(uploaded_file)
            st.image(img, use_column_width=True)
            
            if st.button("🚀 ส่งให้ AI ประเมินแต้ม"):
                with st.spinner("AI กำลังวิเคราะห์ส่วนผสม..."):
                    try:
                        sheet = init_sheets()
                        data = analyze_with_gemini(img)
                        save_to_sheet(sheet, user_name, data['sugar_score'], data['salt_score'], data['effort_score'], data['feedback'])
                        
                        st.balloons()
                        st.success("✅ บันทึกข้อมูลสำเร็จ!")
                        st.info(f"💡 คำแนะนำจาก AI: {data['feedback']}")
                    except Exception as e:
                        st.error("เกิดข้อผิดพลาด (โปรดตรวจสอบการตั้งค่า API หรือ Secrets)")

# --- TAB 2: กระดานผู้นำ ---
with tab2:
    st.header("🏆 จัดอันดับคนรักสุขภาพ")
    
    time_filter = st.radio("เลือกช่วงเวลา:", ["ทั้งหมด (All Time)", "เดือนนี้", "สัปดาห์นี้"], horizontal=True)
    
    if st.button("🔄 โหลดคะแนนล่าสุด"):
        try:
            sheet = init_sheets()
            records = sheet.get_all_records()
            
            if records:
                df = pd.DataFrame(records)
                df['Timestamp'] = pd.to_datetime(df['Timestamp'])
                
                now = datetime.now()
                if time_filter == "สัปดาห์นี้":
                    df = df[df['Timestamp'] >= (now - timedelta(days=7))]
                elif time_filter == "เดือนนี้":
                    df = df[df['Timestamp'].dt.month == now.month]
                
                if df.empty:
                    st.warning("ยังไม่มีข้อมูลในช่วงเวลานี้ครับ")
                else:
                    df['Total_Score'] = (df['Effort'] * 2) + (10 - df['Sugar_Score']) + (10 - df['Salt_Score'])
                    leaderboard = df.groupby('User')['Total_Score'].sum().reset_index()
                    leaderboard = leaderboard.sort_values(by='Total_Score', ascending=False)
                    leaderboard.index = range(1, len(leaderboard) + 1)
                    leaderboard.columns = ["ชื่อผู้ใช้", "คะแนนสะสม"]
                    
                    st.dataframe(leaderboard.style.highlight_max(axis=0, color='lightgreen'), use_container_width=True)
            else:
                st.info("ยังไม่มีใครเช็กอินเลย มาร่วมเป็นคนแรกกันเถอะ!")
        except Exception as e:
            st.error("ไม่สามารถโหลดข้อมูลได้")
