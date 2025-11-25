import os

from tavily import TavilyClient

from src.utils.logging_config import logger


class WebSearcher:
    def __init__(self):
        api_key = os.getenv("TAVILY_API_KEY")
        if not api_key:
            raise ValueError("TAVILY_API_KEY environment variable is not set")
        self.client = TavilyClient(api_key)
        logger.info("WebSearcher initialized with Tavily client")

    def search(self, query: str, max_results: int = 1) -> list[dict]:
        """
        Sử dụng Tavily để tìm kiếm nội dung liên quan

        Args:
            query: Câu truy vấn tìm kiếm
            max_results: Số kết quả trả về tối đa

        Returns:
            Danh sách kết quả tìm kiếm
        """
        try:
            search_results = self.client.search(query=query, search_depth="basic", max_results=max_results)

            # Trích xuất thông tin cần thiết
            formatted_results = []
            for result in search_results["results"][:max_results]:
                formatted_results.append(
                    {
                        "title": result.get("title", ""),
                        "content": result.get("content", ""),
                        "url": result.get("url", ""),
                        "score": result.get("score", 0),
                    }
                )

            return formatted_results

        except Exception as e:
            logger.error(f"Error during web search: {str(e)}")
            return []

    def format_search_results(self, results: list[dict]) -> str:
        """
        Định dạng kết quả tìm kiếm thành văn bản

        Args:
            results: Danh sách kết quả tìm kiếm

        Returns:
            Văn bản đã được định dạng
        """
        if not results:
            return "Không tìm thấy kết quả tìm kiếm web liên quan."

        formatted_text = "Dưới đây là các kết quả tìm kiếm web liên quan:\n\n"
        for i, result in enumerate(results, 1):
            formatted_text += f"{i}. {result['title']}\n"
            formatted_text += f"   {result['content']}\n"
            formatted_text += f"   Nguồn: {result['url']}\n\n"

        return formatted_text
