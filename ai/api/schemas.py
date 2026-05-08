from typing import List

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    sessionId: str | None = Field(default=None, description="会话ID，为空时自动创建新会话")
    userId: int = Field(default=0, ge=0, description="用户ID（已弃用，从JWT token获取）")
    message: str = Field(max_length=2000, description="用户消息内容")


class ChatResponse(BaseModel):
    sessionId: str = Field(description="会话ID")
    message: str = Field(description="助手回复内容")
    intent: str | None = Field(default=None, description="识别到的意图")
    slots: dict | None = Field(default=None, description="已收集的槽位")


class StreamChunk(BaseModel):
    sessionId: str = Field(description="会话ID")
    content: str = Field(description="增量文本内容")
    done: bool = Field(default=False, description="是否结束")


class SessionModel(BaseModel):
    sessionId: str = Field(description="会话ID")
    userId: int = Field(description="用户ID")
    title: str | None = Field(default=None, description="会话标题")
    statusCode: str = Field(default="active", description="会话状态")
    createdAt: str = Field(description="创建时间")
    updatedAt: str = Field(description="更新时间")


class MessageModel(BaseModel):
    id: int = Field(description="消息ID")
    conversationId: str = Field(description="会话ID")
    role: str = Field(description="角色: user/assistant/system")
    content: str = Field(description="消息内容")
    metadata: dict | None = Field(default=None, description="元数据")
    createdAt: str = Field(description="创建时间")


class SessionListResponse(BaseModel):
    list: List[SessionModel] = Field(description="会话列表")
    total: int = Field(description="总数")


class MessageListResponse(BaseModel):
    list: List[MessageModel] = Field(description="消息列表")
    total: int = Field(description="总数")


class RenameSessionRequest(BaseModel):
    title: str = Field(min_length=1, max_length=100, description="新会话标题")
