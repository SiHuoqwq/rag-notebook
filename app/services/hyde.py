from app.services.llm import LLMService

HYDE_PROMPT = """你是一个知识库助手。请根据用户的问题，写一段假设性的回答段落。
这段回答不需要基于真实知识，而是根据问题推断"理想文档中可能包含的内容"。
请用中文回答，控制在 200 字以内。

用户问题: {question}

假设性回答:"""


class HyDEGenerator:
    def __init__(self):
        self.llm = LLMService()

    async def generate(self, question: str) -> str:
        messages = [{"role": "user", "content": HYDE_PROMPT.format(question=question)}]
        return await self.llm.chat(messages, temperature=0.3)
