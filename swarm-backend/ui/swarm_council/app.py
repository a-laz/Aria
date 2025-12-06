"""
Swarm Council - Demo Viewer

Main Streamlit application for visualizing the AI agent swarm in action.
Displays real-time event streams, statistics, and agent reasoning.
"""

import sys
from pathlib import Path

# Add project root to path for imports
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

import streamlit as st
from datetime import datetime

# Page configuration - must be first Streamlit command
st.set_page_config(
    page_title="Swarm Council",
    page_icon="🐝",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Import components and services
from ui.swarm_council.services.event_store import get_event_store
from ui.swarm_council.services.kafka_stream import get_kafka_service, KafkaStreamService
from ui.swarm_council.components.event_stream import render_event_stream
from ui.swarm_council.components.statistics import render_statistics
from ui.swarm_council.components.agent_reasoning import render_agent_reasoning
from ui.swarm_council.components.demo_controls import render_demo_controls


# Custom CSS for styling
def apply_custom_styles():
    st.markdown("""
        <style>
        /* Main header styling */
        .main-header {
            background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
            padding: 1.5rem;
            border-radius: 10px;
            margin-bottom: 1rem;
            border: 1px solid #e94560;
        }
        
        .main-header h1 {
            color: #e94560;
            margin: 0;
            font-family: 'JetBrains Mono', monospace;
        }
        
        .main-header p {
            color: #a0a0a0;
            margin: 0.5rem 0 0 0;
        }
        
        /* Event card styling */
        .event-card {
            background: #1a1a2e;
            border-radius: 8px;
            padding: 1rem;
            margin: 0.5rem 0;
            border-left: 4px solid;
        }
        
        .event-card.intro_request { border-left-color: #4A90D9; }
        .event-card.decision { border-left-color: #50C878; }
        .event-card.vote { border-left-color: #9B59B6; }
        .event-card.audit { border-left-color: #95A5A6; }
        
        /* Stat card styling */
        .stat-card {
            background: linear-gradient(135deg, #16213e 0%, #1a1a2e 100%);
            border-radius: 10px;
            padding: 1rem;
            text-align: center;
            border: 1px solid #2a2a4e;
        }
        
        .stat-value {
            font-size: 2rem;
            font-weight: bold;
            color: #e94560;
        }
        
        .stat-label {
            color: #a0a0a0;
            font-size: 0.9rem;
        }
        
        /* Score gauge styling */
        .score-gauge {
            display: inline-block;
            width: 60px;
            height: 60px;
            border-radius: 50%;
            text-align: center;
            line-height: 60px;
            font-weight: bold;
            font-size: 1.2rem;
        }
        
        .score-high { background: linear-gradient(135deg, #50C878 0%, #2ecc71 100%); color: white; }
        .score-medium { background: linear-gradient(135deg, #F39C12 0%, #f1c40f 100%); color: white; }
        .score-low { background: linear-gradient(135deg, #E74C3C 0%, #c0392b 100%); color: white; }
        
        /* Sidebar styling */
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #1a1a2e 0%, #16213e 100%);
        }
        
        /* Button styling */
        .stButton > button {
            background: linear-gradient(135deg, #e94560 0%, #c73e54 100%);
            color: white;
            border: none;
            border-radius: 5px;
            padding: 0.5rem 1rem;
            font-weight: bold;
        }
        
        .stButton > button:hover {
            background: linear-gradient(135deg, #ff6b6b 0%, #e94560 100%);
        }
        
        /* Hide Streamlit branding */
        #MainMenu {visibility: hidden;}
        footer {visibility: hidden;}
        
        /* Connection status indicator */
        .status-indicator {
            display: inline-block;
            width: 10px;
            height: 10px;
            border-radius: 50%;
            margin-right: 0.5rem;
        }
        
        .status-connected { background: #50C878; }
        .status-disconnected { background: #E74C3C; }
        .status-connecting { background: #F39C12; }
        </style>
    """, unsafe_allow_html=True)


def initialize_session_state():
    """Initialize Streamlit session state variables."""
    if "auto_refresh" not in st.session_state:
        st.session_state.auto_refresh = True
    
    if "refresh_interval" not in st.session_state:
        st.session_state.refresh_interval = 3
    
    if "event_filter" not in st.session_state:
        st.session_state.event_filter = "All"
    
    if "kafka_connected" not in st.session_state:
        st.session_state.kafka_connected = False
    
    if "last_refresh" not in st.session_state:
        st.session_state.last_refresh = datetime.now()


def render_header():
    """Render the main header."""
    st.markdown("""
        <div class="main-header">
            <h1>🐝 Swarm Council</h1>
            <p>Real-time visualization of the AI agent swarm making introduction decisions</p>
        </div>
    """, unsafe_allow_html=True)


def render_sidebar():
    """Render the sidebar with controls."""
    with st.sidebar:
        st.header("⚙️ Controls")
        
        # Kafka connection status
        kafka_service = get_kafka_service()
        is_connected = kafka_service.is_running
        
        status_class = "status-connected" if is_connected else "status-disconnected"
        status_text = "Connected" if is_connected else "Disconnected"
        
        st.markdown(f"""
            <div style="margin-bottom: 1rem;">
                <span class="status-indicator {status_class}"></span>
                <span>Kafka: {status_text}</span>
            </div>
        """, unsafe_allow_html=True)
        
        # Kafka controls
        col1, col2 = st.columns(2)
        with col1:
            if st.button("🔌 Connect" if not is_connected else "🔌 Reconnect"):
                kafka_service.stop()
                kafka_service.start()
                st.rerun()
        
        with col2:
            if st.button("⏹️ Stop"):
                kafka_service.stop()
                st.rerun()
        
        st.divider()
        
        # Auto-refresh toggle
        st.session_state.auto_refresh = st.toggle(
            "Auto-refresh",
            value=st.session_state.auto_refresh,
            help="Automatically refresh the dashboard"
        )
        
        if st.session_state.auto_refresh:
            st.session_state.refresh_interval = st.slider(
                "Refresh interval (seconds)",
                min_value=1,
                max_value=10,
                value=st.session_state.refresh_interval,
            )
        
        # Manual refresh
        if st.button("🔄 Refresh Now"):
            st.rerun()
        
        st.divider()
        
        # Event filter
        st.session_state.event_filter = st.selectbox(
            "Filter events by type",
            ["All", "intro_request", "decision", "vote", "audit"],
            index=["All", "intro_request", "decision", "vote", "audit"].index(
                st.session_state.event_filter
            ),
        )
        
        st.divider()
        
        # Event count
        event_store = get_event_store()
        st.metric("Total Events", event_store.count())
        
        # Clear events
        if st.button("🗑️ Clear Events"):
            event_store.clear()
            st.rerun()
        
        st.divider()
        
        # Last refresh time
        st.caption(f"Last refresh: {st.session_state.last_refresh.strftime('%H:%M:%S')}")


def main():
    """Main application entry point."""
    # Apply custom styles
    apply_custom_styles()
    
    # Initialize session state
    initialize_session_state()
    
    # Render header
    render_header()
    
    # Render sidebar
    render_sidebar()
    
    # Main content area - three column layout
    col_left, col_center, col_right = st.columns([1, 2, 1])
    
    with col_left:
        st.subheader("🎮 Demo Controls")
        render_demo_controls()
        
        st.divider()
        
        st.subheader("📊 Statistics")
        render_statistics()
    
    with col_center:
        st.subheader("📜 Event Stream")
        render_event_stream(
            event_type_filter=st.session_state.event_filter,
            max_events=50
        )
    
    with col_right:
        st.subheader("🧠 Agent Reasoning")
        render_agent_reasoning()
    
    # Update last refresh time
    st.session_state.last_refresh = datetime.now()
    
    # Auto-refresh using st.rerun with a timer
    if st.session_state.auto_refresh:
        import time
        time.sleep(st.session_state.refresh_interval)
        st.rerun()


if __name__ == "__main__":
    main()

