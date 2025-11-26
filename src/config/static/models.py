"""
Cấu hình model mặc định

File này định nghĩa tất cả cấu hình model mặc định mà hệ thống hỗ trợ, bao gồm:
- Chat model (LLM)
- Embedding model
- Reranker model
"""

from pydantic import BaseModel, Field


class ChatModelProvider(BaseModel):
    """Cấu hình nhà cung cấp chat model"""

    name: str = Field(..., description="Tên hiển thị nhà cung cấp")
    url: str = Field(..., description="URL tài liệu nhà cung cấp hoặc danh sách model")
    base_url: str = Field(..., description="API base URL")
    default: str = Field(..., description="Tên model mặc định")
    env: str = Field(..., description="Tên biến môi trường API Key")
    models: list[str] = Field(default_factory=list, description="Danh sách model được hỗ trợ")
    custom: bool = Field(default=False, description="Có phải nhà cung cấp tùy chỉnh không")


class EmbedModelInfo(BaseModel):
    """Cấu hình embedding model"""

    name: str = Field(..., description="Tên model")
    dimension: int = Field(..., description="Số chiều vector")
    base_url: str = Field(..., description="API base URL")
    api_key: str = Field(..., description="API Key hoặc tên biến môi trường")


class RerankerInfo(BaseModel):
    """Cấu hình reranker model"""

    name: str = Field(..., description="Tên model")
    base_url: str = Field(..., description="API base URL")
    api_key: str = Field(..., description="API Key hoặc tên biến môi trường")


# ============================================================
# Cấu hình chat model mặc định
# ============================================================

DEFAULT_CHAT_MODEL_PROVIDERS: dict[str, ChatModelProvider] = {
    "openai": ChatModelProvider(
        name="OpenAI",
        url="https://platform.openai.com/docs/models",
        base_url="https://gpt1.shupremium.com/v1",
        default="gpt-4o-mini",
        env="OPENAI_API_KEY",
        models=["gpt-4", "gpt-4o", "gpt-4o-mini"],
    ),
    "deepseek": ChatModelProvider(
        name="DeepSeek",
        url="https://platform.deepseek.com/api-docs/zh-cn/pricing",
        base_url="https://api.deepseek.com/v1",
        default="deepseek-chat",
        env="DEEPSEEK_API_KEY",
        models=["deepseek-chat", "deepseek-reasoner"],
    ),
    "zhipu": ChatModelProvider(
        name="Zhipu AI (Zhipu)",
        url="https://open.bigmodel.cn/dev/api",
        base_url="https://open.bigmodel.cn/api/paas/v4/",
        default="glm-4.5-flash",
        env="ZHIPUAI_API_KEY",
        models=["glm-4.6", "glm-4.5-air", "glm-4.5-flash"],
    ),
    "siliconflow": ChatModelProvider(
        name="SiliconFlow",
        url="https://cloud.siliconflow.cn/models",
        base_url="https://api.siliconflow.cn/v1",
        default="deepseek-ai/DeepSeek-V3.2-Exp",
        env="SILICONFLOW_API_KEY",
        models=[
            "deepseek-ai/DeepSeek-V3.2-Exp",
            "Qwen/Qwen3-235B-A22B-Thinking-2507",
            "Qwen/Qwen3-235B-A22B-Instruct-2507",
            "moonshotai/Kimi-K2-Instruct-0905",
            "zai-org/GLM-4.6",
        ],
    ),
    "together.ai": ChatModelProvider(
        name="Together.ai",
        url="https://api.together.ai/models",
        base_url="https://api.together.xyz/v1/",
        default="meta-llama/Llama-3.3-70B-Instruct-Turbo-Free",
        env="TOGETHER_API_KEY",
        models=["meta-llama/Llama-3.3-70B-Instruct-Turbo-Free"],
    ),
    "dashscope": ChatModelProvider(
        name="Aliyun Bailian (DashScope)",
        url="https://bailian.console.aliyun.com/?switchAgent=10226727&productCode=p_efm#/model-market",
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        default="qwen-max-latest",
        env="DASHSCOPE_API_KEY",
        models=[
            "qwen-max-latest",
            "qwen-plus-latest",
            "qwen-turbo-latest",
            "qwen3-235b-a22b-thinking-2507",
            "qwen3-235b-a22b-instruct-2507",
        ],
    ),
    "ark": ChatModelProvider(
        name="Doubao (Ark)",
        url="https://console.volcengine.com/ark/region:ark+cn-beijing/model",
        base_url="https://ark.cn-beijing.volces.com/api/v3",
        default="doubao-seed-1-6-250615",
        env="ARK_API_KEY",
        models=[
            "doubao-seed-1-6-250615",
            "doubao-seed-1-6-thinking-250715",
            "doubao-seed-1-6-flash-250715",
        ],
    ),
    "openrouter": ChatModelProvider(
        name="OpenRouter",
        url="https://openrouter.ai/models",
        base_url="https://openrouter.ai/api/v1",
        default="openai/gpt-4o",
        env="OPENROUTER_API_KEY",
        models=[
            "openai/gpt-4o",
            "x-ai/grok-4",
            "google/gemini-2.5-pro",
            "anthropic/claude-sonnet-4",
        ],
    ),
    # "moonshot": ChatModelProvider(
    #     name="Moonshot AI",
    #     url="https://platform.moonshot.cn/docs/overview",
    #     base_url="https://api.moonshot.cn/v1",
    #     default="kimi-latest",
    #     env="MOONSHOT_API_KEY",
    #     models=[
    #         "kimi-latest",
    #         "kimi-k2-thinking",
    #         "kimi-k2-0905-preview",
    #     ],
    # ), # Hiện có vấn đề tương thích Error code: 400 - {'error': {'message': 'Invalid request: function name is invalid, must start with a letter and can contain letters, numbers, underscores, and dashes', 'type': 'invalid_request_error'}}   # noqa: E501
    "modelscope": ChatModelProvider(
        name="ModelScope",
        url="https://www.modelscope.cn/docs/model-service/API-Inference/intro",
        base_url="https://api-inference.modelscope.cn/v1/",
        default="deepseek-ai/DeepSeek-V3.2-Exp",
        env="MODELSCOPE_ACCESS_TOKEN",
        models=[
            "Qwen/Qwen3-32B",
            "deepseek-ai/DeepSeek-V3.2-Exp"
        ],
    ),
}


# ============================================================
# Cấu hình embedding model mặc định
# ============================================================

DEFAULT_EMBED_MODELS: dict[str, EmbedModelInfo] = {
    "siliconflow/BAAI/bge-m3": EmbedModelInfo(
        name="BAAI/bge-m3",
        dimension=1024,
        base_url="https://api.siliconflow.cn/v1/embeddings",
        api_key="SILICONFLOW_API_KEY",
    ),
    "siliconflow/Pro/BAAI/bge-m3": EmbedModelInfo(
        name="Pro/BAAI/bge-m3",
        dimension=1024,
        base_url="https://api.siliconflow.cn/v1/embeddings",
        api_key="SILICONFLOW_API_KEY",
    ),
    "siliconflow/Qwen/Qwen3-Embedding-0.6B": EmbedModelInfo(
        name="Qwen/Qwen3-Embedding-0.6B",
        dimension=1024,
        base_url="https://api.siliconflow.cn/v1/embeddings",
        api_key="SILICONFLOW_API_KEY",
    ),
    "vllm/Qwen/Qwen3-Embedding-0.6B": EmbedModelInfo(
        name="Qwen3-Embedding-0.6B",
        dimension=1024,
        base_url="http://localhost:8000/v1/embeddings",
        api_key="no_api_key",
    ),
    "ollama/nomic-embed-text": EmbedModelInfo(
        name="nomic-embed-text",
        dimension=768,
        base_url="http://localhost:11434/api/embed",
        api_key="no_api_key",
    ),
    "ollama/bge-m3": EmbedModelInfo(
        name="bge-m3",
        dimension=1024,
        base_url="http://localhost:11434/api/embed",
        api_key="no_api_key",
    ),
    "dashscope/text-embedding-v4": EmbedModelInfo(
        name="text-embedding-v4",
        dimension=1024,
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1/embeddings",
        api_key="DASHSCOPE_API_KEY",
    ),
    "openai/text-embedding-3-small": EmbedModelInfo(
        name="text-embedding-3-small",
        dimension=1536,
        base_url="OPENAI_BASE_URL",
        api_key="OPENAI_API_KEY",
    ),
    "openai/text-embedding-3-large": EmbedModelInfo(
        name="text-embedding-3-large",
        dimension=3072,
        base_url="OPENAI_BASE_URL",
        api_key="OPENAI_API_KEY",
    ),
}


# ============================================================
# Cấu hình reranker model mặc định
# ============================================================

DEFAULT_RERANKERS: dict[str, RerankerInfo] = {
    "siliconflow/BAAI/bge-reranker-v2-m3": RerankerInfo(
        name="BAAI/bge-reranker-v2-m3",
        base_url="https://api.siliconflow.cn/v1/rerank",
        api_key="SILICONFLOW_API_KEY",
    ),
    "siliconflow/Pro/BAAI/bge-reranker-v2-m3": RerankerInfo(
        name="Pro/BAAI/bge-reranker-v2-m3",
        base_url="https://api.siliconflow.cn/v1/rerank",
        api_key="SILICONFLOW_API_KEY",
    ),
    "dashscope/gte-rerank-v2": RerankerInfo(
        name="gte-rerank-v2",
        base_url="https://dashscope.aliyuncs.com/api/v1/services/rerank/text-rerank/text-rerank",
        api_key="DASHSCOPE_API_KEY",
    ),
    "dashscope/qwen3-rerank": RerankerInfo(
        name="qwen3-rerank",
        base_url="https://dashscope.aliyuncs.com/api/v1/services/rerank/text-rerank/text-rerank",
        api_key="DASHSCOPE_API_KEY",
    ),
    "vllm/BAAI/bge-reranker-v2-m3": RerankerInfo(
        name="BAAI/bge-reranker-v2-m3",
        base_url="http://localhost:8000/v1/rerank",
        api_key="no_api_key",
    ),
}
