"""Plant-only workflow navigation labels; stage progress never discards source state."""
import streamlit as st

STEPS=['Select format','Upload','Vendor preview','Pick from vendor','Edit picked content','Page 1','Price & commercial terms','Agreement terms','Download']

# Workspace stages after the vendor preview, in flow order: (mode, step label).
WORKSPACE_FLOW=[('pick','Pick from vendor'),('edit','Edit picked content'),('cover','Page 1'),
                ('price','Price & commercial terms'),('agreement','Agreement terms'),('download','Download')]


def step_number(label):
    return STEPS.index(label)+1


def render_steps(current):
    st.caption('  ›  '.join(f'**{i+1}. {name}**' if i==current else f'{i+1}. {name}' for i,name in enumerate(STEPS)))
