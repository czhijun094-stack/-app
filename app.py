import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import io

# --- 1. 环境初始化 ---
plt.switch_backend('Agg') 

st.set_page_config(page_title="电子锯开料系统-余料版", layout="wide")
st.title("📟 电子锯开料排版系统 (含余料统计)")

# --- 2. 侧边栏参数 ---
with st.sidebar:
    st.header("⚙️ 锯机参数")
    margin = st.number_input("四周修边 (mm)", value=5)
    kerf = st.number_input("锯路损耗 (mm)", value=3)
    SHEET_L, SHEET_W = 2440, 1220
    st.divider()
    st.info("提示：余料尺寸已扣除修边及锯路损耗。")

# --- 3. 数据输入表格 ---
st.subheader("1. 录入开料清单")
if 'data' not in st.session_state:
    st.session_state.data = pd.DataFrame([
        {"编号": "1", "长度": 1200, "宽度": 600, "数量": 2},
        {"编号": "2", "长度": 800, "宽度": 400, "数量": 4},
    ])

input_df = st.data_editor(st.session_state.data, num_rows="dynamic", use_container_width=True)
if len(input_df) > 0:
    input_df["编号"] = [str(i+1) for i in range(len(input_df))]

# --- 4. 算法逻辑 ---
def calculate_cutting(df, l_max, w_max, m, k):
    all_parts = []
    for _, row in df.iterrows():
        for _ in range(int(row["数量"])):
            all_parts.append({"id": row["编号"], "l": row["长度"], "w": row["宽度"]})
    
    all_parts.sort(key=lambda x: x['w'], reverse=True)
    
    sheets = []
    parts_left = all_parts[:]
    while parts_left:
        current_sheet = []
        curr_y = m
        temp_parts = parts_left[:]
        
        while temp_parts and curr_y + temp_parts[0]['w'] <= w_max - m:
            strip_w = temp_parts[0]['w']
            curr_x, strip_items = m, []
            next_parts = []
            for p in temp_parts:
                if p['w'] <= strip_w and curr_x + p['l'] <= l_max - m:
                    strip_items.append({"pos": (curr_x, curr_y), "dim": (p['l'], p['w']), "id": p['id']})
                    curr_x += p['l'] + k
                else:
                    next_parts.append(p)
            
            # 计算该分条末端的余料长度
            # 最后一个零件后的剩余长度 = (总长 - 修边) - 当前位置
            strip_rem_l = (l_max - m) - (curr_x - k) if curr_x > m else (l_max - 2*m)
            
            current_sheet.append({
                "strip_w": strip_w, 
                "items": strip_items,
                "rem_l": max(0, strip_rem_l)
            })
            curr_y += strip_w + k
            temp_parts = next_parts
            
        # 计算整张板侧边的余料宽度
        sheet_rem_w = (w_max - m) - (curr_y - k) if curr_y > m else (w_max - 2*m)
        
        sheets.append({
            "strips": current_sheet,
            "rem_w": max(0, sheet_rem_w)
        })
        parts_left = temp_parts
        if len(sheets) > 30: break
    return sheets

# --- 5. 绘图与余料展示 ---
if st.button("🚀 生成开料图纸与余料单", type="primary"):
    results = calculate_cutting(input_df, SHEET_L, SHEET_W, margin, kerf)
    
    if results:
        st.success(f"📊 计算完成：共需 {len(results)} 张板材")
        
        for idx, sheet_data in enumerate(results):
            st.write("---")
            st.write(f"### 第 {idx+1} 张板材图纸")
            
            fig, ax = plt.subplots(figsize=(12, 6))
            ax.add_patch(patches.Rectangle((0, 0), SHEET_L, SHEET_W, facecolor='#f8f9fa', edgecolor='black'))
            ax.add_patch(patches.Rectangle((margin, margin), SHEET_L-2*margin, SHEET_W-2*margin, fill=False, edgecolor='red', ls='--'))
            
            for strip in sheet_data["strips"]:
                for it in strip['items']:
                    ax.add_patch(patches.Rectangle(it['pos'], it['dim'][0], it['dim'][1], facecolor='#e3f2fd', edgecolor='#1976d2'))
                    ax.text(it['pos'][0]+it['dim'][0]/2, it['pos'][1]+it['dim'][1]/2, 
                            it['id'], ha='center', va='center', fontsize=15, weight='bold', color='blue')

            ax.set_xlim(-50, SHEET_L + 50)
            ax.set_ylim(-50, SHEET_W + 50)
            ax.set_aspect('equal')
            ax.axis('off')
            st.pyplot(fig)
            plt.close(fig)

            # --- 余料统计表格 ---
            c1, c2 = st.columns(2)
            with c1:
                st.warning(f"📐 **本张板侧边余料**：\n\n **{int(SHEET_L - 2*margin)} x {int(sheet_data['rem_w'])} mm**")
                st.caption("(这是切完所有条子后剩下的长条)")
            
            with c2:
                st.info("📏 **各分条末端余料：**")
                rem_list = []
                for i, s in enumerate(sheet_data["strips"]):
                    if s['rem_l'] > 10: # 只有大于10mm的才统计
                        rem_list.append({"分条": i+1, "余料尺寸": f"{int(s['rem_l'])} x {int(s['strip_w'])} mm"})
                if rem_list:
                    st.table(rem_list)
                else:
                    st.write("无显著末端余料")
