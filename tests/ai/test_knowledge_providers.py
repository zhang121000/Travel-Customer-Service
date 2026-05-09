from __future__ import annotations

import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from ai.knowledge.context_builder import KnowledgeContext, _safe_int
from ai.knowledge.provider import (
    BusDBProvider,
    TransferDBProvider,
    UserScheduleDBProvider,
    _parse_area_query,
    _parse_date_from_query,
)


def _run(coro):
    return asyncio.get_event_loop().run_until_complete(coro)


# --- _safe_int tests ---


class TestSafeInt:
    def test_none_returns_none(self):
        assert _safe_int(None) is None

    def test_empty_string_returns_none(self):
        assert _safe_int("") is None

    def test_valid_string(self):
        assert _safe_int("42") == 42

    def test_non_numeric_string(self):
        assert _safe_int("abc") is None


# --- _parse_area_query tests ---


class TestParseAreaQuery:
    def test_intro_name(self):
        result = _run(_parse_area_query("介绍下西宁新华联索菲特大酒店"))
        assert result is not None
        assert result["name"] == "西宁新华联索菲特大酒店"

    def test_recommend_area(self):
        result = _run(_parse_area_query("推荐北京的住宿"))
        assert result is not None
        assert result["area"] == "北京"

    def test_area_with_suffix(self):
        result = _run(_parse_area_query("杭州有什么酒店"))
        assert result is not None
        assert result["area"] == "杭州"

    def test_airport_transfer(self):
        result = _run(_parse_area_query("三亚机场接送"))
        assert result is not None
        assert result["area"] == "三亚"

    def test_llm_fallback_on_no_match(self):
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.content = '{"area": "上海", "name": ""}'
        mock_client.chat_completion = AsyncMock(return_value=mock_response)
        with patch("ai.llm.client.get_llm_client", return_value=mock_client):
            result = _run(_parse_area_query("hello world"))
            assert result is not None
            assert result["area"] == "上海"

    def test_llm_fallback_exception(self):
        mock_client = MagicMock()
        mock_client.chat_completion = AsyncMock(side_effect=Exception("LLM down"))
        with patch("ai.llm.client.get_llm_client", return_value=mock_client):
            result = _run(_parse_area_query("xyz"))
            assert result is None


# --- _parse_date_from_query tests ---


class TestParseDateFromQuery:
    def test_valid_date_via_llm(self):
        """A non-regex query should fall through to LLM."""
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.content = '{"date": "2026-05-10"}'
        mock_client.chat_completion = AsyncMock(return_value=mock_response)
        with patch("ai.knowledge.provider.get_llm_client", return_value=mock_client):
            result = _run(_parse_date_from_query("五一假期之后"))
            assert result == "2026-05-10"

    def test_null_date(self):
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.content = '{"date": null}'
        mock_client.chat_completion = AsyncMock(return_value=mock_response)
        with patch("ai.knowledge.provider.get_llm_client", return_value=mock_client):
            result = _run(_parse_date_from_query("随便聊聊"))
            assert result is None

    def test_llm_exception(self):
        mock_client = MagicMock()
        mock_client.chat_completion = AsyncMock(side_effect=Exception("LLM down"))
        with patch("ai.knowledge.provider.get_llm_client", return_value=mock_client):
            result = _run(_parse_date_from_query("我什么时候有空"))
            assert result is None

    def test_regex_today(self):
        """'今天' should resolve via regex without calling LLM."""
        result = _run(_parse_date_from_query("今天有什么安排"))
        from datetime import date
        assert result == date.today().isoformat()

    def test_regex_tomorrow(self):
        """'明天' should resolve via regex without calling LLM."""
        result = _run(_parse_date_from_query("明天的行程"))
        from datetime import date, timedelta
        assert result == (date.today() + timedelta(days=1)).isoformat()

    def test_regex_day_after_tomorrow(self):
        result = _run(_parse_date_from_query("后天"))
        from datetime import date, timedelta
        assert result == (date.today() + timedelta(days=2)).isoformat()

    def test_regex_weekday(self):
        """'下周三' should resolve via regex."""
        result = _run(_parse_date_from_query("下周三"))
        from datetime import date, timedelta
        today = date.today()
        target_wd = 2  # Wednesday
        days_ahead = (target_wd - today.weekday()) % 7 + 7
        assert result == (today + timedelta(days=days_ahead)).isoformat()

    def test_regex_month_day(self):
        """'5月10日' should resolve via regex."""
        result = _run(_parse_date_from_query("5月10日"))
        assert result is not None
        assert result.endswith("-05-10")


# --- BusDBProvider tests ---


class TestBusDBProvider:
    def test_no_route_match(self):
        provider = BusDBProvider()
        ctx = KnowledgeContext(user_message="hello")
        chunks = _run(provider.retrieve("hello", ctx))
        assert "汽车票查询请提供" in chunks[0].content

    def test_with_results(self):
        provider = BusDBProvider()
        ctx = KnowledgeContext(user_message="从北京到天津")
        mock_rows = [{
            "route_name": "京津快线", "departure_city": "北京", "arrival_city": "天津",
            "departure_time": "08:00", "arrival_time": "10:00", "sale_price_amount": 50.0,
        }]
        with patch("ai.knowledge.provider.fetch_buses", new_callable=AsyncMock, return_value=mock_rows):
            chunks = _run(provider.retrieve("从北京到天津的汽车", ctx))
            assert "【汽车】" in chunks[0].content
            assert "京津快线" in chunks[0].content

    def test_empty_results(self):
        provider = BusDBProvider()
        ctx = KnowledgeContext(user_message="从北京到天津")
        with patch("ai.knowledge.provider.fetch_buses", new_callable=AsyncMock, return_value=[]):
            chunks = _run(provider.retrieve("从北京到天津的汽车", ctx))
            assert "抱歉" in chunks[0].content


# --- TransferDBProvider tests ---


class TestTransferDBProvider:
    def test_no_area(self):
        provider = TransferDBProvider()
        ctx = KnowledgeContext(user_message="接送服务")
        chunks = _run(provider.retrieve("接送服务", ctx))
        assert "请提供" in chunks[0].content

    def test_with_results(self):
        provider = TransferDBProvider()
        ctx = KnowledgeContext(user_message="三亚机场接送")
        mock_rows = [{
            "service_code": "S001", "service_name": "三亚机场接机",
            "vehicle_type_code": "sedan", "passenger_capacity": 4,
            "price_amount": 200.0, "available_inventory": 5,
        }]
        with patch("ai.knowledge.provider.fetch_transfers", new_callable=AsyncMock, return_value=mock_rows):
            chunks = _run(provider.retrieve("三亚机场接送", ctx))
            assert "【接送服务】" in chunks[0].content

    def test_empty_results(self):
        provider = TransferDBProvider()
        ctx = KnowledgeContext(user_message="三亚机场接送")
        with patch("ai.knowledge.provider.fetch_transfers", new_callable=AsyncMock, return_value=[]):
            chunks = _run(provider.retrieve("三亚机场接送", ctx))
            assert "抱歉" in chunks[0].content


# --- UserScheduleDBProvider tests ---


class TestUserScheduleDBProvider:
    def test_no_user_id(self):
        provider = UserScheduleDBProvider()
        ctx = KnowledgeContext(user_message="明天有什么安排", user_id=None)
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.content = '{"date": "2026-05-10"}'
        mock_client.chat_completion = AsyncMock(return_value=mock_response)
        with patch("ai.knowledge.provider.get_llm_client", return_value=mock_client):
            chunks = _run(provider.retrieve("明天有什么安排", ctx))
            assert "请先登录" in chunks[0].content

    def test_no_date(self):
        provider = UserScheduleDBProvider()
        ctx = KnowledgeContext(user_message="随便聊聊", user_id=1)
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.content = '{"date": null}'
        mock_client.chat_completion = AsyncMock(return_value=mock_response)
        with patch("ai.llm.client.get_llm_client", return_value=mock_client):
            chunks = _run(provider.retrieve("随便聊聊", ctx))
            assert "请提供具体的日期" in chunks[0].content

    def test_with_results(self):
        provider = UserScheduleDBProvider()
        ctx = KnowledgeContext(user_message="明天有什么安排", user_id=42)
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.content = '{"date": "2026-05-10"}'
        mock_client.chat_completion = AsyncMock(return_value=mock_response)
        mock_rows = [{
            "product_name": "三亚湾酒店", "travel_time": "2026-05-10 14:00",
            "order_no": "ORD001", "status_code": "confirmed",
        }]
        with patch("ai.knowledge.provider.get_llm_client", return_value=mock_client), \
             patch("ai.knowledge.provider.fetch_user_schedule", new_callable=AsyncMock, return_value=mock_rows):
            chunks = _run(provider.retrieve("明天有什么安排", ctx))
            assert "2026-05-10" in chunks[0].content
            assert "三亚湾酒店" in chunks[0].content

    def test_empty_schedule(self):
        provider = UserScheduleDBProvider()
        ctx = KnowledgeContext(user_message="明天有什么安排", user_id=42)
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.content = '{"date": "2026-05-10"}'
        mock_client.chat_completion = AsyncMock(return_value=mock_response)
        with patch("ai.knowledge.provider.get_llm_client", return_value=mock_client), \
             patch("ai.knowledge.provider.fetch_user_schedule", new_callable=AsyncMock, return_value=[]):
            chunks = _run(provider.retrieve("明天有什么安排", ctx))
            assert "没有安排" in chunks[0].content
