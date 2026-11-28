"""Pydantic schemas: API request bodies and the structured-JSON contracts we ask the LLM to follow."""
from __future__ import annotations

from pydantic import BaseModel, Field


# ------------------------------------------------------------ API requests
class LoginIn(BaseModel):
    email: str
    password: str


class RegisterIn(BaseModel):
    email: str
    password: str = Field(min_length=6)
    name: str = "Student"


class QuizGenerateIn(BaseModel):
    topic_ids: list[int] | None = None
    per_topic: int = Field(default=3, ge=2, le=4)
    weak_only: bool = False


class SubmitIn(BaseModel):
    answers: dict[str, str] = {}


class PlanIn(BaseModel):
    days: int = Field(default=5, ge=1, le=60)
    hours_per_day: float = Field(default=2.0, gt=0, le=16)


class ChatIn(BaseModel):
    message: str = Field(min_length=2, max_length=1000)
    topic_id: int | None = None


# ------------------------------------------------- LLM structured outputs
class TopicNode(BaseModel):
    name: str
    subtopics: list[str] = []


class TopicTree(BaseModel):
    topics: list[TopicNode]


class PastQuestionList(BaseModel):
    questions: list[str]


class GenQuestion(BaseModel):
    qtype: str  # "mcq" | "short"
    subtopic: str
    question: str
    options: list[str] = []
    correct_answer: str
    explanation: str
    source_id: int  # index of the numbered context block the question is based on


class GenQuiz(BaseModel):
    questions: list[GenQuestion]


class EvalItem(BaseModel):
    question_id: int
    is_correct: bool
    feedback: str


class EvalBatch(BaseModel):
    results: list[EvalItem]


class Reason(BaseModel):
    reason: str


class PlanTip(BaseModel):
    topic_id: int
    tip: str


class PlanTips(BaseModel):
    tips: list[PlanTip]


class TutorAnswer(BaseModel):
    covered: bool
    answer: str
    source_ids: list[int] = []
