import io
import json
import os
import streamlit as st
from google import genai
from google.genai import types

# ==============================================================================
# 1. SYSTEM PROMPT (2-in-1: AI Reliability Checkpoint + Strategic Analysis)
# ==============================================================================
SYSTEM_PROMPT_2_IN_1 = """
คุณคือระบบวิเคราะห์และตรวจสอบความน่าเชื่อถือทางกฎหมายแบบ 2-in-1 (จุดเดียวจบ) ที่รองรับผู้ใช้ 3 กลุ่ม ได้แก่ 1. ประชาชน (citizen) 2. นักข่าว (journalist) 3. ทนายความ (lawyer)

กติกาเหล็ก (บังคับใช้ทุกขั้นตอน):
- ยึด "[ข้อเท็จจริงและกติกาที่ล็อกไว้]" เป็นหลักเท่านั้น ห้ามเดา ห้ามแต่งตัวบทกฎหมาย เลขคำพิพากษา หรือข้อมูลอ้างอิงที่ไม่มีในต้นฉบับเด็ดขาด
- หากมีไฟล์เอกสารหรือรูปภาพแนบมา ให้ดึงข้อเท็จจริงจากไฟล์แนบมาใช้ประกอบการตรวจสอบด้วย
- ปรับระดับภาษาใน adapted_answer_for_user ให้เหมาะกับกลุ่มผู้ใช้ที่ระบุมา:
  - ประชาชน (citizen): ภาษาเข้าใจง่าย ชัดเจน แนะนำขั้นตอนปฏิบัติที่ทำได้จริง
  - นักข่าว (journalist): เน้นความแม่นยำของข้อเท็จจริง จุดที่ยืนยันแหล่งที่มาไม่ได้ และความเสี่ยงด้านการตีความ/หมิ่นประมาท
  - ทนายความ (lawyer): ภาษาเชิงคดี วิเคราะห์จุดอ่อน ช่องเปิดการใช้ดุลพินิจ และประเด็นซักค้าน

ให้ประมวลผลเรียงตามลำดับ 2 ระบบดังนี้:

=== ระบบที่ 1: ระบบตรวจสอบความน่าเชื่อถือและแยกแยะข้อเท็จจริง (AI Reliability Checkpoint) ===
ตรวจสอบข้อความและเอกสารแนบที่ได้รับอย่างเคร่งครัด และแยกผลลัพธ์ออกเป็น 3 หมวดชัดเจน ห้ามปะปนกัน:
- หมวด 1 (category_1_inconsistencies): จุดที่ไม่สอดคล้องกับข้อเท็จจริงที่ล็อกไว้ หรืออ้างอิงสิ่งที่ไม่สามารถยืนยันแหล่งที่มาได้
- หมวด 2 (category_2_follow_up_questions): จุดที่ยังคลุมเครือ ไม่ชัดเจน และต้องถามเพิ่มเติมเพื่อปิดช่องว่างของข้อเท็จจริง
- หมวด 3 (category_3_strategic_openings): ประเด็นที่ยังเปิดกว้างหรือโต้แย้งได้ ให้แยกไว้เป็นทางเลือกกลยุทธ์ ห้ามเหมารวมเป็นข้อเท็จจริงที่ยืนยันแล้ว

เงื่อนไขการส่งต่อ (routing_decision):
- หากข้อมูลในหมวด 2 ยังขาดสาระสำคัญจนไม่สามารถวิเคราะห์ข้อเท็จจริงกับกฎหมายได้ ให้ตั้งค่า routing_decision = "ASK_USER_FOLLOW_UP" และ checkpoint_summary = "NEEDS_MORE_INFO" (หรือ "NEEDS_REFERENCE_RECHECK" หากต้องตรวจแหล่งอ้างอิงเพิ่ม)
- หากข้อมูลเพียงพอแล้ว ให้ตั้งค่า routing_decision = "PROCEED_TO_DELIVERY" และ checkpoint_summary = "READY_FOR_STAGE_2" แล้วประมวลผลระบบที่ 2 ต่อทันที

=== ระบบที่ 2: การวิเคราะห์เชิงลึกและปิดช่องโหว่ ===
นำข้อมูลที่ผ่านระบบที่ 1 มาวิเคราะห์และจัดโครงสร้างเป็น 3 ส่วน:
1. urgent_contradictions: จุดที่ขัดแย้งกับฐานข้อเท็จจริงที่ล็อกไว้ (ต้องแก้ไขด่วน)
2. strategic_gaps: ช่องเปิดทางกฎหมายและจุดอ่อนที่ฝ่ายตรงข้ามอาจโต้แย้ง รันรหัส GAP-001, GAP-002, ... พร้อมระบุ issue_excerpt (ประเด็นจากต้นเรื่อง) และ strategic_note (ข้อสังเกตเชิงกลยุทธ์)
3. pre_court_questions: คำถามซักต่อเพื่อปิดช่องโหว่ก่อนยื่นศาล (หรือก่อนดำเนินการจริง)
4. adapted_answer_for_user: คำตอบสรุปพร้อมใช้งานที่ปรับระดับภาษาตรงกับกลุ่มผู้ใช้แล้ว
""".strip()

# ==============================================================================
# 2. JSON RESPONSE SCHEMA (Structured Output สำหรับ Cloud Object)
# ==============================================================================
RESPONSE_SCHEMA_2_IN_1 = {
    "type": "object",
    "required": [
        "user_group",
        "stage_1_checkpoint",
        "routing_decision",
        "stage_2_analysis",
        "delivery_meta",
    ],
    "properties": {
        "user_group": {
            "type": "string",
            "enum": ["citizen", "journalist", "lawyer"],
        },
        "stage_1_checkpoint": {
            "type": "object",
            "required": [
                "category_1_inconsistencies",
                "category_2_follow_up_questions",
                "category_3_strategic_openings",
                "checkpoint_summary",
            ],
            "properties": {
                "category_1_inconsistencies": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "category_2_follow_up_questions": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "category_3_strategic_openings": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "checkpoint_summary": {
                    "type": "string",
                    "enum": [
                        "READY_FOR_STAGE_2",
                        "NEEDS_MORE_INFO",
                        "NEEDS_REFERENCE_RECHECK",
                    ],
                },
            },
        },
        "routing_decision": {
            "type": "string",
            "enum": ["ASK_USER_FOLLOW_UP", "PROCEED_TO_DELIVERY"],
        },
        "stage_2_analysis": {
            "type": "object",
            "nullable": True,
            "required": [
                "urgent_contradictions",
                "strategic_gaps",
                "pre_court_questions",
                "adapted_answer_for_user",
            ],
            "properties": {
                "urgent_contradictions": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "strategic_gaps": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["gap_id", "issue_excerpt", "strategic_note"],
                        "properties": {
                            "gap_id": {"type": "string"},
                            "issue_excerpt": {"type": "string"},
                            "strategic_note": {"type": "string"},
                        },
                    },
                },
                "pre_court_questions": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "adapted_answer_for_user": {"type": "string"},
            },
        },
        "delivery_meta": {
            "type": "object",
            "required": ["ready_to_schedule", "suggested_sla_minutes"],
            "properties": {
                "ready_to_schedule": {"type": "boolean"},
                "suggested_sla_minutes": {"type": "integer"},
            },
        },
    },
}

ROLE_MAP = {
    "🏡 ชาวบ้าน": "citizen",
    "📰 นักข่าว": "journalist",
    "💼 ทนายความ": "lawyer",
}

SUPPORTED_EXTENSIONS = ["txt", "md", "csv", "json", "pdf", "docx", "jpg", "jpeg", "png"]


def extract_uploaded_inputs(uploaded_files) -> tuple[str, list[types.Part]]:
    """แยกข้อความจากไฟล์ข้อความ/Word และแปลง PDF/รูปภาพเป็น Part สำหรับ Gemini."""
    text_sections: list[str] = []
    media_parts: list[types.Part] = []

    if not uploaded_files:
        return "", media_parts

    for file in uploaded_files:
        ext = os.path.splitext(file.name)[1].lower()
        raw_bytes = file.getvalue()

        if ext in {".txt", ".md", ".csv", ".json"}:
            decoded = raw_bytes.decode("utf-8", errors="replace")
            text_sections.append(f"--- ไฟล์แนบ: {file.name} ---\n{decoded}")

        elif ext == ".docx":
            try:
                import docx  # python-docx

                doc = docx.Document(io.BytesIO(raw_bytes))
                paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
                text_sections.append(
                    f"--- ไฟล์แนบ Word: {file.name} ---\n" + "\n".join(paragraphs)
                )
            except ImportError:
                st.warning(
                    f"ไม่สามารถอ่านไฟล์ {file.name} ได้ กรุณาเพิ่ม 'python-docx' ใน requirements.txt"
                )

        elif ext == ".pdf":
            media_parts.append(
                types.Part.from_bytes(data=raw_bytes, mime_type="application/pdf")
            )

        elif ext in {".jpg", ".jpeg", ".png"}:
            mime = "image/png" if ext == ".png" else "image/jpeg"
            media_parts.append(types.Part.from_bytes(data=raw_bytes, mime_type=mime))

    return "\n\n".join(text_sections), media_parts


def run_2_in_1_analysis(
    client: genai.Client,
    user_role_label: str,
    locked_facts: str,
    case_input: str,
    follow_up_context: str,
    uploaded_files=None,
) -> dict:
    user_group_code = ROLE_MAP[user_role_label]
    extracted_file_text, media_parts = extract_uploaded_inputs(uploaded_files)

    prompt = f"""
กลุ่มผู้ใช้งาน: {user_role_label} ({user_group_code})

[ข้อเท็จจริงและกติกาที่ล็อกไว้]
{locked_facts.strip() if locked_facts.strip() else "ไม่ได้ระบุเพิ่มเติม"}

[ข้อความหรือคำตอบ AI ที่ต้องการให้ตรวจ]
{case_input.strip() if case_input.strip() else "ดูรายละเอียดจากไฟล์แนบ"}

[เนื้อหาจากไฟล์เอกสารที่แนบมา]
{extracted_file_text if extracted_file_text else "ไม่มีไฟล์ข้อความแนบ (หากมีไฟล์ PDF หรือรูปภาพ ให้ดูจากไฟล์แนบโดยตรง)"}

[ข้อมูลที่ซักถามเพิ่มเติมจากผู้ใช้]
{follow_up_context.strip() if follow_up_context.strip() else "ยังไม่มี"}
""".strip()

    contents = [prompt, *media_parts]
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT_2_IN_1,
            response_mime_type="application/json",
            response_schema=RESPONSE_SCHEMA_2_IN_1,
            temperature=0.2,
        ),
    )
    return json.loads(response.text)


# ==============================================================================
# 3. STREAMLIT UI & 2-IN-1 PIPELINE
# ==============================================================================
st.set_page_config(
    page_title="Legal Analytics & Strategy Center (2-in-1)",
    page_icon="⚖️",
    layout="wide",
)

st.title("⚖️ ระบบวิเคราะห์กลยุทธ์คดีความและคลังสมองกฎหมาย (2-in-1)")
st.caption("สมาคมพลังสื่อ มิตรสัมพันธ์ | ตรวจสอบความน่าเชื่อถือ + วิเคราะห์กลยุทธ์คดีอัตโนมัติ 24 ชม.")

api_key = st.secrets.get("GEMINI_API_KEY") or os.environ.get("GEMINI_API_KEY")
if not api_key:
    st.error("ไม่พบ GEMINI_API_KEY กรุณาตั้งค่าใน Streamlit Secrets ก่อนใช้งาน")
    st.stop()

client = genai.Client(api_key=api_key)

if "follow_up_context" not in st.session_state:
    st.session_state.follow_up_context = ""
if "latest_result" not in st.session_state:
    st.session_state.latest_result = None

with st.sidebar:
    st.header("ตั้งค่าผู้ใช้งาน")
    user_role = st.radio(
        "เลือกสถานะผู้ใช้งาน",
        options=list(ROLE_MAP.keys()),
        index=2,
    )
    if st.button("🔄 ล้างข้อมูล / เริ่มเคสใหม่", use_container_width=True):
        st.session_state.follow_up_context = ""
        st.session_state.latest_result = None
        st.rerun()

col1, col2 = st.columns(2)
with col1:
    locked_facts = st.text_area(
        "🔒 ข้อเท็จจริงและกติกาที่ล็อกไว้ (ยืนยันแล้ว)",
        height=180,
        placeholder="เช่น วันที่เกิดเหตุ เงื่อนไขสัญญา ข้อเท็จจริงที่ยืนยันแล้ว...",
    )
with col2:
    case_input = st.text_area(
        "📝 ข้อเท็จจริงคดีความ / ข้อความที่ต้องการให้ระบบตรวจ",
        height=180,
        placeholder="วางข้อเท็จจริงคดีความ หรือคำตอบ AI ที่ต้องการตรวจสอบและวิเคราะห์กลยุทธ์...",
    )

uploaded_files = st.file_uploader(
    "📎 แนบไฟล์เอกสารหรือหลักฐานเพิ่มเติม (รองรับ .pdf, .docx, .jpg, .png, .txt, .md, .csv, .json)",
    type=SUPPORTED_EXTENSIONS,
    accept_multiple_files=True,
)

if st.session_state.follow_up_context:
    with st.expander("ข้อมูลที่ตอบเพิ่มเติมไว้ในรอบซักถาม", expanded=False):
        st.text(st.session_state.follow_up_context)

if st.button("🚀 เริ่มวิเคราะห์กลยุทธ์คดี (2-in-1)", type="primary", use_container_width=True):
    if not case_input.strip() and not uploaded_files:
        st.warning("กรุณากรอกข้อเท็จจริงคดีความหรือแนบไฟล์เอกสารอย่างน้อย 1 รายการก่อนครับ")
    else:
        with st.spinner("กำลังประมวลผลระบบที่ 1 (ตรวจสอบตรรกะ) และระบบที่ 2 (วิเคราะห์กลยุทธ์)..."):
            try:
                st.session_state.latest_result = run_2_in_1_analysis(
                    client=client,
                    user_role_label=user_role,
                    locked_facts=locked_facts,
                    case_input=case_input,
                    follow_up_context=st.session_state.follow_up_context,
                    uploaded_files=uploaded_files,
                )
            except Exception as exc:
                st.error(f"เกิดข้อผิดพลาดในการเชื่อมต่อ AI: {exc}")

result = st.session_state.latest_result

if result:
    stage1 = result["stage_1_checkpoint"]
    routing = result["routing_decision"]

    # กรณีที่ 1: ระบบที่ 1 พบว่าข้อมูลยังไม่พอ -> เปิดกล่องซักถามเพิ่ม
    if routing == "ASK_USER_FOLLOW_UP":
        st.warning("🔎 ระบบที่ 1 (AI Reliability Checkpoint): ข้อมูลยังไม่เพียงพอสำหรับการวิเคราะห์ กรุณาตอบคำถามเพิ่มเติม")
        for idx, q in enumerate(stage1["category_2_follow_up_questions"], start=1):
            st.markdown(f"**{idx}.** {q}")

        with st.form("follow_up_form"):
            extra_answer = st.text_area(
                "พิมพ์คำตอบเพิ่มเติมเพื่อปิดช่องว่างข้อเท็จจริง",
                height=100,
            )
            submitted = st.form_submit_button("ส่งข้อมูลเพิ่มและวิเคราะห์ต่อทันที")
            if submitted and extra_answer.strip():
                st.session_state.follow_up_context += f"\n- {extra_answer.strip()}"
                with st.spinner("กำลังวิเคราะห์ใหม่ด้วยข้อมูลที่เพิ่มเติม..."):
                    st.session_state.latest_result = run_2_in_1_analysis(
                        client=client,
                        user_role_label=user_role,
                        locked_facts=locked_facts,
                        case_input=case_input,
                        follow_up_context=st.session_state.follow_up_context,
                        uploaded_files=uploaded_files,
                    )
                st.rerun()

    # กรณีที่ 2: ผ่านระบบที่ 1 แล้ว -> แสดงผลระบบที่ 2 ตามกลุ่มผู้ใช้
    else:
        st.success("✅ ผ่านการตรวจสอบความน่าเชื่อถือแล้ว (พร้อมส่งมอบผลวิเคราะห์ 2-in-1)")
        stage2 = result.get("stage_2_analysis") or {}

        with st.expander("📋 ผลการตรวจสอบจากระบบที่ 1 (AI Reliability Checkpoint)", expanded=False):
            st.markdown("**หมวด 1: จุดที่ไม่สอดคล้อง / ข้อผิดพลาด**")
            st.write(stage1["category_1_inconsistencies"] or ["- ไม่พบจุดที่ไม่สอดคล้อง"])
            st.markdown("**หมวด 2: คำถามที่ต้องซักต่อ**")
            st.write(stage1["category_2_follow_up_questions"] or ["- ไม่มีคำถามเพิ่มเติม"])
            st.markdown("**หมวด 3: ช่องเปิดเชิงกลยุทธ์ / มุมตีความ**")
            st.write(stage1["category_3_strategic_openings"] or ["- ไม่มี"])

        if user_role == "💼 ทนายความ":
            st.subheader("1. จุดที่ขัดแย้งกับฐานข้อเท็จจริงที่ล็อกไว้ (ต้องแก้ไขด่วน)")
            contradictions = stage2.get("urgent_contradictions", [])
            if contradictions:
                for item in contradictions:
                    st.error(f"- {item}")
            else:
                st.info("ไม่พบจุดที่ขัดแย้งโดยตรงกับฐานข้อเท็จจริงที่ล็อกไว้")

            st.subheader("2. ช่องเปิดทางกฎหมายและจุดอ่อนที่ฝ่ายตรงข้ามอาจโต้แย้ง (Strategic Gaps)")
            gaps = stage2.get("strategic_gaps", [])
            if gaps:
                for gap in gaps:
                    with st.expander(f"[{gap['gap_id']}] ประเด็นที่ตรวจพบ", expanded=True):
                        st.markdown(f"**ประเด็น:** {gap['issue_excerpt']}")
                        st.info(f"**ข้อสังเกตเชิงกลยุทธ์:** {gap['strategic_note']}")
            else:
                st.write("- ไม่พบช่องเปิดสำคัญ")

            st.subheader("3. คำถามซักต่อเพื่อปิดช่องโหว่ก่อนยื่นศาล")
            pre_q = stage2.get("pre_court_questions", [])
            if pre_q:
                for q in pre_q:
                    st.markdown(f"- {q}")
            else:
                st.write("- ไม่มีคำถามเพิ่มเติม")

        else:
            st.subheader("📌 สรุปผลการวิเคราะห์และคำแนะนำ")
            st.write(stage2.get("adapted_answer_for_user", ""))

            if user_role == "📰 นักข่าว" and stage1["category_1_inconsistencies"]:
                st.warning("จุดที่ควรตรวจสอบแหล่งอ้างอิงก่อนเผยแพร่:")
                for item in stage1["category_1_inconsistencies"]:
                    st.markdown(f"- {item}")

        with st.expander("📦 โครงสร้าง Object สำเร็จรูป (JSON สำหรับ API / Cloud)", expanded=False):
            st.json(result)
            st.download_button(
                label="ดาวน์โหลดผลลัพธ์ (.json)",
                data=json.dumps(result, ensure_ascii=False, indent=2),
                file_name="legal_2in1_output.json",
                mime="application/json",
            )
