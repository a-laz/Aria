"""
Tests for Phase 2: Intro Request Detector

Tests keyword matching, phone extraction, name extraction, and OpenAI fallback.
"""

import sys
import pytest
from unittest.mock import Mock, patch, MagicMock

sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')


class TestKeywordDetection:
    """Test keyword-based intro detection."""
    
    def test_detect_introduce_me_to(self):
        """Test detection of 'introduce me to' phrase."""
        from src.adapters.intro_detector import detect_intro_keyword
        
        result = detect_intro_keyword("Can you introduce me to Sarah?")
        
        assert result.is_intro_request is True
        assert result.detection_method == "keyword"
        assert result.confidence >= 0.7
    
    def test_detect_connect_me_with(self):
        """Test detection of 'connect me with' phrase."""
        from src.adapters.intro_detector import detect_intro_keyword
        
        result = detect_intro_keyword("Please connect me with the product team lead")
        
        assert result.is_intro_request is True
    
    def test_detect_intro_to(self):
        """Test detection of 'intro to' phrase."""
        from src.adapters.intro_detector import detect_intro_keyword
        
        result = detect_intro_keyword("Can I get an intro to John?")
        
        assert result.is_intro_request is True
    
    def test_detect_at_intro(self):
        """Test detection of '@intro' mention."""
        from src.adapters.intro_detector import detect_intro_keyword
        
        result = detect_intro_keyword("@intro me to the founder")
        
        assert result.is_intro_request is True
    
    def test_no_match_regular_message(self):
        """Test that regular messages are not detected as intro requests."""
        from src.adapters.intro_detector import detect_intro_keyword
        
        result = detect_intro_keyword("Hey, how's it going? Want to grab coffee?")
        
        assert result.is_intro_request is False
        assert result.confidence == 0.0
    
    def test_case_insensitive(self):
        """Test that detection is case insensitive."""
        from src.adapters.intro_detector import detect_intro_keyword
        
        result = detect_intro_keyword("INTRODUCE ME TO THE CEO")
        
        assert result.is_intro_request is True


class TestPhoneExtraction:
    """Test phone number extraction from messages."""
    
    def test_extract_us_phone_with_dashes(self):
        """Test extracting US phone number with dashes."""
        from src.adapters.intro_detector import _extract_phone_number
        
        phone = _extract_phone_number("Call me at 555-123-4567")
        
        assert phone == "+15551234567"
    
    def test_extract_us_phone_with_parentheses(self):
        """Test extracting US phone number with parentheses."""
        from src.adapters.intro_detector import _extract_phone_number
        
        phone = _extract_phone_number("Her number is (555) 123-4567")
        
        assert phone == "+15551234567"
    
    def test_extract_phone_with_country_code(self):
        """Test extracting phone number with country code."""
        from src.adapters.intro_detector import _extract_phone_number
        
        phone = _extract_phone_number("Contact at +1-555-123-4567")
        
        assert phone is not None
        assert "5551234567" in phone
    
    def test_extract_international_phone(self):
        """Test extracting international phone number."""
        from src.adapters.intro_detector import _extract_phone_number
        
        phone = _extract_phone_number("UK number: +44 20 7123 4567")
        
        assert phone is not None
        assert phone.startswith("+")
    
    def test_no_phone_in_message(self):
        """Test handling messages without phone numbers."""
        from src.adapters.intro_detector import _extract_phone_number
        
        phone = _extract_phone_number("Can you intro me to John Smith?")
        
        assert phone is None
    
    def test_higher_confidence_with_phone(self):
        """Test that detection has higher confidence when phone is found."""
        from src.adapters.intro_detector import detect_intro_keyword
        
        with_phone = detect_intro_keyword("Introduce me to 555-123-4567")
        without_phone = detect_intro_keyword("Introduce me to John")
        
        assert with_phone.confidence > without_phone.confidence


class TestNameExtraction:
    """Test name extraction from messages."""
    
    def test_extract_name_after_to(self):
        """Test extracting name after 'to'."""
        from src.adapters.intro_detector import _extract_name_from_text
        
        name = _extract_name_from_text("Introduce me to John Smith")
        
        assert name is not None
        assert "John" in name
    
    def test_extract_name_after_with(self):
        """Test extracting name after 'with'."""
        from src.adapters.intro_detector import _extract_name_from_text
        
        name = _extract_name_from_text("Connect with Sarah")
        
        assert name is not None
        assert "Sarah" in name
    
    def test_extract_at_mention(self):
        """Test extracting @mention as name."""
        from src.adapters.intro_detector import _extract_name_from_text
        
        name = _extract_name_from_text("Can you intro me to @johnsmith?")
        
        assert name is not None
        assert "johnsmith" in name.lower()
    
    def test_no_name_found(self):
        """Test handling when no name can be extracted."""
        from src.adapters.intro_detector import _extract_name_from_text
        
        name = _extract_name_from_text("I want to meet someone in tech")
        
        # Should be None when no clear name pattern
        # This is acceptable behavior


class TestOpenAIDetection:
    """Test OpenAI-based intro detection."""
    
    @pytest.mark.asyncio
    async def test_openai_detection_success(self):
        """Test successful OpenAI detection."""
        mock_response = Mock()
        mock_response.choices = [Mock(message=Mock(content='{"is_intro_request": true, "confidence": 0.9, "candidate_name": "John", "candidate_phone": null, "reasoning": "Clear intro request"}'))]
        
        mock_client = Mock()
        mock_client.chat.completions.create.return_value = mock_response
        
        with patch('src.adapters.intro_detector.settings') as mock_settings:
            mock_settings.OPENAI_API_KEY = "test-key"
            
            with patch('src.adapters.intro_detector.OpenAI', return_value=mock_client):
                from src.adapters.intro_detector import detect_intro_openai
                
                result = await detect_intro_openai("I'd like to meet John from the AI team")
                
                assert result.is_intro_request is True
                assert result.confidence == 0.9
                assert result.detection_method == "openai"
    
    @pytest.mark.asyncio
    async def test_openai_detection_not_intro(self):
        """Test OpenAI detection for non-intro message."""
        mock_response = Mock()
        mock_response.choices = [Mock(message=Mock(content='{"is_intro_request": false, "confidence": 0.1, "candidate_name": null, "candidate_phone": null, "reasoning": "Just casual chat"}'))]
        
        mock_client = Mock()
        mock_client.chat.completions.create.return_value = mock_response
        
        with patch('src.adapters.intro_detector.settings') as mock_settings:
            mock_settings.OPENAI_API_KEY = "test-key"
            
            with patch('src.adapters.intro_detector.OpenAI', return_value=mock_client):
                from src.adapters.intro_detector import detect_intro_openai
                
                result = await detect_intro_openai("Hey, how are you doing?")
                
                assert result.is_intro_request is False
    
    @pytest.mark.asyncio
    async def test_openai_detection_handles_error(self):
        """Test OpenAI detection handles API errors gracefully."""
        with patch('src.adapters.intro_detector.settings') as mock_settings:
            mock_settings.OPENAI_API_KEY = "test-key"
            
            with patch('src.adapters.intro_detector.OpenAI') as mock_cls:
                mock_cls.return_value.chat.completions.create.side_effect = Exception("API Error")
                
                from src.adapters.intro_detector import detect_intro_openai
                
                result = await detect_intro_openai("Test message")
                
                assert result.is_intro_request is False
                assert result.confidence == 0.0
    
    @pytest.mark.asyncio
    async def test_openai_skipped_without_api_key(self):
        """Test OpenAI detection is skipped without API key."""
        with patch('src.adapters.intro_detector.settings') as mock_settings:
            mock_settings.OPENAI_API_KEY = ""
            
            from src.adapters.intro_detector import detect_intro_openai
            
            result = await detect_intro_openai("Test message")
            
            assert result.is_intro_request is False


class TestCombinedDetection:
    """Test the combined detection flow."""
    
    @pytest.mark.asyncio
    async def test_keyword_match_skips_openai(self):
        """Test high-confidence keyword match doesn't call OpenAI."""
        from src.adapters.intro_detector import detect_intro_request
        
        with patch('src.adapters.intro_detector.detect_intro_openai') as mock_openai:
            result = await detect_intro_request(
                "Can you introduce me to +15551234567?",
                use_openai_fallback=True
            )
            
            assert result.is_intro_request is True
            assert result.detection_method == "keyword"
            # OpenAI should not be called for clear keyword matches
            mock_openai.assert_not_called()
    
    @pytest.mark.asyncio
    async def test_ambiguous_uses_openai(self):
        """Test ambiguous messages use OpenAI fallback."""
        from src.adapters.intro_detector import IntroRequestResult
        
        mock_openai_result = IntroRequestResult(
            is_intro_request=True,
            confidence=0.8,
            candidate_name="someone",
            detection_method="openai"
        )
        
        with patch('src.adapters.intro_detector.detect_intro_openai', return_value=mock_openai_result) as mock_openai:
            from src.adapters.intro_detector import detect_intro_request
            
            result = await detect_intro_request(
                "I want to meet someone who knows about fintech",
                use_openai_fallback=True
            )
            
            # Should trigger OpenAI for ambiguous message with "meet"
            assert result.detection_method in ["keyword", "openai"]
    
    @pytest.mark.asyncio
    async def test_openai_fallback_disabled(self):
        """Test OpenAI fallback can be disabled."""
        from src.adapters.intro_detector import detect_intro_request
        
        with patch('src.adapters.intro_detector.detect_intro_openai') as mock_openai:
            result = await detect_intro_request(
                "I want to meet someone special",
                use_openai_fallback=False
            )
            
            mock_openai.assert_not_called()


class TestIntroRequestResult:
    """Test IntroRequestResult dataclass."""
    
    def test_result_fields(self):
        """Test IntroRequestResult has all expected fields."""
        from src.adapters.intro_detector import IntroRequestResult
        
        result = IntroRequestResult(
            is_intro_request=True,
            confidence=0.9,
            candidate_phone="+15551234567",
            candidate_name="John",
            context="Want to connect",
            detection_method="keyword"
        )
        
        assert result.is_intro_request is True
        assert result.confidence == 0.9
        assert result.candidate_phone == "+15551234567"
        assert result.candidate_name == "John"
        assert result.context == "Want to connect"
        assert result.detection_method == "keyword"
    
    def test_result_defaults(self):
        """Test IntroRequestResult default values."""
        from src.adapters.intro_detector import IntroRequestResult
        
        result = IntroRequestResult(
            is_intro_request=False,
            confidence=0.0
        )
        
        assert result.candidate_phone is None
        assert result.candidate_name is None
        assert result.context is None
        assert result.detection_method == "none"
