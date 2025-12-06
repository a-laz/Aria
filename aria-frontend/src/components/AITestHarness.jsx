import React, { useState, useEffect, useRef, useCallback } from 'react';

import { Sparkles, Brain, Users, Zap, Play, ChevronRight, Check, X, RefreshCw, MessageSquare, Target, Flame, Scale, Loader2, Clock, Send } from 'lucide-react';

/*
╔══════════════════════════════════════════════════════════════════════════════╗
║                         ARIA AI ENGINE                                       ║
║                Challenge Generation + Chemistry Judging                       ║
╠══════════════════════════════════════════════════════════════════════════════╣
║                                                                              ║
║  TWO CORE FUNCTIONS:                                                         ║
║                                                                              ║
║  1. generateChallenge(profileA, profileB)                                    ║
║     → Personalized challenge that requires BOTH people's skills              ║
║                                                                              ║
║  2. judgeChallenge(challenge, messages)                                      ║
║     → Chemistry scores + unlock decision + feedback                          ║
║                                                                              ║
╚══════════════════════════════════════════════════════════════════════════════╝
*/

// ============================================================================
// TEST PROFILES
// ============================================================================

const TEST_PROFILES = {
  pm_sarah: {
    id: 'pm_sarah',
    name: 'Sarah Chen',
    role: 'Product Lead',
    company: 'Stripe',
    skills: ['Product Strategy', 'User Research', 'Go-to-Market', 'B2B SaaS'],
    bio: 'Former founder, now building payment infrastructure. Obsessed with developer experience.',
    seeking: 'Technical co-founder for fintech side project',
    vibe: 'Strategic, asks great questions, ships fast'
  },
  eng_marcus: {
    id: 'eng_marcus',
    name: 'Marcus Johnson',
    role: 'Senior Engineer',
    company: 'Vercel',
    skills: ['Full-Stack Dev', 'System Design', 'AI/ML', 'Developer Tools'],
    bio: 'Building the future of deployment. Previously founded a dev tools startup (acquired).',
    seeking: 'PM co-founder who understands developers',
    vibe: 'Builder energy, strong opinions loosely held'
  },
  founder_alex: {
    id: 'founder_alex',
    name: 'Alex Rivera',
    role: 'CEO & Co-founder',
    company: 'Stealth AI Startup',
    skills: ['Fundraising', 'Team Building', 'AI Strategy', 'Growth'],
    bio: 'Second-time founder. Raised $5M seed. Building AI for healthcare.',
    seeking: 'Senior engineers who want early-stage equity',
    vibe: 'High energy, moves fast, breaks things'
  },
  vc_jordan: {
    id: 'vc_jordan',
    name: 'Jordan Park',
    role: 'Partner',
    company: 'Sequoia Capital',
    skills: ['Due Diligence', 'Market Analysis', 'Portfolio Support', 'AI/ML'],
    bio: 'Former Google PM. Now backing the next generation of AI companies.',
    seeking: 'Exceptional founders in AI infrastructure',
    vibe: 'Thoughtful, pattern-matching, founder-friendly'
  },
  designer_maya: {
    id: 'designer_maya',
    name: 'Maya Patel',
    role: 'Design Lead',
    company: 'Figma',
    skills: ['Product Design', 'Design Systems', 'User Research', 'Prototyping'],
    bio: 'Designing tools for designers. Previously Airbnb, where I built the design system.',
    seeking: 'Engineers who care about craft',
    vibe: 'Detail-oriented, strong aesthetic sense, collaborative'
  },
  growth_chris: {
    id: 'growth_chris',
    name: 'Chris Wong',
    role: 'Head of Growth',
    company: 'Notion',
    skills: ['Growth Strategy', 'Analytics', 'PLG', 'Content Marketing'],
    bio: 'Grew Notion from 1M to 30M users. Data-driven but brand-aware.',
    seeking: 'Founders who need growth advice',
    vibe: 'Analytical, experimental, community-focused'
  }
};

// ============================================================================
// TEST CONVERSATIONS
// ============================================================================

const TEST_CONVERSATIONS = {
  great_chemistry: [
    { sender: 'a', text: "Okay so fintech + dev tools... what if we built Stripe but for AI API billing? Like, usage-based pricing infrastructure." },
    { sender: 'b', text: "Ooh I love that. The metering problem is SO hard. I've seen teams spend months just on tracking token usage." },
    { sender: 'a', text: "Exactly! And the billing reconciliation is a nightmare. What if we made it like Vercel's pricing UI but for any AI product?" },
    { sender: 'b', text: "Yes AND - we could predict costs before they spike. I could build anomaly detection into the pipeline." },
    { sender: 'a', text: "That's the feature that sells it. 'Never get surprised by your AI bill again.' The positioning writes itself." },
    { sender: 'b', text: "I'm genuinely into this. I could prototype the metering SDK in a weekend. You handle the Stripe integration?" },
    { sender: 'a', text: "Deal. Let's actually build this lol" }
  ],
  mediocre_chemistry: [
    { sender: 'a', text: "So what kind of fintech thing are you thinking?" },
    { sender: 'b', text: "I don't know, maybe something with payments?" },
    { sender: 'a', text: "Yeah payments could be interesting. There's a lot of competition though." },
    { sender: 'b', text: "True. What about crypto?" },
    { sender: 'a', text: "I'm not really into crypto personally." },
    { sender: 'b', text: "Fair. What about like... expense management?" },
    { sender: 'a', text: "Maybe. That could work I guess." }
  ],
  poor_chemistry: [
    { sender: 'a', text: "I think we should build a super app for everything finance." },
    { sender: 'a', text: "Like combining banking, investing, insurance, crypto all in one." },
    { sender: 'a', text: "I have a whole PRD written already actually." },
    { sender: 'b', text: "That's pretty ambitious. How would you handle regulatory?" },
    { sender: 'a', text: "We'd figure it out. The vision is what matters. Are you in or not?" },
    { sender: 'b', text: "I mean, I'd want to understand the technical architecture first..." },
    { sender: 'a', text: "I can explain later. I just need someone who can execute." }
  ],
  creative_chaos: [
    { sender: 'a', text: "Hot take: what if we DON'T build fintech. What if we build anti-fintech." },
    { sender: 'b', text: "Lmao okay I'm listening. What's anti-fintech?" },
    { sender: 'a', text: "An app that helps you spend money worse. Gamifies bad financial decisions." },
    { sender: 'b', text: "HAHA okay but unironically... that's kind of what buy-now-pay-later is??" },
    { sender: 'a', text: "☠️ you're right. Okay okay serious mode. What about the opposite - making saving feel as good as spending?" },
    { sender: 'b', text: "Now THAT'S interesting. Like, dopamine hits for not buying things?" },
    { sender: 'a', text: "Exactly. Show you what you COULD have wasted money on. Little victories." },
    { sender: 'b', text: "I actually love this. The UI could be like anti-Amazon. 'You didn't buy this!'" }
  ]
};

// ============================================================================
// API CALL FUNCTIONS
// ============================================================================

// Use ngrok backend URL when accessing via ngrok, otherwise use relative URLs for Vite proxy
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 
  (window.location.hostname.includes('ngrok') ? 'https://hi.ngrok.app' : '');

async function generateChallenge(profileA, profileB, context = '') {
  try {
    const response = await fetch(`${API_BASE_URL}/api/aria/generate-challenge`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        profile_a: profileA,
        profile_b: profileB,
        context: context || 'General professional networking - both parties expressed interest in connecting.'
      })
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({ detail: response.statusText }));
      throw new Error(errorData.detail || `HTTP ${response.status}`);
    }

    return await response.json();
  } catch (error) {
    console.error('API Error:', error);
    throw error;
  }
}

async function judgeChallenge(challenge, profileA, profileB, messages, timeUsed) {
  try {
    const response = await fetch(`${API_BASE_URL}/api/aria/judge-chemistry`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        challenge: challenge,
        profile_a: profileA,
        profile_b: profileB,
        messages: messages,
        time_used: timeUsed
      })
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({ detail: response.statusText }));
      throw new Error(errorData.detail || `HTTP ${response.status}`);
    }

    return await response.json();
  } catch (error) {
    console.error('API Error:', error);
    throw error;
  }
}

async function generateAIResponse(challenge, profileAI, profileHuman, messages, currentParticipant) {
  try {
    const response = await fetch(`${API_BASE_URL}/api/aria/generate-ai-response`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        challenge: challenge,
        profile_ai: profileAI,
        profile_human: profileHuman,
        profile_a: currentParticipant === 'a' ? profileAI : profileHuman,
        profile_b: currentParticipant === 'b' ? profileAI : profileHuman,
        messages: messages,
        current_participant: currentParticipant
      })
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({ detail: response.statusText }));
      throw new Error(errorData.detail || `HTTP ${response.status}`);
    }

    return await response.json();
  } catch (error) {
    console.error('API Error:', error);
    throw error;
  }
}

// ============================================================================
// TEST HARNESS UI
// ============================================================================

export default function AITestHarness() {
  // Session-based state (loaded from URL)
  const [sessionProfileA, setSessionProfileA] = useState(null); // "You" (requester)
  const [sessionProfileB, setSessionProfileB] = useState(null); // Match
  const [activeTab, setActiveTab] = useState('generate'); // For non-session mode
  
  // Non-session mode state (for test harness)
  const [selectedProfileA, setSelectedProfileA] = useState('pm_sarah');
  const [selectedProfileB, setSelectedProfileB] = useState('eng_marcus');
  const [generatedChallenge, setGeneratedChallenge] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  
  // Collaboration state
  const [collaborationActive, setCollaborationActive] = useState(false);
  const [timeRemaining, setTimeRemaining] = useState(0);
  const [collaborationMessages, setCollaborationMessages] = useState([]);
  const [currentParticipant, setCurrentParticipant] = useState('a'); // 'a' or 'b'
  const [inputText, setInputText] = useState('');
  const [isJudging, setIsJudging] = useState(false);
  const [liveJudgment, setLiveJudgment] = useState(null);
  const [aiModeEnabled, setAiModeEnabled] = useState(false);
  const [aiParticipant, setAiParticipant] = useState('b'); // Which participant is AI ('a' or 'b')
  const [isGeneratingAIResponse, setIsGeneratingAIResponse] = useState(false);
  const [showVerdictScreen, setShowVerdictScreen] = useState(false);
  const [judgingResult, setJudgingResult] = useState(null);
  const messagesEndRef = useRef(null);
  const timerIntervalRef = useRef(null);

  // Use session profiles if available, otherwise fallback to test profiles
  const profileA = sessionProfileA || TEST_PROFILES[selectedProfileA] || { name: 'You', role: 'Participant A', bio: '', skills: [] };
  const profileB = sessionProfileB || TEST_PROFILES[selectedProfileB] || { name: 'Match', role: 'Participant B', bio: '', skills: [] };

  // Check if we're in session mode (session profiles loaded)
  const isSessionMode = sessionProfileA && sessionProfileB;

  // Load challenge from session if session ID in URL
  useEffect(() => {
    const loadSessionChallenge = async () => {
      // Check for session ID in URL path: /challenge/{session_id}
      const pathParts = window.location.pathname.split('/challenge/');
      const sessionId = pathParts.length > 1 ? pathParts[1] : null;
      
      if (sessionId) {
        setLoading(true);
        setError(null);
        try {
          const response = await fetch(`${API_BASE_URL}/api/aria/challenge-session/${sessionId}`);
          if (response.ok) {
            const sessionData = await response.json();
            setGeneratedChallenge(sessionData.challenge);
            
            // Pre-populate profiles from session
            if (sessionData.requester_profile) {
              setSessionProfileA({
                ...sessionData.requester_profile,
                name: 'You', // Override name to show "You"
                isRequester: true
              });
            }
            if (sessionData.matched_profile) {
              setSessionProfileB({
                ...sessionData.matched_profile,
                isMatch: true
              });
            }
            
            // Auto-start collaboration if challenge is loaded
            setCollaborationActive(true);
            setTimeRemaining(sessionData.challenge.time_limit_seconds || 300);
            setCollaborationMessages([]);
            setLiveJudgment(null);
            
            // Enable AI mode if specified in session data
            if (sessionData.ai_mode_enabled) {
              setAiModeEnabled(true);
              setAiParticipant(sessionData.ai_participant || 'b'); // Default to 'b' (match)
              // Start with the human participant (opposite of AI)
              setCurrentParticipant(sessionData.ai_participant === 'a' ? 'b' : 'a');
            } else {
              setCurrentParticipant('a'); // Start with "You" (requester)
            }
            
            console.log(`✅ Loaded challenge from session: ${sessionId}`);
          } else {
            setError('Challenge session not found');
          }
        } catch (e) {
          console.error('Failed to load session:', e);
          setError('Failed to load challenge session');
        }
        setLoading(false);
      }
    };
    
    loadSessionChallenge();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleGenerate = async () => {
    setLoading(true);
    setError(null);
    try {
      const challenge = await generateChallenge(profileA, profileB);
      setGeneratedChallenge(challenge);
      setCollaborationActive(false);
      setCollaborationMessages([]);
      setLiveJudgment(null);
    } catch (e) {
      setError(e.message);
    }
    setLoading(false);
  };

  const startCollaboration = () => {
    if (!generatedChallenge) return;
    setCollaborationActive(true);
    setTimeRemaining(generatedChallenge.time_limit_seconds);
    setCollaborationMessages([]);
    setLiveJudgment(null);
    // If AI mode is enabled, start with the human participant
    if (aiModeEnabled) {
      setCurrentParticipant(aiParticipant === 'a' ? 'b' : 'a');
    } else {
      setCurrentParticipant('a');
    }
  };

  const stopCollaboration = () => {
    setCollaborationActive(false);
    if (timerIntervalRef.current) {
      clearInterval(timerIntervalRef.current);
      timerIntervalRef.current = null;
    }
  };

  const handleAutoJudge = useCallback(async () => {
    if (!generatedChallenge || collaborationMessages.length === 0) {
      setError('No conversation to judge');
      return;
    }
    
    setLoading(true);
    setError(null);
    try {
      const result = await judgeChallenge(
        generatedChallenge,
        profileA,
        profileB,
        collaborationMessages,
        generatedChallenge.time_limit_seconds - timeRemaining
      );
      setJudgingResult(result);
      setCollaborationActive(false);
      setShowVerdictScreen(true);
    } catch (e) {
      setError(e.message);
    }
    setLoading(false);
  }, [generatedChallenge, collaborationMessages, profileA, profileB, timeRemaining]);

  const getVerdictType = (result) => {
    if (!result) return 'maybe';
    
    const score = result.overall_score || 0;
    const verdict = result.verdict?.toLowerCase() || '';
    
    if (score >= 65 || verdict === 'exceptional' || verdict === 'solid') {
      return 'fire';
    } else if (score < 50 || verdict === 'mismatch') {
      return 'dont';
    } else {
      return 'maybe';
    }
  };

  const resetToStart = () => {
    setShowVerdictScreen(false);
    setJudgingResult(null);
    setGeneratedChallenge(null);
    setCollaborationMessages([]);
    setLiveJudgment(null);
    setError(null);
  };

  // Timer countdown effect
  useEffect(() => {
    if (collaborationActive && timeRemaining > 0) {
      timerIntervalRef.current = setInterval(() => {
        setTimeRemaining((prev) => {
          if (prev <= 1) {
            return 0;
          }
          return prev - 1;
        });
      }, 1000);
    }

    return () => {
      if (timerIntervalRef.current) {
        clearInterval(timerIntervalRef.current);
        timerIntervalRef.current = null;
      }
    };
  }, [collaborationActive, timeRemaining]);

  // Handle time running out
  useEffect(() => {
    if (timeRemaining === 0 && collaborationActive && collaborationMessages.length > 0) {
      stopCollaboration();
      handleAutoJudge();
    }
  }, [timeRemaining, collaborationActive, collaborationMessages.length, handleAutoJudge]);

  // Auto-scroll to bottom when new messages arrive
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [collaborationMessages]);

  const handlePeriodicJudge = async () => {
    if (!generatedChallenge || collaborationMessages.length === 0 || isJudging) return;
    
    setIsJudging(true);
    try {
      const result = await judgeChallenge(
        generatedChallenge,
        profileA,
        profileB,
        collaborationMessages,
        generatedChallenge.time_limit_seconds - timeRemaining
      );
      setLiveJudgment(result);
    } catch (e) {
      console.error('Periodic judge error:', e);
    } finally {
      setIsJudging(false);
    }
  };

  // Periodic judging effect
  useEffect(() => {
    if (collaborationActive && collaborationMessages.length > 0 && !isJudging) {
      // Judge after every 3 messages or on first message
      const shouldJudge = collaborationMessages.length % 3 === 0 || 
                         collaborationMessages.length === 1;
      
      if (shouldJudge) {
        const judgeTimer = setTimeout(() => {
          handlePeriodicJudge();
        }, 2000); // Small delay to avoid too frequent calls

        return () => clearTimeout(judgeTimer);
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [collaborationMessages.length, collaborationActive, isJudging]);

  const handleSendMessage = async () => {
    if (!inputText.trim() || !collaborationActive) return;

    const newMessage = {
      sender: currentParticipant,
      text: inputText.trim(),
      timestamp: Date.now()
    };

    const updatedMessages = [...collaborationMessages, newMessage];
    setCollaborationMessages(updatedMessages);
    setInputText('');
    
    // If AI mode is enabled and the next participant is the AI, generate AI response
    const nextParticipant = currentParticipant === 'a' ? 'b' : 'a';
    
    if (aiModeEnabled && nextParticipant === aiParticipant) {
      // Switch to AI participant and generate response
      setCurrentParticipant(nextParticipant);
      setIsGeneratingAIResponse(true);
      
      try {
        const aiProfile = nextParticipant === 'a' ? profileA : profileB;
        const humanProfile = nextParticipant === 'a' ? profileB : profileA;
        
        const aiResponse = await generateAIResponse(
          generatedChallenge,
          aiProfile,
          humanProfile,
          updatedMessages,
          nextParticipant
        );
        
        const aiMessage = {
          sender: nextParticipant,
          text: aiResponse.text,
          timestamp: Date.now()
        };
        
        setCollaborationMessages([...updatedMessages, aiMessage]);
        // Switch back to human participant
        setCurrentParticipant(currentParticipant);
      } catch (e) {
        console.error('Failed to generate AI response:', e);
        setError('Failed to generate AI response');
      } finally {
        setIsGeneratingAIResponse(false);
      }
    } else {
      // Switch participant for next message
      setCurrentParticipant(nextParticipant);
    }
  };

  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage();
    }
  };

  const formatTime = (seconds) => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins}:${secs.toString().padStart(2, '0')}`;
  };

  const handleJudge = async () => {
    if (!generatedChallenge) {
      setError('Generate a challenge first');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const messages = TEST_CONVERSATIONS[selectedConversation];
      const result = await judgeChallenge(
        generatedChallenge,
        profileA,
        profileB,
        messages,
        180
      );
      setJudgingResult(result);
    } catch (e) {
      setError(e.message);
    }
    setLoading(false);
  };

  const ProfileCard = ({ profile, label, selected, onSelect, options }) => (
    <div className="bg-zinc-900 rounded-xl p-4 border border-zinc-800">
      <div className="text-xs text-zinc-500 mb-2">{label}</div>
      <select
        value={selected}
        onChange={(e) => onSelect(e.target.value)}
        className="w-full bg-zinc-800 border border-zinc-700 rounded-lg px-3 py-2 text-white mb-3 focus:outline-none focus:border-violet-500"
      >
        {Object.entries(options).map(([key, p]) => (
          <option key={key} value={key}>{p.name} - {p.role}</option>
        ))}
      </select>
      <div className="space-y-2">
        <div className="font-semibold">{profile.name}</div>
        <div className="text-sm text-zinc-400">{profile.role} @ {profile.company}</div>
        <div className="flex flex-wrap gap-1 mt-2">
          {profile.skills.slice(0, 3).map((skill, i) => (
            <span key={i} className="text-xs bg-zinc-800 text-zinc-400 px-2 py-1 rounded-full">
              {skill}
            </span>
          ))}
        </div>
        <div className="text-xs text-zinc-500 mt-2">
          <span className="text-violet-400">Seeking:</span> {profile.seeking}
        </div>
      </div>
    </div>
  );

  // Verdict Screen
  if (showVerdictScreen && judgingResult) {
    const verdictType = getVerdictType(judgingResult);
    
    return (
      <div className="min-h-screen bg-zinc-950 text-white flex items-center justify-center p-6">
        <div className="max-w-2xl w-full text-center">
          {verdictType === 'fire' && (
            <div className="space-y-8">
              <div className="text-8xl mb-4">🔥</div>
              <h1 className="text-6xl font-bold bg-gradient-to-r from-orange-400 via-red-500 to-pink-500 bg-clip-text text-transparent">
                CHEMISTRY ON FIRE
              </h1>
              <p className="text-xl text-zinc-300 mt-4">
                {judgingResult.feedback_to_both || "You two have genuine chemistry. This connection has real potential."}
              </p>
              <div className="mt-8">
                <div className="text-5xl font-bold text-green-400 mb-2">
                  {judgingResult.overall_score}
                </div>
                <div className="text-sm text-zinc-500">Overall Score</div>
              </div>
            </div>
          )}
          
          {verdictType === 'maybe' && (
            <div className="space-y-8">
              <div className="text-8xl mb-4">🤔</div>
              <h1 className="text-6xl font-bold text-amber-400">
                MAYBE
              </h1>
              <p className="text-xl text-zinc-300 mt-4">
                {judgingResult.feedback_to_both || "There's potential here, but it's not a sure thing. Worth exploring further."}
              </p>
              <div className="mt-8">
                <div className="text-5xl font-bold text-amber-400 mb-2">
                  {judgingResult.overall_score}
                </div>
                <div className="text-sm text-zinc-500">Overall Score</div>
              </div>
            </div>
          )}
          
          {verdictType === 'dont' && (
            <div className="space-y-8">
              <div className="text-8xl mb-4">❌</div>
              <h1 className="text-6xl font-bold text-red-400">
                DON'T CONNECT
              </h1>
              <p className="text-xl text-zinc-300 mt-4">
                {judgingResult.feedback_to_both || "The chemistry isn't there. Better to find other connections."}
              </p>
              <div className="mt-8">
                <div className="text-5xl font-bold text-red-400 mb-2">
                  {judgingResult.overall_score}
                </div>
                <div className="text-sm text-zinc-500">Overall Score</div>
              </div>
            </div>
          )}
          
          <div className="mt-12 flex gap-4 justify-center flex-wrap">
            {/* Only show "Get Contact Info" button in session mode and if verdict is positive */}
            {isSessionMode && (verdictType === 'fire' || verdictType === 'maybe') && (
              <button
                onClick={async () => {
                  const pathParts = window.location.pathname.split('/challenge/');
                  const sessionId = pathParts.length > 1 ? pathParts[1] : null;
                  if (sessionId) {
                    setLoading(true);
                    try {
                      const response = await fetch(
                        `${API_BASE_URL}/api/aria/challenge-session/${sessionId}/send-contact-info`,
                        { method: 'POST' }
                      );
                      if (response.ok) {
                        alert('Contact info sent to your phone!');
                      } else {
                        const error = await response.json();
                        alert(`Failed to send contact info: ${error.detail || 'Unknown error'}`);
                      }
                    } catch (e) {
                      alert(`Error: ${e.message}`);
                    } finally {
                      setLoading(false);
                    }
                  }
                }}
                disabled={loading}
                className="bg-green-600 hover:bg-green-500 text-white px-8 py-3 rounded-xl font-semibold transition-colors disabled:opacity-50 flex items-center gap-2"
              >
                {loading ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    Sending...
                  </>
                ) : (
                  <>
                    <MessageSquare className="w-4 h-4" />
                    Get Each Other's Info
                  </>
                )}
              </button>
            )}
            <button
              onClick={resetToStart}
              className="bg-violet-600 hover:bg-violet-500 text-white px-8 py-3 rounded-xl font-semibold transition-colors"
            >
              Try Another Challenge
            </button>
            <button
              onClick={() => setShowVerdictScreen(false)}
              className="bg-zinc-800 hover:bg-zinc-700 text-zinc-300 px-8 py-3 rounded-xl font-semibold transition-colors"
            >
              View Details
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-zinc-950 text-white p-6">
      <div className="max-w-5xl mx-auto">
        {/* Header */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center gap-2 bg-violet-500/20 text-violet-400 px-4 py-2 rounded-full text-sm mb-4">
            <Brain className="w-4 h-4" />
            {isSessionMode ? 'Collaboration Challenge' : 'ARIA AI Engine Test Harness'}
          </div>
          <h1 className="text-3xl font-bold mb-2">
            {isSessionMode ? 'Your Collaboration Challenge' : 'Challenge Generation + Judging'}
          </h1>
          <p className="text-zinc-400">
            {isSessionMode ? 'Work together to solve this challenge' : 'Test the AI that makes intros feel personal'}
          </p>
        </div>

        {/* Session Mode: Show simplified profile display */}
        {isSessionMode && (
          <div className="grid grid-cols-2 gap-4 mb-6">
            <div className="bg-zinc-900 rounded-xl border border-violet-500/30 p-6">
              <div className="text-xs text-violet-400 mb-2 font-semibold uppercase">YOU</div>
              <div className="text-xl font-bold mb-2">{profileA.name || 'You'}</div>
              {profileA.bio && <div className="text-sm text-zinc-400 mb-2">{profileA.bio}</div>}
              {profileA.role && <div className="text-sm text-zinc-500">{profileA.role}</div>}
              {profileA.company && <div className="text-sm text-zinc-500">@{profileA.company}</div>}
              {profileA.skills && profileA.skills.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-2">
                  {profileA.skills.slice(0, 3).map((skill, i) => (
                    <span key={i} className="bg-zinc-800 text-zinc-300 text-xs px-2 py-1 rounded">
                      {skill}
                    </span>
                  ))}
                </div>
              )}
            </div>
            <div className="bg-zinc-900 rounded-xl border border-amber-500/30 p-6">
              <div className="text-xs text-amber-400 mb-2 font-semibold uppercase">YOUR MATCH</div>
              <div className="text-xl font-bold mb-2">{profileB.name || 'Match'}</div>
              {profileB.bio && <div className="text-sm text-zinc-400 mb-2">{profileB.bio}</div>}
              {profileB.role && <div className="text-sm text-zinc-500">{profileB.role}</div>}
              {profileB.company && <div className="text-sm text-zinc-500">@{profileB.company}</div>}
              {profileB.skills && profileB.skills.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-2">
                  {profileB.skills.slice(0, 3).map((skill, i) => (
                    <span key={i} className="bg-zinc-800 text-zinc-300 text-xs px-2 py-1 rounded">
                      {skill}
                    </span>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* Non-Session Mode: Show profile selection and generate button */}
        {!isSessionMode && (
          <div className="grid grid-cols-2 gap-4 mb-6">
            <ProfileCard
              profile={profileA}
              label="PARTICIPANT A"
              selected={selectedProfileA}
              onSelect={setSelectedProfileA}
              options={TEST_PROFILES}
            />
            <ProfileCard
              profile={profileB}
              label="PARTICIPANT B"
              selected={selectedProfileB}
              onSelect={setSelectedProfileB}
              options={TEST_PROFILES}
            />
          </div>
        )}

        {/* Generate Tab or Session Mode */}
        {(activeTab === 'generate' || isSessionMode) && (
          <div className="space-y-6">
            {!isSessionMode && (
              <button
                onClick={handleGenerate}
                disabled={loading}
                className="w-full bg-gradient-to-r from-violet-600 to-violet-500 hover:from-violet-500 hover:to-violet-400 disabled:opacity-50 text-white font-semibold py-4 px-6 rounded-xl transition-all flex items-center justify-center gap-3"
              >
                {loading ? (
                  <Loader2 className="w-5 h-5 animate-spin" />
                ) : (
                  <Sparkles className="w-5 h-5" />
                )}
                Generate Personalized Challenge
              </button>
            )}

            {error && (
              <div className="bg-red-500/10 border border-red-500/30 rounded-xl p-4 text-red-400">
                {error}
              </div>
            )}

            {generatedChallenge && !collaborationActive && (
              <div className="bg-zinc-900 rounded-xl border border-zinc-800 overflow-hidden">
                <div className="bg-gradient-to-r from-violet-500/10 to-amber-500/10 p-6 border-b border-zinc-800">
                  <div className="flex items-center gap-3 mb-4">
                    <span className="text-3xl">{generatedChallenge.emoji}</span>
                    <div>
                      <h3 className="text-xl font-bold">{generatedChallenge.title}</h3>
                      <div className="text-sm text-zinc-400">
                        {Math.floor(generatedChallenge.time_limit_seconds / 60)} minutes
                      </div>
                    </div>
                  </div>
                  <p className="text-zinc-200">{generatedChallenge.prompt}</p>
                </div>
                
                <div className="p-6 space-y-4">
                  <div>
                    <div className="text-xs text-zinc-500 mb-2">WHY THIS CHALLENGE</div>
                    <p className="text-sm text-zinc-300">{generatedChallenge.why_this_pairing}</p>
                  </div>
                  
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <div className="text-xs text-zinc-500 mb-2">SUCCESS SIGNALS</div>
                      <div className="space-y-1">
                        {generatedChallenge.success_signals?.map((signal, i) => (
                          <div key={i} className="flex items-start gap-2 text-sm">
                            <Check className="w-4 h-4 text-green-400 mt-0.5 shrink-0" />
                            <span className="text-zinc-300">{signal}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                    <div>
                      <div className="text-xs text-zinc-500 mb-2">FAILURE SIGNALS</div>
                      <div className="space-y-1">
                        {generatedChallenge.failure_signals?.map((signal, i) => (
                          <div key={i} className="flex items-start gap-2 text-sm">
                            <X className="w-4 h-4 text-red-400 mt-0.5 shrink-0" />
                            <span className="text-zinc-300">{signal}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>

                  <div>
                    <div className="text-xs text-zinc-500 mb-2">JUDGING WEIGHTS</div>
                    <div className="flex gap-3">
                      {Object.entries(generatedChallenge.judging_weights || {}).map(([key, value]) => (
                        <div key={key} className="bg-zinc-800 rounded-lg px-3 py-2">
                          <div className="text-xs text-zinc-500 capitalize">{key}</div>
                          <div className="text-lg font-semibold text-violet-400">
                            {Math.round(value * 100)}%
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="mt-6 space-y-3">
                    <div className="bg-zinc-800/50 rounded-lg p-4 border border-zinc-700">
                      <div className="flex items-center justify-between mb-3">
                        <div>
                          <div className="font-medium text-sm mb-1">AI Participant Mode</div>
                          <div className="text-xs text-zinc-400">Let an AI act as one participant</div>
                        </div>
                        <label className="relative inline-flex items-center cursor-pointer">
                          <input
                            type="checkbox"
                            checked={aiModeEnabled}
                            onChange={(e) => {
                              setAiModeEnabled(e.target.checked);
                              if (!e.target.checked) {
                                setAiParticipant('b');
                              }
                            }}
                            className="sr-only peer"
                          />
                          <div className="w-11 h-6 bg-zinc-700 peer-focus:outline-none peer-focus:ring-2 peer-focus:ring-violet-500 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-violet-600"></div>
                        </label>
                      </div>
                      {aiModeEnabled && (
                        <div className="mt-3">
                          <div className="text-xs text-zinc-500 mb-2">AI will act as:</div>
                          <div className="flex gap-2">
                            <button
                              onClick={() => setAiParticipant('a')}
                              className={`flex-1 px-3 py-2 rounded-lg text-sm transition-colors ${
                                aiParticipant === 'a'
                                  ? 'bg-violet-600 text-white'
                                  : 'bg-zinc-700 text-zinc-300 hover:bg-zinc-600'
                              }`}
                            >
                              {profileA.name}
                            </button>
                            <button
                              onClick={() => setAiParticipant('b')}
                              className={`flex-1 px-3 py-2 rounded-lg text-sm transition-colors ${
                                aiParticipant === 'b'
                                  ? 'bg-violet-600 text-white'
                                  : 'bg-zinc-700 text-zinc-300 hover:bg-zinc-600'
                              }`}
                            >
                              {profileB.name}
                            </button>
                          </div>
                        </div>
                      )}
                    </div>
                    <button
                      onClick={startCollaboration}
                      className="w-full bg-gradient-to-r from-green-600 to-green-500 hover:from-green-500 hover:to-green-400 text-white font-semibold py-4 px-6 rounded-xl transition-all flex items-center justify-center gap-3"
                    >
                      <Play className="w-5 h-5" />
                      Start Collaboration
                    </button>
                  </div>
                </div>
              </div>
            )}

            {/* Collaboration Interface */}
            {collaborationActive && generatedChallenge && (
              <div className="space-y-4">
                {/* Timer and Status */}
                <div className="bg-zinc-900 rounded-xl border border-zinc-800 p-4">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-3">
                      <Clock className={`w-5 h-5 ${timeRemaining < 60 ? 'text-red-400 animate-pulse' : 'text-amber-400'}`} />
                      <div>
                        <div className="text-2xl font-bold font-mono">
                          {formatTime(timeRemaining)}
                        </div>
                        <div className="text-xs text-zinc-500">Time Remaining</div>
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      {isJudging && (
                        <div className="flex items-center gap-2 text-sm text-zinc-400">
                          <Loader2 className="w-4 h-4 animate-spin" />
                          <span>Judging...</span>
                        </div>
                      )}
                      <button
                        onClick={handleAutoJudge}
                        disabled={loading || collaborationMessages.length === 0}
                        className="bg-amber-600 hover:bg-amber-500 disabled:opacity-50 text-white px-4 py-2 rounded-lg text-sm font-medium transition-colors"
                      >
                        Finish & Judge
                      </button>
                    </div>
                  </div>
                </div>

                {/* Live Judgment Preview */}
                {liveJudgment && (
                  <div className="bg-violet-500/10 border border-violet-500/30 rounded-xl p-4">
                    <div className="text-xs text-violet-400 mb-2">LIVE JUDGMENT</div>
                    <div className="flex items-center gap-4">
                      <div>
                        <div className="text-2xl font-bold text-violet-400">
                          {liveJudgment.overall_score}
                        </div>
                        <div className="text-xs text-zinc-500">Overall Score</div>
                      </div>
                      <div className="flex-1">
                        <div className="text-sm text-zinc-300 capitalize mb-1">
                          {liveJudgment.verdict}
                        </div>
                        <div className="text-xs text-zinc-400">
                          {liveJudgment.feedback_to_both}
                        </div>
                      </div>
                    </div>
                  </div>
                )}

                {/* Challenge Reminder */}
                <div className="bg-zinc-900 rounded-xl border border-zinc-800 p-4">
                  <div className="flex items-start gap-3">
                    <span className="text-2xl">{generatedChallenge.emoji}</span>
                    <div className="flex-1">
                      <div className="font-semibold mb-1">{generatedChallenge.title}</div>
                      <div className="text-sm text-zinc-300">{generatedChallenge.prompt}</div>
                    </div>
                  </div>
                </div>

                {/* Chat Interface */}
                <div className="bg-zinc-900 rounded-xl border border-zinc-800 overflow-hidden flex flex-col" style={{ height: '500px' }}>
                  <div className="p-4 border-b border-zinc-800">
                    <div className="flex items-center justify-between">
                      <div className="text-sm text-zinc-400">
                        {aiModeEnabled && currentParticipant === aiParticipant ? (
                          <>
                            <span className="text-violet-400">AI ({currentParticipant === 'a' ? profileA.name : profileB.name})</span>
                            {isGeneratingAIResponse && (
                              <span className="ml-2 text-xs">thinking...</span>
                            )}
                          </>
                        ) : (
                          <>
                            Currently typing as: <span className="text-white font-medium">
                              {currentParticipant === 'a' ? profileA.name : profileB.name}
                            </span>
                          </>
                        )}
                      </div>
                      {aiModeEnabled && (
                        <div className="text-xs bg-violet-500/20 text-violet-400 px-2 py-1 rounded-full">
                          AI Mode: {aiParticipant === 'a' ? profileA.name : profileB.name}
                        </div>
                      )}
                    </div>
                  </div>
                  
                  <div className="flex-1 overflow-y-auto p-4 space-y-3">
                    {collaborationMessages.length === 0 ? (
                      <div className="text-center text-zinc-500 text-sm py-8">
                        Start collaborating! Take turns responding to the challenge.
                      </div>
                    ) : (
                      collaborationMessages.map((msg, i) => (
                        <div key={i} className={`flex ${msg.sender === 'a' ? 'justify-start' : 'justify-end'}`}>
                          <div className={`max-w-xs px-4 py-2 rounded-lg ${
                            msg.sender === 'a'
                              ? 'bg-zinc-800 text-zinc-200'
                              : 'bg-violet-600/30 text-zinc-200'
                          }`}>
                            <div className="text-xs text-zinc-500 mb-1">
                              {msg.sender === 'a' ? profileA.name : profileB.name}
                            </div>
                            <div className="text-sm">{msg.text}</div>
                          </div>
                        </div>
                      ))
                    )}
                    <div ref={messagesEndRef} />
                  </div>

                  <div className="p-4 border-t border-zinc-800">
                    {aiModeEnabled && currentParticipant === aiParticipant ? (
                      <div className="text-center text-zinc-500 text-sm py-2">
                        {isGeneratingAIResponse ? (
                          <div className="flex items-center justify-center gap-2">
                            <Loader2 className="w-4 h-4 animate-spin" />
                            <span>AI is thinking...</span>
                          </div>
                        ) : (
                          'Waiting for AI response...'
                        )}
                      </div>
                    ) : (
                      <div className="flex gap-2">
                        <input
                          type="text"
                          value={inputText}
                          onChange={(e) => setInputText(e.target.value)}
                          onKeyPress={handleKeyPress}
                          placeholder={`Type your response as ${currentParticipant === 'a' ? profileA.name : profileB.name}...`}
                          className="flex-1 bg-zinc-800 border border-zinc-700 rounded-lg px-4 py-2 text-white focus:outline-none focus:border-violet-500"
                          disabled={timeRemaining === 0 || isGeneratingAIResponse}
                        />
                        <button
                          onClick={handleSendMessage}
                          disabled={!inputText.trim() || timeRemaining === 0 || isGeneratingAIResponse}
                          className="bg-violet-600 hover:bg-violet-500 disabled:opacity-50 disabled:cursor-not-allowed text-white px-4 py-2 rounded-lg transition-colors flex items-center gap-2"
                        >
                          {isGeneratingAIResponse ? (
                            <Loader2 className="w-4 h-4 animate-spin" />
                          ) : (
                            <Send className="w-4 h-4" />
                          )}
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              </div>
            )}
          </div>
        )}

        {/* Judge Tab */}
        {activeTab === 'judge' && (
          <div className="space-y-6">
            {/* Conversation Selector */}
            <div className="bg-zinc-900 rounded-xl p-4 border border-zinc-800">
              <div className="text-xs text-zinc-500 mb-2">SELECT TEST CONVERSATION</div>
              <div className="grid grid-cols-2 gap-3">
                {Object.entries(TEST_CONVERSATIONS).map(([key, msgs]) => (
                  <button
                    key={key}
                    onClick={() => setSelectedConversation(key)}
                    className={`text-left p-3 rounded-lg border transition-colors ${
                      selectedConversation === key
                        ? 'bg-violet-500/20 border-violet-500/50'
                        : 'bg-zinc-800 border-zinc-700 hover:border-zinc-600'
                    }`}
                  >
                    <div className="font-medium capitalize mb-1">
                      {key.replace(/_/g, ' ')}
                    </div>
                    <div className="text-xs text-zinc-400">
                      {msgs.length} messages
                    </div>
                  </button>
                ))}
              </div>
            </div>

            {/* Preview Conversation */}
            <div className="bg-zinc-900 rounded-xl p-4 border border-zinc-800">
              <div className="text-xs text-zinc-500 mb-3">CONVERSATION PREVIEW</div>
              <div className="space-y-2 max-h-64 overflow-y-auto">
                {TEST_CONVERSATIONS[selectedConversation].map((msg, i) => (
                  <div key={i} className={`flex ${msg.sender === 'a' ? 'justify-start' : 'justify-end'}`}>
                    <div className={`max-w-xs px-3 py-2 rounded-lg text-sm ${
                      msg.sender === 'a'
                        ? 'bg-zinc-800 text-zinc-200'
                        : 'bg-violet-600/30 text-zinc-200'
                    }`}>
                      <div className="text-xs text-zinc-500 mb-1">
                        {msg.sender === 'a' ? profileA.name : profileB.name}
                      </div>
                      {msg.text}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <button
              onClick={handleJudge}
              disabled={loading || !generatedChallenge}
              className="w-full bg-gradient-to-r from-amber-600 to-amber-500 hover:from-amber-500 hover:to-amber-400 disabled:opacity-50 text-white font-semibold py-4 px-6 rounded-xl transition-all flex items-center justify-center gap-3"
            >
              {loading ? (
                <Loader2 className="w-5 h-5 animate-spin" />
              ) : (
                <Scale className="w-5 h-5" />
              )}
              Judge This Conversation
            </button>

            {!generatedChallenge && (
              <div className="text-center text-zinc-500 text-sm">
                ↑ Generate a challenge first in the "Generate Challenge" tab
              </div>
            )}

            {error && (
              <div className="bg-red-500/10 border border-red-500/30 rounded-xl p-4 text-red-400">
                {error}
              </div>
            )}

            {judgingResult && !showVerdictScreen && (
              <div className="bg-zinc-900 rounded-xl border border-zinc-800 overflow-hidden">
                {/* Verdict Banner */}
                <div className={`p-6 border-b border-zinc-800 ${
                  judgingResult.unlock
                    ? 'bg-gradient-to-r from-green-500/10 to-emerald-500/10'
                    : 'bg-gradient-to-r from-red-500/10 to-orange-500/10'
                }`}>
                  <div className="flex items-center justify-between">
                    <div>
                      <div className={`text-3xl font-bold ${
                        judgingResult.unlock ? 'text-green-400' : 'text-red-400'
                      }`}>
                        {judgingResult.unlock ? '🔓 UNLOCKED' : '🔒 NOT YET'}
                      </div>
                      <div className="text-zinc-400 capitalize">{judgingResult.verdict}</div>
                    </div>
                    <div className="text-right">
                      <div className="text-4xl font-bold text-white">
                        {judgingResult.overall_score}
                      </div>
                      <div className="text-xs text-zinc-500">OVERALL SCORE</div>
                    </div>
                  </div>
                </div>

                <div className="p-6 space-y-6">
                  {/* Scores */}
                  <div>
                    <div className="text-xs text-zinc-500 mb-3">SCORE BREAKDOWN</div>
                    <div className="grid grid-cols-2 gap-4">
                      {Object.entries(judgingResult.scores || {}).map(([key, data]) => (
                        <div key={key} className="bg-zinc-800/50 rounded-lg p-4">
                          <div className="flex items-center justify-between mb-2">
                            <span className="text-sm font-medium capitalize">{key}</span>
                            <span className={`text-lg font-bold ${
                              data.score >= 70 ? 'text-green-400' :
                              data.score >= 50 ? 'text-amber-400' : 'text-red-400'
                            }`}>
                              {data.score}
                            </span>
                          </div>
                          <div className="h-2 bg-zinc-700 rounded-full overflow-hidden mb-2">
                            <div
                              className={`h-full rounded-full ${
                                data.score >= 70 ? 'bg-green-500' :
                                data.score >= 50 ? 'bg-amber-500' : 'bg-red-500'
                              }`}
                              style={{ width: `${data.score}%` }}
                            />
                          </div>
                          <div className="text-xs text-zinc-400">{data.reasoning}</div>
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* Feedback */}
                  <div>
                    <div className="text-xs text-zinc-500 mb-2">FEEDBACK TO BOTH</div>
                    <p className="text-zinc-300 bg-zinc-800/50 rounded-lg p-4">
                      {judgingResult.feedback_to_both}
                    </p>
                  </div>

                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <div className="text-xs text-zinc-500 mb-2">PRIVATE TO {profileA.name.toUpperCase()}</div>
                      <p className="text-sm text-zinc-400 bg-zinc-800/50 rounded-lg p-3">
                        {judgingResult.private_feedback_a}
                      </p>
                    </div>
                    <div>
                      <div className="text-xs text-zinc-500 mb-2">PRIVATE TO {profileB.name.toUpperCase()}</div>
                      <p className="text-sm text-zinc-400 bg-zinc-800/50 rounded-lg p-3">
                        {judgingResult.private_feedback_b}
                      </p>
                    </div>
                  </div>

                  {/* Highlight & Concern */}
                  <div className="grid grid-cols-2 gap-4">
                    {judgingResult.highlight_moment && (
                      <div className="bg-green-500/10 border border-green-500/20 rounded-lg p-4">
                        <div className="text-xs text-green-400 mb-1">✨ HIGHLIGHT</div>
                        <p className="text-sm text-zinc-300">{judgingResult.highlight_moment}</p>
                      </div>
                    )}
                    {judgingResult.concern && (
                      <div className="bg-amber-500/10 border border-amber-500/20 rounded-lg p-4">
                        <div className="text-xs text-amber-400 mb-1">⚠️ CONCERN</div>
                        <p className="text-sm text-zinc-300">{judgingResult.concern}</p>
                      </div>
                    )}
                  </div>
                </div>
              </div>
            )}
          </div>
        )}

        {/* Scenarios Tab */}
        {activeTab === 'scenarios' && (
          <div className="space-y-6">
            <div className="bg-zinc-900 rounded-xl p-6 border border-zinc-800">
              <h3 className="font-semibold mb-4 flex items-center gap-2">
                <Target className="w-5 h-5 text-violet-400" />
                Test Matrix
              </h3>
              <p className="text-zinc-400 text-sm mb-6">
                Run all profile combinations × conversation types to calibrate the AI.
              </p>
              
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-zinc-800">
                      <th className="text-left py-2 px-3 text-zinc-500">Pairing</th>
                      <th className="text-left py-2 px-3 text-zinc-500">Great</th>
                      <th className="text-left py-2 px-3 text-zinc-500">Mediocre</th>
                      <th className="text-left py-2 px-3 text-zinc-500">Poor</th>
                      <th className="text-left py-2 px-3 text-zinc-500">Creative</th>
                    </tr>
                  </thead>
                  <tbody>
                    {[
                      ['PM × Engineer', '✓', '✓', '✓', '✓'],
                      ['Founder × VC', '—', '—', '—', '—'],
                      ['Designer × Engineer', '—', '—', '—', '—'],
                      ['Growth × Founder', '—', '—', '—', '—'],
                    ].map((row, i) => (
                      <tr key={i} className="border-b border-zinc-800/50">
                        <td className="py-3 px-3 font-medium">{row[0]}</td>
                        {row.slice(1).map((cell, j) => (
                          <td key={j} className="py-3 px-3">
                            <span className={cell === '✓' ? 'text-green-400' : 'text-zinc-600'}>
                              {cell}
                            </span>
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <button className="mt-6 bg-zinc-800 hover:bg-zinc-700 text-zinc-300 py-3 px-6 rounded-xl transition-colors flex items-center gap-2">
                <Play className="w-4 h-4" />
                Run Full Test Suite
                <span className="text-zinc-500 text-xs">(Coming Soon)</span>
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

