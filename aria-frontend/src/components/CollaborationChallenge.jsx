import React, { useState, useEffect, useRef } from 'react';
import './CollaborationChallenge.css';

// Use ngrok backend URL when accessing via ngrok, otherwise use relative URLs for Vite proxy
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 
  (window.location.hostname.includes('ngrok') ? 'https://hi.ngrok.app' : '');

// Default profiles (can be replaced with props or API data)
const DEFAULT_PROFILE_A = {
  name: 'You',
  role: 'Builder',
  company: 'Hackathon Enthusiast',
  bio: 'Builder and hackathon enthusiast. Interested in AI, startups, and connecting with innovators.',
  skills: ['AI', 'Startups', 'Innovation']
};

const DEFAULT_PROFILE_B = {
  name: 'Alice Chen',
  role: 'Product Manager',
  company: 'Series B Startup',
  bio: 'Product manager at a Series B startup. Passionate about building user-centric products.',
  skills: ['Product Strategy', 'User Research', 'B2B SaaS'],
  phone: '+1234567890', // Example phone number - replace with actual phone number
  email: 'alice.chen@example.com',
  linkedin: 'linkedin.com/in/alicechen'
};

const CollaborationChallenge = () => {
  const [challenge, setChallenge] = useState(null);
  const [timeLeft, setTimeLeft] = useState(286); // 4:46 in seconds
  const [timerRunning, setTimerRunning] = useState(false);
  const [isColliding, setIsColliding] = useState(false);
  const [showTimer, setShowTimer] = useState(false);
  const [showChallenge, setShowChallenge] = useState(false);
  const [showWorkspace, setShowWorkspace] = useState(false);
  const [profilesFaded, setProfilesFaded] = useState(false);
  const [containerShake, setContainerShake] = useState(false);
  const [collisionBurst, setCollisionBurst] = useState(false);
  const [mergedBadge, setMergedBadge] = useState(false);
  const [inputValue, setInputValue] = useState('');
  const [messages, setMessages] = useState([]);
  const [currentTyping, setCurrentTyping] = useState('You');
  const [isJudging, setIsJudging] = useState(false);
  const [judgingResult, setJudgingResult] = useState(null);
  const [showResults, setShowResults] = useState(false);
  const [isGeneratingAIResponse, setIsGeneratingAIResponse] = useState(false);
  const [isGeneratingChallenge, setIsGeneratingChallenge] = useState(false);
  const [isSendingContactInfo, setIsSendingContactInfo] = useState(false);
  const [contactInfoSent, setContactInfoSent] = useState(false);
  const [sessionData, setSessionData] = useState(null); // Store session data (matched_profile, requester_phone)
  
  const canvasRef = useRef(null);
  const particlesRef = useRef([]);
  const animationFrameRef = useRef(null);
  const timerIntervalRef = useRef(null);
  const animationTimeoutRefs = useRef([]);
  const messagesEndRef = useRef(null);

  // Particle system
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;

    class Particle {
      constructor() {
        this.x = Math.random() * canvas.width;
        this.y = Math.random() * canvas.height;
        this.size = Math.random() * 2 + 0.5;
        this.speedX = Math.random() * 0.5 - 0.25;
        this.speedY = Math.random() * 0.5 - 0.25;
        this.opacity = Math.random() * 0.5 + 0.2;
      }

      update() {
        this.x += this.speedX;
        this.y += this.speedY;

        if (this.x > canvas.width) this.x = 0;
        if (this.x < 0) this.x = canvas.width;
        if (this.y > canvas.height) this.y = 0;
        if (this.y < 0) this.y = canvas.height;
      }

      draw() {
        ctx.fillStyle = `rgba(13, 148, 136, ${this.opacity})`;
        ctx.beginPath();
        ctx.arc(this.x, this.y, this.size, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    // Initialize particles
    const particles = [];
    const particleCount = 80;
    for (let i = 0; i < particleCount; i++) {
      particles.push(new Particle());
    }
    particlesRef.current = particles;

    function animate() {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      
      particles.forEach(particle => {
        particle.update();
        particle.draw();
      });

      // Connect nearby particles
      particles.forEach((a, i) => {
        particles.slice(i + 1).forEach(b => {
          const dx = a.x - b.x;
          const dy = a.y - b.y;
          const distance = Math.sqrt(dx * dx + dy * dy);

          if (distance < 100) {
            ctx.strokeStyle = `rgba(13, 148, 136, ${0.2 * (1 - distance / 100)})`;
            ctx.lineWidth = 0.5;
            ctx.beginPath();
            ctx.moveTo(a.x, a.y);
            ctx.lineTo(b.x, b.y);
            ctx.stroke();
          }
        });
      });

      animationFrameRef.current = requestAnimationFrame(animate);
    }

    animate();

    const handleResize = () => {
      canvas.width = window.innerWidth;
      canvas.height = window.innerHeight;
    };

    window.addEventListener('resize', handleResize);

    return () => {
      if (animationFrameRef.current) {
        cancelAnimationFrame(animationFrameRef.current);
      }
      window.removeEventListener('resize', handleResize);
    };
  }, []);

  // Timer countdown
  useEffect(() => {
    if (!timerRunning || timeLeft <= 0) return;

    const interval = setInterval(() => {
      setTimeLeft(prev => {
        if (prev <= 1) {
          setTimerRunning(false);
          return 0;
        }
        return prev - 1;
      });
    }, 1000);

    timerIntervalRef.current = interval;

    return () => {
      if (interval) clearInterval(interval);
    };
  }, [timerRunning, timeLeft]);

  // Auto-scroll to bottom when new messages arrive
  useEffect(() => {
    if (messagesEndRef.current) {
      messagesEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages, isGeneratingAIResponse]);

  const formatTime = (seconds) => {
    const minutes = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${minutes}:${secs.toString().padStart(2, '0')}`;
  };

  const totalTime = challenge?.time_limit_seconds || 286;
  const progressPercentage = (timeLeft / totalTime) * 100;
  const strokeDashoffset = 226 - (progressPercentage / 100) * 226;

  // Reset animation
  const resetAnimation = () => {
    setIsColliding(false);
    setShowTimer(false);
    setShowChallenge(false);
    setShowWorkspace(false);
    setProfilesFaded(false);
    setContainerShake(false);
    setCollisionBurst(false);
    setMergedBadge(false);
    if (challenge) {
      setTimeLeft(challenge.time_limit_seconds || 286);
    } else {
      setTimeLeft(286);
    }
    setTimerRunning(false);
  };

  // Start animation sequence
  const startAnimationSequence = () => {
    // Clear any existing timeouts
    animationTimeoutRefs.current.forEach(timeout => clearTimeout(timeout));
    animationTimeoutRefs.current = [];
    
    resetAnimation();
    
    // Step 1: Start collision after 5s
    const timeout1 = setTimeout(() => {
      setIsColliding(true);
      
      // Step 2: Show burst effect at collision point (after 1s of collision animation)
      const timeout2 = setTimeout(() => {
        setContainerShake(true);
        setCollisionBurst(true);
        setMergedBadge(true);
        const shakeTimeout = setTimeout(() => setContainerShake(false), 500);
        animationTimeoutRefs.current.push(shakeTimeout);
        
        // Step 3: Show timer at top, show challenge in center
        const timeout3 = setTimeout(() => {
          setProfilesFaded(true);
          setShowTimer(true);
          setShowChallenge(true);
          setTimerRunning(true);
          
          // Step 4: Show workspace after 2 seconds
          const timeout4 = setTimeout(() => {
            setShowWorkspace(true);
          }, 2000);
          animationTimeoutRefs.current.push(timeout4);
        }, 800);
        animationTimeoutRefs.current.push(timeout3);
      }, 1000);
      animationTimeoutRefs.current.push(timeout2);
    }, 5000);
    animationTimeoutRefs.current.push(timeout1);
  };

  // Generate challenge function
  const generateChallenge = async () => {
    setIsGeneratingChallenge(true);
    try {
      const response = await fetch(`${API_BASE_URL}/api/aria/generate-challenge`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          profile_a: DEFAULT_PROFILE_A,
          profile_b: DEFAULT_PROFILE_B,
          context: 'General professional networking - both parties expressed interest in connecting.'
        })
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const generatedChallenge = await response.json();
      setChallenge(generatedChallenge);
      setTimeLeft(generatedChallenge.time_limit_seconds || 286);
      return generatedChallenge;
    } catch (error) {
      console.error('Failed to generate challenge:', error);
      
      // Check if it's a blocked request (ad blocker)
      if (error.message.includes('Failed to fetch') || error.name === 'TypeError') {
        console.warn('Request may be blocked by browser extension (ad blocker). Using fallback challenge.');
        // Show a subtle warning but don't break the UX
        if (window.confirm && !sessionStorage.getItem('adblock-warned')) {
          const userWantsInfo = window.confirm(
            '⚠️ Request blocked by browser extension.\n\n' +
            'Your ad blocker may be blocking API requests. To fix:\n' +
            '1. Disable ad blocker for this site\n' +
            '2. Or add an exception for ' + window.location.hostname + '\n\n' +
            'Click OK to continue with fallback challenge, or Cancel to retry.'
          );
          sessionStorage.setItem('adblock-warned', 'true');
          if (!userWantsInfo) {
            // User cancelled, retry
            return generateChallenge();
          }
        }
      }
      
      // Fallback to default challenge
      const fallbackChallenge = {
        title: 'Future Startup Fusion',
        emoji: '🚀',
        prompt: `${DEFAULT_PROFILE_A.name} and ${DEFAULT_PROFILE_B.name}, you're co-founding a B2B SaaS platform that uses AI to automate workflow optimization for tech teams. ${DEFAULT_PROFILE_A.name}, design the AI-powered automation engine. ${DEFAULT_PROFILE_B.name}, outline the user research and go-to-market strategy. Together, create the first 3 core features that would make teams switch.`,
        time_limit_seconds: 286
      };
      setChallenge(fallbackChallenge);
      setTimeLeft(286);
      return fallbackChallenge;
    } finally {
      setIsGeneratingChallenge(false);
    }
  };

  // Load session data and generate challenge on mount
  useEffect(() => {
    let mounted = true;
    let isInitialized = false;
    
    const init = async () => {
      // Prevent double initialization in the same effect run
      if (isInitialized) {
        return;
      }
      isInitialized = true;
      
      // Check if we're in a session (URL has /challenge/{session_id})
      const pathParts = window.location.pathname.split('/challenge/');
      const sessionId = pathParts.length > 1 ? pathParts[1] : null;
      
      if (sessionId) {
        // Load session data
        try {
          const sessionResponse = await fetch(`${API_BASE_URL}/api/aria/challenge-session/${sessionId}`);
          if (sessionResponse.ok) {
            const loadedSessionData = await sessionResponse.json();
            console.log('Loaded session data:', loadedSessionData);
            
            // Store session data for later use (matched_profile, requester_phone)
            setSessionData(loadedSessionData);
            
            // Use challenge from session if available
            if (loadedSessionData.challenge) {
              setChallenge(loadedSessionData.challenge);
              setTimeLeft(loadedSessionData.challenge.time_limit_seconds || 286);
            } else {
              // Fallback to generating challenge
              await generateChallenge();
            }
          } else {
            console.warn('Failed to load session, generating new challenge');
            await generateChallenge();
          }
        } catch (error) {
          console.error('Error loading session:', error);
          // Fallback to generating challenge
          await generateChallenge();
        }
      } else {
        // No session ID, generate new challenge
        await generateChallenge();
      }
      
      if (mounted) {
        // Start animation sequence after challenge is generated/loaded
        startAnimationSequence();
      }
    };
    
    init();
    
    return () => {
      mounted = false;
      // Clear all animation timeouts on unmount
      animationTimeoutRefs.current.forEach(timeout => clearTimeout(timeout));
      animationTimeoutRefs.current = [];
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Generate AI response function
  const generateAIResponse = async (updatedMessages) => {
    try {
      // Format messages for API (convert to 'a' and 'b' format)
      const formattedMessages = updatedMessages.map(msg => ({
        sender: msg.sender === 'You' ? 'a' : 'b',
        text: msg.text,
        timestamp: msg.timestamp
      }));

      if (!challenge) {
        throw new Error('Challenge not loaded');
      }

      const requestBody = {
        challenge: challenge,
        profile_ai: DEFAULT_PROFILE_B,
        profile_human: DEFAULT_PROFILE_A,
        messages: formattedMessages,
        current_participant: 'b' // Alice Chen is participant 'b'
      };

      console.log('Sending AI response request to:', `${API_BASE_URL}/api/aria/generate-ai-response`);
      console.log('Request body:', JSON.stringify(requestBody, null, 2));

      const response = await fetch(`${API_BASE_URL}/api/aria/generate-ai-response`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(requestBody)
      });

      if (!response.ok) {
        const errorText = await response.text();
        console.error('API error response:', errorText);
        throw new Error(`HTTP error! status: ${response.status}, body: ${errorText}`);
      }

      const result = await response.json();
      console.log('AI response result:', result);
      return result.text;
    } catch (error) {
      console.error('Failed to generate AI response:', error);
      throw error;
    }
  };

  const handleSend = async () => {
    if (!inputValue.trim() || isGeneratingAIResponse) return;
    
    const userMessage = {
      id: Date.now(),
      sender: currentTyping,
      text: inputValue,
      timestamp: new Date()
    };
    
    const updatedMessages = [...messages, userMessage];
    setMessages(updatedMessages);
    setInputValue('');
    
    // Generate AI response
    setIsGeneratingAIResponse(true);
    try {
      console.log('Generating AI response with:', {
        challenge: challenge?.title,
        messagesCount: updatedMessages.length,
        profile_ai: DEFAULT_PROFILE_B.name,
        profile_human: DEFAULT_PROFILE_A.name
      });
      
      const aiResponseText = await generateAIResponse(updatedMessages);
      
      console.log('AI response received:', aiResponseText);
      
      setMessages(prev => [...prev, {
        id: Date.now() + 1,
        sender: 'Alice Chen',
        text: aiResponseText,
        timestamp: new Date()
      }]);
    } catch (error) {
      console.error('Failed to get AI response:', error);
      console.error('Error details:', {
        message: error.message,
        stack: error.stack,
        challenge: challenge?.title,
        API_BASE_URL
      });
      // Fallback to a simple response if API fails
      setMessages(prev => [...prev, {
        id: Date.now() + 1,
        sender: 'Alice Chen',
        text: 'I see what you mean. Let me think about that...',
        timestamp: new Date()
      }]);
    } finally {
      setIsGeneratingAIResponse(false);
    }
  };

  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  // Judge chemistry function
  const judgeChemistry = async () => {
    if (messages.length === 0) {
      alert('Please have at least one message before judging.');
      return;
    }

    if (!challenge) {
      alert('Challenge not loaded. Please refresh the page.');
      return;
    }

    setIsJudging(true);
    try {
      // Format messages for API (convert to 'a' and 'b' format)
      const formattedMessages = messages.map(msg => ({
        sender: msg.sender === 'You' ? 'a' : 'b',
        text: msg.text,
        timestamp: msg.timestamp
      }));

      const timeUsed = challenge.time_limit_seconds - timeLeft;

      const response = await fetch(`${API_BASE_URL}/api/aria/judge-chemistry`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          challenge: challenge,
          profile_a: DEFAULT_PROFILE_A,
          profile_b: DEFAULT_PROFILE_B,
          messages: formattedMessages,
          time_used: timeUsed
        })
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const result = await response.json();
      setJudgingResult(result);
      setShowResults(true);
      setTimerRunning(false);
    } catch (error) {
      console.error('Failed to judge chemistry:', error);
      alert('Failed to judge chemistry. Please try again.');
    } finally {
      setIsJudging(false);
    }
  };

  const handleFinishAndJudge = () => {
    judgeChemistry();
  };

  // Send contact info function
  const handleSendContactInfo = async () => {
    if (contactInfoSent || isSendingContactInfo) {
      return;
    }

    // Check if we're in a session (preferred method - uses session endpoint)
    const pathParts = window.location.pathname.split('/challenge/');
    const sessionId = pathParts.length > 1 ? pathParts[1] : null;
    
    setIsSendingContactInfo(true);
    try {
      let response;
      
      if (sessionId) {
        // Try session endpoint first (preferred method)
        let useFallback = false;
        try {
          response = await fetch(`${API_BASE_URL}/api/aria/challenge-session/${sessionId}/send-contact-info`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' }
          });
          
          // If session endpoint fails (404), fall back to using stored session data or prompt
          if (!response.ok && response.status === 404) {
            console.warn('Session not found on backend (404), attempting fallback');
            useFallback = true;
          }
        } catch (error) {
          console.warn('Session endpoint failed, attempting fallback:', error);
          useFallback = true;
        }
        
        // Fallback: Use stored session data, or prompt for phone number
        if (useFallback) {
          if (sessionData && sessionData.requester_phone && sessionData.matched_profile) {
            console.log('Using stored session data as fallback');
            response = await fetch(`${API_BASE_URL}/api/aria/send-contact-info`, {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({
                requester_phone: sessionData.requester_phone,
                matched_profile: sessionData.matched_profile
              })
            });
          } else {
            // No stored session data - prompt for phone number
            console.warn('No stored session data available, prompting for phone number');
            const urlParams = new URLSearchParams(window.location.search);
            let requesterPhone = urlParams.get('phone');
            
            if (!requesterPhone) {
              requesterPhone = prompt('Enter your phone number to receive contact info:');
              if (!requesterPhone) {
                setIsSendingContactInfo(false);
                return;
              }
            }
            
            // Use default matched profile (Alice Chen) as fallback
            response = await fetch(`${API_BASE_URL}/api/aria/send-contact-info`, {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({
                requester_phone: requesterPhone.trim(),
                matched_profile: DEFAULT_PROFILE_B
              })
            });
          }
        }
      } else {
        // Fallback: Get phone number from URL params or prompt
        const urlParams = new URLSearchParams(window.location.search);
        let requesterPhone = urlParams.get('phone') || DEFAULT_PROFILE_A.phone;
        
        // Final fallback: prompt for phone number
        if (!requesterPhone) {
          requesterPhone = prompt('Enter your phone number to receive contact info:');
          if (!requesterPhone) {
            setIsSendingContactInfo(false);
            return;
          }
        }
        
        // Use direct endpoint with phone and profile
        response = await fetch(`${API_BASE_URL}/api/aria/send-contact-info`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            requester_phone: requesterPhone.trim(),
            matched_profile: DEFAULT_PROFILE_B
          })
        });
      }

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({ detail: response.statusText }));
        throw new Error(errorData.detail || `HTTP error! status: ${response.status}`);
      }

      const result = await response.json();
      setContactInfoSent(true);
      
      // Show success message and attempt to close/redirect
      setTimeout(() => {
        // Try to close the window if it was opened by JavaScript
        // This will only work if the window was opened via window.open()
        if (window.opener) {
          window.close();
        } else {
          // If we can't close, show a message and suggest going back to iMessage
          const shouldClose = confirm('✅ Contact info sent successfully!\n\nCheck your iMessage for the contact details.\n\nWould you like to close this window?');
          if (shouldClose) {
            // Try to navigate back or close
            if (window.history.length > 1) {
              window.history.back();
            } else {
              // If no history, try to close anyway (may not work due to browser security)
              window.close();
            }
          }
        }
      }, 1000); // Wait 1 second to show the success state
    } catch (error) {
      console.error('Failed to send contact info:', error);
      alert(`❌ Failed to send contact info: ${error.message}`);
      setIsSendingContactInfo(false);
    }
  };

  return (
    <div className="collaboration-challenge">
      <div className="gradient-bg"></div>
      <canvas ref={canvasRef} id="particles"></canvas>
      <div className="orb orb-1"></div>
      <div className="orb orb-2"></div>
      <div className="orb orb-3"></div>

      <div className={`container ${showTimer ? 'with-top-timer' : ''} ${containerShake ? 'shake' : ''}`}>
        <div className={`timer-section ${showTimer ? 'visible' : ''}`}>
          <div className="timer-display">
            <div className="timer-circle">
              <svg className="timer-svg" width="80" height="80">
                <defs>
                  <linearGradient id="timer-gradient" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" style={{stopColor:'#0d9488', stopOpacity:1}} />
                    <stop offset="100%" style={{stopColor:'#f4a261', stopOpacity:1}} />
                  </linearGradient>
                </defs>
                <circle className="timer-circle-bg" cx="40" cy="40" r="36"/>
                <circle 
                  className="timer-circle-progress" 
                  cx="40" 
                  cy="40" 
                  r="36"
                  style={{
                    strokeDasharray: 226,
                    strokeDashoffset: strokeDashoffset
                  }}
                />
              </svg>
              <div className="timer-text">⏱️</div>
            </div>
            <div>
              <div className="timer-label">Time Remaining</div>
              <div className="timer-time">{formatTime(timeLeft)}</div>
            </div>
          </div>
          <button 
            className="finish-btn" 
            onClick={handleFinishAndJudge}
            disabled={isJudging || messages.length === 0}
          >
            {isJudging ? 'Judging...' : 'Finish & Judge'}
          </button>
        </div>

        <div className={`profiles ${profilesFaded ? 'faded' : ''}`}>
          <div className={`collision-burst ${collisionBurst ? 'active' : ''}`}></div>
          <div className={`merged-badge ${mergedBadge ? 'active' : ''}`}>
            <span>⚡</span>
            <span>Collaboration Initiated</span>
            <span>⚡</span>
          </div>
          <div className={`profile-card ${isColliding ? 'colliding' : ''}`}>
            <div className="profile-label">You</div>
            <div className="profile-name">You</div>
            <p className="profile-bio">Builder and hackathon enthusiast. Interested in AI, startups, and connecting with innovators.</p>
          </div>
          <div className={`profile-card ${isColliding ? 'colliding' : ''}`}>
            <div className="profile-label">Your Match</div>
            <div className="profile-name">Alice Chen</div>
            <p className="profile-bio">Product manager at a Series B startup. Passionate about building user-centric products.</p>
          </div>
        </div>

        <div className={`challenge-card ${showChallenge ? 'visible' : ''}`}>
          {isGeneratingChallenge ? (
            <div className="challenge-loading">
              <div className="typing-dots">
                <div className="typing-dot"></div>
                <div className="typing-dot"></div>
                <div className="typing-dot"></div>
              </div>
              <p>Generating personalized challenge...</p>
            </div>
          ) : challenge ? (
            <>
              <div className="challenge-header">
                <span className="challenge-icon">{challenge.emoji || '🚀'}</span>
                <h2 className="challenge-title">{challenge.title || 'Collaboration Challenge'}</h2>
              </div>
              <p className="challenge-description">
                {challenge.prompt || challenge.description || 'Work together to solve this challenge!'}
              </p>
            </>
          ) : (
            <div className="challenge-loading">
              <p>Loading challenge...</p>
            </div>
          )}
        </div>

        <div className={`workspace ${showWorkspace ? 'visible' : ''}`}>
          <div className="workspace-header">
            <div className="typing-indicator">
              <span>Currently typing as: <strong>{currentTyping}</strong></span>
              <div className="typing-dots">
                <div className="typing-dot"></div>
                <div className="typing-dot"></div>
                <div className="typing-dot"></div>
              </div>
            </div>
            <div className="ai-badge">
              <div className="ai-icon"></div>
              AI Mode: Alice Chen
            </div>
          </div>
          <div className="workspace-content">
            {messages.length === 0 ? (
              <div>Start collaborating! Take turns responding to the challenge</div>
            ) : (
              <div className="messages">
                {messages.map(msg => (
                  <div key={msg.id} className={`message ${msg.sender === 'You' ? 'message-user' : 'message-ai'}`}>
                    <div className="message-sender">{msg.sender}</div>
                    <div className="message-text">{msg.text}</div>
                  </div>
                ))}
                {isGeneratingAIResponse && (
                  <div className="message message-ai">
                    <div className="message-sender">Alice Chen</div>
                    <div className="message-text typing-indicator-inline">
                      <span>.</span><span>.</span><span>.</span>
                    </div>
                  </div>
                )}
                <div ref={messagesEndRef} />
              </div>
            )}
          </div>
          <div className="input-area">
            <div className="input-wrapper">
              <input 
                type="text" 
                placeholder={`Type your response as ${currentTyping}...`}
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
                onKeyPress={handleKeyPress}
              />
            </div>
            <button 
              className="send-btn" 
              onClick={handleSend}
              disabled={isGeneratingAIResponse || !inputValue.trim()}
            >
              {isGeneratingAIResponse ? '...' : '➤'}
            </button>
          </div>
        </div>
      </div>

      {/* Results Modal */}
      {showResults && judgingResult && (
        <div className="results-overlay" onClick={() => setShowResults(false)}>
          <div className="results-modal" onClick={(e) => e.stopPropagation()}>
            <div className="results-header">
              <h2 className="results-title">Collaboration Results</h2>
              <button className="results-close" onClick={() => setShowResults(false)}>×</button>
            </div>
            
            <div className="results-content">
              <div className="overall-score-section">
                <div className="score-circle">
                  <div className="score-value">{judgingResult.overall_score || 0}</div>
                  <div className="score-label">Overall Score</div>
                </div>
                <div className={`verdict-badge verdict-${judgingResult.verdict?.toLowerCase() || 'lukewarm'}`}>
                  {judgingResult.verdict || 'Lukewarm'}
                </div>
              </div>

              <div className="scores-grid">
                <div className="score-item">
                  <div className="score-name">Chemistry</div>
                  <div className="score-bar">
                    <div 
                      className="score-bar-fill" 
                      style={{ width: `${judgingResult.scores?.chemistry?.score || 0}%` }}
                    ></div>
                  </div>
                  <div className="score-number">{judgingResult.scores?.chemistry?.score || 0}</div>
                  <div className="score-reasoning">{judgingResult.scores?.chemistry?.reasoning || ''}</div>
                </div>

                <div className="score-item">
                  <div className="score-name">Collaboration</div>
                  <div className="score-bar">
                    <div 
                      className="score-bar-fill" 
                      style={{ width: `${judgingResult.scores?.collaboration?.score || 0}%` }}
                    ></div>
                  </div>
                  <div className="score-number">{judgingResult.scores?.collaboration?.score || 0}</div>
                  <div className="score-reasoning">{judgingResult.scores?.collaboration?.reasoning || ''}</div>
                </div>

                <div className="score-item">
                  <div className="score-name">Creativity</div>
                  <div className="score-bar">
                    <div 
                      className="score-bar-fill" 
                      style={{ width: `${judgingResult.scores?.creativity?.score || 0}%` }}
                    ></div>
                  </div>
                  <div className="score-number">{judgingResult.scores?.creativity?.score || 0}</div>
                  <div className="score-reasoning">{judgingResult.scores?.creativity?.reasoning || ''}</div>
                </div>

                <div className="score-item">
                  <div className="score-name">Substance</div>
                  <div className="score-bar">
                    <div 
                      className="score-bar-fill" 
                      style={{ width: `${judgingResult.scores?.substance?.score || 0}%` }}
                    ></div>
                  </div>
                  <div className="score-number">{judgingResult.scores?.substance?.score || 0}</div>
                  <div className="score-reasoning">{judgingResult.scores?.substance?.reasoning || ''}</div>
                </div>
              </div>

              <div className="feedback-section">
                <div className="feedback-item">
                  <div className="feedback-label">Feedback to Both</div>
                  <div className="feedback-text">{judgingResult.feedback_to_both || ''}</div>
                </div>

                {judgingResult.highlight_moment && (
                  <div className="feedback-item highlight">
                    <div className="feedback-label">✨ Highlight Moment</div>
                    <div className="feedback-text">{judgingResult.highlight_moment}</div>
                  </div>
                )}

                {judgingResult.concern && (
                  <div className="feedback-item concern">
                    <div className="feedback-label">⚠️ Concern</div>
                    <div className="feedback-text">{judgingResult.concern}</div>
                  </div>
                )}

                <div className="unlock-status">
                  {judgingResult.unlock ? (
                    <button
                      className={`unlock-badge unlocked ${contactInfoSent ? 'sent' : ''}`}
                      onClick={handleSendContactInfo}
                      disabled={isSendingContactInfo || contactInfoSent}
                    >
                      {isSendingContactInfo ? (
                        <>⏳ Sending...</>
                      ) : contactInfoSent ? (
                        <>✅ Connection Unlocked</>
                      ) : (
                        <>🔓 Connection Unlocked</>
                      )}
                    </button>
                  ) : (
                    <div className="unlock-badge locked">
                      🔒 Connection Not Unlocked
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default CollaborationChallenge;

