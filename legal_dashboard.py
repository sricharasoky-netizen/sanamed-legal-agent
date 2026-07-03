import streamlit as st
import json
import datetime

# --- ฟังก์ชันจัดการข้อมูล ---
def load_data():
    try:
        with open("case_database.json", "r", encoding='utf-8') as f:
            return json.load(f)
    except: 
        return []

def save_data(data):
    with open("case_database.json", "w", encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

data = load_data()

# ==================== คำนวณ Dashboard ====================
# 1. นับเฉพาะเรื่องที่ผ่านการตรวจสอบจากแอดมินแล้ว (ไม่นับเคสรอสอบถาม และไม่นับเคสที่ถูกตีกลับ)
approved_cases = [d for d in data if d.get("status") not in ["รอแอดมินสอบถาม", "ถูกตีกลับ/ขอข้อมูลเพิ่ม"]]
total_cases = len(approved_cases)

# 2. ช่วยเหลือสำเร็จแล้ว (นับเคสที่ปิดแล้ว)
closed_cases = len([d for d in approved_cases if d.get("status") == "ปิดเคสแล้ว"])

# 3. กำลังดำเนินการ (นับเคสที่ผ่านแอดมินมาแล้ว แต่ยังปิดไม่ลง)
pending_cases = len([d for d in approved_cases if d.get("status") != "ปิดเคสแล้ว"])
# ==============================================================================

# --- ตั้งค่าหน้าเว็บ ---
st.set_page_config(page_title="สมาคมพลังสื่อฯ", layout="wide")

# CSS ตกแต่ง (แดงไล่เฉดทอง)
st.markdown("""
    <style>
    .hero { 
        background: linear-gradient(90deg, #B22222, #DAA520); 
        padding: 40px; border-radius: 10px; color: white; text-align: center; 
    }
    div.stButton > button { background-color: #DAA520; color: white; font-weight: bold; width: 100%; }
    </style>
""", unsafe_allow_html=True)

# --- หน้าแสดงผล ---
tab1, tab2 = st.tabs(["🏠 หน้าแรก", "⚖️ ระบบจัดการภายใน"])

with tab1:
    st.markdown('<div class="hero"><h1>เพื่อความยุติธรรม เพื่อความทรงธรรม เพื่อประชาชน</h1><p>สมาคมพลังสื่อ มิตรสัมพันธ์ช่วยเหลือสังคม ตรวจสอบความทุจริต และยืนเคียงข้างผู้บริสุทธิ์</p></div>', unsafe_allow_html=True)
    st.write("##")
    col1, col2, col3 = st.columns(3)
    col1.metric("เรื่องร้องเรียนที่รับเข้าระบบ", total_cases)
    col2.metric("ช่วยเหลือสำเร็จแล้ว", closed_cases)
    col3.metric("กำลังดำเนินการภายใน", pending_cases)
    if st.button("📝 ยื่นเรื่องร้องเรียนออนไลน์"):
        st.info("กรุณาไปที่ Tab 'ระบบจัดการภายใน' เพื่อทำรายการค๊า")

with tab2:
    mode = st.radio("เลือกโหมดการใช้งาน:", ["ประชาชน (ยื่นเรื่อง)", "เจ้าหน้าที่ (แอดมิน/ผอ./ทนาย)"])
    
    # ==================== ฝั่งประชาชน (ยื่นเรื่อง) ====================
    if mode == "ประชาชน (ยื่นเรื่อง)":
        citizen_action = st.selectbox("เลือกบริการประชาชน:", ["📝 ยื่นเรื่องร้องเรียนใหม่", "🔍 ติดตาม/แก้ไขเคสที่ถูกตีกลับ"])
        
        if citizen_action == "📝 ยื่นเรื่องร้องเรียนใหม่":
            with st.form("citizen_form"):
                name = st.text_input("ชื่อ-นามสกุล")
                age = st.number_input("อายุ", min_value=0)
                job = st.text_input("อาชีพ")
                address = st.text_area("ที่อยู่")
                complaint = st.text_area("รายละเอียดปัญหา")
                if st.form_submit_button("ส่งเรื่อง"):
                    if name and complaint:
                        data.append({
                            "timestamp": str(datetime.datetime.now()), 
                            "citizen": {"name": name, "age": age, "job": job, "address": address}, 
                            "complaint": complaint, 
                            "status": "รอแอดมินสอบถาม", 
                            "admin_notes": "", 
                            "lawyer_analysis": "", 
                            "assigned_lawyer": "", 
                            "case_type": "รอระบุ"
                        })
                        save_data(data)
                        st.success("บันทึกข้อมูลเรียบร้อยค๊า!")
                        st.rerun()
                    else:
                        st.error("กรุณากรอกชื่อและรายละเอียดปัญหาด้วยค๊า")
                        
        elif citizen_action == "🔍 ติดตาม/แก้ไขเคสที่ถูกตีกลับ":
            st.write("### ค้นหาเคสของคุณเพื่อตรวจสอบสภานะและแก้ไขข้อมูล")
            search_name = st.text_input("พิมพ์ ชื่อ หรือ ชื่อร้าน ที่ใช้ยื่นเรื่องร้องเรียน:")
            
            if search_name:
                # ดึงเลข idx ประจำแถวออกมาเพื่อป้องกันปัญหากล่องฟอร์มซ้ำ (Duplicate Key)
                found_cases = [(idx, d) for idx, d in enumerate(data) if search_name.strip() in d["citizen"]["name"]]
                
                if found_cases:
                    for idx, target_case in found_cases:
                        current_status = target_case.get("status", "รอระบุ")
                        st.info(f"📌 เคสของคุณ: **{target_case['citizen']['name']}** | สถานะปัจจุบัน: **{current_status}**")
                        
                        if current_status == "ถูกตีกลับ/ขอข้อมูลเพิ่ม":
                            st.warning(f"⚠️ ข้อความแจ้งเตือนจากแอดมิน: {target_case.get('admin_notes', 'ไม่มีบันทึกข้อความ')}")
                            
                            with st.form(key=f"edit_form_{idx}"):
                                st.write("✏️ **แก้ไขรายละเอียดคำร้องของคุณด้านล่างนี้:**")
                                updated_complaint = st.text_area("รายละเอียดปัญหา (ปรับปรุงใหม่):", value=target_case["complaint"])
                                
                                if st.form_submit_button("ส่งข้อมูลแก้ไขใหม่อีกครั้ง"):
                                    target_case["complaint"] = updated_complaint
                                    target_case["status"] = "รอแอดมินสอบถาม"
                                    target_case["timestamp"] = str(datetime.datetime.now())
                                    
                                    save_data(data)
                                    st.success("แก้ไขข้อมูลสำเร็จและส่งเรื่องกลับไปยังระบบตรวจสอบเรียบร้อยแล้วค๊า!")
                                    st.rerun()
                        else:
                            st.write("เคสนี้อยู่ในขั้นตอนดำเนินงานของเจ้าหน้าที่อยู่แล้ว ไม่ต้องแก้ไขเพิ่มเติมนะจ๊ะ")
                else:
                    st.error("❌ ไม่พบข้อมูลคำร้องเรียนภายใต้ชื่อนี้ในระบบ กรุณาตรวจสอบการสะกดคำด้วยค๊า")

    # ==================== ฝั่งเจ้าหน้าที่ (แอดมิน/ผอ./ทนาย) ====================
    else:
        role = st.selectbox("เลือกบทบาท:", ["แอดมิน", "ผู้อำนวยการ", "ทนายความ"])
        
        if role == "แอดมิน":
            st.write("### รายการเรื่องร้องเรียนที่รอตรวจสอบ")
            admin_cases = [d for d in data if d["status"] == "รอแอดมินสอบถาม"]
            
            if not admin_cases:
                st.info("ตอนนี้ยังไม่มีเคสใหม่ที่รอตรวจสอบค๊า")
            
            for i, d in enumerate(data):
                if d["status"] == "รอแอดมินสอบถาม":
                    with st.expander(f"📋 เคสคุณ: {d['citizen']['name']} (อาชีพ: {d['citizen']['job']})"):
                        st.write(f"**รายละเอียดปัญหา:** {d['complaint']}")
                        st.write(f"**ที่อยู่:** {d['citizen']['address']}")
                        
                        notes = st.text_area("บันทึกเพิ่มเติมจากแอดมิน:", d["admin_notes"], key=f"n_{i}")
                        
                        btn_col1, btn_col2 = st.columns(2)
                        with btn_col1:
                            if st.button("👍 อนุมัติ (Approve) ส่งให้ ผอ.", key=f"app_{i}"):
                                d["admin_notes"] = notes
                                d["status"] = "รอผู้อำนวยการวิเคราะห์"
                                save_data(data)
                                st.success("อนุมัติและส่งต่อให้ ผอ. เรียบร้อยแล้วค๊า")
                                st.rerun()
                                
                        with btn_col2:
                            if st.button("↩️ ตีกลับ/ขอข้อมูลเพิ่ม", key=f"ret_{i}"):
                                d["admin_notes"] = notes
                                d["status"] = "ถูกตีกลับ/ขอข้อมูลเพิ่ม"
                                save_data(data)
                                st.warning("ตีกลับเคสเพื่อให้ประชาชนแก้ไขข้อมูลแล้วค๊า")
                                st.rerun()

        elif role == "ผู้อำนวยการ":
            for i, d in enumerate(data):
                if d["status"] == "รอผู้อำนวยการวิเคราะห์":
                    with st.expander(f"วิเคราะห์: {d['citizen']['name']}"):
                        an = st.text_area("ผลวิเคราะห์:", key=f"an{i}")
                        ty = st.selectbox("ประเภท:", ["แพ่ง", "อาญา", "ปกครอง"], key=f"ty{i}")
                        lw = st.text_input("ทนาย:", key=f"lw{i}")
                        if st.button("ส่งให้ทนาย", key=f"bs{i}"): 
                            d.update({"lawyer_analysis": an, "case_type": ty, "assigned_lawyer": lw, "status": "กำลังดำเนินการ"})
                            save_data(data)
                            st.rerun()
                elif d["status"] == "รอ ผอ. อนุมัติปิดเคส":
                    with st.expander(f"อนุมัติปิด: {d['citizen']['name']}"):
                        st.write(f"รายงานทนาย: {d.get('court_report')}")
                        if st.button("อนุมัติ", key=f"cl{i}"): 
                            d["status"] = "ปิดเคสแล้ว"
                            save_data(data)
                            st.rerun()
                            
        elif role == "ทนายความ":
            for i, d in enumerate(data):
                if d["status"] == "กำลังดำเนินการ":
                    with st.expander(f"คดีของคุณ: {d['citizen']['name']}"):
                        st.write(f"วิเคราะห์จาก ผอ.: {d['lawyer_analysis']}")
                        rpt = st.text_area("รายงาน:", key=f"rpt{i}")
                        if st.button("ส่งรายงาน", key=f"sr{i}"): 
                            d["court_report"] = rpt
                            d["status"] = "รอ ผอ. อนุมัติปิดเคส"
                            save_data(data)
                            st.rerun()