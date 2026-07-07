from app.services.llm import LLMService

TAG_PROMPT = """请为以下笔记内容生成 2-5 个标签。标签应该简洁（1-3个词），能够概括内容主题。
只输出标签列表，用逗号分隔。例如: Python, FastAPI, Web开发

笔记标题: {title}
笔记内容: {content}

标签:"""


class TaggingService:
    def __init__(self):
        self.llm = LLMService()

    async def generate_tags(self, title: str, content: str) -> list[str]:
        prompt = TAG_PROMPT.format(title=title, content=content[:2000])
        messages = [{"role": "user", "content": prompt}]
        result = await self.llm.chat(messages, temperature=0.3)
        tags = [t.strip() for t in result.split(",") if t.strip()]
        return tags[:5]
