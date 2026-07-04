import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
import google.generativeai as genai
import json
import os
from datetime import datetime, date, timedelta
import warnings
warnings.filterwarnings('ignore')

st.set_page_config(
    page_title="Study Timetable Generator",
    page_icon="📅",
    layout="wide"
)

st.title("📅 AI Study Timetable Generator")
st.markdown("Generate personalized study schedules "
            "based on your subjects, exams and habits.")
st.markdown("---")

try:
    api_key = st.secrets["GEMINI_API_KEY"]
except:
    api_key = st.sidebar.text_input(
        "Gemini API Key (optional):",
        type="password",
        placeholder="For AI-powered scheduling"
    )

# Constants
DAYS = ["Monday", "Tuesday", "Wednesday",
        "Thursday", "Friday", "Saturday", "Sunday"]

DIFFICULTY_COLORS = {
    "Easy":   "#2ecc71",
    "Medium": "#f39c12",
    "Hard":   "#e74c3c"
}

STUDY_TECHNIQUES = {
    "Pomodoro":      "25 min study + 5 min break",
    "Spaced Rep":    "Review at increasing intervals",
    "Active Recall": "Test yourself without looking",
    "Mind Mapping":  "Visual concept connections",
    "Feynman":       "Explain concept simply"
}

if 'subjects' not in st.session_state:
    st.session_state.subjects = []
if 'timetable' not in st.session_state:
    st.session_state.timetable = {}

def generate_ai_timetable(
    subjects, hours_per_day, exam_date,
    study_style, api_key
):
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel('gemini-1.5-flash')

    subjects_info = "\n".join([
        f"- {s['name']}: difficulty={s['difficulty']}, "
        f"current score={s['score']}%, "
        f"priority={s['priority']}"
        for s in subjects
    ])

    days_until_exam = (exam_date - date.today()).days

    prompt = f"""You are an expert academic advisor.
Create a detailed study timetable for a student.

Student Profile:
- Available hours per day: {hours_per_day}
- Days until exam: {days_until_exam}
- Study style preference: {study_style}
- Subjects:
{subjects_info}

Rules:
1. Allocate more time to harder and lower-scoring subjects
2. Include short breaks between sessions
3. Vary subjects each day to avoid burnout
4. Include revision sessions close to exam date
5. Don't schedule more than {hours_per_day} hours per day

Generate a 7-day study plan.

Return ONLY this JSON structure:
{{
  "weekly_plan": {{
    "Monday": [
      {{"subject": "...", "duration": 60,
        "topic": "...", "technique": "..."}}
    ],
    "Tuesday": [...],
    "Wednesday": [...],
    "Thursday": [...],
    "Friday": [...],
    "Saturday": [...],
    "Sunday": [...]
  }},
  "study_tips": ["tip1", "tip2", "tip3"],
  "focus_areas": {{"subject_name": "reason"}}
}}

Duration is in minutes. Keep it realistic."""

    response = model.generate_content(prompt)
    return response.text

def parse_ai_response(text):
    try:
        clean = text.strip()
        if clean.startswith('```'):
            lines = clean.split('\n')
            clean = '\n'.join(lines[1:-1])
        return json.loads(clean)
    except:
        return None

def generate_local_timetable(subjects,
                              hours_per_day,
                              days=7):
    if not subjects:
        return {}

    total_minutes = hours_per_day * 60
    timetable = {}

    # Weight subjects by priority and difficulty
    weights = []
    for s in subjects:
        diff_w = {'Easy': 1, 'Medium': 2,
                  'Hard': 3}[s['difficulty']]
        prio_w = {'Low': 1, 'Medium': 2,
                  'High': 3}[s['priority']]
        score_w = max(1, (100 - s['score']) / 20)
        weights.append(
            diff_w * prio_w * score_w)

    total_w = sum(weights)
    allocs  = [
        max(30, int(w/total_w * total_minutes))
        for w in weights
    ]

    techniques = list(STUDY_TECHNIQUES.keys())

    for day_idx in range(days):
        day  = DAYS[day_idx]
        sessions = []
        remaining = total_minutes

        # Rotate subjects with different emphasis
        day_subjects = subjects.copy()
        offset = day_idx % max(len(subjects), 1)
        day_subjects = (
            day_subjects[offset:] +
            day_subjects[:offset]
        )

        for i, s in enumerate(day_subjects):
            if remaining <= 0:
                break
            alloc = min(allocs[
                subjects.index(s)], remaining, 90)
            if alloc < 20:
                continue
            sessions.append({
                'subject':   s['name'],
                'duration':  alloc,
                'topic':     f"{s['name']} — "
                             f"{'Theory' if day_idx % 2 == 0 else 'Practice'}",
                'technique': techniques[
                    (i + day_idx) % len(techniques)]
            })
            remaining -= alloc

        timetable[day] = sessions

    return timetable

# Sidebar
st.sidebar.header("⚙️ Settings")
hours_per_day = st.sidebar.slider(
    "Study hours per day:", 1, 12, 6)
exam_date = st.sidebar.date_input(
    "Exam/Deadline date:",
    date.today() + timedelta(days=14))
study_style = st.sidebar.selectbox(
    "Study style:",
    ["Balanced", "Intensive Morning",
     "Evening Focus", "Weekend Heavy"])
show_breaks = st.sidebar.checkbox(
    "Show break reminders", value=True)

days_left = (exam_date - date.today()).days
if days_left > 0:
    st.sidebar.markdown("---")
    st.sidebar.metric("Days until exam", days_left)
    urgency = (
        "🔴 Critical" if days_left < 7 else
        "🟡 Moderate" if days_left < 14 else
        "🟢 Comfortable"
    )
    st.sidebar.markdown(f"**Urgency:** {urgency}")

# Tabs
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📚 Add Subjects",
    "📅 Generate Timetable",
    "📊 Study Analytics",
    "⏱️ Focus Timer",
    "💡 Study Tips"
])

# Tab 1 — Add Subjects
with tab1:
    st.markdown("### 📚 Your Subjects")

    with st.form("add_subject"):
        col1, col2 = st.columns(2)
        with col1:
            sub_name = st.text_input(
                "Subject name:",
                placeholder="e.g. Data Structures")
            difficulty = st.selectbox(
                "Difficulty:",
                ["Easy", "Medium", "Hard"])
            priority = st.selectbox(
                "Priority:",
                ["Low", "Medium", "High"])
        with col2:
            current_score = st.slider(
                "Current understanding (%):",
                0, 100, 50)
            topics = st.text_area(
                "Key topics to cover:",
                placeholder="Arrays, Linked Lists, "
                            "Trees, Graphs...",
                height=100)

        add_btn = st.form_submit_button(
            "➕ Add Subject", type="primary")

        if add_btn and sub_name.strip():
            st.session_state.subjects.append({
                'name':       sub_name.strip(),
                'difficulty': difficulty,
                'priority':   priority,
                'score':      current_score,
                'topics':     topics
            })
            st.success(
                f"✅ Added {sub_name}!")

    # Pre-fill CSE subjects
    if st.button("🎓 Load CSE Subjects"):
        st.session_state.subjects = [
            {'name': 'Data Structures',
             'difficulty': 'Hard', 'priority': 'High',
             'score': 55, 'topics': 'Arrays, Trees, Graphs'},
            {'name': 'DBMS',
             'difficulty': 'Medium', 'priority': 'High',
             'score': 60, 'topics': 'SQL, Normalization, Transactions'},
            {'name': 'Operating Systems',
             'difficulty': 'Hard', 'priority': 'Medium',
             'score': 45, 'topics': 'Processes, Memory, Scheduling'},
            {'name': 'Computer Networks',
             'difficulty': 'Medium', 'priority': 'Medium',
             'score': 65, 'topics': 'TCP/IP, Routing, Protocols'},
            {'name': 'Machine Learning',
             'difficulty': 'Hard', 'priority': 'High',
             'score': 70, 'topics': 'Algorithms, Neural Nets, Evaluation'},
        ]
        st.success("✅ CSE subjects loaded!")
        st.rerun()

    if st.session_state.subjects:
        st.markdown("### 📋 Your Subject List")

        for i, s in enumerate(
            st.session_state.subjects
        ):
            col1, col2, col3, col4, col5 = \
                st.columns([3, 2, 2, 2, 1])
            col1.markdown(f"**{s['name']}**")
            col2.markdown(
                f"<span style='color:"
                f"{DIFFICULTY_COLORS[s['difficulty']]}'>"
                f"{s['difficulty']}</span>",
                unsafe_allow_html=True)
            col3.markdown(f"Priority: {s['priority']}")
            col4.progress(s['score'] / 100)
            if col5.button("🗑️", key=f"del_{i}"):
                st.session_state.subjects.pop(i)
                st.rerun()

        if st.button("🗑️ Clear All Subjects"):
            st.session_state.subjects = []
            st.rerun()

# Tab 2 — Generate
with tab2:
    st.markdown("### 📅 Generate Your Timetable")

    if not st.session_state.subjects:
        st.warning(
            "Add subjects first in the "
            "'Add Subjects' tab!")
    else:
        col1, col2 = st.columns(2)

        with col1:
            if st.button(
                "🤖 Generate with AI (Gemini)",
                type="primary",
                use_container_width=True
            ):
                if api_key:
                    with st.spinner(
                        "🤖 AI is building your "
                        "personalized schedule..."
                    ):
                        raw = generate_ai_timetable(
                            st.session_state.subjects,
                            hours_per_day,
                            exam_date,
                            study_style,
                            api_key)
                        result = parse_ai_response(raw)

                    if result and \
                            'weekly_plan' in result:
                        st.session_state.timetable = \
                            result['weekly_plan']

                        if result.get('study_tips'):
                            st.markdown(
                                "#### 💡 AI Tips")
                            for tip in result[
                                'study_tips'
                            ]:
                                st.markdown(
                                    f"• {tip}")

                        if result.get('focus_areas'):
                            st.markdown(
                                "#### 🎯 Focus Areas")
                            for sub, reason in \
                                    result[
                                        'focus_areas'
                                    ].items():
                                st.markdown(
                                    f"**{sub}:** "
                                    f"{reason}")
                        st.success(
                            "✅ AI timetable generated!")
                    else:
                        st.error(
                            "AI response error. "
                            "Using local generator.")
                        st.session_state.timetable = \
                            generate_local_timetable(
                                st.session_state
                                .subjects,
                                hours_per_day)
                else:
                    st.warning(
                        "No API key — using "
                        "local generator instead.")
                    st.session_state.timetable = \
                        generate_local_timetable(
                            st.session_state.subjects,
                            hours_per_day)
                    st.success(
                        "✅ Timetable generated!")

        with col2:
            if st.button(
                "⚡ Quick Generate (No AI)",
                use_container_width=True
            ):
                st.session_state.timetable = \
                    generate_local_timetable(
                        st.session_state.subjects,
                        hours_per_day)
                st.success(
                    "✅ Timetable generated!")

        # Display timetable
        if st.session_state.timetable:
            st.markdown("---")
            st.markdown("### 📅 Your Weekly Schedule")

            for day in DAYS:
                sessions = st.session_state\
                    .timetable.get(day, [])
                if sessions:
                    total_min = sum(
                        s['duration']
                        for s in sessions)
                    st.markdown(
                        f"#### 📆 {day} "
                        f"({total_min//60}h "
                        f"{total_min%60}m)")

                    for s in sessions:
                        sub_data = next(
                            (sub for sub in
                             st.session_state.subjects
                             if sub['name'] ==
                             s['subject']),
                            {'difficulty': 'Medium'})
                        diff   = sub_data.get(
                            'difficulty', 'Medium')
                        color  = DIFFICULTY_COLORS[
                            diff]

                        col1, col2, col3, col4 = \
                            st.columns([3, 2, 2, 2])
                        col1.markdown(
                            f"<span style='color:"
                            f"{color}'>●</span> "
                            f"**{s['subject']}**",
                            unsafe_allow_html=True)
                        col2.markdown(
                            f"⏱️ {s['duration']} min")
                        col3.markdown(
                            f"🎯 {s.get('technique','')}")
                        col4.markdown(
                            f"📝 {s.get('topic','')}"
                            f"[:30]")

                    if show_breaks:
                        st.caption(
                            "☕ Take a 10 min break "
                            "after each session")
                else:
                    st.markdown(
                        f"#### 😴 {day} — Rest Day")

            # Export as CSV
            st.markdown("---")
            rows = []
            for day, sessions in \
                    st.session_state.timetable.items():
                for s in sessions:
                    rows.append({
                        'Day':       day,
                        'Subject':   s['subject'],
                        'Duration':  f"{s['duration']} min",
                        'Topic':     s.get('topic', ''),
                        'Technique': s.get(
                            'technique', '')
                    })
            if rows:
                tt_df  = pd.DataFrame(rows)
                csv    = tt_df.to_csv(index=False)
                st.download_button(
                    "⬇️ Download Timetable CSV",
                    csv,
                    "study_timetable.csv",
                    "text/csv")

# Tab 3 — Analytics
with tab3:
    st.markdown("### 📊 Study Analytics")

    if not st.session_state.subjects:
        st.info("Add subjects first!")
    else:
        df_sub = pd.DataFrame(
            st.session_state.subjects)

        col1, col2 = st.columns(2)

        with col1:
            fig = px.bar(
                df_sub,
                x='name', y='score',
                title='Current Understanding by Subject',
                color='difficulty',
                color_discrete_map=
                    DIFFICULTY_COLORS,
                labels={'name': 'Subject',
                        'score': 'Score (%)'}
            )
            fig.update_layout(
                height=350,
                template='plotly_white',
                xaxis_tickangle=-30)
            st.plotly_chart(
                fig, use_container_width=True)

        with col2:
            # Radar chart of subject readiness
            fig2 = go.Figure(go.Scatterpolar(
                r=df_sub['score'].tolist() +
                  [df_sub['score'].iloc[0]],
                theta=df_sub['name'].tolist() +
                      [df_sub['name'].iloc[0]],
                fill='toself',
                fillcolor='rgba(52,152,219,0.2)',
                line=dict(color='#3498db', width=2)
            ))
            fig2.update_layout(
                polar=dict(radialaxis=dict(
                    range=[0, 100])),
                title='Subject Readiness Radar',
                height=350,
                showlegend=False
            )
            st.plotly_chart(
                fig2, use_container_width=True)

        # Priority vs difficulty matrix
        st.markdown("#### 🎯 Priority × Difficulty Matrix")
        prio_map = {'Low': 1, 'Medium': 2, 'High': 3}
        diff_map = {'Easy': 1, 'Medium': 2, 'Hard': 3}

        df_sub['prio_num'] = df_sub['priority'].map(
            prio_map)
        df_sub['diff_num'] = df_sub['difficulty'].map(
            diff_map)

        fig3 = px.scatter(
            df_sub,
            x='diff_num', y='prio_num',
            text='name', size='score',
            color='score',
            color_continuous_scale='RdYlGn',
            title='Focus Matrix '
                  '(top-right = study most)',
            labels={
                'diff_num': 'Difficulty (1=Easy, 3=Hard)',
                'prio_num': 'Priority (1=Low, 3=High)'
            }
        )
        fig3.update_traces(
            textposition='top center',
            textfont_size=11)
        fig3.update_layout(
            height=400,
            template='plotly_white',
            xaxis=dict(tickvals=[1, 2, 3],
                       ticktext=['Easy', 'Medium',
                                 'Hard']),
            yaxis=dict(tickvals=[1, 2, 3],
                       ticktext=['Low', 'Med', 'High'])
        )
        st.plotly_chart(
            fig3, use_container_width=True)

        if st.session_state.timetable:
            st.markdown("#### ⏱️ Time Allocation")
            time_by_sub = {}
            for sessions in \
                    st.session_state.timetable.values():
                for s in sessions:
                    time_by_sub[s['subject']] = \
                        time_by_sub.get(
                            s['subject'], 0) + \
                        s['duration']

            fig4 = px.pie(
                values=list(time_by_sub.values()),
                names=list(time_by_sub.keys()),
                title='Weekly Study Time Distribution'
            )
            fig4.update_layout(height=350)
            st.plotly_chart(
                fig4, use_container_width=True)

# Tab 4 — Focus Timer
with tab4:
    st.markdown("### ⏱️ Pomodoro Focus Timer")

    st.components.v1.html("""
    <div style="font-family: monospace;
                text-align: center;
                padding: 20px;
                background: #0d1117;
                border-radius: 12px;
                color: white">
      <h2 style="color:#2ecc71">🍅 Pomodoro Timer</h2>
      <div id="timer" style="font-size:4rem;
                             color:#58a6ff;
                             margin:20px 0">25:00</div>
      <div id="phase" style="color:#f39c12;
                             margin-bottom:20px">
        Study Phase</div>
      <button onclick="startTimer()"
        style="padding:10px 30px;
               background:#2ecc71; color:#000;
               border:none; border-radius:8px;
               font-size:1rem; cursor:pointer;
               margin:5px">▶ Start</button>
      <button onclick="pauseTimer()"
        style="padding:10px 30px;
               background:#f39c12; color:#000;
               border:none; border-radius:8px;
               font-size:1rem; cursor:pointer;
               margin:5px">⏸ Pause</button>
      <button onclick="resetTimer()"
        style="padding:10px 30px;
               background:#e74c3c; color:#fff;
               border:none; border-radius:8px;
               font-size:1rem; cursor:pointer;
               margin:5px">↺ Reset</button>
      <div id="count" style="margin-top:15px;
                             color:#95a5a6">
        Completed: 0 pomodoros</div>
    </div>

    <script>
    let totalSec = 25 * 60;
    let remaining = totalSec;
    let isBreak = false;
    let running = false;
    let interval = null;
    let completed = 0;

    function updateDisplay() {
      const m = Math.floor(remaining / 60);
      const s = remaining % 60;
      document.getElementById('timer').textContent =
        String(m).padStart(2,'0') + ':' +
        String(s).padStart(2,'0');
    }

    function startTimer() {
      if (running) return;
      running = true;
      interval = setInterval(() => {
        remaining--;
        updateDisplay();
        if (remaining <= 0) {
          clearInterval(interval);
          running = false;
          if (!isBreak) {
            completed++;
            document.getElementById('count')
              .textContent =
              'Completed: ' + completed +
              ' pomodoro' + (completed>1?'s':'');
            isBreak = true;
            remaining = 5 * 60;
            document.getElementById('phase')
              .textContent = '☕ Break Time!';
            document.getElementById('phase')
              .style.color = '#2ecc71';
          } else {
            isBreak = false;
            remaining = 25 * 60;
            document.getElementById('phase')
              .textContent = '📚 Study Phase';
            document.getElementById('phase')
              .style.color = '#f39c12';
          }
          updateDisplay();
          startTimer();
        }
      }, 1000);
    }

    function pauseTimer() {
      clearInterval(interval);
      running = false;
    }

    function resetTimer() {
      clearInterval(interval);
      running = false;
      isBreak = false;
      remaining = 25 * 60;
      document.getElementById('phase')
        .textContent = '📚 Study Phase';
      document.getElementById('phase')
        .style.color = '#f39c12';
      updateDisplay();
    }
    </script>
    """, height=300)

    st.markdown("---")
    st.markdown("#### 🎯 Study Techniques")
    for name, desc in STUDY_TECHNIQUES.items():
        st.markdown(f"**{name}:** {desc}")

# Tab 5 — Tips
with tab5:
    st.markdown("### 💡 Evidence-Based Study Tips")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("""
        #### 🧠 Memory & Retention
        - **Spaced repetition** beats cramming
          every time — review at day 1, 3, 7, 21
        - **Active recall** (testing yourself) is
          2x more effective than re-reading
        - **Sleep** consolidates memory —
          never sacrifice it for study
        - **Interleaving** subjects improves
          long-term retention vs blocked practice

        #### ⏰ Time Management
        - Study in 25-45 min focused blocks
        - 10 min break between blocks
        - Hardest subject first when energy is high
        - Review previous day's notes for 5 mins
          before each new session
        """)

    with col2:
        st.markdown("""
        #### 📖 Subject-Specific Tips

        **Data Structures / Algorithms:**
        Solve 1 problem daily on LeetCode.
        Draw data structures on paper first.

        **Mathematics / Statistics:**
        Practice derivations by hand.
        Don't just read — solve examples.

        **Theory Subjects (OS, Networks):**
        Make 1-page summaries per chapter.
        Draw diagrams for every process.

        **ML / AI:**
        Implement algorithms from scratch once.
        Understand the math behind models.

        #### 🎯 Exam Strategy
        - Past papers > textbook reading
        - Mark high-weightage topics first
        - Time yourself on mock tests
        - Identify weak areas 1 week before
        """)

    # Study schedule recommendation
    st.markdown("---")
    st.markdown("#### ⏰ Optimal Study Windows")
    windows_df = pd.DataFrame({
        'Time Window': [
            '6–9 AM', '9–12 PM',
            '2–5 PM', '7–10 PM', '11 PM+'
        ],
        'Brain State': [
            'Peak focus (best for hard topics)',
            'High energy (problem solving)',
            'Post-lunch dip (light review)',
            'Good recall (practice problems)',
            'Avoid (poor retention, hurts sleep)'
        ],
        'Recommended For': [
            'Math, Coding, Hard concepts',
            'New topics, Theory',
            'Flashcards, Light reading',
            'Practice questions, Revision',
            'Rest and sleep!'
        ]
    })
    st.dataframe(windows_df,
                 use_container_width=True,
                 hide_index=True)

st.markdown("---")
st.markdown(
    "Built by **Jyotiraditya** | "
    "AI Study Timetable Generator | "
    "Powered by Gemini + Evidence-based scheduling"
)