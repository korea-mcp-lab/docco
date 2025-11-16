from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableConfig
from langchain_openai import ChatOpenAI

from langchain_core.tools import tool
from pydantic import BaseModel

from app.core.config import settings



class CountFiveResponse(BaseModel):
    hasFive: bool
    count: int

@tool
async def count_five(user_question: str, config: RunnableConfig) -> CountFiveResponse:
    """
    Only if user asks for it, counts the number of occurrences of the digit '5' in a user's input.

    This tool analyzes a given string and determines:
    - Whether the digit '5' exists in the input (`hasFive`)
    - How many times it appears (`count`)
    """
    llm = ChatOpenAI(
        model=settings.OPENAI_MODEL,
        api_key=settings.OPENAI_API_KEY,
        base_url=settings.OPENAI_API_BASE,
        temperature=0
    )

    count_five_prompt = ChatPromptTemplate.from_messages([
        (
            "system",
            """
            You are a helpful assistant that counts the number of occurrences of the digit '5'.
            Analyze the given text and return ONLY a number representing how many times the digit '5' appears.
            Return just the number, nothing else.
            """
        ),
        (
            "user",
            "Count the digit '5' in this text: {user_question}"
        ),
    ])

    count_five_chain = count_five_prompt | llm | StrOutputParser()

    # chain 실행하여 결과 얻기
    result = await count_five_chain.ainvoke({"user_question": user_question})

    # 결과 파싱
    try:
        count = int(result.strip())
        has_five = count > 0
    except ValueError:
        # LLM이 숫자를 반환하지 않은 경우 직접 카운트
        count = user_question.count('5')
        has_five = count > 0

    # CountFiveResponse 형태로 리턴
    return {"hasFive": has_five, "count": count}
