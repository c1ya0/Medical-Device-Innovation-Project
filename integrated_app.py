# streamlit run risk_eval/integrated_app_v2.py
# required packages: streamlit, plotly, numpy, pandas, fpdf
# functional optimization of v1

import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
import numpy as np
from datetime import datetime, timedelta
import pandas as pd
import styles
from logic import calculate_risk, create_population_chart, create_pdf, HAS_FPDF

# --- 設定頁面配置（必須在第一次 st 調用之前）---
st.set_page_config(
    page_title="RadShield AI: 整合版病患風險管理系統 v2",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- 載入自定義 CSS ---
st.markdown(styles.load_css(), unsafe_allow_html=True)
st.markdown("""
    <style>
    /* 移除此處的 CSS，統一由 styles.py 管理 */
    </style>
""", unsafe_allow_html=True)

# 確保頁面有內容顯示
st.markdown("")  # 空行，確保頁面開始渲染

# --- 初始化 Session State ---
if 'epro_history' not in st.session_state:
    st.session_state.epro_history = []
if 'current_patient_id' not in st.session_state:
    st.session_state.current_patient_id = None

# --- UI Helper Functions ---
def create_risk_gauge(score, title, subtitle=""):
    """
    創建儀表板圖表 (Gauge Chart) - 視覺優化版
    """
    # 決定指針顏色 (根據分數)
    if score < 30: 
        bar_color = "#10b981" # Green
        current_color = "rgba(16, 185, 129, 0.25)"
    elif score < 60: 
        bar_color = "#f59e0b" # Amber
        current_color = "rgba(245, 158, 11, 0.25)"
    else: 
        bar_color = "#ef4444" # Red
        current_color = "rgba(239, 68, 68, 0.25)"

    fig = go.Figure(go.Indicator(
        mode = "gauge+number",
        value = score,
        number = {'suffix': "%", 'valueformat': ".0f", 'font': {'size': 42, 'color': '#1f2937', 'family': 'Manrope, Arial, sans-serif'}}, 
        domain = {'x': [0, 1], 'y': [0, 1]},
        gauge = {
            'axis': {
                'range': [0, 100],
                'tickwidth': 1,
                'tickcolor': "#94a3b8",
                'tickmode': 'array',
                'tickvals': [0, 15, 30, 45, 60, 75, 90, 100],
                'tickfont': {'size': 13, 'color': '#94a3b8', 'family': 'Inter, sans-serif'},
                'tickangle': 0
            },
            'bar': {'color': bar_color, 'thickness': 0.2}, # 指針變細一點
            'bgcolor': "white",
            'borderwidth': 0, # 移除邊框，更現代
            'steps': [
                {'range': [0, 30], 'color': "#dcfce7"},   # 實色淺綠 (Tailwind green-100)
                {'range': [30, 60], 'color': "#fef3c7"},  # 實色淺橘 (Tailwind amber-100)
                {'range': [60, 100], 'color': "#fee2e2"}  # 實色淺紅 (Tailwind red-100)
            ],
            'threshold': {
                'line': {'color': "#991b1b", 'width': 3}, # 深紅色警戒線
                'thickness': 0.8, # 稍微突出
                'value': 60
            }
        }
    ))
    
    # 移除 Pie 圖裝飾環，保持簡潔

    # 構建標題 HTML
    title_html = f"<span style='font-size: 20px; font-weight: bold; color: #1e40af'>{title}</span><br><span style='font-size: 14px; color: #64748b'>{subtitle}</span>"

    fig.update_layout(
        height=340, # 增加高度以容納標題
        width=430,
        margin=dict(l=40,r=40,t=90,b=80), # 增加頂部邊距
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        font={'family': 'Manrope, Arial, sans-serif'},
        title={
            'text': title_html,
            'y': 0.9,
            'x': 0.5,
            'xanchor': 'center',
            'yanchor': 'top'
        }
    )
    return fig

# --- 初始化變數 ---
p_name = "陳大明 (Chen, Da-Ming)"
p_name_en = "Chen, Da-Ming"
p_id = "P-2024-089"
p_age = 68
p_birthday = datetime(1956, 5, 15)
c_diabetes = False
c_ibd = False
c_anticoag = False
c_smoking = False
g_atm = False
g_nbn = False
g_lig4 = False
g_lig1 = False
g_pcna = False
g_rev3l = False
g_polh = False
g_xpc = False
d_v70 = 18
d_v50 = 35
modality_multiplier = 1.0

# --- 側邊欄導航與輸入 ---
with st.sidebar:
    # 使用 Markdown 來設置藍色背景下的白色標題
    # 使用負 margin-top 將標題向上移動，縮短與收合按鈕的距離
    # 放大字體並向上移動
    st.markdown("""
    <h1 style='color: #ffffff; font-weight: 700; margin-bottom: 0.5rem; margin-top: -2.5rem; font-size: 1.75rem;'>🛡️ RadShield</h1>
    """, unsafe_allow_html=True)
    
    # 模式選擇
    mode = st.radio(
        "選擇模式",
        ["臨床決策支援", "病患回饋量表(ePRO)"],
        key="mode_selector",
        label_visibility="collapsed"
    )
    
    st.markdown("---")
    
    if mode == "臨床決策支援":
        st.header("Patient Info")
        
        with st.expander("1. Clinical Profile", expanded=False):
            p_name = st.text_input("Patient Name", "陳大明 (Chen, Da-Ming)")
            p_name_en = "Chen, Da-Ming" if "Chen" in p_name else "Patient-001" 
            p_id = st.text_input("Patient ID", "P-2024-089")
            # p_age = st.number_input("Age", 40, 90, 68)
            # p_birthday = st.date_input("Date of Birth", datetime(1956, 5, 15))
            
            st.markdown("<div style='margin: 0.3rem 0; border-top: 1px solid rgba(255,255,255,0.25);'></div>", unsafe_allow_html=True)
            st.subheader("Risk Factors")
            c_diabetes = st.checkbox("糖尿病 (Diabetes)")
            c_ibd = st.checkbox("發炎性腸病 (IBD)")
            c_anticoag = st.checkbox("使用抗凝血劑 (Anticoagulants)")
            c_smoking = st.checkbox("吸菸史 (Smoking History)")

        with st.expander("2. Radiogenomics Panel", expanded=False):
            col_g1, col_g2 = st.columns(2)
            with col_g1:
                g_atm = st.checkbox("ATM")
                g_nbn = st.checkbox("NBN")
                g_lig1 = st.checkbox("LIG1")
                g_lig4 = st.checkbox("LIG4")
            with col_g2:
                g_pcna = st.checkbox("PCNA")
                g_rev3l = st.checkbox("REV3L")
                g_polh = st.checkbox("POLH")
                g_xpc = st.checkbox("XPC")

        with st.expander("3. Dosimetry (DVH)", expanded=False):
            # 治療模式選擇
            modality_option = st.selectbox(
                "治療模式 (Treatment Modality)",
                ["VMAT (Standard)", "IMRT", "Proton Therapy"]
            )
            modality_map = {
                "VMAT (Standard)": 1.0,
                "IMRT": 1.0,
                "Proton Therapy": 0.5
            }
            modality_multiplier = modality_map[modality_option]
            # st.warning("Concept 3: DVH Constraints")
            d_v70 = st.slider("Rectum V70 (%)", 0, 40, 18)
            d_v50 = st.slider("Rectum V50 (%)", 0, 80, 35)
    else:
        # 病患存活照護模式
        st.header("病患回饋量表(ePRO)")
        patient_id = st.text_input("Patient ID", value=st.session_state.current_patient_id or "P-2024-089")
        st.session_state.current_patient_id = patient_id

# --- 主畫面 ---
if mode == "臨床決策支援":
    # 整合資料
    patient_data = {
        'name': p_name,
        'name_en': p_name_en,
        'id': p_id,
        'ibd': c_ibd,
        'diabetes': c_diabetes,
        'anticoagulants': c_anticoag,
        'atm_mutation': g_atm,
        'nbn_mutation': g_nbn,
        'lig1_mutation': g_lig1,
        'lig4_mutation': g_lig4,
        'pcna_mutation': g_pcna,
        'rev3l_mutation': g_rev3l,
        'polh_mutation': g_polh,
        'xpc_mutation': g_xpc,
        'rectum_v70': d_v70,
        'rectum_v50': d_v50,
        'age': p_age,
        'modality': modality_multiplier
    }
    
    # 執行風險運算
    risk_result = calculate_risk(patient_data)
    
    # 主畫面 UI（藍色主題）
    st.markdown(f"""
    <h1 style='color: #1e40af; font-weight: 700; margin-bottom: 0.5rem;'>Patient: {p_name}</h1>
    <p style='color: #64748b; font-size: 1.15rem;'><strong>ID:</strong> {p_id} | <strong>Date of Birth:</strong> {p_birthday.strftime('%Y/%m/%d')}</p>
    """, unsafe_allow_html=True)
    
    tab1, tab2, tab3, tab4 = st.tabs(["📊 Risk Dashboard", "📈 Population Study", "🧬 Analysis Detail", "📄 Decision Report"])
    
    # Tab 1: Dashboard (Optimization 1: Gauge Charts)
    with tab1:
        col1, col2 = st.columns([1,1], gap="large")
        with col1:
            st.markdown("<div class='gauge-wrapper'>", unsafe_allow_html=True)
            st.plotly_chart(create_risk_gauge(risk_result['acute_score'], "急性風險 (Acute)", "治療期間 ~ 3個月內"), use_container_width=False, key="acute_gauge")
            st.markdown("</div>", unsafe_allow_html=True)
        with col2:
            st.markdown("<div class='gauge-wrapper'>", unsafe_allow_html=True)
            st.plotly_chart(create_risk_gauge(risk_result['chronic_score'], "慢性風險 (Chronic)", "治療後 6個月以上"), use_container_width=False, key="chronic_gauge")
            st.markdown("</div>", unsafe_allow_html=True)
        
        st.markdown("<div style='margin-top: -1.5rem; margin-bottom: 1rem; border-top: 1px solid #e2e8f0;'></div>", unsafe_allow_html=True)
        
        # CDS 區塊視覺優化
        st.subheader("💡 Clinical Decision Support (CDS)")
        
        if risk_result['recommendations']:
            for rec in risk_result['recommendations']:
                # 使用自定義 HTML 樣式取代單調的 st.warning/error
                if "SpaceOAR" in rec or "V70" in rec:
                    st.markdown(f"""
                    <div style="background-color: #fee2e2; border-left: 5px solid #dc2626; padding: 15px; border-radius: 5px; margin-bottom: 10px;">
                        <p style="color: #991b1b; margin: 0; font-weight: 600;">🛑 警示：{rec}</p>
                    </div>
                    """, unsafe_allow_html=True)
                else:
                    st.markdown(f"""
                    <div style="background-color: #fef3c7; border-left: 5px solid #d97706; padding: 15px; border-radius: 5px; margin-bottom: 10px;">
                        <p style="color: #92400e; margin: 0; font-weight: 600;">⚠️ 建議：{rec}</p>
                    </div>
                    """, unsafe_allow_html=True)
        else:
            st.markdown("""
            <div style="background-color: #dcfce7; border-left: 5px solid #16a34a; padding: 15px; border-radius: 5px;">
                <p style="color: #166534; margin: 0; font-weight: 600;">✅ 低風險：目前評估為低風險，建議維持標準治療計畫。</p>
            </div>
            """, unsafe_allow_html=True)
    
    # Tab 2: Population Study
    with tab2:
        st.subheader("族群風險定位 (Population Study)")
        st.caption("圖表顯示該患者相對於院內 1,200 例攝護腺癌放療患者的風險分佈位置")
        
        pop_chart = create_population_chart(risk_result['overall_score'])
        st.plotly_chart(pop_chart, use_container_width=True)
        
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Model Confidence", "87.4%")
        with col2:
            st.metric("Population Size", "1,200")
        with col3:
            st.metric("Patient Position", f"{risk_result['overall_score']:.1f}")
    
    # Tab 3: Analysis
    with tab3:
        # 頂部標題區塊
        st.markdown("""
        <div style='background: linear-gradient(135deg, #1e40af 0%, #3b82f6 100%); 
                    padding: 1.5rem; 
                    border-radius: 12px; 
                    margin-bottom: 2rem;
                    box-shadow: 0 4px 6px rgba(0,0,0,0.1);'>
            <h2 style='color: #ffffff; margin: 0; font-size: 1.75rem; font-weight: 700; display: flex; align-items: center; gap: 0.75rem;'>
                🧬 Risk Radar : Multi-dimensional Risk Evaluation
            </h2>
            <p style='color: rgba(255,255,255,0.9); margin: 0.5rem 0 0 0; font-size: 1rem;'>綜合評估患者在各風險維度的表現</p>
        </div>
        """, unsafe_allow_html=True)
        
        # 主內容區：雷達圖 + 風險因子卡片
        col_chart, col_text = st.columns([2.2, 1], gap="large")
        
        with col_chart:
            categories = ['Dosimetry', 'Genomics', 'Comorbidities', 'Meds', 'Age']
            values = [
                min(d_v70 * 3, 100),
                90 if (g_atm or g_lig4 or g_rev3l or g_polh) else 20,
                80 if (c_ibd or c_diabetes) else 20,
                80 if c_anticoag else 10,
                70 if p_age > 75 else 40
            ]
            # 確保 Radar Plot 閉合
            categories = categories + [categories[0]]
            values = values + [values[0]]
            
            # 計算風險等級顏色
            max_value = max(values[:-1]) if len(values) > 1 else 0
            if max_value < 30:
                primary_color = '#10b981'  # Green
                fill_color = 'rgba(16, 185, 129, 0.25)'
            elif max_value < 60:
                primary_color = '#f59e0b'  # Amber
                fill_color = 'rgba(245, 158, 11, 0.25)'
            else:
                primary_color = '#ef4444'  # Red
                fill_color = 'rgba(239, 68, 68, 0.25)'
            
            fig = go.Figure()
            fig.add_trace(go.Scatterpolar(
                r=values, 
                theta=categories, 
                fill='toself', 
                name='Risk Profile', 
                line_color=primary_color,
                fillcolor=fill_color,
                line_width=4,
                marker=dict(
                    size=10,
                    color=primary_color,
                    line=dict(width=2, color='#ffffff')
                )
            ))
            
            # 添加風險區域參考線
            for threshold in [30, 60]:
                threshold_values = [threshold] * (len(categories))
                fig.add_trace(go.Scatterpolar(
                    r=threshold_values,
                    theta=categories,
                    fill='none',
                    line=dict(
                        color='#94a3b8' if threshold == 30 else '#f59e0b',
                        width=1.5,
                        dash='dash'
                    ),
                    showlegend=False,
                    hoverinfo='skip'
                ))
            
            fig.update_layout(
                polar=dict(
                    radialaxis=dict(
                        visible=True, 
                        range=[0, 100],
                        gridcolor='#e2e8f0',
                        linecolor='#cbd5e1',
                        tickmode='linear',
                        tick0=0,
                        dtick=20,
                        tickfont=dict(size=11, color='#64748b', family='Inter, sans-serif'),
                        ticklen=6,
                        tickwidth=1
                    ),
                    angularaxis=dict(
                        tickfont=dict(size=15, color='#1e293b', family='Inter, Arial, sans-serif', weight='bold'),
                        linecolor='#cbd5e1',
                        linewidth=2
                    ),
                    bgcolor='rgba(248, 250, 252, 0.5)',
                    gridshape='linear'
                ), 
                showlegend=False, 
                height=500,
                margin=dict(l=60, r=60, t=20, b=60),
                plot_bgcolor='rgba(0,0,0,0)',
                paper_bgcolor='rgba(0,0,0,0)',
                font=dict(color='#1e293b', family='Inter, sans-serif')
            )
            
            st.plotly_chart(fig, use_container_width=True, config={'displayModeBar': False})
        
        with col_text:
            # 風險因子卡片區塊
            st.markdown("""
            <div style='background: linear-gradient(135deg, #f8fafc 0%, #ffffff 100%); 
                        border: 2px solid #e2e8f0; 
                        border-radius: 16px; 
                        padding: 0.75rem; 
                        box-shadow: 0 4px 12px rgba(0,0,0,0.08);
                        margin-bottom: 1rem;'>
                <h3 style='color: #1e40af; margin: 0 0 0.5rem 0; font-size: 1.25rem; font-weight: 700; display: flex; align-items: center; gap: 0.5rem;'>
                    ⚠️ 主要風險因子
                </h3>
            </div>
            """, unsafe_allow_html=True)
            
            if risk_result['drivers']:
                for idx, driver in enumerate(risk_result['drivers'], 1):
                    # 根據風險等級決定顏色
                    if any(keyword in driver for keyword in ['V70', '高劑量', 'High']):
                        risk_color = '#ef4444'
                        risk_bg = '#fee2e2'
                        icon = '🔴'
                    elif any(keyword in driver for keyword in ['基因', 'Genomics', '突變']):
                        risk_color = '#f59e0b'
                        risk_bg = '#fef3c7'
                        icon = '🟡'
                    else:
                        risk_color = '#3b82f6'
                        risk_bg = '#dbeafe'
                        icon = '🔵'
                    
                    st.markdown(f"""
                    <div style='background: {risk_bg}; 
                                border-left: 4px solid {risk_color}; 
                                border-radius: 8px; 
                                padding: 1rem; 
                                margin-bottom: 0.75rem;
                                box-shadow: 0 2px 4px rgba(0,0,0,0.05);'>
                        <div style='display: flex; align-items: center; gap: 0.5rem;'>
                            <span style='font-size: 1.25rem;'>{icon}</span>
                            <p style='color: {risk_color}; margin: 0; font-weight: 600; font-size: 0.95rem;'>{driver}</p>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
            else:
                st.markdown("""
                <div style='background: #dcfce7; 
                            border-left: 4px solid #10b981; 
                            border-radius: 8px; 
                            padding: 1.5rem; 
                            text-align: center;
                            box-shadow: 0 2px 4px rgba(0,0,0,0.05);'>
                    <div style='font-size: 2rem; margin-bottom: 0.5rem;'>✅</div>
                    <p style='color: #166534; margin: 0; font-weight: 600; font-size: 1rem;'>無顯著風險因子</p>
                    <p style='color: #15803d; margin: 0.5rem 0 0 0; font-size: 0.85rem; opacity: 0.8;'>目前評估為低風險狀態</p>
                </div>
                """, unsafe_allow_html=True)
            
            # 風險評分摘要卡片
            st.markdown("<div style='margin-top: 1.5rem;'></div>", unsafe_allow_html=True)
            st.markdown(f"""
            <div style='background: linear-gradient(135deg, #1e40af 0%, #3b82f6 100%); 
                        border-radius: 12px; 
                        padding: 1.25rem; 
                        box-shadow: 0 4px 12px rgba(30, 64, 175, 0.2);'>
                <h4 style='color: #ffffff; margin: 0 0 0.75rem 0; font-size: 0.9rem; font-weight: 600; opacity: 0.9;'>風險評分摘要</h4>
                <div style='display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.5rem;'>
                    <span style='color: rgba(255,255,255,0.9); font-size: 0.85rem;'>急性風險</span>
                    <span style='color: #ffffff; font-weight: 700; font-size: 1.1rem;'>{risk_result['acute_score']:.0f}%</span>
                </div>
                <div style='display: flex; justify-content: space-between; align-items: center;'>
                    <span style='color: rgba(255,255,255,0.9); font-size: 0.85rem;'>慢性風險</span>
                    <span style='color: #ffffff; font-weight: 700; font-size: 1.1rem;'>{risk_result['chronic_score']:.0f}%</span>
                </div>
            </div>
            """, unsafe_allow_html=True)
    
    # Tab 4: Report
    with tab4:
        st.header("Clinical Report Preview")
        
        # 準備預設的 Markdown 報告內容
        default_report_markdown = f"""# RadShield AI - Patient Risk Report
**Patient:** {patient_data['name']} ({patient_data['id']})
**Date:** {datetime.now().strftime('%Y-%m-%d')}

## Risk Assessment
- **Acute Toxicity Risk:** {risk_result['acute_level']} (Score: {risk_result['acute_score']:.1f})
- **Late Toxicity Risk:** {risk_result['chronic_level']} (Score: {risk_result['chronic_score']:.1f})

## Identified Risk Drivers
{chr(10).join(['- ' + d for d in risk_result['drivers']] if risk_result['drivers'] else ['- No significant drivers'])}

## Optimization Recommendations
{chr(10).join(['- ' + r for r in risk_result['recommendations']] if risk_result['recommendations'] else ['- Maintain Standard of Care'])}

---
*Generated by RadShield AI Prototype*
"""
        
        # 允許醫師編輯報告內容
        st.caption("您可以在下方編輯報告內容，完成後點擊生成 PDF")
        edited_report = st.text_area("Edit Report Content", value=default_report_markdown, height=400, label_visibility="collapsed")
        
        st.markdown("---")
        
        # PDF 下載按鈕
        st.subheader("Download")
        if HAS_FPDF:
            if 'pdf_generated' not in st.session_state:
                st.session_state.pdf_generated = False
            if 'pdf_bytes' not in st.session_state:
                st.session_state.pdf_bytes = None
            
            if st.button("Generate PDF Report", key="generate_pdf"):
                try:
                    # 這裡我們還是使用 logic.py 中的 create_pdf，它接受 patient_data 和 risk_result
                    # 若要支援編輯過的 Markdown 轉 PDF 會需要修改 create_pdf 邏輯
                    # 為了保持簡化，我們暫時維持結構化數據的 PDF 生成，但這裡展示了如何讓使用者編輯文字版本
                    st.session_state.pdf_bytes = create_pdf(patient_data, risk_result)
                    st.session_state.pdf_generated = True
                    st.success("✅ PDF 報告已生成！請點擊下方按鈕下載。")
                except Exception as e:
                    st.error(f"❌ 生成 PDF 時發生錯誤：{str(e)}")
                    st.session_state.pdf_generated = False
            
            if st.session_state.pdf_generated and st.session_state.pdf_bytes:
                st.download_button(
                    label="📥 Download PDF to EMR",
                    data=st.session_state.pdf_bytes,
                    file_name=f"RadShield_Report_{p_id}.pdf",
                    mime="application/pdf",
                    key="download_pdf"
                )
        else:
            st.warning("⚠️ 未安裝 'fpdf' 套件，僅提供純文字下載。")
            st.download_button(
                label="📥 Download Text Report",
                data=edited_report, # 下載編輯過的內容
                file_name=f"RadShield_Report_{p_id}.txt",
                mime="text/plain",
                key="download_txt"
            )

else:
    # 病患存活照護模式
    st.markdown("""
    <h1 style='color: #1e40af; font-weight: 700; margin-bottom: 0.5rem;'>病患回饋量表(ePRO)</h1>
    """, unsafe_allow_html=True)
    
    tab1, tab2 = st.tabs(["📝 症狀回報 (ePRO)", "📊 歷史趨勢"])
    
    with tab1:
        # 重新設計的 ePRO 表單 UI/UX
        with st.form("epro_form"):
            # 標題區域 - 更現代化的設計
            st.markdown("""
            <div style='background: linear-gradient(135deg, #1e40af 0%, #3b82f6 100%); 
                        padding: 1.5rem; 
                        border-radius: 12px; 
                        margin-bottom: 2rem;
                        box-shadow: 0 4px 6px rgba(0,0,0,0.1);'>
                <h2 style='color: #ffffff; margin: 0; font-size: 1.5rem; font-weight: 700; display: flex; align-items: center; gap: 0.5rem;'>
                    📋 今日症狀回報
                </h2>
                <p style='color: rgba(255,255,255,0.9); margin: 0.5rem 0 0 0; font-size: 0.95rem;'>請填寫您今日的症狀狀況，幫助醫療團隊了解您的恢復情況</p>
            </div>
            """, unsafe_allow_html=True)
            
            # 2x2 排列布局
            # 第一行：直腸出血 | 疼痛指數
            row1_col1, row1_col2 = st.columns(2, gap="large")
            
            with row1_col1:
                # 問題 1: 直腸出血 - 卡片式設計
                st.markdown("""
                <div class='epro-question-card' style='background: #ffffff; 
                            border: 2px solid #e2e8f0; 
                            border-radius: 12px; 
                            padding: 1rem; 
                            margin-bottom: 1rem;
                            box-shadow: 0 2px 4px rgba(0,0,0,0.05);'>
                    <div style='display: flex; align-items: center; justify-content: space-between; margin-bottom: 0.75rem;'>
                        <div style='display: flex; align-items: center; gap: 0.75rem;'>
                            <div style='background: #fee2e2; width: 40px; height: 40px; border-radius: 10px; display: flex; align-items: center; justify-content: center; font-size: 1.5rem;'>🩸</div>
                            <h3 style='color: #1e293b; margin: 0; font-size: 1.15rem; font-weight: 700;'>是否有排便出血？</h3>
                        </div>
                        <p style='color: #64748b; font-size: 0.9rem; margin: 0;'>記得留意排便狀況</p>
                    </div>
                </div>
                """, unsafe_allow_html=True)
                # Radio button 選項 - 改進的視覺設計
                bleeding = st.radio(
                    "",
                    ["無", "輕微(衛生紙)", "嚴重(滴血)"],
                    key="bleeding",
                    horizontal=True
                )
            
            with row1_col2:
                # 疼痛指數 - 卡片式設計
                st.markdown("""
                <div class='epro-question-card' style='background: #ffffff; 
                            border: 2px solid #e2e8f0; 
                            border-radius: 12px; 
                            padding: 1rem; 
                            margin-bottom: 1rem;
                            box-shadow: 0 2px 4px rgba(0,0,0,0.05);'>
                    <div style='display: flex; align-items: center; justify-content: space-between; margin-bottom: 0.75rem;'>
                        <div style='display: flex; align-items: center; gap: 0.75rem;'>
                            <div style='background: #fef3c7; width: 40px; height: 40px; border-radius: 10px; display: flex; align-items: center; justify-content: center; font-size: 1.5rem;'>😣</div>
                            <h3 style='color: #1e293b; margin: 0; font-size: 1.15rem; font-weight: 700;'>疼痛指數</h3>
                        </div>
                        <p style='color: #64748b; font-size: 0.9rem; margin: 0;'>0 = 無痛，10 = 最痛</p>
                    </div>
                </div>
                """, unsafe_allow_html=True)
                pain = st.slider(
                    "",
                    0, 10, 0,
                    key="pain_slider"
                )
            
            # 第二行：排便急迫感 | 今日排便次數
            row2_col1, row2_col2 = st.columns(2, gap="large")
            
            with row2_col1:
                # 排便急迫感 - 卡片式設計
                st.markdown("""
                <div class='epro-question-card' style='background: #ffffff; 
                            border: 2px solid #e2e8f0; 
                            border-radius: 12px; 
                            padding: 1rem; 
                            margin-bottom: 1rem;
                            box-shadow: 0 2px 4px rgba(0,0,0,0.05);'>
                    <div style='display: flex; align-items: center; justify-content: space-between; margin-bottom: 0.75rem;'>
                        <div style='display: flex; align-items: center; gap: 0.75rem;'>
                            <div style='background: #dbeafe; width: 40px; height: 40px; border-radius: 10px; display: flex; align-items: center; justify-content: center; font-size: 1.5rem;'>⚡</div>
                            <h3 style='color: #1e293b; margin: 0; font-size: 1.15rem; font-weight: 700;'>排便急迫感</h3>
                        </div>
                        <p style='color: #64748b; font-size: 0.9rem; margin: 0;'>0 = 完全沒有，10 = 非常嚴重</p>
                    </div>
                </div>
                """, unsafe_allow_html=True)
                urgency = st.slider(
                    "",
                    0, 10, 0,
                    key="urgency_slider"
                )
            
            with row2_col2:
                # 今日排便次數 - 卡片式設計
                st.markdown("""
                <div class='epro-question-card' style='background: #ffffff; 
                            border: 2px solid #e2e8f0; 
                            border-radius: 12px; 
                            padding: 1rem; 
                            margin-bottom: 1rem;
                            box-shadow: 0 2px 4px rgba(0,0,0,0.05);'>
                    <div style='display: flex; align-items: center; justify-content: space-between; margin-bottom: 0.75rem;'>
                        <div style='display: flex; align-items: center; gap: 0.75rem;'>
                            <div style='background: #dcfce7; width: 40px; height: 40px; border-radius: 10px; display: flex; align-items: center; justify-content: center; font-size: 1.5rem;'>🚽</div>
                            <h3 style='color: #1e293b; margin: 0; font-size: 1.15rem; font-weight: 700;'>今日排便次數</h3>
                        </div>
                        <p style='color: #64748b; font-size: 0.9rem; margin: 0;'>請輸入您今日的排便次數</p>
                    </div>
                </div>
                """, unsafe_allow_html=True)
                frequency = st.number_input(
                    "",
                    min_value=0,
                    max_value=20,
                    value=1,
                    key="frequency_input"
                )
            
            # 提交按鈕 - 更突出的設計
            st.markdown("<div style='margin-top: 2rem;'></div>", unsafe_allow_html=True)
            submitted = st.form_submit_button(
                "📤 提交回報", 
                type="primary", 
                use_container_width=True
            )
            
            if submitted:
                epro_entry = {
                    'date': datetime.now().strftime('%Y-%m-%d %H:%M'),
                    'bleeding': bleeding,
                    'urgency': urgency,
                    'pain': pain,
                    'frequency': frequency,
                    'patient_id': st.session_state.current_patient_id
                }
                st.session_state.epro_history.append(epro_entry)
                st.success("✅ 資料已同步至醫療團隊")
                
                # 風險警示邏輯
                if pain >= 7 or bleeding == "嚴重(滴血)":
                    st.warning("⚠️ 偵測到高風險症狀，建議提早安排大腸直腸科轉診")
    
    with tab2:
        st.subheader("近期症狀趨勢")
        
        if len(st.session_state.epro_history) > 0:
            # 準備圖表數據
            df = pd.DataFrame(st.session_state.epro_history)
            df['date'] = pd.to_datetime(df['date'])
            df = df.sort_values('date')
            
            # 疼痛趨勢圖（藍色主題）
            fig_pain = px.line(
                df, 
                x='date', 
                y='pain',
                title='疼痛指數趨勢',
                labels={'pain': '疼痛指數', 'date': '日期'}
            )
            fig_pain.update_traces(
                line_color='#2563eb', 
                line_width=3,
                marker_color='#3b82f6',
                marker_size=8
            )
            fig_pain.update_layout(
                plot_bgcolor='white',
                paper_bgcolor='white',
                font=dict(color='#1e293b'),
                xaxis=dict(gridcolor='#e2e8f0'),
                yaxis=dict(gridcolor='#e2e8f0')
            )
            st.plotly_chart(fig_pain, use_container_width=True)
            
            # 急迫感趨勢圖（深藍色虛線）
            fig_urgency = px.line(
                df, 
                x='date', 
                y='urgency',
                title='排便急迫感趨勢',
                labels={'urgency': '急迫感', 'date': '日期'}
            )
            fig_urgency.update_traces(
                line_color='#1e40af', 
                line_width=3, 
                line_dash='dash',
                marker_color='#3b82f6',
                marker_size=8
            )
            fig_urgency.update_layout(
                plot_bgcolor='white',
                paper_bgcolor='white',
                font=dict(color='#1e293b'),
                xaxis=dict(gridcolor='#e2e8f0'),
                yaxis=dict(gridcolor='#e2e8f0')
            )
            st.plotly_chart(fig_urgency, use_container_width=True)
            
            # 顯示歷史記錄表格
            st.subheader("歷史記錄")
            display_df = df[['date', 'bleeding', 'pain', 'urgency', 'frequency']].copy()
            st.dataframe(display_df, use_container_width=True)
        else:
            st.info("尚無歷史記錄，請先提交症狀回報")
    
    # 自我照護建議
    st.markdown("---")
    st.subheader("推薦閱讀 (個人化衛教)")
    
    col1, col2 = st.columns(2)
    
    with col1:
        with st.expander("🥗 低渣飲食指南", expanded=False):
            st.markdown("""
            **適合目前有輕微腹瀉症狀的您，減少腸道刺激。**
            
            - 避免高纖維食物（全麥、堅果、種子）
            - 選擇白米、白麵包、去皮水果
            - 避免辛辣、油炸食物
            - 少量多餐，細嚼慢嚥
            """)
    
    with col2:
        with st.expander("💊 益生菌補充", expanded=False):
            st.markdown("""
            **最新的研究顯示特定菌株有助於黏膜修復。**
            
            - 建議使用含 Lactobacillus 和 Bifidobacterium 的產品
            - 每日補充，持續至少 4-6 週
            - 與抗生素間隔 2 小時服用
            - 選擇有臨床實證的菌株
            """)

